# DevStation — AI Assistant Usage Guide

## 1. Configuring a Provider (`/assistant/providers`)

- Open **AI Assistant** in the sidebar and switch to **Providers & Models**.
- Add local Ollama (`http://127.0.0.1:11434`) or an API provider (OpenAI, Anthropic, Gemini, OpenAI-compatible).
- Click **Test & Discover Models**. Only models returned by that provider are listed for selection.

## 2. Starting a Project-Aware Chat (`/assistant`)

1. Choose an **Assistant Mode** (`General`, `Code`, `Debugging`, `Code Reviewer`, `Documentation`, `Testing`, `Architecture`, `Learning`).
2. Select your configured **Provider** and **Model**.
3. Open **Context** to bind the conversation to a registered **Project** or **Workspace**, add specific relative file paths (`.py`, `.js`, `.jsx`, etc.), paste an error trace, or toggle **Git Diff**, **Terminal Output**, **Server Logs**, **Test Results**, and **Docs**.
4. Click **Preview Sent Context** to verify exact character budgets and secret redaction before sending.
5. Submit your prompt; watch streamed tokens appear in real time, use **Stop Generation** to cancel SSE streaming at any time, or click **Export** to download a Markdown transcript.

## 3. Running DevStation Tools & Proposing Edits

- **Tools Drawer:** Invoke approved read-only tools directly (`projects.list`, `projects.read_file`, `projects.search`, `git.status`, `git.diff`, `servers.list`, `servers.logs`, `tests.recent`, `databases.list_connections`, `api.list_collections`, `automation.list_workflows`).
- **Side-Effect Tools & Edits:** Calling `servers.start`, `servers.stop`, `terminal.execute`, or submitting via **Propose Edit** queues an entry in **Pending AI Approvals** with a unified diff preview. Nothing changes until you click **Approve & Execute** (and backups are saved under `%USERPROFILE%\.devstation\ai-backups\`).

## 4. Monitoring Usage & Disabling AI (`/assistant/history`, `/assistant/settings`)

- Inspect request counts, input/output tokens (with explicit `(est)` indicators when a provider omits exact token totals), latency, and configurable monthly threshold warnings under **History & Usage**.
- Toggle **Enable AI Assistant features** off or disable **Allow External Providers** in **AI Settings & Privacy** at any time; core DevStation workflows continue working unaffected.
