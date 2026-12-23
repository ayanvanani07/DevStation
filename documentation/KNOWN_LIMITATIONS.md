# DevStation — Known Limitations (`v1.0.0-rc.1`)

1. **Unsigned Windows Binaries & SmartScreen:**
   - Release builds generated without a publisher EV/OV Authenticode certificate (`CSC_LINK`) are **unsigned**. Microsoft Defender SmartScreen displays an unknown-publisher warning until a certificate is configured in GitHub Secrets / release build env.
2. **Manual Update Checking (No Auto-Downloader):**
   - `DEVSTATION_UPDATE_MANIFEST_URL` defaults to empty (offline-first). Even when pointed at an HTTPS manifest, DevStation reports version availability and instructs users to run verified installer upgrades rather than auto-installing unverified binaries.
3. **No Public Cloud Relay / Direct Remote Hosting of Local Agent:**
   - The FastAPI agent binds exclusively to local machine loopback (`127.0.0.1`) by default. Pairing a remote hosted Vercel browser session with your desktop workstation requires a user-managed HTTPS reverse proxy or tunnel (Cloudflare Access / Tailscale / SSH tunnel) + explicit `Allowed Web Origins` entry.
4. **External Runtime & Provider Dependencies:**
   - Docker inspection requires a running local Docker CLI/daemon (`dockerd` / Docker Desktop).
   - PostgreSQL and MySQL database tabs support live connections when external credentials are provided (`psycopg` / `PyMySQL` drivers bundled), while SQLite works offline immediately.
   - Cloud hosting deploys (Vercel/Netlify/GitHub Pages) require personal provider API tokens.
   - AI Assistant (`Ollama`, `LM Studio`, `llama.cpp`) works offline when a local runtime is installed; cloud AI providers are optional and require external user keys.
5. **Windows Primary Platform Target:**
   - Interactive ConPTY (`pywinpty`) terminal sessions, Windows DPAPI (`CryptProtectData`), and NSIS packaging specifically target **Windows 11 (`x64`)**.
6. **Sandbox vs Host Windows Execution for Git Remote Tests:**
   - Inside restricted Windows terminal sandboxes that deny `NtCreateDirectoryObject`, Git for Windows spawning MSYS `sh.exe` during local bare-remote push fails with `0xC0000022`. Running on normal Windows 11 host passes all Git tests (`5/5` verified).
