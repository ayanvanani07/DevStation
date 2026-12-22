"""Windows shell detection service for CMD, PowerShell, PowerShell 7, Git Bash, and WSL."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

from src.terminal.schemas import ShellInfoSchema


def _run_probe(args: List[str], timeout: float = 3.0) -> tuple[bool, str, str]:
    """Run a bounded read-only version/info command safely without a shell."""
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
            shell=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw_out = proc.stdout or b""
        raw_err = proc.stderr or b""
        # Windows tools like wsl.exe often emit UTF-16LE with null bytes.
        if b"\x00" in raw_out[:64]:
            stdout = raw_out.decode("utf-16-le", errors="replace").replace("\x00", "")
        else:
            stdout = raw_out.decode("utf-8", errors="replace")
        if b"\x00" in raw_err[:64]:
            stderr = raw_err.decode("utf-16-le", errors="replace").replace("\x00", "")
        else:
            stderr = raw_err.decode("utf-8", errors="replace")
        return proc.returncode == 0, stdout.strip(), stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, "", str(exc)


def _detect_cmd() -> ShellInfoSchema:
    comspec = os.environ.get("COMSPEC")
    exe = comspec if comspec and Path(comspec).is_file() else shutil.which("cmd.exe")
    if not exe:
        return ShellInfoSchema(
            shell_type="cmd",
            display_name="Windows Command Prompt (CMD)",
            available=False,
            notes="cmd.exe was not found on PATH or COMSPEC.",
        )
    ok, out, _ = _run_probe([exe, "/c", "ver"])
    version = out.splitlines()[0].strip() if ok and out else None
    return ShellInfoSchema(
        shell_type="cmd",
        display_name="Windows Command Prompt (CMD)",
        available=True,
        executable_path=str(Path(exe).resolve()),
        version=version,
        startup_args=["/Q"],
    )


def _detect_powershell() -> ShellInfoSchema:
    exe = shutil.which("powershell.exe")
    if not exe:
        candidate = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        if candidate.is_file():
            exe = str(candidate)
    if not exe:
        return ShellInfoSchema(
            shell_type="powershell",
            display_name="Windows PowerShell",
            available=False,
            notes="powershell.exe is not installed or unavailable.",
        )
    ok, out, _ = _run_probe([exe, "-NoLogo", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"])
    version = out.splitlines()[0].strip() if ok and out else None
    return ShellInfoSchema(
        shell_type="powershell",
        display_name="Windows PowerShell",
        available=True,
        executable_path=str(Path(exe).resolve()),
        version=version,
        startup_args=["-NoLogo"],
    )


def _detect_pwsh() -> ShellInfoSchema:
    exe = shutil.which("pwsh.exe") or shutil.which("pwsh")
    if not exe:
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),):
            candidate = Path(base) / "PowerShell" / "7" / "pwsh.exe"
            if candidate.is_file():
                exe = str(candidate)
                break
    if not exe:
        return ShellInfoSchema(
            shell_type="pwsh",
            display_name="PowerShell 7+",
            available=False,
            notes="PowerShell 7 (pwsh.exe) is not installed on this system.",
        )
    ok, out, _ = _run_probe([exe, "-NoLogo", "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"])
    version = out.splitlines()[0].strip() if ok and out else None
    return ShellInfoSchema(
        shell_type="pwsh",
        display_name="PowerShell 7+",
        available=True,
        executable_path=str(Path(exe).resolve()),
        version=version,
        startup_args=["-NoLogo"],
    )


def _detect_git_bash() -> ShellInfoSchema:
    candidates: List[Path] = []
    git_exe = shutil.which("git.exe") or shutil.which("git")
    if git_exe:
        git_path = Path(git_exe).resolve()
        # Usually Git\cmd\git.exe -> Git\bin\bash.exe
        candidates.append(git_path.parent.parent / "bin" / "bash.exe")
        candidates.append(git_path.parent / "bash.exe")

    for env_key in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        base = os.environ.get(env_key)
        if base:
            candidates.append(Path(base) / "Git" / "bin" / "bash.exe")
            candidates.append(Path(base) / "Programs" / "Git" / "bin" / "bash.exe")

    bash_on_path = shutil.which("bash.exe")
    if bash_on_path:
        resolved = Path(bash_on_path).resolve()
        # Exclude Windows System32 bash.exe WSL shim
        if "system32" not in str(resolved).lower():
            candidates.append(resolved)

    exe: Optional[str] = None
    for cand in candidates:
        if cand.is_file():
            exe = str(cand.resolve())
            break

    if not exe:
        return ShellInfoSchema(
            shell_type="git_bash",
            display_name="Git Bash",
            available=False,
            notes="Git for Windows bash.exe was not found.",
        )
    ok, out, _ = _run_probe([exe, "--version"])
    version = out.splitlines()[0].strip() if ok and out else None
    return ShellInfoSchema(
        shell_type="git_bash",
        display_name="Git Bash",
        available=True,
        executable_path=exe,
        version=version,
        startup_args=["--login", "-i"],
    )


def _detect_wsl() -> ShellInfoSchema:
    exe = shutil.which("wsl.exe")
    if not exe:
        candidate = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe"
        if candidate.is_file():
            exe = str(candidate)
    if not exe:
        return ShellInfoSchema(
            shell_type="wsl",
            display_name="Windows Subsystem for Linux (WSL)",
            available=False,
            notes="wsl.exe is not available on this Windows installation.",
        )

    ok, out, err = _run_probe([exe, "-l", "-q"], timeout=4.0)
    distros = [line.strip() for line in out.splitlines() if line.strip()]
    if not ok or not distros:
        reason = err or "No WSL Linux distributions are currently installed or configured."
        return ShellInfoSchema(
            shell_type="wsl",
            display_name="Windows Subsystem for Linux (WSL)",
            available=False,
            executable_path=str(Path(exe).resolve()),
            distributions=[],
            notes=reason,
        )

    _, ver_out, _ = _run_probe([exe, "--version"], timeout=3.0)
    version = ver_out.splitlines()[0].strip() if ver_out else None
    return ShellInfoSchema(
        shell_type="wsl",
        display_name="Windows Subsystem for Linux (WSL)",
        available=True,
        executable_path=str(Path(exe).resolve()),
        version=version,
        startup_args=["-d", distros[0]],
        distributions=distros,
        default_distribution=distros[0],
        notes=f"{len(distros)} distribution(s) detected: {', '.join(distros)}",
    )


def detect_available_shells() -> List[ShellInfoSchema]:
    """Probe and return real Windows shell availability and startup definitions."""
    return [
        _detect_powershell(),
        _detect_pwsh(),
        _detect_cmd(),
        _detect_git_bash(),
        _detect_wsl(),
    ]


def get_shell_map() -> Dict[str, ShellInfoSchema]:
    return {item.shell_type: item for item in detect_available_shells()}


def build_shell_command(shell: ShellInfoSchema, wsl_distribution: Optional[str] = None) -> List[str]:
    """Return safe argument list to launch the chosen shell."""
    if not shell.available or not shell.executable_path:
        raise ValueError(f"Shell '{shell.display_name}' is not available on this machine.")

    if shell.shell_type == "wsl":
        target_distro = (wsl_distribution or shell.default_distribution or "").strip()
        if not target_distro:
            raise ValueError("No WSL distribution is configured.")
        if shell.distributions and target_distro not in shell.distributions:
            raise ValueError(f"WSL distribution '{target_distro}' is not installed.")
        return [shell.executable_path, "-d", target_distro]

    return [shell.executable_path, *shell.startup_args]
