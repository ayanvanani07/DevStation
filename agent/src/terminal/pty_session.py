"""ConPTY-backed interactive terminal session manager with verified piped fallback."""

from __future__ import annotations

import asyncio
from collections import deque
import codecs
import logging
import os
import subprocess
import threading
import time
from datetime import datetime, timezone
from typing import Callable, Deque, Dict, List, Optional, Set

import psutil

from src.monitoring.process_monitor import register_owned_process, unregister_owned_process

logger = logging.getLogger("devstation.terminal.pty")

try:
    from winpty import PtyProcess as WinPtyProcess  # type: ignore

    HAS_WINPTY = True
except Exception:  # pragma: no cover - platform/environment fallback
    WinPtyProcess = None
    HAS_WINPTY = False


_SAFE_ENV_KEYS = {
    "ALLUSERSPROFILE",
    "APPDATA",
    "COMMONPROGRAMFILES",
    "COMMONPROGRAMFILES(X86)",
    "COMSPEC",
    "HOME",
    "HOMEDRIVE",
    "HOMEPATH",
    "LOCALAPPDATA",
    "NUMBER_OF_PROCESSORS",
    "OS",
    "PATH",
    "PATHEXT",
    "PROCESSOR_ARCHITECTURE",
    "PROGRAMDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PSMODULEPATH",
    "SYSTEMDRIVE",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "USERDOMAIN",
    "USERNAME",
    "USERPROFILE",
    "WINDIR",
}


def build_safe_terminal_env(extra_env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Build sanitized terminal environment preserving OS basics plus approved extra vars."""
    env: Dict[str, str] = {}
    for key, value in os.environ.items():
        if key.upper() in _SAFE_ENV_KEYS:
            env[key] = value
    env.setdefault("TERM", "xterm-256color")
    env.setdefault("COLORTERM", "truecolor")
    if extra_env:
        for key, value in extra_env.items():
            clean_key = str(key or "").strip()
            if not clean_key or "=" in clean_key or "\x00" in clean_key:
                continue
            env[clean_key] = str(value)
    return env


class LiveTerminalSession:
    """Manages a single live PTY/piped terminal process and its WS subscribers."""

    def __init__(
        self,
        *,
        session_uid: str,
        name: str,
        shell_type: str,
        command_argv: List[str],
        working_directory: str,
        cols: int = 100,
        rows: int = 28,
        project_id: Optional[int] = None,
        extra_env: Optional[Dict[str, str]] = None,
        on_exit_callback: Optional[Callable[[str, int], None]] = None,
    ) -> None:
        self.session_uid = session_uid
        self.name = name
        self.shell_type = shell_type
        self.command_argv = command_argv
        self.working_directory = working_directory
        self.cols = cols
        self.rows = rows
        self.project_id = project_id
        self.extra_env = extra_env or {}
        self.on_exit_callback = on_exit_callback

        self.pty_backend = "conpty"
        self.pid: Optional[int] = None
        self.exit_code: Optional[int] = None
        self.status: str = "starting"
        self.started_at = datetime.now(timezone.utc)
        self.ended_at: Optional[datetime] = None

        self._winpty = None
        self._proc: Optional[subprocess.Popen[bytes]] = None
        self._buffer: Deque[str] = deque(maxlen=400)
        self._lock = threading.Lock()
        self._stop_requested = False
        self._subscribers: Set[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict]]] = set()
        self._reader_thread: Optional[threading.Thread] = None
        self._stderr_thread: Optional[threading.Thread] = None

    def start(self) -> None:
        env = build_safe_terminal_env(self.extra_env)
        if HAS_WINPTY and WinPtyProcess is not None:
            try:
                cmd_line = subprocess.list2cmdline(self.command_argv)
                self._winpty = WinPtyProcess.spawn(
                    cmd_line,
                    cwd=self.working_directory,
                    env=env,
                    dimensions=(self.rows, self.cols),
                )
                self.pty_backend = "conpty"
                self.pid = getattr(self._winpty, "pid", None)
                self.status = "running"
                if self.pid:
                    register_owned_process(
                        int(self.pid),
                        f"Terminal: {self.name} ({self.shell_type})",
                        project_id=self.project_id,
                        source_module="terminal",
                    )
                self._reader_thread = threading.Thread(
                    target=self._read_winpty_loop,
                    name=f"devstation-pty-{self.session_uid[:8]}",
                    daemon=True,
                )
                self._reader_thread.start()
                return
            except Exception as exc:
                logger.warning(
                    "ConPTY spawn failed for %s (%s), falling back to piped process: %s",
                    self.shell_type,
                    self.session_uid,
                    exc,
                )

        # Fallback: non-ConPTY piped subprocess (truthfully flagged pty_backend='piped')
        self.pty_backend = "piped"
        self._proc = subprocess.Popen(
            self.command_argv,
            cwd=self.working_directory,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.pid = self._proc.pid
        self.status = "running"
        if self.pid:
            register_owned_process(
                int(self.pid),
                f"Terminal (piped): {self.name} ({self.shell_type})",
                project_id=self.project_id,
                source_module="terminal",
            )
        self._reader_thread = threading.Thread(
            target=self._read_pipe_loop,
            args=(self._proc.stdout, False),
            name=f"devstation-pipe-out-{self.session_uid[:8]}",
            daemon=True,
        )
        self._stderr_thread = threading.Thread(
            target=self._read_pipe_loop,
            args=(self._proc.stderr, True),
            name=f"devstation-pipe-err-{self.session_uid[:8]}",
            daemon=True,
        )
        self._reader_thread.start()
        self._stderr_thread.start()

    def subscribe(self, loop: asyncio.AbstractEventLoop) -> asyncio.Queue[dict]:
        q: asyncio.Queue[dict] = asyncio.Queue(maxsize=500)
        with self._lock:
            self._subscribers.add((loop, q))
        return q

    def unsubscribe(self, loop: asyncio.AbstractEventLoop, q: asyncio.Queue[dict]) -> None:
        with self._lock:
            self._subscribers.discard((loop, q))

    def _emit(self, payload: dict) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for loop, q in subs:
            if loop.is_closed():
                continue
            try:
                loop.call_soon_threadsafe(self._safe_put, q, payload)
            except RuntimeError:
                pass

    @staticmethod
    def _safe_put(q: asyncio.Queue[dict], payload: dict) -> None:
        try:
            q.put_nowait(payload)
        except asyncio.QueueFull:
            try:
                q.get_nowait()
                q.put_nowait(payload)
            except Exception:
                pass

    def _append_output(self, text: str) -> None:
        if not text:
            return
        with self._lock:
            self._buffer.append(text)
        self._emit({"type": "output", "data": text})

    def recent_output(self) -> str:
        with self._lock:
            return "".join(self._buffer)

    def write_input(self, data: str) -> None:
        if not self.is_alive():
            raise RuntimeError("Terminal session is no longer running.")
        if self._winpty is not None:
            self._winpty.write(data)
            return
        if self._proc is not None and self._proc.stdin is not None:
            encoded = data.encode("utf-8", errors="replace")
            self._proc.stdin.write(encoded)
            self._proc.stdin.flush()

    def send_interrupt(self) -> None:
        if not self.is_alive():
            return
        if self._winpty is not None:
            self._winpty.write("\x03")
            return
        if self._proc is not None and self._proc.stdin is not None:
            try:
                self._proc.stdin.write(b"\x03")
                self._proc.stdin.flush()
            except OSError:
                pass

    def resize(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        if self._winpty is not None and self.is_alive():
            try:
                self._winpty.setwinsize(rows, cols)
            except Exception as exc:
                logger.debug("Ignoring winpty resize error for %s: %s", self.session_uid, exc)

    def is_alive(self) -> bool:
        if self._winpty is not None:
            try:
                return bool(self._winpty.isalive())
            except Exception:
                return False
        if self._proc is not None:
            return self._proc.poll() is None
        return False

    def terminate(self, force: bool = True) -> Optional[int]:
        self._stop_requested = True
        pid = self.pid
        try:
            if self._winpty is not None:
                if self.is_alive():
                    self._winpty.terminate(force=force)
                self._winpty.close(force=force)
            elif self._proc is not None and self._proc.poll() is None:
                self._terminate_process_tree(self._proc.pid)
        except Exception as exc:
            logger.debug("Terminal termination warning for %s: %s", self.session_uid, exc)
        if pid:
            unregister_owned_process(pid)
        if self.status == "running":
            self.status = "closed"
        self.ended_at = datetime.now(timezone.utc)
        return self.exit_code

    @staticmethod
    def _terminate_process_tree(pid: int) -> None:
        try:
            parent = psutil.Process(pid)
            children = parent.children(recursive=True)
            for child in children:
                try:
                    child.terminate()
                except psutil.Error:
                    pass
            parent.terminate()
            psutil.wait_procs([parent, *children], timeout=2.0)
            for proc in [parent, *children]:
                if proc.is_running():
                    try:
                        proc.kill()
                    except psutil.Error:
                        pass
        except psutil.NoSuchProcess:
            pass

    def _finalize(self, exit_code: Optional[int]) -> None:
        if self.ended_at is not None and self.status in {"exited", "closed"}:
            return
        self.exit_code = 0 if exit_code is None else int(exit_code)
        self.status = "closed" if self._stop_requested else "exited"
        self.ended_at = datetime.now(timezone.utc)
        if self.pid:
            unregister_owned_process(self.pid)
        self._emit({"type": "exit", "exit_code": self.exit_code, "status": self.status})
        if self.on_exit_callback is not None:
            try:
                self.on_exit_callback(self.session_uid, self.exit_code)
            except Exception as exc:
                logger.debug("Terminal exit callback failed: %s", exc)

    def _read_winpty_loop(self) -> None:
        try:
            assert self._winpty is not None
            while not self._stop_requested:
                try:
                    chunk = self._winpty.read(4096)
                except EOFError:
                    break
                except OSError:
                    if not self._winpty.isalive():
                        break
                    time.sleep(0.03)
                    continue
                if chunk:
                    self._append_output(chunk)
                elif not self._winpty.isalive():
                    break
                else:
                    time.sleep(0.02)
        except Exception as exc:
            logger.debug("ConPTY reader terminated for %s: %s", self.session_uid, exc)
        finally:
            code = getattr(self._winpty, "exitstatus", None) if self._winpty is not None else None
            self._finalize(code)

    def _read_pipe_loop(self, stream, is_stderr: bool) -> None:
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        try:
            if stream is None:
                return
            while not self._stop_requested:
                chunk = stream.read(4096)
                if not chunk:
                    break
                text = decoder.decode(chunk, final=False)
                if text:
                    self._append_output(text)
            tail = decoder.decode(b"", final=True)
            if tail:
                self._append_output(tail)
        except Exception as exc:
            logger.debug("Pipe reader terminated for %s: %s", self.session_uid, exc)
        finally:
            if not is_stderr and self._proc is not None:
                code = self._proc.poll()
                if code is None:
                    try:
                        code = self._proc.wait(timeout=1.5)
                    except subprocess.TimeoutExpired:
                        code = None
                self._finalize(code)


class PtySessionRegistry:
    """In-memory coordinator tracking active ConPTY/piped terminal sessions."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._sessions: Dict[str, LiveTerminalSession] = {}

    def add(self, live: LiveTerminalSession) -> None:
        with self._lock:
            self._sessions[live.session_uid] = live

    def get(self, session_uid: str) -> Optional[LiveTerminalSession]:
        with self._lock:
            return self._sessions.get(session_uid)

    def remove(self, session_uid: str) -> Optional[LiveTerminalSession]:
        with self._lock:
            return self._sessions.pop(session_uid, None)

    def list_live(self) -> List[LiveTerminalSession]:
        with self._lock:
            return list(self._sessions.values())

    def shutdown_all(self) -> None:
        with self._lock:
            items = list(self._sessions.values())
            self._sessions.clear()
        for live in items:
            live.terminate(force=True)


pty_session_registry = PtySessionRegistry()
