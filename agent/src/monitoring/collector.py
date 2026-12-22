"""Background metrics & alert collector integrated into FastAPI lifespan."""

from __future__ import annotations

import logging
import threading
import time

from database.connection import get_session_factory
from src.core.ws_events import ws_event_hub
from src.models.monitoring import SystemMetricSnapshot
from src.monitoring.alert_service import evaluate_alert_conditions
from src.monitoring.process_monitor import list_processes
from src.monitoring.retention import get_or_create_preferences_model, run_retention_cleanup
from src.monitoring.system_metrics import collect_system_metrics

logger = logging.getLogger("devstation.monitoring.collector")


class MonitoringCollector:
    """Thread-safe periodic system metric sampler and alert evaluator."""

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._tick_counter = 0

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run_loop, name="MonitoringCollector", daemon=True)
            self._thread.start()
            logger.info("Monitoring collector started.")

    def stop(self) -> None:
        with self._lock:
            self._stop_event.set()
            thread = self._thread
            self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)
            logger.info("Monitoring collector stopped.")

    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def tick_once(self) -> SystemMetricSnapshot | None:
        """Execute one deterministic sampling, snapshot write, and alert check cycle."""
        session_factory = get_session_factory()
        with session_factory() as db:
            pref = get_or_create_preferences_model(db)
            metrics = collect_system_metrics(include_per_core=False)
            proc_summary = list_processes(db, category="all", sort_by="cpu", limit=10, include_details=False)

            snap = SystemMetricSnapshot(
                cpu_percent=metrics.cpu.utilization_percent,
                memory_percent=metrics.memory.utilization_percent,
                memory_used_mb=metrics.memory.used_mb,
                memory_total_mb=metrics.memory.total_mb,
                disk_percent=metrics.primary_disk_percent,
                network_upload_bps=metrics.network.upload_bps,
                network_download_bps=metrics.network.download_bps,
                active_processes=proc_summary.total,
                devstation_processes=proc_summary.devstation_owned_count,
            )
            db.add(snap)
            db.commit()
            db.refresh(snap)

            evaluate_alert_conditions(db, metrics=metrics)

            self._tick_counter += 1
            if self._tick_counter % 30 == 0:
                run_retention_cleanup(db)

            ws_event_hub.publish(
                "monitoring.metrics",
                {
                    "captured_at": metrics.captured_at.isoformat(),
                    "cpu_percent": metrics.cpu.utilization_percent,
                    "memory_percent": metrics.memory.utilization_percent,
                    "memory_used_mb": metrics.memory.used_mb,
                    "memory_total_mb": metrics.memory.total_mb,
                    "disk_percent": metrics.primary_disk_percent,
                    "network_upload_bps": metrics.network.upload_bps,
                    "network_download_bps": metrics.network.download_bps,
                    "active_processes": proc_summary.total,
                    "devstation_processes": proc_summary.devstation_owned_count,
                    "poll_interval_seconds": pref.metrics_poll_interval_seconds,
                },
            )
            return snap

    def _run_loop(self) -> None:
        # Initial slight delay so startup completes cleanly before first poll
        if self._stop_event.wait(timeout=1.5):
            return
        while not self._stop_event.is_set():
            interval = 5
            try:
                self.tick_once()
                session_factory = get_session_factory()
                with session_factory() as db:
                    interval = max(2, min(60, get_or_create_preferences_model(db).metrics_poll_interval_seconds))
            except Exception as exc:
                logger.warning("Monitoring collector tick error: %s", exc)
            if self._stop_event.wait(timeout=float(interval)):
                break


monitoring_collector = MonitoringCollector()
