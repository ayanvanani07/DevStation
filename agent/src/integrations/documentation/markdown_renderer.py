"""Safe GitHub-Flavored Markdown renderer with strict HTML sanitization."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^```([A-Za-z0-9_+\-.]*)\s*$")
_TASK_RE = re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(.+)$")
_UL_RE = re.compile(r"^\s*[-*+]\s+(.+)$")
_OL_RE = re.compile(r"^\s*\d+\.\s+(.+)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")

_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
_ITALIC_RE = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)|(?<!_)_([^_]+)_(?!_)")
_STRIKE_RE = re.compile(r"~~([^~]+)~~")


def _is_safe_link_url(raw_url: str) -> bool:
    cleaned = raw_url.strip().lower()
    if not cleaned:
        return False
    if cleaned.startswith(("javascript:", "vbscript:", "data:")):
        return False
    if cleaned.startswith(("http://", "https://", "mailto:", "#", "/")):
        return True
    if ".." in cleaned:
        return False
    return True


def _is_safe_image_src(
    raw_src: str,
    project_root: Optional[Path] = None,
    allow_external_images: bool = False,
) -> Tuple[bool, Optional[str]]:
    cleaned = raw_src.strip()
    low = cleaned.lower()
    if not cleaned or low.startswith(("javascript:", "vbscript:", "data:text/html")):
        return False, "Blocked unsafe image URI."
    if low.startswith(("http://", "https://")):
        if not allow_external_images:
            return False, "External remote images are disabled by default for privacy."
        return True, None
    if ".." in Path(cleaned).parts or Path(cleaned).is_absolute():
        return False, "Image path traversal outside project root is blocked."
    if project_root is not None:
        try:
            candidate = (project_root.resolve() / cleaned).resolve()
            if not candidate.is_relative_to(project_root.resolve()):
                return False, "Image escapes project root."
        except OSError:
            return False, "Invalid image path."
    return True, None


def _render_inline(
    text: str,
    project_root: Optional[Path] = None,
    allow_external_images: bool = False,
    blocked_notes: Optional[List[str]] = None,
) -> str:
    # Extract inline code spans first so inner markdown/HTML stays escaped literally
    placeholders: List[str] = []

    def _stash(snippet: str) -> str:
        idx = len(placeholders)
        placeholders.append(snippet)
        return f"\x00CODE{idx}\x00"

    def _code_repl(m: re.Match) -> str:
        return _stash(f"<code>{html.escape(m.group(1), quote=True)}</code>")

    escaped = html.escape(text, quote=True)
    # Restore backticks matched before escaping? Handle code spans directly on escaped string cleanly:
    escaped = _CODE_SPAN_RE.sub(_code_repl, escaped)

    def _img_repl(m: re.Match) -> str:
        alt = m.group(1)
        src = html.unescape(m.group(2))
        ok, reason = _is_safe_image_src(src, project_root, allow_external_images)
        if not ok:
            if blocked_notes is not None and reason:
                blocked_notes.append(f"{src}: {reason}")
            return _stash(f'<span class="ds-md-blocked-img">[Image blocked: {html.escape(alt or src, quote=True)}]</span>')
        safe_src = html.escape(src, quote=True)
        return _stash(f'<img src="{safe_src}" alt="{alt}" loading="lazy" />')

    escaped = _IMG_RE.sub(_img_repl, escaped)

    def _link_repl(m: re.Match) -> str:
        label = m.group(1)
        url = html.unescape(m.group(2))
        if not _is_safe_link_url(url):
            if blocked_notes is not None:
                blocked_notes.append(f"Blocked unsafe link URL: {url}")
            return _stash(f'<span class="ds-md-blocked-link">{label}</span>')
        safe_url = html.escape(url, quote=True)
        return _stash(f'<a href="{safe_url}" rel="noopener noreferrer">{label}</a>')

    escaped = _LINK_RE.sub(_link_repl, escaped)
    escaped = _BOLD_RE.sub(lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", escaped)
    escaped = _ITALIC_RE.sub(lambda m: f"<em>{m.group(1) or m.group(2)}</em>", escaped)
    escaped = _STRIKE_RE.sub(lambda m: f"<del>{m.group(1)}</del>", escaped)

    for idx, snippet in enumerate(placeholders):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)
    return escaped


def extract_markdown_metadata(content: str) -> Tuple[Optional[str], List[str], str]:
    """Extract first heading title, heading list, and plain search excerpt cleanly."""
    title: Optional[str] = None
    headings: List[str] = []
    plain_lines: List[str] = []
    in_code = False

    for raw_line in (content or "").splitlines():
        line = raw_line.strip()
        if _FENCE_RE.match(line):
            in_code = not in_code
            continue
        if in_code:
            continue
        hm = _HEADING_RE.match(line)
        if hm:
            text = hm.group(2).strip()
            if title is None:
                title = text[:255]
            if len(headings) < 50:
                headings.append(text[:160])
        elif line:
            plain_lines.append(line)

    excerpt = " ".join(plain_lines)[:800]
    return title, headings, excerpt


def render_markdown_to_safe_html(
    content: str,
    project_root: Optional[Path] = None,
    allow_external_images: bool = False,
) -> Dict[str, object]:
    """Render Markdown to strictly sanitized HTML with zero raw script/event-handler execution."""
    lines = (content or "").splitlines()
    out: List[str] = []
    headings: List[Dict[str, object]] = []
    blocked_notes: List[str] = []

    i = 0
    in_code = False
    code_lang = ""
    code_lines: List[str] = []

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if in_code:
            if stripped.startswith("```"):
                safe_lang = html.escape(code_lang or "plaintext", quote=True)
                safe_code = html.escape("\n".join(code_lines), quote=False)
                out.append(f'<pre><code class="language-{safe_lang}">{safe_code}</code></pre>')
                in_code = False
                code_lang = ""
                code_lines = []
            else:
                code_lines.append(raw)
            i += 1
            continue

        fm = _FENCE_RE.match(stripped)
        if fm:
            in_code = True
            code_lang = fm.group(1)
            code_lines = []
            i += 1
            continue

        if not stripped:
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            out.append("<hr />")
            i += 1
            continue

        hm = _HEADING_RE.match(stripped)
        if hm:
            level = len(hm.group(1))
            text = hm.group(2).strip()
            slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or f"section-{len(headings) + 1}"
            headings.append({"level": level, "text": text, "id": slug})
            rendered = _render_inline(text, project_root, allow_external_images, blocked_notes)
            out.append(f'<h{level} id="{html.escape(slug, quote=True)}">{rendered}</h{level}>')
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines: List[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            rendered_q = "<br />".join(
                _render_inline(q, project_root, allow_external_images, blocked_notes)
                for q in quote_lines
            )
            out.append(f"<blockquote><p>{rendered_q}</p></blockquote>")
            continue

        # GFM Table
        if "|" in stripped and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1]):
            def _split_row(row_str: str) -> List[str]:
                trimmed = row_str.strip().strip("|")
                return [cell.strip() for cell in trimmed.split("|")]

            headers = _split_row(raw)
            i += 2
            body_rows: List[List[str]] = []
            while i < len(lines) and "|" in lines[i].strip() and lines[i].strip():
                body_rows.append(_split_row(lines[i]))
                i += 1
            ths = "".join(
                f"<th>{_render_inline(h, project_root, allow_external_images, blocked_notes)}</th>"
                for h in headers
            )
            trs = []
            for row in body_rows:
                tds = "".join(
                    f"<td>{_render_inline(c, project_root, allow_external_images, blocked_notes)}</td>"
                    for c in row
                )
                trs.append(f"<tr>{tds}</tr>")
            out.append(f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>")
            continue

        # Task list or Unordered list
        if _TASK_RE.match(raw) or _UL_RE.match(raw):
            items: List[str] = []
            while i < len(lines) and (_TASK_RE.match(lines[i]) or _UL_RE.match(lines[i])):
                tm = _TASK_RE.match(lines[i])
                if tm:
                    checked = " checked" if tm.group(1).lower() == "x" else ""
                    txt = _render_inline(tm.group(2), project_root, allow_external_images, blocked_notes)
                    items.append(f'<li class="ds-md-task"><input type="checkbox" disabled{checked} /> {txt}</li>')
                else:
                    um = _UL_RE.match(lines[i])
                    if um:
                        txt = _render_inline(um.group(1), project_root, allow_external_images, blocked_notes)
                        items.append(f"<li>{txt}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list
        if _OL_RE.match(raw):
            items = []
            while i < len(lines) and _OL_RE.match(lines[i]):
                om = _OL_RE.match(lines[i])
                if om:
                    txt = _render_inline(om.group(1), project_root, allow_external_images, blocked_notes)
                    items.append(f"<li>{txt}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        # Paragraph
        para_lines: List[str] = []
        while (
            i < len(lines)
            and lines[i].strip()
            and not _HEADING_RE.match(lines[i].strip())
            and not _FENCE_RE.match(lines[i].strip())
            and not lines[i].strip().startswith(">")
            and not _UL_RE.match(lines[i])
            and not _OL_RE.match(lines[i])
        ):
            para_lines.append(lines[i].strip())
            i += 1
        rendered_p = _render_inline(" ".join(para_lines), project_root, allow_external_images, blocked_notes)
        out.append(f"<p>{rendered_p}</p>")

    if in_code:
        safe_code = html.escape("\n".join(code_lines), quote=False)
        out.append(f"<pre><code>{safe_code}</code></pre>")

    return {
        "sanitized_html": "\n".join(out),
        "headings": headings,
        "blocked_elements": sorted(set(blocked_notes)),
    }
