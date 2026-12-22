"""Controlled process execution, live WS streaming, timeout, and cancellation manager."""

from __future__ import annotations

import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from src.core.ws_events import ws_event_hub
from src.integrations.quality.base import (
    MAX_OUTPUT_CHARS,
    QualityIntegrationError,
    redact_quality_output,
    truncate_output,
)

DEFAULT_EXECUTION_TIMEOUT_SEC = 180
MAX_EXECUTION_TIMEOUT_SEC = 900


@dataclass
class ProcessExecutionResult:
    """Captured result from a controlled quality tool subprocess invocation."""

    command: List[str]
    cwd: str
    status: str  # Passed | Failed | Canceled | Error
    exit_code: Optional[int]
    stdout: str
    stderr: str
    output_truncated: bool
    duration_seconds: float
    owner_pid: Optional[int] = None
    timed_out: bool = False
    canceled: bool = False


@dataclass
class _ManagedProcess:
    run_id: int
    process: subprocess.Popen
    pid: int
    cancel_requested: bool = False
    timed_out: bool = False


_LOCK = threading.Lock()
_ACTIVE_PROCESSES: Dict[int, _ManagedProcess] = {}
_CUSTOM_RUNNER: Optional[Callable[[List[str], Path, int, Optional[int]], ProcessExecutionResult]] = None


def set_quality_command_runner(
    runner: Optional[Callable[[List[str], Path, int, Optional[int]], ProcessExecutionResult]],
) -> None:
    """Test hook allowing mocked subprocess execution without patching subprocess internals globally."""
    global _CUSTOM_RUNNER
    _CUSTOM_RUNNER = runner


def _kill_process_tree(proc: subprocess.Popen, pid: int) -> None:
    """Terminate only a DevStation-owned subprocess and its child processes."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True,
                text=True,
                timeout=10,
                shell=False,
            )
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass
    else:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except OSError:
                pass


def cancel_managed_run(run_id: int) -> bool:
    """Cancel an active DevStation-owned test process if currently running."""
    with _LOCK:
        managed = _ACTIVE_PROCESSES.get(run_id)
        if not managed:
            return False
        managed.cancel_requested = True
        pid = managed.pid
        proc = managed.process

    _kill_process_tree(proc, pid)
    ws_event_hub.publish("quality.run_canceled", {"run_id": run_id, "pid": pid})
    return True


def list_active_run_ids() -> List[int]:
    with _LOCK:
        return list(_ACTIVE_PROCESSES.keys())


def run_quality_command(
    command: List[str],
    cwd: Path,
    timeout_seconds: int = DEFAULT_EXECUTION_TIMEOUT_SEC,
    run_id: Optional[int] = None,
    stream_events: bool = False,
) -> ProcessExecutionResult:
    """Execute a tool command using argument arrays inside a validated project directory."""
    if not command:
        raise QualityIntegrationError("Command cannot be empty.", status_code=400)
    if not cwd.exists() or not cwd.is_dir():
        raise QualityIntegrationError(f"Working directory does not exist: {cwd}", status_code=400)

    bounded_timeout = max(5, min(int(timeout_seconds), MAX_EXECUTION_TIMEOUT_SEC))

    if _CUSTOM_RUNNER is not None:
        return _CUSTOM_RUNNER(command, cwd, bounded_timeout, run_id)

    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    started = time.monotonic()

    try:
        proc = subprocess.Popen(
            command,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            creationflags=creationflags,
        )
    except FileNotFoundError as exc:
        raise QualityIntegrationError(
            f"Tool executable not found: {command[0]}",
            status_code=400,
            code="executable_not_found",
        ) from exc
    except PermissionError as exc:
        raise QualityIntegrationError(
            f"Permission denied executing {command[0]}: {exc}",
            status_code=403,
            code="permission_denied",
        ) from exc
    except OSError as exc:
        raise QualityIntegrationError(
            f"Failed to launch tool '{command[0]}': {exc}",
            status_code=500,
            code="launch_failed",
        ) from exc

    managed: Optional[_ManagedProcess] = None
    if run_id is not None:
        managed = _ManagedProcess(run_id=run_id, process=proc, pid=proc.pid)
        with _LOCK:
            _ACTIVE_PROCESSES[run_id] = managed
        if stream_events:
            ws_event_hub.publish(
                "quality.run_started",
                {"run_id": run_id, "pid": proc.pid, "command": " ".join(command)},
            )

    stdout_chunks: List[str] = []
    stderr_chunks: List[str] = []
    total_chars = 0
    truncated = False
    chunk_lock = threading.Lock()

    def _drain(pipe, sink: List[str], stream_name: str) -> None:
        nonlocal total_chars, truncated
        if pipe is None:
            return
        try:
            for line in iter(pipe.readline, ""):
                safe_line = redact_quality_output(line)
                with chunk_lock:
                    if total_chars < MAX_OUTPUT_CHARS * 2:
                        sink.append(safe_line)
                        total_chars += len(safe_line)
                    else:
                        truncated = True
                if stream_events and run_id is not None:
                    ws_event_hub.publish(
                        "quality.run_output",
                        {"run_id": run_id, "stream": stream_name, "line": safe_line.rstrip("\r\n")},
                    )
        finally:
            try:
                pipe.close()
            except OSError:
                pass

    t_out = threading.Thread(target=_drain, args=(proc.stdout, stdout_chunks, "stdout"), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, stderr_chunks, "stderr"), daemon=True)
    t_out.start()
    t_err.start()

    timed_out = False
    try:
        proc.wait(timeout=bounded_timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        if managed is not None:
            managed.timed_out = True
        _kill_process_tree(proc, proc.pid)
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
    finally:
        t_out.join(timeout=2)
        t_err.join(timeout=2)
        if run_id is not None:
            with _LOCK:
                _ACTIVE_PROCESSES.pop(run_id, None)

    duration = round(time.monotonic() - started, 3)
    raw_stdout = "".join(stdout_chunks)
    raw_stderr = "".join(stderr_chunks)
    clipped_stdout, trunc_out = truncate_output(raw_stdout)
    clipped_stderr, trunc_err = truncate_output(raw_stderr)
    output_truncated = truncated or trunc_out or trunc_err

    canceled = bool(managed and managed.cancel_requested)
    exit_code = proc.returncode

    if canceled:
        status = "Canceled"
    elif timed_out:
        status = "Error"
        clipped_stderr = (clipped_stderr + f"\n[Execution timed out after {bounded_timeout}s]").strip()
    elif exit_code == 0:
        status = "Passed"
    else:
        status = "Failed"

    if stream_events and run_id is not None:
        ws_event_hub.publish(
            "quality.run_completed",
            {
                "run_id": run_id,
                "status": status,
                "exit_code": exit_code,
                "duration": duration,
            },
        )

    return ProcessExecutionResult(
        command=command,
        cwd=str(cwd),
        status=status,
        exit_code=exit_code,
        stdout=clipped_stdout,
        stderr=clipped_stderr,
        output_truncated=output_truncated,
        duration_seconds=duration,
        owner_pid=proc.pid,
        timed_out=timed_out,
        canceled=canceled,
    )
