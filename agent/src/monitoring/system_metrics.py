"""Safe Windows-compatible system resource collector using psutil."""

from __future__ import annotations

import platform
import threading
import time
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import psutil

from src.monitoring.schemas import (
    CpuMetricsSchema,
    DiskDriveSchema,
    DiskIoSchema,
    MemoryMetricsSchema,
    NetworkInterfaceSchema,
    NetworkMetricsSchema,
    SystemHostInfoSchema,
    SystemMetricsSnapshotSchema,
)

_NET_LOCK = threading.Lock()
_PREV_NET_SAMPLE: Optional[Tuple[float, int, int]] = None


def collect_system_metrics(include_per_core: bool = True) -> SystemMetricsSnapshotSchema:
    """Collect real CPU, memory, disk, network, and host uptime metrics without blocking."""
    global _PREV_NET_SAMPLE

    warnings: List[str] = []
    now_dt = datetime.now(timezone.utc)

    # CPU
    try:
        util = round(float(psutil.cpu_percent(interval=None)), 1)
    except Exception as exc:
        util = 0.0
        warnings.append(f"CPU utilization unavailable: {exc}")

    try:
        logical_cores = psutil.cpu_count(logical=True) or 0
        physical_cores = psutil.cpu_count(logical=False)
    except Exception:
        logical_cores = 0
        physical_cores = None

    freq_mhz: Optional[float] = None
    freq_max_mhz: Optional[float] = None
    try:
        freq = psutil.cpu_freq()
        if freq is not None:
            freq_mhz = round(float(freq.current), 1)
            freq_max_mhz = round(float(freq.max), 1) if freq.max else None
    except Exception:
        pass

    per_core: List[float] = []
    if include_per_core:
        try:
            per_core = [round(float(x), 1) for x in psutil.cpu_percent(interval=None, percpu=True)]
        except Exception:
            per_core = []

    cpu_schema = CpuMetricsSchema(
        utilization_percent=util,
        logical_cores=logical_cores,
        physical_cores=physical_cores,
        frequency_mhz=freq_mhz,
        frequency_max_mhz=freq_max_mhz,
        per_core_percent=per_core,
    )

    # Memory & Swap
    try:
        vmem = psutil.virtual_memory()
        total_mb = round(vmem.total / (1024 * 1024), 1)
        used_mb = round(vmem.used / (1024 * 1024), 1)
        avail_mb = round(vmem.available / (1024 * 1024), 1)
        mem_pct = round(float(vmem.percent), 1)
    except Exception as exc:
        total_mb = used_mb = avail_mb = mem_pct = 0.0
        warnings.append(f"Memory metrics unavailable: {exc}")

    try:
        swap = psutil.swap_memory()
        swap_total_mb = round(swap.total / (1024 * 1024), 1)
        swap_used_mb = round(swap.used / (1024 * 1024), 1)
        swap_pct = round(float(swap.percent), 1)
    except Exception:
        swap_total_mb = swap_used_mb = swap_pct = 0.0

    memory_schema = MemoryMetricsSchema(
        total_mb=total_mb,
        used_mb=used_mb,
        available_mb=avail_mb,
        utilization_percent=mem_pct,
        swap_total_mb=swap_total_mb,
        swap_used_mb=swap_used_mb,
        swap_percent=swap_pct,
    )

    # Disks
    drives: List[DiskDriveSchema] = []
    primary_disk_pct = 0.0
    try:
        partitions = psutil.disk_partitions(all=False)
        for part in partitions:
            if not part.mountpoint:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue
            drive = DiskDriveSchema(
                device=part.device,
                mountpoint=part.mountpoint,
                fstype=part.fstype or None,
                total_gb=round(usage.total / (1024**3), 2),
                used_gb=round(usage.used / (1024**3), 2),
                free_gb=round(usage.free / (1024**3), 2),
                utilization_percent=round(float(usage.percent), 1),
            )
            drives.append(drive)
        if drives:
            primary_disk_pct = drives[0].utilization_percent
    except Exception as exc:
        warnings.append(f"Disk partition inspection failed: {exc}")

    disk_io_schema: Optional[DiskIoSchema] = None
    try:
        dio = psutil.disk_io_counters()
        if dio is not None:
            disk_io_schema = DiskIoSchema(
                read_bytes=int(dio.read_bytes),
                write_bytes=int(dio.write_bytes),
                read_count=int(dio.read_count),
                write_count=int(dio.write_count),
            )
    except Exception:
        disk_io_schema = None

    # Network
    upload_bps = 0.0
    download_bps = 0.0
    bytes_sent = 0
    bytes_recv = 0
    try:
        nio = psutil.net_io_counters(pernic=False)
        if nio is not None:
            bytes_sent = int(nio.bytes_sent)
            bytes_recv = int(nio.bytes_recv)
            now_mono = time.monotonic()
            with _NET_LOCK:
                if _PREV_NET_SAMPLE is not None:
                    prev_ts, prev_sent, prev_recv = _PREV_NET_SAMPLE
                    elapsed = now_mono - prev_ts
                    if elapsed > 0.05 and bytes_sent >= prev_sent and bytes_recv >= prev_recv:
                        upload_bps = round((bytes_sent - prev_sent) / elapsed, 1)
                        download_bps = round((bytes_recv - prev_recv) / elapsed, 1)
                _PREV_NET_SAMPLE = (now_mono, bytes_sent, bytes_recv)
    except Exception as exc:
        warnings.append(f"Network counters unavailable: {exc}")

    interfaces: List[NetworkInterfaceSchema] = []
    try:
        stats_map = psutil.net_if_stats()
        addrs_map = psutil.net_if_addrs()
        for iface_name, st in stats_map.items():
            addr_list: List[str] = []
            for addr in addrs_map.get(iface_name, []):
                if addr.address and not addr.address.startswith("fe80::"):
                    addr_list.append(addr.address)
            interfaces.append(
                NetworkInterfaceSchema(
                    name=iface_name,
                    is_up=bool(st.isup),
                    speed_mbps=int(st.speed) if st.speed else None,
                    addresses=addr_list[:4],
                )
            )
    except Exception as exc:
        warnings.append(f"Network interfaces unavailable: {exc}")

    network_schema = NetworkMetricsSchema(
        upload_bps=upload_bps,
        download_bps=download_bps,
        bytes_sent=bytes_sent,
        bytes_recv=bytes_recv,
        interfaces=interfaces,
    )

    # Host / OS
    boot_dt: Optional[datetime] = None
    uptime_sec = 0.0
    try:
        bt = psutil.boot_time()
        boot_dt = datetime.fromtimestamp(bt, tz=timezone.utc)
        uptime_sec = max(0.0, round(time.time() - bt, 1))
    except Exception:
        pass

    host_schema = SystemHostInfoSchema(
        os_name=platform.system(),
        os_version=platform.version(),
        platform=platform.platform(),
        architecture=platform.machine(),
        hostname=platform.node(),
        boot_time=boot_dt,
        uptime_seconds=uptime_sec,
    )

    return SystemMetricsSnapshotSchema(
        captured_at=now_dt,
        cpu=cpu_schema,
        memory=memory_schema,
        drives=drives,
        primary_disk_percent=primary_disk_pct,
        disk_io=disk_io_schema,
        network=network_schema,
        host=host_schema,
        warnings=warnings,
    )
