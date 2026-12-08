"""Bundled UI fonts (Barlow + Barlow Condensed, SIL OFL 1.1), served offline.

The desktop UI loads them straight from frontend/fonts/; the phone voter page
and the OBS countdown page fetch them from their own HTTP servers at /fonts/<file>.
"""
import sys
from pathlib import Path

FONT_FILES = (
    "barlow-400.woff2", "barlow-500.woff2", "barlow-600.woff2",
    "barlowc-600.woff2", "barlowc-700.woff2",
)

# @font-face block for pages served over HTTP (voter page, countdown page).
# font-display:swap → text is readable immediately on a slow phone connection.
FONT_FACE_CSS = (
    '@font-face{font-family:"Barlow";src:url("/fonts/barlow-400.woff2") format("woff2");font-weight:400;font-display:swap}'
    '@font-face{font-family:"Barlow";src:url("/fonts/barlow-500.woff2") format("woff2");font-weight:500;font-display:swap}'
    '@font-face{font-family:"Barlow";src:url("/fonts/barlow-600.woff2") format("woff2");font-weight:600;font-display:swap}'
    '@font-face{font-family:"Barlow Condensed";src:url("/fonts/barlowc-600.woff2") format("woff2");font-weight:600;font-display:swap}'
    '@font-face{font-family:"Barlow Condensed";src:url("/fonts/barlowc-700.woff2") format("woff2");font-weight:700;font-display:swap}'
)

_cache = {}


def _font_dir() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "frontend" / "fonts"


def font_bytes(name: str):
    """Bytes of a bundled font, or None. Only whitelisted file names are served."""
    if name not in FONT_FILES:
        return None
    if name not in _cache:
        try:
            _cache[name] = (_font_dir() / name).read_bytes()
        except OSError:
            _cache[name] = None
    return _cache[name]


def send_font(handler, path: str) -> bool:
    """Answer GET /fonts/<file> on a BaseHTTPRequestHandler. True if handled."""
    if not path.startswith("/fonts/"):
        return False
    body = font_bytes(path[len("/fonts/"):])
    if body is None:
        handler.send_error(404)
        return True
    handler.send_response(200)
    handler.send_header("Content-Type", "font/woff2")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "public, max-age=31536000, immutable")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.end_headers()
    handler.wfile.write(body)
    return True
