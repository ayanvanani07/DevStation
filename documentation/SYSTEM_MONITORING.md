# System Resource Monitoring Guide

## Metrics Collected (`psutil`)
1. **CPU:** Overall utilization %, logical & physical core counts, frequency (MHz), and per-core utilization bars.
2. **Memory & Swap:** Total, used, and available physical RAM (MB) plus utilization % and Windows pagefile/swap metrics.
3. **Storage & Disk I/O:** Mounted drives (`psutil.disk_partitions(all=False)`) excluding inaccessible drives gracefully, with total/used/free GB and cumulative read/write counters.
4. **Network:** Active adapter link status, speed, IP addresses, and non-blocking delta throughput (bytes/sec upload & download).
5. **Host Identity & Uptime:** OS name/version, platform, architecture, hostname, boot timestamp, and uptime duration.

## Sampling & History
- `MonitoringCollector` runs inside `agent/main.py` lifespan, recording bounded `SystemMetricSnapshot` rows at the interval configured in `MonitoringPreference.metrics_poll_interval_seconds` (2–60s).
- Snapshots are streamed immediately to connected UI clients via WebSocket `/ws/v1/events` (`type: "monitoring.metrics"`).
- Users may trigger immediate sampling via **Sample Now** (`POST /api/v1/monitoring/system/sample`).
