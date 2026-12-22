# DevStation — AI Website & Browser Control

DevStation Universal AI drives real websites via headless Google Chrome / Microsoft Edge DevTools Protocol (`agent/src/ai/browser_service.py`) over `websockets` + `httpx` with zero Playwright binary download required.

## Safety & Authorization Rules

1. **Explicit Domain Allowlist (`ai_browser_permissions`):** No URL can be opened or inspected unless its hostname matches an enabled `AIBrowserPermission` record (`localhost`, `127.0.0.1`, etc.). Unapproved domains return HTTP `403`.
2. **Protocol & Credential Protection:**
   - Only `http://` and `https://` URLs are allowed (`file://`, `javascript:`, `chrome://` are rejected).
   - Selectors referencing `password`, `passwd`, `card`, `cvv`, `cvc`, `credit`, `payment`, `secret`, or `token` are strictly blocked (`403`).
   - `document.cookie` and browser storage are never collected.
3. **Interactive Gate:** `click` and `fill` actions require `allow_interact=True` on the domain record plus `confirmed=True`.
4. **Real Capabilities Supported:**
   - Page structure & visible text inspection
   - Links count, sample hrefs, button labels, form counts, and broken image detection (`!img.complete || img.naturalWidth === 0`)
   - Live browser console & unhandled JS exception capture (`Log.entryAdded`, `Runtime.exceptionThrown`)
   - PNG screenshots saved locally to `%USERPROFILE%\.devstation\ai-screenshots\` (when `allow_screenshots=True`)
