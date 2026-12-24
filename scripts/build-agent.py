"""Build standalone DevStation FastAPI Agent executable + Windows .ico asset via PyInstaller."""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = ROOT / "agent"
BUILD_ASSETS = ROOT / "build"


def generate_monochrome_icon(dest_ico: Path) -> None:
    """Create a crisp monochrome dark DevStation Windows .ico (32x32 + 256x256 PNG-in-ICO)."""
    dest_ico.parent.mkdir(parents=True, exist_ok=True)
    sizes = [32, 256]
    png_blobs = []

    for sz in sizes:
        rows = bytearray()
        border = max(2, sz // 16)
        inner = sz // 4
        for y in range(sz):
            rows.append(0)  # PNG filter type 0
            for x in range(sz):
                if x < border or y < border or x >= sz - border or y >= sz - border:
                    r, g, b, a = 63, 63, 70, 255  # #3F3F46 crisp border
                elif inner <= x < sz - inner and (y in (inner, inner + border, sz - inner - 1) or abs(x - y) <= border):
                    r, g, b, a = 244, 244, 245, 255  # #F4F4F5 monogram accent
                else:
                    r, g, b, a = 9, 9, 11, 255  # #09090B DevStation bg
                rows.extend((r, g, b, a))

        def _chunk(tag: bytes, payload: bytes) -> bytes:
            crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
            return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", sz, sz, 8, 6, 0, 0, 0)
        idat = zlib.compress(bytes(rows), level=9)
        png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")
        png_blobs.append((sz, png))

    header = struct.pack("<HHH", 0, 1, len(png_blobs))
    offset = 6 + 16 * len(png_blobs)
    entries = bytearray()
    for sz, blob in png_blobs:
        w = 0 if sz >= 256 else sz
        entries.extend(struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(blob), offset))
        offset += len(blob)

    dest_ico.write_bytes(header + bytes(entries) + b"".join(b for _, b in png_blobs))


def build_agent() -> None:
    generate_monochrome_icon(BUILD_ASSETS / "icon.ico")

    dist_dir = AGENT_DIR / "dist"
    work_dir = AGENT_DIR / "build"
    spec_file = AGENT_DIR / "devstation-agent.spec"
    for p in (dist_dir, work_dir):
        if p.exists():
            shutil.rmtree(p)
    if spec_file.exists():
        spec_file.unlink()

    data_sep = os.pathsep
    agent_version_file = AGENT_DIR / "version.json"
    add_data_args = [
        "--add-data",
        f"{AGENT_DIR / 'alembic.ini'}{data_sep}.",
        "--add-data",
        f"{AGENT_DIR / 'alembic'}{data_sep}alembic",
    ]
    if agent_version_file.is_file():
        add_data_args.extend(["--add-data", f"{agent_version_file}{data_sep}."])

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name",
        "devstation-agent",
        "--icon",
        str(BUILD_ASSETS / "icon.ico"),
        "--paths",
        str(AGENT_DIR),
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(AGENT_DIR),
        *add_data_args,
        "--collect-submodules",
        "src",
        "--collect-submodules",
        "uvicorn",
        "--collect-submodules",
        "sqlalchemy",
        "--collect-submodules",
        "alembic",
        "--collect-submodules",
        "pydantic",
        "--collect-submodules",
        "jwt",
        "--collect-submodules",
        "psycopg",
        "--collect-submodules",
        "pymysql",
        "--collect-submodules",
        "winpty",
        "--collect-data",
        "winpty",
        str(AGENT_DIR / "main.py"),
    ]
    print("Running PyInstaller build:", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    exe_name = "devstation-agent.exe" if sys.platform == "win32" else "devstation-agent"
    exe = dist_dir / "devstation-agent" / exe_name
    if not exe.exists():
        raise FileNotFoundError(f"Expected bundled executable missing: {exe}")
    print(f"Standalone agent built successfully: {exe} ({exe.stat().st_size} bytes)")


if __name__ == "__main__":
    build_agent()
