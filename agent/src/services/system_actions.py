"""Safe desktop/OS integration actions: opening project folders and installed editors."""

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class EditorDefinition:
    id: str
    name: str
    commands: List[str]
    windows_paths: List[str]


_SUPPORTED_EDITORS: List[EditorDefinition] = [
    EditorDefinition(
        id="vscode",
        name="Visual Studio Code",
        commands=["code"],
        windows_paths=[
            r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe",
            r"%ProgramFiles%\Microsoft VS Code\Code.exe",
        ],
    ),
    EditorDefinition(
        id="cursor",
        name="Cursor",
        commands=["cursor"],
        windows_paths=[
            r"%LOCALAPPDATA%\Programs\cursor\Cursor.exe",
            r"%ProgramFiles%\Cursor\Cursor.exe",
        ],
    ),
    EditorDefinition(
        id="windsurf",
        name="Windsurf",
        commands=["windsurf"],
        windows_paths=[r"%LOCALAPPDATA%\Programs\Windsurf\Windsurf.exe"],
    ),
    EditorDefinition(
        id="pycharm",
        name="PyCharm",
        commands=["pycharm64", "pycharm"],
        windows_paths=[],
    ),
    EditorDefinition(
        id="intellij",
        name="IntelliJ IDEA",
        commands=["idea64", "idea"],
        windows_paths=[],
    ),
    EditorDefinition(
        id="sublime",
        name="Sublime Text",
        commands=["subl"],
        windows_paths=[r"%ProgramFiles%\Sublime Text\sublime_text.exe"],
    ),
    EditorDefinition(
        id="zed",
        name="Zed",
        commands=["zed"],
        windows_paths=[r"%LOCALAPPDATA%\Programs\Zed\Zed.exe"],
    ),
]


class ActionUnavailableError(RuntimeError):
    """Raised when a requested OS or editor integration is not available."""


def _find_editor_executable(editor: EditorDefinition) -> Optional[str]:
    for cmd in editor.commands:
        found = shutil.which(cmd)
        if found:
            return found

    if os.name == "nt":
        for raw in editor.windows_paths:
            expanded = os.path.expandvars(raw)
            if Path(expanded).is_file():
                return expanded

    return None


def detect_installed_editors() -> List[dict]:
    """Detect actually installed code editors on the current machine."""
    detected: List[dict] = []
    for editor in _SUPPORTED_EDITORS:
        exe = _find_editor_executable(editor)
        if exe:
            detected.append(
                {
                    "id": editor.id,
                    "name": editor.name,
                    "executable": exe,
                }
            )
    return detected


def open_project_folder(project_root: Path) -> None:
    """Open a validated project directory in the host file explorer."""
    if not project_root.is_dir():
        raise ActionUnavailableError(f"Project directory does not exist: {project_root}")

    if os.name == "nt":
        subprocess.Popen(["explorer.exe", str(project_root)], shell=False)
    elif os.uname().sysname == "Darwin":  # pragma: no cover - non-Windows
        subprocess.Popen(["open", str(project_root)], shell=False)
    else:  # pragma: no cover - non-Windows
        subprocess.Popen(["xdg-open", str(project_root)], shell=False)


def open_project_in_editor(project_root: Path, editor_id: Optional[str] = None) -> dict:
    """Launch an installed code editor on a validated project directory."""
    if not project_root.is_dir():
        raise ActionUnavailableError(f"Project directory does not exist: {project_root}")

    installed = detect_installed_editors()
    if not installed:
        raise ActionUnavailableError(
            "No supported code editor installation was detected on this system."
        )

    chosen = None
    if editor_id:
        for item in installed:
            if item["id"] == editor_id:
                chosen = item
                break
        if chosen is None:
            raise ActionUnavailableError(
                f"Requested editor '{editor_id}' is not installed or could not be found."
            )
    else:
        chosen = installed[0]

    subprocess.Popen([chosen["executable"], str(project_root)], shell=False)
    return chosen
