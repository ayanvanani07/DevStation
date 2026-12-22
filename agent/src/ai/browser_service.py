"""Authorized Website & Browser Control Service via Headless Chrome/Edge CDP."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timezone
import fnmatch
import json
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import uuid

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
import websockets

from config import settings
from src.ai.schemas import (
    AIBrowserPermissionCreate,
    AIBrowserPermissionSchema,
    BrowserActionRequest,
)
from src.models.ai_assistant import AIBrowserPermission

_CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]
_FORBIDDEN_SELECTOR_HINTS = ("password", "passwd", "card", "cvv", "cvc", "credit", "payment", "secret", "token")


def detect_browser_executable() -> Optional[str]:
    for cand in _CHROME_PATHS:
        if cand.is_file():
            return str(cand)
    for name in ("chrome", "msedge", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def list_browser_permissions(db: Session) -> List[AIBrowserPermissionSchema]:
    rows = db.execute(select(AIBrowserPermission).order_by(AIBrowserPermission.domain_pattern.asc())).scalars().all()
    return [AIBrowserPermissionSchema.model_validate(r, from_attributes=True) for r in rows]


def upsert_browser_permission(db: Session, payload: AIBrowserPermissionCreate) -> AIBrowserPermissionSchema:
    pattern = payload.domain_pattern.strip().lower()
    if any(ch in pattern for ch in (" ", "/", "?", "#")):
        raise HTTPException(status_code=400, detail="Enter a domain or host pattern only (e.g. 'localhost', '127.0.0.1', '*.example.com').")
    row = db.execute(select(AIBrowserPermission).where(AIBrowserPermission.domain_pattern == pattern)).scalar_one_or_none()
    if row is None:
        row = AIBrowserPermission(
            domain_pattern=pattern,
            allow_read=payload.allow_read,
            allow_interact=payload.allow_interact,
            allow_screenshots=payload.allow_screenshots,
            enabled=payload.enabled,
            notes=payload.notes,
        )
        db.add(row)
    else:
        row.allow_read = payload.allow_read
        row.allow_interact = payload.allow_interact
        row.allow_screenshots = payload.allow_screenshots
        row.enabled = payload.enabled
        row.notes = payload.notes
    db.commit()
    db.refresh(row)
    return AIBrowserPermissionSchema.model_validate(row, from_attributes=True)


def delete_browser_permission(db: Session, perm_id: int) -> dict:
    row = db.get(AIBrowserPermission, perm_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Browser domain permission not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": perm_id}


def check_url_authorization(db: Session, url: str, *, require_interact: bool = False, require_screenshot: bool = False) -> tuple[str, AIBrowserPermission]:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Only http:// and https:// URLs with a valid hostname are supported.")
    host = parsed.hostname.lower()
    perms = (
        db.execute(select(AIBrowserPermission).where(AIBrowserPermission.enabled.is_(True)))
        .scalars()
        .all()
    )
    matched: Optional[AIBrowserPermission] = None
    for p in perms:
        pat = p.domain_pattern.lower().strip()
        if host == pat or fnmatch.fnmatch(host, pat):
            matched = p
            break
    if matched is None:
        raise HTTPException(
            status_code=403,
            detail=f"Domain '{host}' is not in DevStation's authorized AI Browser Permissions list. Add and enable it explicitly first.",
        )
    if not matched.allow_read:
        raise HTTPException(status_code=403, detail=f"Read access is disabled for domain '{host}'.")
    if require_interact and not matched.allow_interact:
        raise HTTPException(status_code=403, detail=f"DOM interaction (click/fill) is not enabled for '{host}'.")
    if require_screenshot and not matched.allow_screenshots:
        raise HTTPException(status_code=403, detail=f"Screenshots are disabled for domain '{host}'.")
    return parsed.geturl(), matched


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def _cdp_call(ws: Any, req_id: int, method: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    await ws.send(json.dumps({"id": req_id, "method": method, "params": params or {}}))
    while True:
        raw = await asyncio.wait_for(ws.recv(), timeout=15.0)
        msg = json.loads(raw)
        if msg.get("id") == req_id:
            if "error" in msg:
                raise RuntimeError(str(msg["error"]))
            return dict(msg.get("result") or {})


async def execute_browser_action(db: Session, payload: BrowserActionRequest) -> Dict[str, Any]:
    """Execute a real headless Chrome/Edge CDP operation within authorized domain boundaries."""
    is_interact = payload.action in {"click", "fill"}
    is_shot = payload.action == "screenshot"

    safe_url, _perm = check_url_authorization(
        db,
        payload.url,
        require_interact=is_interact,
        require_screenshot=is_shot,
    )

    if is_interact:
        sel = (payload.selector or "").strip()
        if not sel:
            raise HTTPException(status_code=400, detail="DOM selector is required for click/fill actions.")
        lower_sel = sel.lower()
        if any(h in lower_sel for h in _FORBIDDEN_SELECTOR_HINTS):
            raise HTTPException(
                status_code=403,
                detail="Automated interaction with password, payment, card, or secret fields is strictly blocked.",
            )
        if not payload.confirmed:
            raise HTTPException(status_code=400, detail="Interactive browser actions require explicit confirmation.")

    exe = detect_browser_executable()
    if not exe:
        raise HTTPException(
            status_code=503,
            detail="No local Chromium/Chrome or Microsoft Edge binary was detected for browser control.",
        )

    port = _free_port()
    tmp_profile = tempfile.mkdtemp(prefix="devstation_ai_cdp_")
    proc = subprocess.Popen(
        [
            exe,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--remote-debugging-port={port}",
            f"--user-data-dir={tmp_profile}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        ws_url: Optional[str] = None
        async with httpx.AsyncClient(timeout=2.0) as client:
            for _ in range(25):
                try:
                    r = await client.get(f"http://127.0.0.1:{port}/json/list")
                    if r.status_code == 200 and isinstance(r.json(), list) and r.json():
                        ws_url = r.json()[0].get("webSocketDebuggerUrl")
                        if ws_url:
                            break
                except Exception:
                    await asyncio.sleep(0.2)

        if not ws_url:
            raise HTTPException(status_code=503, detail="Headless browser CDP endpoint did not start cleanly in time.")

        console_errors: List[str] = []
        async with websockets.connect(ws_url, max_size=16 * 1024 * 1024) as ws:
            await _cdp_call(ws, 1, "Page.enable")
            await _cdp_call(ws, 2, "Runtime.enable")
            await _cdp_call(ws, 3, "Log.enable")
            await _cdp_call(ws, 4, "Page.navigate", {"url": safe_url})

            # Wait briefly for DOM interactive/complete state while collecting Log/Console/Exception events
            deadline = asyncio.get_event_loop().time() + 4.0
            while asyncio.get_event_loop().time() < deadline:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=0.35)
                    evt = json.loads(raw)
                    method = evt.get("method", "")
                    if method == "Runtime.exceptionThrown":
                        desc = ((evt.get("params") or {}).get("exceptionDetails") or {}).get("text") or "JS Exception"
                        console_errors.append(str(desc)[:300])
                    elif method == "Log.entryAdded":
                        entry = (evt.get("params") or {}).get("entry") or {}
                        if entry.get("level") in {"error", "warning"}:
                            console_errors.append(f"[{entry.get('level')}] {str(entry.get('text') or '')[:300]}")
                    elif method == "Page.loadEventFired":
                        break
                except asyncio.TimeoutError:
                    break

            await asyncio.sleep(0.3)

            if payload.action == "click":
                sel_json = json.dumps(payload.selector)
                js = f"""(() => {{
                  const el = document.querySelector({sel_json});
                  if (!el) return {{ok:false, error:'Element not found'}};
                  el.click();
                  return {{ok:true, tag: el.tagName, text: (el.innerText || '').slice(0, 120)}};
                }})()"""
                res = await _cdp_call(ws, 5, "Runtime.evaluate", {"expression": js, "returnByValue": True})
                val = (res.get("result") or {}).get("value") or {}
                return {"action": "click", "url": safe_url, "result": val, "console_errors": console_errors}

            if payload.action == "fill":
                sel_json = json.dumps(payload.selector)
                val_json = json.dumps(payload.value or "")
                js = f"""(() => {{
                  const el = document.querySelector({sel_json});
                  if (!el) return {{ok:false, error:'Element not found'}};
                  if ((el.type || '').toLowerCase() === 'password') return {{ok:false, error:'Password inputs are blocked'}};
                  el.focus();
                  el.value = {val_json};
                  el.dispatchEvent(new Event('input', {{bubbles:true}}));
                  el.dispatchEvent(new Event('change', {{bubbles:true}}));
                  return {{ok:true, tag: el.tagName}};
                }})()"""
                res = await _cdp_call(ws, 5, "Runtime.evaluate", {"expression": js, "returnByValue": True})
                val = (res.get("result") or {}).get("value") or {}
                return {"action": "fill", "url": safe_url, "result": val, "console_errors": console_errors}

            if payload.action == "screenshot":
                shot = await _cdp_call(ws, 5, "Page.captureScreenshot", {"format": "png"})
                b64 = shot.get("data") or ""
                out_dir = settings.resolved_data_dir / "ai-screenshots"
                out_dir.mkdir(parents=True, exist_ok=True)
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                file_path = out_dir / f"shot_{stamp}_{uuid.uuid4().hex[:6]}.png"
                if b64:
                    file_path.write_bytes(base64.b64decode(b64))
                return {
                    "action": "screenshot",
                    "url": safe_url,
                    "screenshot_path": str(file_path),
                    "bytes": file_path.stat().st_size if file_path.exists() else 0,
                    "console_errors": console_errors,
                }

            # open | inspect | console_errors -> inspect real DOM structure safely (never reads cookies/localStorage)
            inspect_js = """(() => {
              const links = Array.from(document.querySelectorAll('a[href]')).slice(0, 40).map(a => ({text: (a.innerText||'').trim().slice(0,80), href: a.getAttribute('href')}));
              const brokenImages = Array.from(document.querySelectorAll('img')).filter(img => !img.complete || img.naturalWidth === 0).map(img => img.getAttribute('src') || 'unnamed-img').slice(0, 20);
              const buttons = Array.from(document.querySelectorAll('button,[role="button"]')).slice(0, 30).map(b => (b.innerText || b.getAttribute('aria-label') || '').trim().slice(0, 80));
              const forms = Array.from(document.querySelectorAll('form')).length;
              return {
                title: document.title || '',
                final_url: window.location.href,
                text_excerpt: (document.body ? document.body.innerText : '').slice(0, 3000),
                links_count: document.querySelectorAll('a[href]').length,
                sample_links: links,
                buttons: buttons,
                forms_count: forms,
                broken_images: brokenImages
              };
            })()"""
            res = await _cdp_call(ws, 6, "Runtime.evaluate", {"expression": inspect_js, "returnByValue": True})
            page_data = (res.get("result") or {}).get("value") or {}
            return {
                "action": payload.action,
                "url": safe_url,
                "browser_binary": exe,
                "inspection": page_data,
                "console_errors": console_errors,
            }
    finally:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        shutil.rmtree(tmp_profile, ignore_errors=True)
