# DevStation Terminal Workspace Guide

## Supported Windows Shells
DevStation probes the local Windows 11 host safely without executing scripts or guessing installation directories:
- **Windows PowerShell (`powershell`)** — Windows PowerShell 5.1 (`powershell.exe`)
- **PowerShell 7 (`pwsh`)** — Cross-platform PowerShell (`pwsh.exe`) when installed
- **Windows Command Prompt (`cmd`)** — `%COMSPEC%` / `cmd.exe`
- **Git Bash (`git_bash`)** — Git for Windows `bash.exe` (excludes System32 WSL `bash.exe` shim)
- **WSL (`wsl`)** — Windows Subsystem for Linux (`wsl.exe`) with installed distributions via `wsl.exe -l -q`

## Interactive Terminal (`ConPTY` + `xterm.js`)
- Powered by `pywinpty` (`ConPTY`) on Windows 11 and rendered using `@xterm/xterm` + `@xterm/addon-fit`.
- Streams terminal output, ANSI colors, prompts, and keystrokes bidirectionally over `/ws/v1/terminal/{session_uid}`.
- Supports terminal resize (`ResizeObserver`), `Ctrl+C` (`SIGINT`) interruption, multi-tab management, inline tab renaming, tab reordering, horizontal split view, vertical split view, and resizable split percentage.
- If ConPTY fails to initialize in a restricted session, the session accurately sets `pty_backend: "piped"` instead of misreporting full PTY capability.

## Terminal Profiles, Presets & Command History
- **Profiles (`/api/v1/terminal/profiles`):** Store preferred shell, starting directory, safe environment variables, font size/family, and optional startup command. Startup commands require explicit `startup_approved: true` confirmation and are never auto-executed without approval.
- **Presets (`/api/v1/terminal/presets`):** Built-in technology presets (`nodejs`, `python`, `docker`, `any`) plus custom user-defined presets.
- **Command History (`/api/v1/terminal/history`):** Searchable, project-filterable command records with automatic redaction of CLI `--token` / `--password` flags, env secret assignments, Bearer headers, and URL credentials before persistence.
