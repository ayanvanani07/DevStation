"""Workflow scheduler supporting cron, interval, and one-time triggers with safe missed-run skipping."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional, Set

from sqlalchemy.orm import Session

from database.connection import get_session_factory
from src.models.automation import AutomationTrigger, AutomationWorkflow

logger = logging.getLogger("devstation.automation.scheduler")

_CRON_LIMITS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))


def _parse_cron_field(field: str, min_val: int, max_val: int, is_dow: bool = False) -> Set[int]:
    values: Set[int] = set()
    for part in field.split(","):
        part = part.strip()
        if not part:
            raise ValueError("Empty cron segment.")
        step = 1
        if "/" in part:
            base, step_str = part.split("/", 1)
            if not step_str.isdigit() or int(step_str) <= 0:
                raise ValueError(f"Invalid step value '{step_str}' in cron field '{field}'.")
            step = int(step_str)
        else:
            base = part

        if base == "*":
            start, end = min_val, max_val
        elif "-" in base:
            s_str, e_str = base.split("-", 1)
            if not s_str.isdigit() or not e_str.isdigit():
                raise ValueError(f"Invalid range '{base}' in cron field '{field}'.")
            start, end = int(s_str), int(e_str)
            if start > end or start < min_val or end > max_val:
                raise ValueError(f"Cron range '{base}' out of bounds ({min_val}-{max_val}).")
        else:
            if not base.isdigit():
                raise ValueError(f"Invalid token '{base}' in cron field '{field}'.")
            num = int(base)
            if num < min_val or num > max_val:
                raise ValueError(f"Cron value {num} out of bounds ({min_val}-{max_val}).")
            start, end = num, (max_val if "/" in part else num)

        for v in range(start, end + 1, step):
            values.add(0 if (is_dow and v == 7) else v)
    return values


def validate_cron_expression(expr: str) -> tuple[Set[int], Set[int], Set[int], Set[int], Set[int]]:
    parts = (expr or "").strip().split()
    if len(parts) != 5:
        raise ValueError("Cron expression must contain 5 fields: minute hour day month weekday.")
    parsed = tuple(
        _parse_cron_field(parts[idx], _CRON_LIMITS[idx][0], _CRON_LIMITS[idx][1], is_dow=(idx == 4))
        for idx in range(5)
    )
    return parsed  # type: ignore[return-value]


def compute_next_cron_run(expr: str, after: Optional[datetime] = None) -> datetime:
    """Compute the next matching UTC timestamp strictly after `after`."""
    mins, hours, doms, months, dows = validate_cron_expression(expr)
    base = (after or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(second=0, microsecond=0)
    candidate = base + timedelta(minutes=1)
    # Search up to 366 days ahead
    max_checks = 366 * 24 * 60
    step = 0
    while step < max_checks:
        step += 1
        if candidate.month not in months:
            # Advance to next month cleanly
            next_month = candidate.month + 1
            year = candidate.year + (1 if next_month > 12 else 0)
            month = 1 if next_month > 12 else next_month
            candidate = candidate.replace(year=year, month=month, day=1, hour=0, minute=0)
            continue
        # Python weekday(): Monday=0..Sunday=6 -> cron 0=Sun,1=Mon..6=Sat
        cron_dow = (candidate.weekday() + 1) % 7
        if candidate.day not in doms or cron_dow not in dows:
            candidate = (candidate + timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if candidate.hour not in hours:
            candidate = (candidate + timedelta(hours=1)).replace(minute=0)
            continue
        if candidate.minute in mins:
            return candidate
        candidate = candidate + timedelta(minutes=1)
    raise ValueError("Cron expression does not match any date within 366 days.")


def compute_next_trigger_time(
    trigger_type: str,
    configuration: dict,
    now: Optional[datetime] = None,
) -> Optional[datetime]:
    """Calculate the next execution datetime cleanly without backfilling past intervals."""
    ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if trigger_type == "interval":
        seconds = int(configuration.get("interval_seconds") or 0)
        if seconds < 10:
            raise ValueError("interval_seconds must be at least 10 seconds.")
        return ref + timedelta(seconds=seconds)
    if trigger_type == "cron":
        return compute_next_cron_run(str(configuration.get("cron") or ""), after=ref)
    if trigger_type == "once":
        raw_at = str(configuration.get("run_at") or "").strip()
        if not raw_at:
            raise ValueError("run_at ISO datetime is required for one-time triggers.")
        dt = datetime.fromisoformat(raw_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt if dt > ref else None
    return None


class WorkflowScheduler:
    """Agent-owned background scheduler for enabled scheduled triggers."""

    MISSED_RUN_GRACE_SECONDS = 90

    def __init__(self) -> None:
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._dispatch_fn: Optional[Callable[[int, str], None]] = None

    def set_dispatcher(self, fn: Callable[[int, str], None]) -> None:
        self._dispatch_fn = fn

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._skip_stale_schedules_on_startup()
        self._thread = threading.Thread(target=self._run_loop, name="devstation-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _skip_stale_schedules_on_startup(self) -> None:
        """Advance overdue next_run_at values on startup instead of firing missed runs all at once."""
        now = datetime.now(timezone.utc)
        grace = now - timedelta(seconds=self.MISSED_RUN_GRACE_SECONDS)
        SessionLocal = get_session_factory()
        with SessionLocal() as db:
            rows = (
                db.query(AutomationTrigger)
                .filter(
                    AutomationTrigger.enabled.is_(True),
                    AutomationTrigger.trigger_type.in_(["interval", "cron", "once"]),
                    AutomationTrigger.next_run_at.isnot(None),
                )
                .all()
            )
            changed = False
            for trig in rows:
                nxt = trig.next_run_at
                if nxt and nxt.tzinfo is None:
                    nxt = nxt.replace(tzinfo=timezone.utc)
                if nxt and nxt < grace:
                    if trig.trigger_type == "once":
                        trig.enabled = False
                        trig.next_run_at = None
                    else:
                        trig.next_run_at = compute_next_trigger_time(trig.trigger_type, trig.configuration or {}, now=now)
                    changed = True
            if changed:
                db.commit()

    def tick_once(self, now: Optional[datetime] = None) -> int:
        """Inspect enabled scheduled triggers once; dispatch only non-missed due triggers."""
        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        grace = ref - timedelta(seconds=self.MISSED_RUN_GRACE_SECONDS)
        SessionLocal = get_session_factory()
        dispatched = 0
        due_jobs: list[tuple[int, str]] = []

        with SessionLocal() as db:
            triggers = (
                db.query(AutomationTrigger)
                .join(AutomationWorkflow, AutomationTrigger.workflow_id == AutomationWorkflow.id)
                .filter(
                    AutomationWorkflow.enabled.is_(True),
                    AutomationTrigger.enabled.is_(True),
                    AutomationTrigger.trigger_type.in_(["interval", "cron", "once"]),
                    AutomationTrigger.next_run_at.isnot(None),
                )
                .all()
            )
            for trig in triggers:
                nxt = trig.next_run_at
                if nxt and nxt.tzinfo is None:
                    nxt = nxt.replace(tzinfo=timezone.utc)
                if nxt is None or nxt > ref:
                    continue
                if nxt < grace:
                    # Missed-run safety policy: advance forward without replaying missed backlog
                    if trig.trigger_type == "once":
                        trig.enabled = False
                        trig.next_run_at = None
                    else:
                        trig.next_run_at = compute_next_trigger_time(trig.trigger_type, trig.configuration or {}, now=ref)
                    continue

                trig.last_triggered_at = ref
                if trig.trigger_type == "once":
                    trig.enabled = False
                    trig.next_run_at = None
                else:
                    trig.next_run_at = compute_next_trigger_time(trig.trigger_type, trig.configuration or {}, now=ref)
                due_jobs.append((trig.workflow_id, f"schedule:{trig.trigger_type}"))
            db.commit()

        for wf_id, source in due_jobs:
            if self._dispatch_fn is not None:
                try:
                    self._dispatch_fn(wf_id, source)
                    dispatched += 1
                except Exception as exc:  # pragma: no cover - defensive scheduler log
                    logger.warning("Scheduled workflow %s failed to dispatch: %s", wf_id, exc)
        return dispatched

    def _run_loop(self) -> None:
        while not self._stop_event.wait(5):
            try:
                self.tick_once()
            except Exception as exc:  # pragma: no cover
                logger.warning("Scheduler tick error: %s", exc)


workflow_scheduler = WorkflowScheduler()
