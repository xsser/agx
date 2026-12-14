#!/usr/bin/env python3
"""Zero-dependency SVG sanitizer, rasterizer, terminal canvas & MCP image renderer for agx.

Capabilities:
1. Detects SVG content returned in Gemini chats:
   - Fenced blocks: ```svg ... ```, or ```xml / ```html blocks whose root is `<svg>`
   - Raw inline `<svg ...>...</svg>` elements in Markdown prose
   - Inline `![alt](data:image/svg+xml;base64,...)` / utf8 data URIs
2. Sanitizes untrusted model-generated SVG XML before rasterization or saving:
   - Rejects `<!DOCTYPE` / `<!ENTITY` XXE bombs
   - Strips `<script>`, `<foreignObject>`, `on*` event attributes, and external
     `http://` / `https://` / `file://` hrefs & CSS `@import` / `url(...)` (SSRF/LFI safe)
   - Auto-injects `xmlns="http://www.w3.org/2000/svg"` when omitted by the model
3. Multi-tier rasterization to RGBA & PNG (zero third-party Python packages):
   - Tier 1: Native OS / CLI rasterizers (`resvg`, `rsvg-convert`, macOS `/usr/bin/sips`,
     `/usr/bin/qlmanage`, `magick`) + pure-Python stdlib PNG decoder (all 5 PNG filters)
   - Tier 2: Pure-Python stdlib anti-aliased 2D vector rasterizer (`<rect>`, `<circle>`,
     `<ellipse>`, `<line>`, `<polyline>`, `<polygon>`, `<path>` M/L/H/V/C/S/Q/T/A/Z,
     `<g transform>`, `<linearGradient>` / `<radialGradient>`, `<text>` bitmap glyphs)
     + pure-Python `zlib` PNG encoder
4. Auto-contrast background compositing (dark `#0F172A` vs light `#F8FAFC` card when
   transparent SVG contains dark strokes/text) + rendering across:
   - CLI Terminal: Kitty/Ghostty graphics protocol, iTerm2/WezTerm OSC 1337 inline PNG,
     24-bit TrueColor `▀` half-block pixel canvas, or monochrome ASCII/Unicode fallback
   - Full-screen TUI (`prompt_toolkit` `FormattedText` TrueColor half-block fragments)
   - MCP responses (`type: "image"`, `mimeType: "image/png"` + saved `.svg`/`.png` paths)
"""

from __future__ import annotations

import base64
import hashlib
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

_FENCED_BLOCK_RE = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[ \t]*(?P<info>[^\r\n]*)\r?\n(?P<body>[\s\S]*?)\r?\n[ \t]*(?P=fence)[ \t]*$",
    re.MULTILINE,
)
_INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)")
_RAW_SVG_RE = re.compile(r"<svg\b[\s\S]*?</svg\s*>", re.IGNORECASE)
_DATA_URI_SVG_RE = re.compile(
    r"!\[(?P<alt>[^\]]*)\]\(\s*data:image/svg\+xml(?P<meta>;[^,)]*)?,(?P<payload>[^)]+)\)",
    re.IGNORECASE,
)
_XXE_PRECHECK_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)
_CSS_COMMENT_RE = re.compile(r"/\*[\s\S]*?\*/")
_CSS_HEX_ESCAPE_RE = re.compile(r"\\([0-9a-fA-F]{1,6})(?:\r\n|[ \t\r\n\f])?|\\([^\r\n\f0-9a-fA-F])")
_AT_IMPORT_RE = re.compile(r"@\s*import\b[^;{}]*(?:;|$)", re.IGNORECASE)
_ANY_CSS_URL_RE = re.compile(r"url\(\s*(?P<q>['\"]?)\s*(?P<target>.*?)\s*(?P=q)\s*\)", re.IGNORECASE | re.DOTALL)
_SAFE_FRAGMENT_RE = re.compile(r"^#[A-Za-z0-9_.:-]+$")


def _decode_css_escapes(css_text: str) -> str:
    """Decode W3C CSS Syntax Level 3 §4.3.7 hex codepoint and single-char backslash escapes."""
    if "\\" not in css_text:
        return css_text

    def _sub_esc(m: re.Match[str]) -> str:
        hex_part = m.group(1)
        if hex_part is not None:
            cp = int(hex_part, 16)
            if cp == 0 or 0xD800 <= cp <= 0xDFFF or cp > 0x10FFFF:
                return "\ufffd"
            return chr(cp)
        return m.group(2) or ""

    return _CSS_HEX_ESCAPE_RE.sub(_sub_esc, css_text)


def _sanitize_css_urls_and_imports(css_text: str) -> str:
    """Canonicalize CSS comments & escapes, strip `@import`, and whitelist `url(#fragment)` only (CWE-918/CWE-22)."""
    canonical = _CSS_COMMENT_RE.sub("", _decode_css_escapes(_CSS_COMMENT_RE.sub("", css_text)))
    no_imports = _AT_IMPORT_RE.sub("", canonical)

    def _replace_url(m: re.Match[str]) -> str:
        target = (m.group("target") or "").strip()
        if _SAFE_FRAGMENT_RE.fullmatch(target):
            return f"url({target})"
        return "none"

    return _ANY_CSS_URL_RE.sub(_replace_url, no_imports)

# Standard CSS/SVG named colors subset (covers common diagram colors)
_NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (239, 68, 68),
    "crimson": (220, 20, 60),
    "coral": (255, 127, 80),
    "tomato": (255, 99, 71),
    "orange": (249, 115, 22),
    "darkorange": (255, 140, 0),
    "gold": (234, 179, 8),
    "yellow": (250, 204, 21),
    "lime": (132, 204, 22),
    "limegreen": (50, 205, 50),
    "green": (34, 197, 94),
    "darkgreen": (22, 101, 52),
    "forestgreen": (34, 139, 34),
    "seagreen": (46, 139, 87),
    "teal": (20, 184, 166),
    "cyan": (6, 182, 212),
    "aqua": (6, 182, 212),
    "turquoise": (64, 224, 208),
    "skyblue": (56, 189, 248),
    "deepskyblue": (0, 191, 255),
    "dodgerblue": (30, 144, 255),
    "royalblue": (65, 105, 225),
    "steelblue": (70, 130, 180),
    "blue": (59, 130, 246),
    "darkblue": (30, 58, 138),
    "navy": (15, 23, 42),
    "midnightblue": (25, 25, 112),
    "indigo": (99, 102, 241),
    "slateblue": (106, 90, 205),
    "purple": (168, 85, 247),
    "violet": (139, 92, 246),
    "blueviolet": (138, 43, 226),
    "magenta": (217, 70, 239),
    "fuchsia": (217, 70, 239),
    "hotpink": (255, 105, 180),
    "pink": (244, 114, 182),
    "brown": (180, 83, 9),
    "saddlebrown": (139, 69, 19),
    "tan": (210, 180, 140),
    "wheat": (245, 222, 179),
    "beige": (245, 245, 220),
    "ivory": (255, 255, 240),
    "snow": (255, 250, 250),
    "whitesmoke": (245, 245, 245),
    "lightgray": (209, 213, 219),
    "lightgrey": (209, 213, 219),
    "silver": (192, 192, 192),
    "darkgray": (156, 163, 175),
    "darkgrey": (156, 163, 175),
    "gray": (107, 114, 128),
    "grey": (107, 114, 128),
    "dimgray": (75, 85, 99),
    "dimgrey": (75, 85, 99),
    "slategray": (100, 116, 139),
    "slategrey": (100, 116, 139),
    "darkslategray": (30, 41, 59),
    "darkslategrey": (30, 41, 59),
}

# Compact 5x7 ASCII bitmap font (packed 7 rows of 5-bit ints) for pure-Python fallback `<text>`
_FONT_5X7: dict[str, tuple[int, ...]] = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    "!": (4, 4, 4, 4, 4, 0, 4),
    '"': (10, 10, 0, 0, 0, 0, 0),
    "#": (10, 31, 10, 10, 31, 10, 0),
    "$": (4, 15, 20, 14, 5, 30, 4),
    "%": (25, 26, 4, 8, 11, 19, 0),
    "&": (12, 18, 20, 8, 21, 18, 13),
    "'": (4, 4, 0, 0, 0, 0, 0),
    "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
    "*": (0, 4, 21, 14, 21, 4, 0),
    "+": (0, 4, 4, 31, 4, 4, 0),
    ",": (0, 0, 0, 0, 4, 4, 8),
    "-": (0, 0, 0, 31, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 4, 4),
    "/": (1, 2, 2, 4, 8, 8, 16),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31),
    "3": (31, 2, 4, 6, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
    ":": (0, 4, 4, 0, 4, 4, 0),
    ";": (0, 4, 0, 0, 4, 4, 8),
    "<": (2, 4, 8, 16, 8, 4, 2),
    "=": (0, 0, 31, 0, 31, 0, 0),
    ">": (8, 4, 2, 1, 2, 4, 8),
    "?": (14, 17, 1, 2, 4, 0, 4),
    "@": (14, 17, 23, 21, 23, 16, 14),
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (28, 18, 17, 17, 17, 18, 28),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 21, 19, 17, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 21, 10),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "[": (14, 8, 8, 8, 8, 8, 14),
    "\\": (16, 8, 8, 4, 2, 2, 1),
    "]": (14, 2, 2, 2, 2, 2, 14),
    "^": (4, 10, 17, 0, 0, 0, 0),
    "_": (0, 0, 0, 0, 0, 0, 31),
    "|": (4, 4, 4, 4, 4, 4, 4),
}


@dataclass
class SvgBlock:
    index: int
    start: int
    end: int
    raw_svg: str
    clean_svg: str
    width: int
    height: int
    title: str
    texts: list[str]
    is_fenced: bool


def get_svg_render_mode() -> str:
    """Resolve effective SVG terminal rendering mode (`auto` | `ansi` | `kitty` | `iterm2` | `off`)."""
    env_m = os.environ.get("AGX_SVG_RENDER", "").strip().lower()
    if env_m in ("auto", "ansi", "kitty", "iterm2", "off", "false", "0", "none"):
        return "off" if env_m in ("off", "false", "0", "none") else env_m
    try:
        import user_config as _uc

        cfg = _uc.load_effective_config(include_env=True)
        val = str(((cfg.get("ui") or {}).get("svg_render")) or "auto").strip().lower()
        if val in ("auto", "ansi", "kitty", "iterm2", "off"):
            return val
    except Exception:  # noqa: BLE001
        pass
    return "auto"


def _svg_cache_dir() -> Path:
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    root = Path(xdg_cache).expanduser() if xdg_cache else (Path.home() / ".cache")
    d = root / "agx" / "svg"
    try:
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)
    except OSError:
        pass
    return d


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _parse_svg_length(raw: str | None, default: float = 0.0) -> float:
    if not raw:
        return default
    s = str(raw).strip().lower()
    if s.endswith("%"):
        return default
    m = re.match(r"^([+-]?(?:\d+\.?\d*|\.\d+))([a-z]*)$", s)
    if not m:
        return default
    val = float(m.group(1))
    unit = m.group(2)
    scale = {"": 1.0, "px": 1.0, "pt": 1.333333, "pc": 16.0, "mm": 3.779528, "cm": 37.79528, "in": 96.0}.get(unit, 1.0)
    return val * scale


def sanitize_svg_xml(raw_svg: str) -> tuple[str, int, int, str, list[str]]:
    """Validate and sanitize untrusted SVG XML.
    Returns `(clean_svg_xml, width_px, height_px, title, extracted_texts)`.
    Raises `ValueError` if not a valid or safe `<svg>`.
    """
    if not raw_svg or len(raw_svg) > 2_000_000:
        raise ValueError("SVG size out of bounds")
    if _XXE_PRECHECK_RE.search(raw_svg):
        raise ValueError("Rejected SVG with DOCTYPE/ENTITY declaration")

    m_svg = _RAW_SVG_RE.search(raw_svg)
    if not m_svg:
        raise ValueError("No <svg> element found")
    svg_src = m_svg.group(0).strip()

    # Inject default SVG xmlns if the model omitted it (required by macOS sips & strict renderers)
    open_tag_m = re.match(r"^<svg\b([^>]*)>", svg_src, re.IGNORECASE)
    if open_tag_m and "xmlns=" not in open_tag_m.group(1).lower():
        svg_src = svg_src[:4] + f' xmlns="{SVG_NS}"' + svg_src[4:]

    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", XLINK_NS)
    root = ET.fromstring(svg_src)
    if _local_tag(root.tag) != "svg":
        raise ValueError("Root element is not <svg>")

    forbidden_tags = {
        "script",
        "foreignobject",
        "iframe",
        "embed",
        "object",
        "audio",
        "video",
        "set",
        "animate",
        "animatecolor",
        "animatemotion",
        "animatetransform",
        "mpath",
        "feimage",
        "a",
    }
    title_text = ""
    texts: list[str] = []

    def _clean_elem(el: ET.Element) -> None:
        nonlocal title_text
        to_remove: list[ET.Element] = []
        for child in list(el):
            ctag = _local_tag(child.tag)
            if ctag in forbidden_tags:
                to_remove.append(child)
                continue
            if ctag == "title" and not title_text and (child.text or "").strip():
                title_text = (child.text or "").strip()[:80]
            elif ctag in ("text", "tspan"):
                t_val = "".join(child.itertext()).strip()
                if t_val and ctag == "text" and len(texts) < 24:
                    texts.append(re.sub(r"\s+", " ", t_val)[:80])
            if ctag == "style" and child.text:
                child.text = _sanitize_css_urls_and_imports(child.text)
            _clean_elem(child)
        for bad in to_remove:
            el.remove(bad)

        bad_attrs: list[str] = []
        for ak, av in list(el.attrib.items()):
            ak_low = _local_tag(ak)
            av_s = str(av).strip()
            if ak_low.startswith("on") or ak_low == "base":
                bad_attrs.append(ak)
            elif ak_low in ("href", "src"):
                low_v = av_s.lower()
                if not (_SAFE_FRAGMENT_RE.fullmatch(av_s) or low_v.startswith("data:image/png;base64,") or low_v.startswith("data:image/jpeg;base64,")):
                    bad_attrs.append(ak)
            elif ak_low == "style":
                el.attrib[ak] = _sanitize_css_urls_and_imports(av_s)
            elif "url(" in _decode_css_escapes(_CSS_COMMENT_RE.sub("", av_s)).lower():
                sanitized_attr = _sanitize_css_urls_and_imports(av_s)
                if sanitized_attr == "none" or "none" in sanitized_attr:
                    bad_attrs.append(ak)
                else:
                    el.attrib[ak] = sanitized_attr
        for ba in bad_attrs:
            el.attrib.pop(ba, None)

    _clean_elem(root)

    vb_raw = root.attrib.get("viewBox") or root.attrib.get("viewbox") or ""
    vb_w, vb_h = 0.0, 0.0
    vb_parts = [p for p in re.split(r"[\s,]+", vb_raw.strip()) if p]
    if len(vb_parts) == 4:
        try:
            vb_w = max(0.0, float(vb_parts[2]))
            vb_h = max(0.0, float(vb_parts[3]))
        except ValueError:
            vb_w, vb_h = 0.0, 0.0

    attr_w = _parse_svg_length(root.attrib.get("width"), 0.0)
    attr_h = _parse_svg_length(root.attrib.get("height"), 0.0)
    eff_w = int(round(attr_w or vb_w or 480))
    eff_h = int(round(attr_h or vb_h or 280))
    eff_w = max(16, min(eff_w, 4096))
    eff_h = max(16, min(eff_h, 4096))

    if not vb_parts:
        root.attrib["viewBox"] = f"0 0 {eff_w} {eff_h}"
    # Ensure explicit pixel width/height on root so `sips` / `qlmanage` rasterize at crisp resolution
    scale_up = 1.0
    if max(eff_w, eff_h) < 360:
        scale_up = 360.0 / max(eff_w, eff_h)
    elif max(eff_w, eff_h) > 1024:
        scale_up = 1024.0 / max(eff_w, eff_h)
    rast_w = max(64, int(round(eff_w * scale_up)))
    rast_h = max(64, int(round(eff_h * scale_up)))
    root.attrib["width"] = str(rast_w)
    root.attrib["height"] = str(rast_h)

    xml_out = ET.tostring(root, encoding="unicode")
    if 'xmlns="' not in xml_out[:200]:
        xml_out = xml_out.replace("<svg", f'<svg xmlns="{SVG_NS}"', 1)
    return xml_out, eff_w, eff_h, title_text, texts


def extract_svg_blocks(markdown_text: str) -> list[SvgBlock]:
    """Locate all renderable SVG blocks (fenced, data-URI, or standalone inline `<svg>`) in a chat response."""
    if not markdown_text or ("<svg" not in markdown_text.lower() and "image/svg+xml" not in markdown_text.lower()):
        return []

    spans: list[tuple[int, int, str, bool, str]] = []
    occupied: list[tuple[int, int]] = []

    for fm in _FENCED_BLOCK_RE.finditer(markdown_text):
        f_start, f_end = fm.start(), fm.end()
        occupied.append((f_start, f_end))
        info = (fm.group("info") or "").strip()
        lang = info.split()[0].lower() if info else ""
        body = (fm.group("body") or "").strip()
        if lang in ("svg", "xml", "html", "") and info.lower() in ("svg", "xml", "html", ""):
            stripped_body = re.sub(r"^(?:<\?xml[^>]*\?>\s*|<!--[\s\S]*?-->\s*)*", "", body, flags=re.IGNORECASE)
            if stripped_body.lower().startswith("<svg") and "</svg>" in stripped_body.lower():
                spans.append((f_start, f_end, stripped_body, True, ""))

    def _overlaps_occupied(s: int, e: int) -> bool:
        return any(not (e <= os_s or s >= os_e) for os_s, os_e in occupied)

    for ic in _INLINE_CODE_RE.finditer(markdown_text):
        if not _overlaps_occupied(ic.start(), ic.end()):
            occupied.append((ic.start(), ic.end()))

    for dm in _DATA_URI_SVG_RE.finditer(markdown_text):
        if _overlaps_occupied(dm.start(), dm.end()):
            continue
        meta = (dm.group("meta") or "").lower()
        payload = dm.group("payload") or ""
        try:
            if ";base64" in meta:
                decoded = base64.b64decode(payload).decode("utf-8", errors="replace")
            else:
                decoded = urllib.parse.unquote(payload)
        except Exception:  # noqa: BLE001
            continue
        if "<svg" in decoded.lower():
            occupied.append((dm.start(), dm.end()))
            spans.append((dm.start(), dm.end(), decoded, True, (dm.group("alt") or "").strip()))

    for rm in _RAW_SVG_RE.finditer(markdown_text):
        if _overlaps_occupied(rm.start(), rm.end()):
            continue
        spans.append((rm.start(), rm.end(), rm.group(0), False, ""))

    spans.sort(key=lambda x: x[0])
    blocks: list[SvgBlock] = []
    for idx, (s_pos, e_pos, raw_s, is_f, alt_title) in enumerate(spans, start=1):
        try:
            clean_s, w, h, t_title, txts = sanitize_svg_xml(raw_s)
        except Exception:  # noqa: BLE001
            continue
        blocks.append(
            SvgBlock(
                index=len(blocks) + 1,
                start=s_pos,
                end=e_pos,
                raw_svg=raw_s,
                clean_svg=clean_s,
                width=w,
                height=h,
                title=t_title or alt_title,
                texts=txts,
                is_fenced=is_f,
            )
        )
    return blocks


# ---------------------------------------------------------------------------
# Pure-Python Stdlib PNG Encoder & Decoder (supports all 5 PNG scanline filters)
# ---------------------------------------------------------------------------


def encode_rgba_to_png(width: int, height: int, rgba: bytes | bytearray) -> bytes:
    """Encode a `width * height * 4` RGBA buffer into a valid PNG byte stream using stdlib `zlib`."""
    stride = width * 4
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)  # Filter type 0 (None)
        row_off = y * stride
        raw_rows.extend(rgba[row_off : row_off + stride])

    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype)
        crc = zlib.crc32(data, crc) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), level=6)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_to_rgba(png_bytes: bytes) -> tuple[int, int, bytearray]:
    """Decode non-interlaced 8-bit/16-bit PNG (`color_type` 0, 2, 3, 4, 6) into 8-bit RGBA."""
    if not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG signature")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    plte = b""
    trns = b""
    idat_parts: list[bytes] = []

    while pos + 8 <= len(png_bytes):
        ln, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        cdata = png_bytes[pos + 8 : pos + 8 + ln]
        pos += 12 + ln
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _comp, _filt, interlace = struct.unpack(">IIBBBBB", cdata)
        elif ctype == b"PLTE":
            plte = cdata
        elif ctype == b"tRNS":
            trns = cdata
        elif ctype == b"IDAT":
            idat_parts.append(cdata)
        elif ctype == b"IEND":
            break

    if width <= 0 or height <= 0 or interlace != 0 or bit_depth not in (8, 16):
        raise ValueError(f"Unsupported PNG format ({width}x{height}, depth={bit_depth}, interlace={interlace})")

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type, 0)
    if channels == 0:
        raise ValueError(f"Unsupported PNG color_type={color_type}")

    bytes_per_sample = 2 if bit_depth == 16 else 1
    bpp = channels * bytes_per_sample
    row_bytes = width * bpp
    raw = zlib.decompress(b"".join(idat_parts))
    expected_min = height * (1 + row_bytes)
    if len(raw) < expected_min:
        raise ValueError("Truncated PNG IDAT stream")

    prev_row = bytearray(row_bytes)
    cur_row = bytearray(row_bytes)
    out_rgba = bytearray(width * height * 4)
    src_off = 0

    for y in range(height):
        ftype = raw[src_off]
        src_off += 1
        row_slice = raw[src_off : src_off + row_bytes]
        src_off += row_bytes

        if ftype == 0:
            cur_row[:] = row_slice
        elif ftype == 1:  # Sub
            for i in range(row_bytes):
                left = cur_row[i - bpp] if i >= bpp else 0
                cur_row[i] = (row_slice[i] + left) & 0xFF
        elif ftype == 2:  # Up
            for i in range(row_bytes):
                cur_row[i] = (row_slice[i] + prev_row[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(row_bytes):
                left = cur_row[i - bpp] if i >= bpp else 0
                cur_row[i] = (row_slice[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(row_bytes):
                left = cur_row[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                cur_row[i] = (row_slice[i] + _paeth_predictor(left, up, up_left)) & 0xFF
        else:
            raise ValueError(f"Invalid PNG scanline filter {ftype}")

        dst_base = y * width * 4
        step = bytes_per_sample
        if color_type == 6:  # RGBA
            if step == 1:
                out_rgba[dst_base : dst_base + width * 4] = cur_row
            else:
                for x in range(width):
                    si = x * 8
                    di = dst_base + x * 4
                    out_rgba[di] = cur_row[si]
                    out_rgba[di + 1] = cur_row[si + 2]
                    out_rgba[di + 2] = cur_row[si + 4]
                    out_rgba[di + 3] = cur_row[si + 6]
        elif color_type == 2:  # RGB
            for x in range(width):
                si = x * 3 * step
                di = dst_base + x * 4
                out_rgba[di] = cur_row[si]
                out_rgba[di + 1] = cur_row[si + step]
                out_rgba[di + 2] = cur_row[si + 2 * step]
                out_rgba[di + 3] = 255
        elif color_type == 0:  # Grayscale
            for x in range(width):
                g = cur_row[x * step]
                di = dst_base + x * 4
                out_rgba[di] = g
                out_rgba[di + 1] = g
                out_rgba[di + 2] = g
                out_rgba[di + 3] = 255
        elif color_type == 4:  # Gray + Alpha
            for x in range(width):
                si = x * 2 * step
                di = dst_base + x * 4
                g = cur_row[si]
                out_rgba[di] = g
                out_rgba[di + 1] = g
                out_rgba[di + 2] = g
                out_rgba[di + 3] = cur_row[si + step]
        elif color_type == 3:  # Indexed Palette
            for x in range(width):
                pidx = cur_row[x]
                di = dst_base + x * 4
                if pidx * 3 + 2 < len(plte):
                    out_rgba[di] = plte[pidx * 3]
                    out_rgba[di + 1] = plte[pidx * 3 + 1]
                    out_rgba[di + 2] = plte[pidx * 3 + 2]
                out_rgba[di + 3] = trns[pidx] if pidx < len(trns) else 255

        prev_row[:] = cur_row

    return width, height, out_rgba


# ---------------------------------------------------------------------------
# Tier 2: Pure-Python Stdlib 2D Vector SVG Fallback Rasterizer
# ---------------------------------------------------------------------------


def _parse_color(raw: str | None, defs_grads: dict[str, tuple[int, int, int, int]]) -> tuple[int, int, int, int] | None:
    if not raw:
        return None
    s = raw.strip().lower()
    if s in ("none", "transparent"):
        return (0, 0, 0, 0) if s == "transparent" else None
    if s.startswith("url("):
        m = re.search(r"#([a-zA-Z0-9_.:-]+)", raw)
        if m and m.group(1) in defs_grads:
            return defs_grads[m.group(1)]
        return (56, 189, 248, 255)
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3 and all(c in "0123456789abcdef" for c in h):
            return (int(h[0] * 2, 16), int(h[1] * 2, 16), int(h[2] * 2, 16), 255)
        if len(h) == 6 and all(c in "0123456789abcdef" for c in h):
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
        if len(h) == 8 and all(c in "0123456789abcdef" for c in h):
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(h[6:8], 16))
    m_rgb = re.match(r"^rgba?\(\s*([^)]+)\)$", s)
    if m_rgb:
        parts = [p.strip() for p in re.split(r"[\s,/]+", m_rgb.group(1)) if p.strip()]
        if len(parts) >= 3:
            try:
                vals = []
                for p in parts[:3]:
                    vals.append(int(round(float(p[:-1]) * 2.55)) if p.endswith("%") else int(round(float(p))))
                alpha = 255
                if len(parts) >= 4:
                    ap = parts[3]
                    alpha = int(round(float(ap[:-1]) * 2.55)) if ap.endswith("%") else int(round(float(ap) * (255.0 if float(ap) <= 1.0 else 1.0)))
                return (max(0, min(vals[0], 255)), max(0, min(vals[1], 255)), max(0, min(vals[2], 255)), max(0, min(alpha, 255)))
            except ValueError:
                pass
    if s in _NAMED_COLORS:
        r, g, b = _NAMED_COLORS[s]
        return (r, g, b, 255)
    return (226, 232, 240, 255)


def _mul_mat(m1: tuple[float, ...], m2: tuple[float, ...]) -> tuple[float, ...]:
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return (
        a1 * a2 + c1 * b2,
        b1 * a2 + d1 * b2,
        a1 * c2 + c1 * d2,
        b1 * c2 + d1 * d2,
        a1 * e2 + c1 * f2 + e1,
        b1 * e2 + d1 * f2 + f1,
    )


def _parse_transform(raw: str | None) -> tuple[float, ...]:
    mat = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    if not raw:
        return mat
    for fn, arg_s in re.findall(r"([a-zA-Z]+)\s*\(([^)]*)\)", raw):
        nums = [float(x) for x in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?", arg_s, re.I)]
        fl = fn.lower()
        cur = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        if fl == "translate" and nums:
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            cur = (1.0, 0.0, 0.0, 1.0, tx, ty)
        elif fl == "scale" and nums:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            cur = (sx, 0.0, 0.0, sy, 0.0, 0.0)
        elif fl == "rotate" and nums:
            ang = math.radians(nums[0])
            ca, sa = math.cos(ang), math.sin(ang)
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                cur = _mul_mat(_mul_mat((1, 0, 0, 1, cx, cy), (ca, sa, -sa, ca, 0, 0)), (1, 0, 0, 1, -cx, -cy))
            else:
                cur = (ca, sa, -sa, ca, 0.0, 0.0)
        elif fl == "matrix" and len(nums) >= 6:
            cur = tuple(nums[:6])
        mat = _mul_mat(mat, cur)
    return mat


def _apply_mat(mat: tuple[float, ...], x: float, y: float) -> tuple[float, float]:
    a, b, c, d, e, f = mat
    return (a * x + c * y + e, b * x + d * y + f)


def _flatten_svg_path(d_str: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Flatten SVG `<path d='...'>` commands (M/L/H/V/C/S/Q/T/A/Z) into polylines `(points, closed)`."""
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?", d_str)
    subpaths: list[tuple[list[tuple[float, float]], bool]] = []
    cur_pts: list[tuple[float, float]] = []
    cx = cy = sx = sy = 0.0
    prev_ctrl: tuple[float, float] | None = None
    prev_cmd = ""
    i = 0

    def _next_num() -> float:
        nonlocal i
        val = float(tokens[i])
        i += 1
        return val

    def _has_num() -> bool:
        return i < len(tokens) and not tokens[i].isalpha()

    cmd = ""
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
        elif not cmd:
            i += 1
            continue

        is_rel = cmd.islower()
        cu = cmd.upper()

        if cu == "M":
            if cur_pts:
                subpaths.append((cur_pts, False))
            nx, ny = _next_num(), _next_num()
            if is_rel:
                nx += cx
                ny += cy
            cx, cy = nx, ny
            sx, sy = cx, cy
            cur_pts = [(cx, cy)]
            cmd = "l" if is_rel else "L"
            prev_ctrl = None
        elif cu == "Z":
            if cur_pts:
                cur_pts.append((sx, sy))
                subpaths.append((cur_pts, True))
                cur_pts = []
            cx, cy = sx, sy
            prev_ctrl = None
        elif cu == "L":
            while _has_num():
                nx, ny = _next_num(), _next_num()
                if is_rel:
                    nx += cx
                    ny += cy
                cx, cy = nx, ny
                cur_pts.append((cx, cy))
            prev_ctrl = None
        elif cu == "H":
            while _has_num():
                nx = _next_num()
                cx = cx + nx if is_rel else nx
                cur_pts.append((cx, cy))
            prev_ctrl = None
        elif cu == "V":
            while _has_num():
                ny = _next_num()
                cy = cy + ny if is_rel else ny
                cur_pts.append((cx, cy))
            prev_ctrl = None
        elif cu in ("C", "S"):
            while _has_num():
                if cu == "C":
                    x1, y1 = _next_num(), _next_num()
                    if is_rel:
                        x1 += cx
                        y1 += cy
                else:
                    if prev_cmd.upper() in ("C", "S") and prev_ctrl is not None:
                        x1, y1 = 2 * cx - prev_ctrl[0], 2 * cy - prev_ctrl[1]
                    else:
                        x1, y1 = cx, cy
                x2, y2, nx, ny = _next_num(), _next_num(), _next_num(), _next_num()
                if is_rel:
                    x2 += cx
                    y2 += cy
                    nx += cx
                    ny += cy
                steps = 14
                for st in range(1, steps + 1):
                    t = st / steps
                    mt = 1.0 - t
                    px = mt**3 * cx + 3 * mt**2 * t * x1 + 3 * mt * t**2 * x2 + t**3 * nx
                    py = mt**3 * cy + 3 * mt**2 * t * y1 + 3 * mt * t**2 * y2 + t**3 * ny
                    cur_pts.append((px, py))
                prev_ctrl = (x2, y2)
                cx, cy = nx, ny
                prev_cmd = cmd
            continue
        elif cu in ("Q", "T"):
            while _has_num():
                if cu == "Q":
                    x1, y1 = _next_num(), _next_num()
                    if is_rel:
                        x1 += cx
                        y1 += cy
                else:
                    if prev_cmd.upper() in ("Q", "T") and prev_ctrl is not None:
                        x1, y1 = 2 * cx - prev_ctrl[0], 2 * cy - prev_ctrl[1]
                    else:
                        x1, y1 = cx, cy
                nx, ny = _next_num(), _next_num()
                if is_rel:
                    nx += cx
                    ny += cy
                steps = 10
                for st in range(1, steps + 1):
                    t = st / steps
                    mt = 1.0 - t
                    px = mt * mt * cx + 2 * mt * t * x1 + t * t * nx
                    py = mt * mt * cy + 2 * mt * t * y1 + t * t * ny
                    cur_pts.append((px, py))
                prev_ctrl = (x1, y1)
                cx, cy = nx, ny
                prev_cmd = cmd
            continue
        elif cu == "A":
            while _has_num():
                rx = abs(_next_num())
                ry = abs(_next_num())
                phi = math.radians(_next_num())
                fa = 1 if _next_num() != 0.0 else 0
                fs = 1 if _next_num() != 0.0 else 0
                nx, ny = _next_num(), _next_num()
                if is_rel:
                    nx += cx
                    ny += cy
                if rx < 1e-6 or ry < 1e-6 or (abs(nx - cx) < 1e-6 and abs(ny - cy) < 1e-6):
                    cur_pts.append((nx, ny))
                else:
                    # SVG F.6.5 endpoint-to-center parameterization
                    c_phi, s_phi = math.cos(phi), math.sin(phi)
                    dx2, dy2 = (cx - nx) / 2.0, (cy - ny) / 2.0
                    x1p = c_phi * dx2 + s_phi * dy2
                    y1p = -s_phi * dx2 + c_phi * dy2
                    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
                    if lam > 1.0:
                        sl = math.sqrt(lam)
                        rx *= sl
                        ry *= sl
                    num = max(0.0, rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p)
                    den = max(1e-9, rx * rx * y1p * y1p + ry * ry * x1p * x1p)
                    coef = math.sqrt(num / den) * (-1.0 if fa == fs else 1.0)
                    cxp = coef * (rx * y1p / ry)
                    cyp = coef * (-ry * x1p / rx)
                    ccx = c_phi * cxp - s_phi * cyp + (cx + nx) / 2.0
                    ccy = s_phi * cxp + c_phi * cyp + (cy + ny) / 2.0

                    def _ang(ux: float, uy: float, vx: float, vy: float) -> float:
                        dot = ux * vx + uy * vy
                        ln = max(1e-9, math.hypot(ux, uy) * math.hypot(vx, vy))
                        a = math.acos(max(-1.0, min(1.0, dot / ln)))
                        return -a if (ux * vy - uy * vx) < 0 else a

                    th1 = _ang(1.0, 0.0, (x1p - cxp) / rx, (y1p - cyp) / ry)
                    dth = _ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
                    if fs == 0 and dth > 0:
                        dth -= 2 * math.pi
                    elif fs == 1 and dth < 0:
                        dth += 2 * math.pi
                    steps = max(8, int(abs(dth) * 12))
                    for st in range(1, steps + 1):
                        th = th1 + dth * (st / steps)
                        ct, st_sin = math.cos(th), math.sin(th)
                        px = c_phi * rx * ct - s_phi * ry * st_sin + ccx
                        py = s_phi * rx * ct + c_phi * ry * st_sin + ccy
                        cur_pts.append((px, py))
                cx, cy = nx, ny
            prev_ctrl = None
        else:
            break
        prev_cmd = cmd

    if cur_pts:
        subpaths.append((cur_pts, False))
    return subpaths


def _pure_python_rasterize_svg(clean_svg: str, out_w: int = 320) -> tuple[int, int, bytearray]:
    """Pure-stdlib 2x-supersampled vector SVG rasterizer (fallback when OS CLI rasterizers are absent)."""
    root = ET.fromstring(clean_svg)
    vb_parts = [float(p) for p in re.split(r"[\s,]+", (root.attrib.get("viewBox") or "0 0 320 200").strip()) if p]
    if len(vb_parts) == 4 and vb_parts[2] > 0 and vb_parts[3] > 0:
        min_x, min_y, vb_w, vb_h = vb_parts
    else:
        min_x, min_y, vb_w, vb_h = 0.0, 0.0, 320.0, 200.0

    aspect = max(0.15, min(vb_h / vb_w, 4.0))
    w = max(48, min(out_w, 420))
    h = max(24, int(round(w * aspect)))
    # 2x supersampling for crisp anti-aliased edges
    sw, sh = w * 2, h * 2
    buf = bytearray(sw * sh * 4)

    sx_scale = sw / vb_w
    sy_scale = sh / vb_h
    root_mat = (sx_scale, 0.0, 0.0, sy_scale, -min_x * sx_scale, -min_y * sy_scale)

    defs_grads: dict[str, tuple[int, int, int, int]] = {}
    for el in root.iter():
        lt = _local_tag(el.tag)
        if lt in ("lineargradient", "radialgradient") and el.attrib.get("id"):
            stops = []
            for st in el:
                if _local_tag(st.tag) == "stop":
                    sc = st.attrib.get("stop-color") or ""
                    if not sc and "style" in st.attrib:
                        m = re.search(r"stop-color\s*:\s*([^;]+)", st.attrib["style"], re.I)
                        if m:
                            sc = m.group(1)
                    c_parsed = _parse_color(sc, {})
                    if c_parsed:
                        stops.append(c_parsed)
            if stops:
                r = sum(c[0] for c in stops) // len(stops)
                g = sum(c[1] for c in stops) // len(stops)
                b = sum(c[2] for c in stops) // len(stops)
                defs_grads[el.attrib["id"]] = (r, g, b, 255)

    def _blend_px(px: int, py: int, r: int, g: int, b: int, a: int) -> None:
        if px < 0 or py < 0 or px >= sw or py >= sh or a <= 0:
            return
        idx = (py * sw + px) * 4
        da = buf[idx + 3]
        if a >= 255 or da == 0:
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = max(a, da)
            return
        sa = a / 255.0
        inv = 1.0 - sa
        out_a = sa + (da / 255.0) * inv
        if out_a <= 1e-6:
            return
        buf[idx] = int(min(255, (r * sa + buf[idx] * (da / 255.0) * inv) / out_a))
        buf[idx + 1] = int(min(255, (g * sa + buf[idx + 1] * (da / 255.0) * inv) / out_a))
        buf[idx + 2] = int(min(255, (b * sa + buf[idx + 2] * (da / 255.0) * inv) / out_a))
        buf[idx + 3] = int(min(255, out_a * 255.0))

    def _fill_poly(pts: list[tuple[float, float]], col: tuple[int, int, int, int]) -> None:
        if len(pts) < 3 or col[3] <= 0:
            return
        ys = [p[1] for p in pts]
        y_min = max(0, int(math.floor(min(ys))))
        y_max = min(sh - 1, int(math.ceil(max(ys))))
        r, g, b, a = col
        n = len(pts)
        for py in range(y_min, y_max + 1):
            scan_y = py + 0.5
            xs: list[float] = []
            for k in range(n):
                x1, y1 = pts[k]
                x2, y2 = pts[(k + 1) % n]
                if (y1 <= scan_y < y2) or (y2 <= scan_y < y1):
                    xs.append(x1 + (scan_y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = max(0, int(math.ceil(xs[k] - 0.5)))
                xb = min(sw - 1, int(math.floor(xs[k + 1] + 0.5)))
                for px in range(xa, xb + 1):
                    _blend_px(px, py, r, g, b, a)

    def _stroke_poly(pts: list[tuple[float, float]], col: tuple[int, int, int, int], width_px: float, closed: bool) -> None:
        if len(pts) < 2 or col[3] <= 0 or width_px <= 0:
            return
        r, g, b, a = col
        rad = max(0.6, width_px * 0.5)
        irad = int(math.ceil(rad))
        rad_sq = rad * rad
        count = len(pts) if closed else len(pts) - 1
        for k in range(count):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % len(pts)]
            dist = max(1.0, math.hypot(x2 - x1, y2 - y1))
            steps = int(math.ceil(dist * 1.5))
            for s in range(steps + 1):
                t = s / steps
                cx_p = x1 + (x2 - x1) * t
                cy_p = y1 + (y2 - y1) * t
                ix, iy = int(round(cx_p)), int(round(cy_p))
                for dy in range(-irad, irad + 1):
                    for dx in range(-irad, irad + 1):
                        if dx * dx + dy * dy <= rad_sq:
                            _blend_px(ix + dx, iy + dy, r, g, b, a)

    def _style_map(el: ET.Element, inherited: dict[str, str]) -> dict[str, str]:
        st = dict(inherited)
        for k in ("fill", "stroke", "stroke-width", "opacity", "fill-opacity", "stroke-opacity", "font-size"):
            if k in el.attrib:
                st[k] = el.attrib[k]
        if "style" in el.attrib:
            for item in el.attrib["style"].split(";"):
                if ":" in item:
                    sk, sv = item.split(":", 1)
                    st[sk.strip().lower()] = sv.strip()
        return st

    def _walk(el: ET.Element, mat: tuple[float, ...], inh: dict[str, str]) -> None:
        lt = _local_tag(el.tag)
        if lt in ("defs", "style", "title", "desc", "metadata"):
            return
        cur_mat = _mul_mat(mat, _parse_transform(el.attrib.get("transform")))
        st = _style_map(el, inh)
        op = max(0.0, min(1.0, float(st.get("opacity") or 1.0)))
        f_op = op * max(0.0, min(1.0, float(st.get("fill-opacity") or 1.0)))
        s_op = op * max(0.0, min(1.0, float(st.get("stroke-opacity") or 1.0)))

        raw_fill = st.get("fill", "#E2E8F0")
        fill_c = _parse_color(raw_fill, defs_grads)
        if fill_c:
            fill_c = (fill_c[0], fill_c[1], fill_c[2], int(round(fill_c[3] * f_op)))
        stroke_c = _parse_color(st.get("stroke", "none"), defs_grads)
        if stroke_c:
            stroke_c = (stroke_c[0], stroke_c[1], stroke_c[2], int(round(stroke_c[3] * s_op)))
        sw_val = _parse_svg_length(st.get("stroke-width"), 1.0) * math.hypot(cur_mat[0], cur_mat[1])

        polys: list[tuple[list[tuple[float, float]], bool]] = []
        if lt == "rect":
            x = _parse_svg_length(el.attrib.get("x"), 0.0)
            y = _parse_svg_length(el.attrib.get("y"), 0.0)
            rw = _parse_svg_length(el.attrib.get("width"), 0.0)
            rh = _parse_svg_length(el.attrib.get("height"), 0.0)
            rx = min(_parse_svg_length(el.attrib.get("rx"), 0.0), rw * 0.5)
            ry = min(_parse_svg_length(el.attrib.get("ry"), rx), rh * 0.5)
            if rw > 0 and rh > 0:
                if rx > 0.5 and ry > 0.5:
                    pts_r: list[tuple[float, float]] = []
                    corners = [
                        (x + rw - rx, y + ry, -math.pi / 2, 0.0),
                        (x + rw - rx, y + rh - ry, 0.0, math.pi / 2),
                        (x + rx, y + rh - ry, math.pi / 2, math.pi),
                        (x + rx, y + ry, math.pi, 1.5 * math.pi),
                    ]
                    for ccx, ccy, a0, a1 in corners:
                        for step in range(7):
                            ang = a0 + (a1 - a0) * (step / 6.0)
                            pts_r.append(_apply_mat(cur_mat, ccx + rx * math.cos(ang), ccy + ry * math.sin(ang)))
                    polys.append((pts_r, True))
                else:
                    raw_pts = [(x, y), (x + rw, y), (x + rw, y + rh), (x, y + rh)]
                    polys.append(([_apply_mat(cur_mat, px, py) for px, py in raw_pts], True))
        elif lt in ("circle", "ellipse"):
            cx = _parse_svg_length(el.attrib.get("cx"), 0.0)
            cy = _parse_svg_length(el.attrib.get("cy"), 0.0)
            rx = _parse_svg_length(el.attrib.get("r" if lt == "circle" else "rx"), 0.0)
            ry = rx if lt == "circle" else _parse_svg_length(el.attrib.get("ry"), 0.0)
            if rx > 0 and ry > 0:
                c_pts = [
                    _apply_mat(cur_mat, cx + rx * math.cos(2 * math.pi * k / 36.0), cy + ry * math.sin(2 * math.pi * k / 36.0))
                    for k in range(36)
                ]
                polys.append((c_pts, True))
        elif lt == "line":
            x1 = _parse_svg_length(el.attrib.get("x1"), 0.0)
            y1 = _parse_svg_length(el.attrib.get("y1"), 0.0)
            x2 = _parse_svg_length(el.attrib.get("x2"), 0.0)
            y2 = _parse_svg_length(el.attrib.get("y2"), 0.0)
            polys.append(([_apply_mat(cur_mat, x1, y1), _apply_mat(cur_mat, x2, y2)], False))
            fill_c = None
        elif lt in ("polyline", "polygon"):
            nums = [float(v) for v in re.findall(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?", el.attrib.get("points") or "")]
            p_pts = [_apply_mat(cur_mat, nums[k], nums[k + 1]) for k in range(0, len(nums) - 1, 2)]
            polys.append((p_pts, lt == "polygon"))
            if lt == "polyline" and "fill" not in el.attrib and "fill" not in (el.attrib.get("style") or ""):
                fill_c = None
        elif lt == "path":
            for sp_pts, closed in _flatten_svg_path(el.attrib.get("d") or ""):
                polys.append(([_apply_mat(cur_mat, px, py) for px, py in sp_pts], closed))
        elif lt == "text":
            txt_s = re.sub(r"\s+", " ", "".join(el.itertext()).strip())
            if txt_s and fill_c:
                tx = _parse_svg_length(el.attrib.get("x"), 0.0)
                ty = _parse_svg_length(el.attrib.get("y"), 16.0)
                fsize = max(8.0, _parse_svg_length(st.get("font-size"), 14.0))
                px0, py0 = _apply_mat(cur_mat, tx, ty)
                scale_g = max(1, int(round((fsize * math.hypot(cur_mat[0], cur_mat[1])) / 9.0)))
                cur_x = int(round(px0))
                base_y = int(round(py0)) - 7 * scale_g
                r, g, b, a = fill_c
                for ch in txt_s[:64]:
                    glyph = _FONT_5X7.get(ch.upper())
                    if glyph is not None:
                        for gy, mask in enumerate(glyph):
                            for gx in range(5):
                                if mask & (1 << (4 - gx)):
                                    for sy_i in range(scale_g):
                                        for sx_i in range(scale_g):
                                            _blend_px(cur_x + gx * scale_g + sx_i, base_y + gy * scale_g + sy_i, r, g, b, a)
                        cur_x += 6 * scale_g
                    elif ord(ch) > 127:
                        # Compact CJK glyph box indicator in fallback rasterizer (exact text is also shown below canvas)
                        for gy in range(1, 6):
                            for gx in range(1, 7):
                                if gy in (1, 3, 5) or gx in (1, 4, 6):
                                    for sy_i in range(scale_g):
                                        for sx_i in range(scale_g):
                                            _blend_px(cur_x + gx * scale_g + sx_i, base_y + gy * scale_g + sy_i, r, g, b, a)
                        cur_x += 8 * scale_g

        for pts, closed in polys:
            if fill_c and len(pts) >= 3:
                _fill_poly(pts, fill_c)
            if stroke_c:
                _stroke_poly(pts, stroke_c, sw_val, closed)

        if lt != "text":
            for child in el:
                _walk(child, cur_mat, st)

    _walk(root, root_mat, {})
    # Downsample 2x supersampled buffer to `(w, h)`
    down = downsample_rgba_box(sw, sh, buf, w, h, bg_rgb=None)
    return w, h, down


# ---------------------------------------------------------------------------
# Multi-Tier Rasterization + Auto-Contrast Compositing + Terminal/TUI/MCP Output
# ---------------------------------------------------------------------------


def _try_native_cli_rasterize(clean_svg: str, max_px: int = 640) -> bytes | None:
    with tempfile.TemporaryDirectory(prefix="agx_svg_") as td:
        os.chmod(td, 0o700)
        svg_p = Path(td) / "in.svg"
        png_p = Path(td) / "out.png"
        svg_p.write_text(clean_svg, encoding="utf-8")

        candidates: list[list[str]] = []
        resvg_bin = shutil.which("resvg")
        if resvg_bin:
            candidates.append([resvg_bin, "-w", str(max_px), str(svg_p), str(png_p)])
        rsvg_bin = shutil.which("rsvg-convert")
        if rsvg_bin:
            candidates.append([rsvg_bin, "-w", str(max_px), "-o", str(png_p), str(svg_p)])
        if sys.platform == "darwin" and Path("/usr/bin/sips").is_file():
            candidates.append(["/usr/bin/sips", "-Z", str(max_px), "-s", "format", "png", str(svg_p), "--out", str(png_p)])
        if sys.platform == "darwin" and Path("/usr/bin/qlmanage").is_file():
            candidates.append(["/usr/bin/qlmanage", "-t", "-s", str(max_px), "-o", td, str(svg_p)])
        magick_bin = shutil.which("magick")
        if magick_bin:
            candidates.append([magick_bin, "-background", "none", str(svg_p), "-resize", f"{max_px}x{max_px}>", str(png_p)])

        for cmd in candidates:
            try:
                proc = subprocess.run(cmd, capture_output=True, timeout=6, check=False)
                cand_png = Path(td) / f"{svg_p.name}.png" if "qlmanage" in cmd[0] else png_p
                if proc.returncode == 0 and cand_png.is_file() and cand_png.stat().st_size > 32:
                    data = cand_png.read_bytes()
                    if data.startswith(b"\x89PNG\r\n\x1a\n"):
                        return data
            except Exception:  # noqa: BLE001
                continue
    return None


def _pick_auto_contrast_bg(width: int, height: int, rgba: bytes | bytearray) -> tuple[int, int, int]:
    """Choose dark slate `(15, 23, 42)` vs soft light `(248, 250, 252)` card background
    so dark-ink-on-transparent SVGs remain 100% legible in dark terminals.
    """
    total = width * height
    if total <= 0:
        return (15, 23, 42)
    step = max(1, total // 2000)
    transparent_cnt = 0
    fg_cnt = 0
    lum_sum = 0.0
    sampled = 0
    for idx_px in range(0, total, step):
        sampled += 1
        off = idx_px * 4
        a = rgba[off + 3]
        if a < 40:
            transparent_cnt += 1
        elif a >= 128:
            fg_cnt += 1
            lum_sum += (0.2126 * rgba[off] + 0.7152 * rgba[off + 1] + 0.0722 * rgba[off + 2]) / 255.0
    if sampled > 0 and (transparent_cnt / sampled) > 0.25 and fg_cnt > 0:
        avg_lum = lum_sum / fg_cnt
        if avg_lum < 0.34:
            return (248, 250, 252)
    return (15, 23, 42)


def downsample_rgba_box(
    src_w: int,
    src_h: int,
    rgba: bytes | bytearray,
    dst_w: int,
    dst_h: int,
    *,
    bg_rgb: tuple[int, int, int] | None = (15, 23, 42),
) -> bytearray:
    """Area-averaging box filter downsampler with optional background alpha compositing."""
    out = bytearray(dst_w * dst_h * 4)
    for dy in range(dst_h):
        sy0 = int(dy * src_h / dst_h)
        sy1 = max(sy0 + 1, int((dy + 1) * src_h / dst_h))
        sy1 = min(src_h, sy1)
        for dx in range(dst_w):
            sx0 = int(dx * src_w / dst_w)
            sx1 = max(sx0 + 1, int((dx + 1) * src_w / dst_w))
            sx1 = min(src_w, sx1)

            r_acc = g_acc = b_acc = a_acc = 0.0
            cnt = 0
            for sy in range(sy0, sy1):
                row_base = sy * src_w * 4
                for sx in range(sx0, sx1):
                    off = row_base + sx * 4
                    a = rgba[off + 3] / 255.0
                    if bg_rgb is not None:
                        inv = 1.0 - a
                        r_acc += rgba[off] * a + bg_rgb[0] * inv
                        g_acc += rgba[off + 1] * a + bg_rgb[1] * inv
                        b_acc += rgba[off + 2] * a + bg_rgb[2] * inv
                        a_acc += 255.0
                    else:
                        r_acc += rgba[off] * a
                        g_acc += rgba[off + 1] * a
                        b_acc += rgba[off + 2] * a
                        a_acc += rgba[off + 3]
                    cnt += 1
            di = (dy * dst_w + dx) * 4
            if cnt > 0:
                if bg_rgb is not None:
                    out[di] = int(min(255, round(r_acc / cnt)))
                    out[di + 1] = int(min(255, round(g_acc / cnt)))
                    out[di + 2] = int(min(255, round(b_acc / cnt)))
                    out[di + 3] = 255
                else:
                    avg_a = a_acc / cnt
                    if avg_a > 1.0:
                        scale_a = 255.0 / avg_a
                        out[di] = int(min(255, round((r_acc / cnt) * scale_a)))
                        out[di + 1] = int(min(255, round((g_acc / cnt) * scale_a)))
                        out[di + 2] = int(min(255, round((b_acc / cnt) * scale_a)))
                        out[di + 3] = int(min(255, round(avg_a)))
    return out


def rasterize_and_persist_svg(block: SvgBlock, *, max_px: int = 640) -> dict[str, Any]:
    """Rasterize sanitized SVG to RGBA + PNG and persist deterministic `.svg` and `.png` cache files (0600)."""
    digest = hashlib.sha256(block.clean_svg.encode("utf-8")).hexdigest()[:16]
    c_dir = _svg_cache_dir()
    svg_path = c_dir / f"svg-{digest}.svg"
    png_path = c_dir / f"svg-{digest}.png"

    png_bytes: bytes | None = None
    w = h = 0
    rgba: bytearray | None = None

    if png_path.is_file() and png_path.stat().st_size > 32:
        try:
            cached_png = png_path.read_bytes()
            w, h, rgba = decode_png_to_rgba(cached_png)
            png_bytes = cached_png
        except Exception:  # noqa: BLE001
            png_bytes = None
            rgba = None

    if png_bytes is None or rgba is None:
        native_png = _try_native_cli_rasterize(block.clean_svg, max_px=max_px)
        if native_png is not None:
            try:
                w, h, rgba = decode_png_to_rgba(native_png)
                png_bytes = native_png
            except Exception:  # noqa: BLE001
                png_bytes = None
                rgba = None

    if png_bytes is None or rgba is None:
        w, h, rgba = _pure_python_rasterize_svg(block.clean_svg, out_w=min(max_px, 360))
        bg = _pick_auto_contrast_bg(w, h, rgba)
        composited = downsample_rgba_box(w, h, rgba, w, h, bg_rgb=bg)
        png_bytes = encode_rgba_to_png(w, h, composited)

    for fp, data in ((svg_path, block.clean_svg.encode("utf-8")), (png_path, png_bytes)):
        try:
            if not fp.is_file():
                fd = os.open(str(fp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                try:
                    os.write(fd, data)
                finally:
                    os.close(fd)
                os.chmod(fp, 0o600)
        except OSError:
            pass

    return {
        "index": block.index,
        "title": block.title,
        "texts": block.texts,
        "width": block.width,
        "height": block.height,
        "raster_width": w,
        "raster_height": h,
        "rgba": rgba,
        "png_bytes": png_bytes,
        "svg_path": str(svg_path),
        "png_path": str(png_path),
    }


def _detect_inline_pixel_protocol(mode: str) -> str:
    if mode in ("kitty", "iterm2", "ansi"):
        return mode
    if not sys.stdout.isatty() or os.environ.get("TMUX"):
        return "ansi"
    if os.environ.get("KITTY_WINDOW_ID") or os.environ.get("GHOSTTY_RESOURCES_DIR") or os.environ.get("TERM") in ("xterm-kitty", "xterm-ghostty"):
        return "kitty"
    if os.environ.get("TERM_PROGRAM") in ("iTerm.app", "WezTerm"):
        return "iterm2"
    return "ansi"


def _compute_canvas_cells(w: int, h: int, max_cols: int, max_rows: int = 26) -> tuple[int, int]:
    # Terminal character cells are ~1:2 aspect ratio; each cell holds 2 vertical half-block subpixels (`▀`)
    cols = max(20, min(max_cols, 76))
    aspect = max(0.15, min(h / max(1, w), 3.0))
    sub_h = max(8, int(round(cols * aspect)))
    if sub_h > max_rows * 2:
        scale = (max_rows * 2) / sub_h
        sub_h = max_rows * 2
        cols = max(16, int(round(cols * scale)))
    if sub_h % 2 == 1:
        sub_h += 1
    return cols, sub_h


def _format_kitty_png(png_bytes: bytes, cols: int) -> str:
    b64 = base64.b64encode(png_bytes).decode("ascii")
    chunks: list[str] = []
    step = 4096
    for i in range(0, len(b64), step):
        part = b64[i : i + step]
        more = 1 if (i + step) < len(b64) else 0
        if i == 0:
            chunks.append(f"\x1b_Ga=T,f=100,c={cols},q=2,m={more};{part}\x1b\\")
        else:
            chunks.append(f"\x1b_Gm={more};{part}\x1b\\")
    return "".join(chunks)


def _format_iterm2_png(png_bytes: bytes, cols: int) -> str:
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return f"\x1b]1337;File=inline=1;size={len(png_bytes)};width={cols};preserveAspectRatio=1:{b64}\x07"


def render_svg_block_ansi(
    block: SvgBlock,
    *,
    max_cols: int = 68,
    color_enabled: bool = True,
    mode: str = "auto",
) -> str:
    """Render a sanitized `SvgBlock` into a terminal-ready string (TrueColor `▀` canvas, Kitty/iTerm2 PNG, or ASCII)."""
    info = rasterize_and_persist_svg(block)
    rw, rh, rgba = info["raster_width"], info["raster_height"], info["rgba"]
    bg = _pick_auto_contrast_bg(rw, rh, rgba)
    cols, sub_h = _compute_canvas_cells(info["width"], info["height"], max_cols)

    try:
        import i18n as _i18n

        lbl_svg = _i18n.tr("SVG 矢量图渲染")
    except Exception:  # noqa: BLE001
        lbl_svg = "SVG Preview"

    title_part = f" · {block.title}" if block.title else ""
    hdr_plain = f"✦ {lbl_svg}{title_part} ({block.width}×{block.height})"
    foot_plain = f"  PNG: {info['png_path']}  |  SVG: {info['svg_path']}"

    proto = _detect_inline_pixel_protocol(mode) if color_enabled else "mono"
    lines: list[str] = []
    if color_enabled:
        lines.append(f"\x1b[38;5;75;1m{hdr_plain}\x1b[0m")
    else:
        lines.append(hdr_plain)

    if proto == "kitty":
        lines.append(_format_kitty_png(info["png_bytes"], cols))
    elif proto == "iterm2":
        lines.append(_format_iterm2_png(info["png_bytes"], cols))
    else:
        grid = downsample_rgba_box(rw, rh, rgba, cols, sub_h, bg_rgb=bg)
        shades = " ░▒▓█"
        border_c = "\x1b[38;5;240m" if color_enabled else ""
        rst = "\x1b[0m" if color_enabled else ""
        lines.append(f"{border_c}┌{'─' * cols}┐{rst}")
        for row_pair in range(0, sub_h, 2):
            row_chars: list[str] = [f"{border_c}│{rst}"]
            y_top = row_pair
            y_bot = row_pair + 1
            for x in range(cols):
                ti = (y_top * cols + x) * 4
                bi = (y_bot * cols + x) * 4
                r1, g1, b1 = grid[ti], grid[ti + 1], grid[ti + 2]
                r2, g2, b2 = grid[bi], grid[bi + 1], grid[bi + 2]
                if color_enabled:
                    row_chars.append(f"\x1b[38;2;{r1};{g1};{b1};48;2;{r2};{g2};{b2}m▀")
                else:
                    lum = ((r1 + r2) * 0.1063 + (g1 + g2) * 0.3576 + (b1 + b2) * 0.0361) / 255.0
                    s_idx = max(0, min(len(shades) - 1, int(round(lum * (len(shades) - 1)))))
                    row_chars.append(shades[s_idx])
            row_chars.append(f"{rst}{border_c}│{rst}")
            lines.append("".join(row_chars))
        lines.append(f"{border_c}└{'─' * cols}┘{rst}")

    if block.texts:
        caption = " · ".join(block.texts[:6])
        if len(caption) > cols + 4:
            caption = caption[: cols + 1] + "..."
        lines.append(f"\x1b[38;5;246m  Aa: {caption}\x1b[0m" if color_enabled else f"  Aa: {caption}")
    lines.append(f"\x1b[38;5;243m{foot_plain}\x1b[0m" if color_enabled else foot_plain)
    return "\n".join(lines)


def render_inline_svgs_in_text(
    text: str,
    *,
    color_enabled: bool = True,
    max_cols: int | None = None,
) -> str:
    """Replace all SVG blocks in a Markdown response with rendered terminal graphics cards."""
    mode = get_svg_render_mode()
    if mode == "off" or not text:
        return text
    blocks = extract_svg_blocks(text)
    if not blocks:
        return text
    if max_cols is None:
        try:
            max_cols = max(32, min(shutil.get_terminal_size((88, 24)).columns - 6, 76))
        except Exception:  # noqa: BLE001
            max_cols = 68

    out_parts: list[str] = []
    cursor = 0
    for blk in blocks:
        out_parts.append(text[cursor : blk.start])
        try:
            rendered = render_svg_block_ansi(blk, max_cols=max_cols, color_enabled=color_enabled, mode=mode)
            out_parts.append("\n" + rendered + "\n")
        except Exception:  # noqa: BLE001
            out_parts.append(text[blk.start : blk.end])
        cursor = blk.end
    out_parts.append(text[cursor:])
    return "".join(out_parts)


def render_svg_ptk_fragments(
    raw_svg: str,
    *,
    max_cols: int = 64,
    indent: str = "  ",
) -> list[tuple[str, str]]:
    """Render an SVG block into `prompt_toolkit` `FormattedText` `(style, text)` fragments
    using 24-bit `#rrggbb` half-block cells so full-screen TUI scrolls & resizes cleanly.
    """
    if get_svg_render_mode() == "off":
        return []
    clean_s, w, h, title, texts = sanitize_svg_xml(raw_svg)
    blk = SvgBlock(1, 0, len(raw_svg), raw_svg, clean_s, w, h, title, texts, True)
    info = rasterize_and_persist_svg(blk)
    rw, rh, rgba = info["raster_width"], info["raster_height"], info["rgba"]
    bg = _pick_auto_contrast_bg(rw, rh, rgba)
    cols, sub_h = _compute_canvas_cells(w, h, max(24, min(max_cols, 72)), max_rows=22)
    grid = downsample_rgba_box(rw, rh, rgba, cols, sub_h, bg_rgb=bg)

    try:
        import i18n as _i18n

        lbl_svg = _i18n.tr("SVG 矢量图渲染")
    except Exception:  # noqa: BLE001
        lbl_svg = "SVG Preview"

    title_part = f" · {title}" if title else ""
    frags: list[tuple[str, str]] = [
        ("class:accent bold", f"{indent}✦ {lbl_svg}{title_part} ({w}×{h})\n"),
        ("class:border", f"{indent}┌{'─' * cols}┐\n"),
    ]
    for row_pair in range(0, sub_h, 2):
        frags.append(("class:border", f"{indent}│"))
        y_top = row_pair
        y_bot = row_pair + 1
        # Coalesce adjacent cells sharing identical fg/bg colors to minimize FormattedText tuple count
        run_style = ""
        run_len = 0
        for x in range(cols):
            ti = (y_top * cols + x) * 4
            bi = (y_bot * cols + x) * 4
            st = f"fg:#{grid[ti]:02x}{grid[ti+1]:02x}{grid[ti+2]:02x} bg:#{grid[bi]:02x}{grid[bi+1]:02x}{grid[bi+2]:02x}"
            if st == run_style:
                run_len += 1
            else:
                if run_len > 0:
                    frags.append((run_style, "▀" * run_len))
                run_style = st
                run_len = 1
        if run_len > 0:
            frags.append((run_style, "▀" * run_len))
        frags.append(("class:border", "│\n"))
    frags.append(("class:border", f"{indent}└{'─' * cols}┘\n"))
    if texts:
        cap = " · ".join(texts[:6])
        if len(cap) > cols + 4:
            cap = cap[: cols + 1] + "..."
        frags.append(("class:muted", f"{indent}Aa: {cap}\n"))
    frags.append(("class:muted", f"{indent}PNG: {info['png_path']}  |  SVG: {info['svg_path']}\n"))
    return frags


def render_svgs_for_return(text: str) -> list[dict[str, Any]]:
    """Extract, sanitize, rasterize, and persist all SVGs in `text` for MCP / JSON return payloads."""
    if not text or get_svg_render_mode() == "off":
        return []
    blocks = extract_svg_blocks(text)
    if not blocks:
        return []
    rendered: list[dict[str, Any]] = []
    for blk in blocks[:8]:
        try:
            info = rasterize_and_persist_svg(blk)
            rendered.append(
                {
                    "index": info["index"],
                    "title": info["title"],
                    "width": info["width"],
                    "height": info["height"],
                    "svg_path": info["svg_path"],
                    "png_path": info["png_path"],
                    "mime_type": "image/png",
                    "png_base64": base64.b64encode(info["png_bytes"]).decode("ascii"),
                }
            )
        except Exception:  # noqa: BLE001
            continue
    return rendered
