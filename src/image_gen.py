#!/usr/bin/env python3
"""Generated-image extraction, authenticated download, dimension sniffing & persistence for agx.

Schema grounded in Gemini Web's live BG3 frontend AST definitions:
- `assistant_boq_bard_application_ast_ImageGenerationOutput` -> `generatedImageContent[]`
  (`assistant_lamda_GeneratedImageContent`: `imageId`, `image.imageBytes`,
   `image.fileAttachment.{referenceId,name,mimeType,fileType,inlineBytes,servingUrl,
   servingUrls.{downloadUrl,previewUrl,thumbnailUrl}}`)
- `assistant_boq_bard_application_ast_ImageFile` -> `renderableFile.fileAttachment`
- `assistant_boq_bard_application_ast_Image` -> `imageUseCase`, `imageContents[]`
  (only treated as generated when `imageUseCase` marks generation or URL is a
   Google-hosted generated/FIFE asset, avoiding unrelated web search thumbnails)
- Placeholder links `https://googleusercontent.com/image_generation_content/<digits>`
  are recognized as placeholders, never attempted as direct binary downloads.
"""

from __future__ import annotations

import base64
import hashlib
import os
import re
import struct
import subprocess
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any

MAX_GENERATED_IMAGE_BYTES = 25 * 1024 * 1024
DEFAULT_MAX_MCP_IMAGE_BYTES = 8 * 1024 * 1024
_O_BINARY = getattr(os, "O_BINARY", 0)

# Placeholder links emitted in prose/AST by Gemini Web (not directly downloadable binaries).
PLACEHOLDER_URL_RE = re.compile(
    r"^https?://googleusercontent\.com/(?:image_generation_content|image_content)/[\d_]+/?$",
    re.IGNORECASE,
)

_CORE_IMAGE_COOKIES = frozenset({
    "SID",
    "HSID",
    "SSID",
    "APISID",
    "SAPISID",
    "__Secure-1PSID",
    "__Secure-3PSID",
    "__Secure-1PAPISID",
    "__Secure-3PAPISID",
    "__Secure-1PSIDTS",
    "__Secure-3PSIDTS",
    "__Secure-1PSIDCC",
    "__Secure-3PSIDCC",
    "SIDCC",
})

# Canonical Google image/FIFE CDN allowlist derived from Gemini Web's BG3 frontend.
_ALLOWED_GOOGLE_IMAGE_HOST_RE = re.compile(
    r"^(?:"
    r"(?:lh[3-6](?:-tt|-d[a-gyz]|-testonly(?:-rollout)?)?)\.(?:ggpht|googleusercontent|google|sandbox\.google)\.com"
    r"|lh7-(?:eu|us|qw|rt|xx|ty)\.(?:googleusercontent|google)\.com"
    r"|(?:[a-z0-9-]+\.)?fife\.usercontent\.google\.com"
    r"|contribution\.usercontent\.google\.com"
    r"|ccp-lh\.googleusercontent\.com"
    r"|(?:(?:cp|ci|gp)[3-6]|ap[1-2])\.(?:ggpht|googleusercontent)\.com"
    r"|gz[0-1]\.googleusercontent\.com"
    r"|lh3-gm\.google\.com"
    r"|drive\.google\.com"
    r"|gemini\.google\.com"
    r"|[a-z0-9-]+\.googleusercontent\.com"
    r")$",
    re.IGNORECASE,
)

# Markdown image regex for fallback scanning of direct Google FIFE image links.
_MD_IMAGE_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<url>https://[^\s)\"'>]+)\)")

_MIME_EXT: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/avif": ".avif",
    "image/heic": ".heic",
    "image/heif": ".heif",
    "image/tiff": ".tiff",
}

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")
_URL_PRIORITY_FIELDS: tuple[tuple[str, str], ...] = (
    ("downloadUrl", "download_url"),
    ("download_url", "download_url"),
    ("servingUrl", "serving_url"),
    ("serving_url", "serving_url"),
    ("previewUrl", "preview_url"),
    ("preview_url", "preview_url"),
    ("fifeUrl", "fife_url"),
    ("fullSizeUrl", "full_size_url"),
    ("url", "url"),
    ("uri", "uri"),
    ("thumbnailUrl", "thumbnail_url"),
    ("thumbnail_url", "thumbnail_url"),
)


def _slim_google_image_cookie(cookie_str: str) -> str:
    """Keep only core cross-subdomain Google session cookies for FIFE/gg-dl downloads.

    Verified live against Nano Banana 3: replaying origin-bound `gemini.google.com`
    cookies (`OSID`, `__Secure-OSID`) on the 3-hop `gg-dl ->
    work.fife.usercontent.google.com -> lh3.googleusercontent.com/rd-gg-dl/` chain
    triggers HTTP 403 Forbidden. Keeping only core `.google.com` session cookies
    returns HTTP 200 with the verified raster image bytes.
    """
    if not cookie_str:
        return ""
    kept: list[str] = []
    for part in str(cookie_str).split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        kn = k.strip()
        if kn in _CORE_IMAGE_COOKIES:
            kept.append(f"{kn}={v.strip()}")
    return "; ".join(kept) if kept else str(cookie_str).strip()


def _prefer_fullres_google_image_url(url: str, *, authuser: str = "") -> list[str]:
    """Return prioritized URL variants: `=s0` full-res + `authuser=N` for multi-login `gg-dl` URLs."""
    u = str(url or "").strip()
    if not u:
        return []
    parsed = urllib.parse.urlparse(u)
    host = (parsed.hostname or "").lower()
    au = str(authuser or "").strip()
    is_non_zero_au = bool(au and au.isdigit() and au != "0")

    def _with_authuser(target: str) -> str:
        if not is_non_zero_au:
            return target
        pt = urllib.parse.urlparse(target)
        q = urllib.parse.parse_qs(pt.query, keep_blank_values=True)
        if "authuser" in q:
            return target
        q["authuser"] = [au]
        return urllib.parse.urlunparse(pt._replace(query=urllib.parse.urlencode(q, doseq=True)))

    if "googleusercontent.com" in host and ("/gg-dl/" in parsed.path or "/rd-gg-dl/" in parsed.path):
        variants: list[str] = []
        if not re.search(r"=[a-zA-Z0-9-]+$", parsed.path):
            full_path = parsed.path + "=s0"
            full_u = urllib.parse.urlunparse(parsed._replace(path=full_path))
            variants.append(_with_authuser(full_u))
            if is_non_zero_au:
                variants.append(full_u)
        variants.append(_with_authuser(u))
        if u not in variants:
            variants.append(u)
        return variants
    if is_non_zero_au and "googleusercontent.com" in host:
        au_u = _with_authuser(u)
        return [au_u, u] if au_u != u else [u]
    return [u]


def is_placeholder_url(url: str) -> bool:
    """Return True if *url* is a Gemini Web synthetic placeholder link."""
    return bool(PLACEHOLDER_URL_RE.match(str(url or "").strip()))


def is_allowed_google_image_url(url: str) -> bool:
    """Allow only HTTPS URLs on Google-owned image/content hosts (excluding placeholders)."""
    s = str(url or "").strip()
    if not s or is_placeholder_url(s):
        return False
    parsed = urllib.parse.urlparse(s)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return False
    if parsed.username or parsed.password:
        return False
    host = parsed.hostname.lower().rstrip(".")
    if not _ALLOWED_GOOGLE_IMAGE_HOST_RE.match(host):
        return False
    if host == "drive.google.com":
        if not parsed.path.startswith(("/drive-usercontent", "/drive-viewer", "/uc")):
            return False
    return True


def _clean_url(val: Any) -> str:
    return val.strip() if isinstance(val, str) and val.strip() else ""


def _decode_inline_bytes(val: Any) -> bytes:
    """Decode base64/data-URI/raw-bytes image payloads safely."""
    if isinstance(val, (bytes, bytearray)):
        return bytes(val)
    if not isinstance(val, str):
        return b""
    s = val.strip()
    if not s:
        return b""
    if s.startswith("data:"):
        comma = s.find(",")
        if comma < 0:
            return b""
        meta = s[:comma].lower()
        payload = s[comma + 1 :]
        if ";base64" not in meta:
            return b""
        s = payload
    compact = re.sub(r"\s+", "", s)
    if len(compact) < 16 or len(compact) > int(MAX_GENERATED_IMAGE_BYTES * 1.4):
        return b""
    # Pad standard/urlsafe base64 if unpadded
    compact = compact.replace("-", "+").replace("_", "/")
    pad = (-len(compact)) % 4
    if pad:
        compact += "=" * pad
    try:
        raw = base64.b64decode(compact, validate=True)
    except Exception:  # noqa: BLE001
        return b""
    return raw if len(raw) <= MAX_GENERATED_IMAGE_BYTES else b""


def _sniff_image_mime(data: bytes, fallback: str = "") -> str:
    """Identify raster image MIME type via magic bytes (zero external deps)."""
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if len(data) >= 6 and data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if len(data) >= 2 and data[:2] == b"BM":
        return "image/bmp"
    if len(data) >= 4 and data[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in (b"avif", b"avis"):
            return "image/avif"
        if brand in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1"):
            return "image/heic"
    # Fallback ONLY if payload does not look like HTML/JSON error text
    head = data[:64].lstrip().lower()
    if head.startswith((b"<!doctype", b"<html", b"{", b"[", b"<xml", b"<?xml")):
        return ""
    fb = str(fallback or "").split(";", 1)[0].strip().lower()
    if fb == "image/jpg":
        fb = "image/jpeg"
    return fb if fb in _MIME_EXT else ""


def read_image_dimensions(data: bytes, mime_type: str = "") -> tuple[int, int]:
    """Best-effort pure-stdlib image width/height parser for PNG, GIF, JPEG, WEBP."""
    try:
        mime = mime_type or _sniff_image_mime(data)
        if mime == "image/png" and len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
            return int(w), int(h)
        if mime == "image/gif" and len(data) >= 10:
            w, h = struct.unpack("<HH", data[6:10])
            return int(w), int(h)
        if mime == "image/webp" and len(data) >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            chunk = data[12:16]
            if chunk == b"VP8X" and len(data) >= 30:
                w = 1 + int.from_bytes(data[24:27], "little")
                h = 1 + int.from_bytes(data[27:30], "little")
                return w, h
            if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
                bits = int.from_bytes(data[21:25], "little")
                return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
            if chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
                w, h = struct.unpack("<HH", data[26:30])
                return w & 0x3FFF, h & 0x3FFF
        if mime == "image/jpeg" and len(data) >= 4 and data[:2] == b"\xff\xd8":
            i = 2
            n = len(data)
            while i < n:
                if data[i] != 0xFF:
                    i += 1
                    continue
                while i < n and data[i] == 0xFF:
                    i += 1
                if i >= n:
                    break
                marker = data[i]
                i += 1
                if marker in (0xD8, 0xD9) or (0xD0 <= marker <= 0xD7):
                    continue
                if i + 2 > n:
                    break
                seg_len = struct.unpack(">H", data[i : i + 2])[0]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    if i + 7 <= n:
                        h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                        return int(w), int(h)
                    break
                i += seg_len
    except Exception:  # noqa: BLE001
        pass
    return 0, 0


def _collect_urls_from_dict(obj: dict[str, Any], *, out_candidates: list[tuple[str, str]], out_placeholders: list[str]) -> None:
    """Collect prioritized downloadable URLs and placeholder URLs from a dict."""
    for field, label in _URL_PRIORITY_FIELDS:
        raw_u = _clean_url(obj.get(field))
        if not raw_u:
            continue
        if is_placeholder_url(raw_u):
            if raw_u not in out_placeholders:
                out_placeholders.append(raw_u)
        elif raw_u.startswith("https://") or raw_u.startswith("http://"):
            pair = (raw_u, label)
            if pair not in out_candidates:
                out_candidates.append(pair)
    serving_urls = obj.get("servingUrls")
    if isinstance(serving_urls, dict):
        for field, label in (
            ("downloadUrl", "download_url"),
            ("previewUrl", "preview_url"),
            ("thumbnailUrl", "thumbnail_url"),
        ):
            raw_u = _clean_url(serving_urls.get(field))
            if not raw_u:
                continue
            if is_placeholder_url(raw_u):
                if raw_u not in out_placeholders:
                    out_placeholders.append(raw_u)
            else:
                pair = (raw_u, label)
                if pair not in out_candidates:
                    out_candidates.append(pair)


def _candidate_from_generated_item(item: dict[str, Any], *, kind: str) -> dict[str, Any] | None:
    """Convert one `assistant_lamda_GeneratedImageContent` or `FileAttachment` dict into a candidate."""
    if not isinstance(item, dict):
        return None
    image_id = _clean_url(item.get("imageId") or item.get("id"))
    img_obj = item.get("image") if isinstance(item.get("image"), dict) else {}
    fa = (
        img_obj.get("fileAttachment")
        if isinstance(img_obj.get("fileAttachment"), dict)
        else (
            img_obj.get("downloadFileAttachment")
            if isinstance(img_obj.get("downloadFileAttachment"), dict)
            else (item.get("fileAttachment") if isinstance(item.get("fileAttachment"), dict) else {})
        )
    )
    dl_fa = img_obj.get("downloadFileAttachment") if isinstance(img_obj.get("downloadFileAttachment"), dict) else {}
    if not img_obj and not fa and (
        item.get("servingUrl")
        or item.get("servingUrls")
        or item.get("imageBytes")
        or item.get("inlineBytes")
        or item.get("url")
    ):
        fa = item

    ref_id = _clean_url(fa.get("referenceId") or item.get("referenceId"))
    mime_hint = _clean_url(fa.get("mimeType") or img_obj.get("mimeType") or item.get("mimeType")).lower()
    alt = _clean_url(
        item.get("altText")
        or item.get("alt")
        or img_obj.get("altText")
        or img_obj.get("alt")
        or item.get("caption")
        or fa.get("name")
        or item.get("title")
    )
    name = _clean_url(fa.get("name") or item.get("name"))

    # Inline binary payload check (imageBytes takes priority over inlineBytes)
    inline_b64 = ""
    inline_mime = ""
    inline_sha = ""
    for source_dict, key in (
        (img_obj, "imageBytes"),
        (item, "imageBytes"),
        (fa, "inlineBytes"),
        (item, "inlineBytes"),
    ):
        val = source_dict.get(key)
        if not val:
            continue
        raw = _decode_inline_bytes(val)
        if raw:
            sniffed = _sniff_image_mime(raw, fallback=mime_hint)
            if sniffed:
                inline_b64 = base64.b64encode(raw).decode("ascii")
                inline_mime = sniffed
                inline_sha = hashlib.sha256(raw).hexdigest()
                break

    url_candidates: list[tuple[str, str]] = []
    placeholders: list[str] = []
    for sub in (dl_fa, fa, img_obj, item):
        if isinstance(sub, dict) and sub:
            _collect_urls_from_dict(sub, out_candidates=url_candidates, out_placeholders=placeholders)

    # Filter out non-image FileAttachments (e.g. PDFs/CSVs) when mimeType is explicitly non-image
    if mime_hint and not mime_hint.startswith("image/") and mime_hint not in ("application/octet-stream", "unknown_mime_type"):
        if not inline_mime:
            return None

    if not inline_b64 and not url_candidates and not placeholders:
        return None

    return {
        "kind": kind,
        "image_id": image_id,
        "reference_id": ref_id,
        "name": name,
        "alt": alt,
        "mime_type": inline_mime or mime_hint,
        "inline_base64": inline_b64,
        "inline_sha256": inline_sha,
        "url_candidates": [{"url": u, "source": src} for u, src in url_candidates],
        "placeholder_urls": placeholders,
    }


def _dedupe_key(entry: dict[str, Any]) -> str:
    """Stable deduplication key for merging streaming frame snapshots."""
    if entry.get("image_id"):
        return f"id:{entry['image_id']}"
    if entry.get("reference_id"):
        return f"ref:{entry['reference_id']}"
    if entry.get("inline_sha256") or entry.get("sha256"):
        return f"sha:{entry.get('inline_sha256') or entry.get('sha256')}"
    cands = entry.get("url_candidates") or []
    if cands:
        return f"url:{cands[0].get('url', '')}"
    if entry.get("source_url"):
        return f"url:{entry['source_url']}"
    if entry.get("placeholder_urls"):
        return f"ph:{entry['placeholder_urls'][0]}"
    return ""


def _merge_candidate(existing: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    """Merge an updated candidate from a later stream frame, keeping richest metadata."""
    merged = dict(existing)
    for k in ("image_id", "reference_id", "name", "alt", "mime_type", "kind"):
        if not merged.get(k) and incoming.get(k):
            merged[k] = incoming[k]
    if incoming.get("inline_base64") and not merged.get("inline_base64"):
        merged["inline_base64"] = incoming["inline_base64"]
        merged["inline_sha256"] = incoming.get("inline_sha256", "")
        if incoming.get("mime_type"):
            merged["mime_type"] = incoming["mime_type"]
    # Merge URL candidates preserving priority order
    seen_urls = {c.get("url") for c in (merged.get("url_candidates") or []) if isinstance(c, dict)}
    out_cands = list(merged.get("url_candidates") or [])
    for c in incoming.get("url_candidates") or []:
        if isinstance(c, dict) and c.get("url") and c["url"] not in seen_urls:
            seen_urls.add(c["url"])
            out_cands.append(c)
    merged["url_candidates"] = out_cands

    seen_ph = set(merged.get("placeholder_urls") or [])
    out_ph = list(merged.get("placeholder_urls") or [])
    for ph in incoming.get("placeholder_urls") or []:
        if ph and ph not in seen_ph:
            seen_ph.add(ph)
            out_ph.append(ph)
    merged["placeholder_urls"] = out_ph

    # Preserve materialized fields if already downloaded
    for k in ("path", "bytes", "sha256", "width", "height", "source", "source_url", "error"):
        if not merged.get(k) and incoming.get(k):
            merged[k] = incoming[k]
    return merged


def merge_image_entries(base: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Order-preserving merge & deduplication of generated image records."""
    out: list[dict[str, Any]] = []
    index_by_key: dict[str, int] = {}
    for src in (base, incoming):
        for item in src or []:
            if not isinstance(item, dict):
                continue
            key = _dedupe_key(item)
            if key and key in index_by_key:
                idx = index_by_key[key]
                out[idx] = _merge_candidate(out[idx], item)
            else:
                if key:
                    index_by_key[key] = len(out)
                out.append(dict(item))
    return out


def _walk_ast_for_images(node: Any, out: list[dict[str, Any]]) -> None:
    """Recursively traverse BG3 AST nodes to extract generated images."""
    if isinstance(node, list):
        for item in node:
            _walk_ast_for_images(item, out)
        return
    if not isinstance(node, dict):
        return

    tn = str(node.get("__typename") or "")
    if tn == "assistant_boq_bard_application_ast_ImageGenerationOutput" or "generatedImageContent" in node:
        gen_list = node.get("generatedImageContent")
        if isinstance(gen_list, list):
            for it in gen_list:
                cand = _candidate_from_generated_item(it, kind="image_generation_output")
                if cand:
                    out.append(cand)
    if tn == "assistant_boq_bard_application_ast_ImageFile":
        rf = node.get("renderableFile")
        if isinstance(rf, dict) and isinstance(rf.get("fileAttachment"), dict):
            cand = _candidate_from_generated_item(rf["fileAttachment"], kind="image_file")
            if cand:
                out.append(cand)
    if tn == "assistant_boq_bard_application_ast_Image" or (
        "imageContents" in node and isinstance(node.get("imageContents"), list)
    ):
        use_case = str(node.get("imageUseCase") or "").upper()
        is_gen_use_case = ("GENERAT" in use_case) or ("CREATE" in use_case) or ("EDIT" in use_case)
        img_contents = node.get("imageContents")
        if isinstance(img_contents, list):
            for it in img_contents:
                if not isinstance(it, dict):
                    continue
                cand = _candidate_from_generated_item(it, kind="image_content")
                if not cand:
                    continue
                # Accept if explicitly marked as generation, or if it has inline bytes / allowed Google image URL
                has_google_url = any(
                    is_allowed_google_image_url(str(c.get("url") or ""))
                    for c in (cand.get("url_candidates") or [])
                )
                if is_gen_use_case or cand.get("inline_base64") or has_google_url:
                    out.append(cand)

    # Generic nested containers (Carousel, Grid, Layout, etc.)
    for k, v in node.items():
        if k in ("generatedImageContent", "imageContents", "imageBytes", "inlineBytes"):
            continue
        if isinstance(v, (dict, list)):
            _walk_ast_for_images(v, out)


def extract_generated_images_from_markdown(text: str) -> list[dict[str, Any]]:
    """Fallback scan for direct HTTPS Google FIFE image links inside Markdown text."""
    if not text or "![" not in text:
        return []
    out: list[dict[str, Any]] = []
    for m in _MD_IMAGE_RE.finditer(text):
        url = m.group("url").strip()
        if not is_allowed_google_image_url(url):
            continue
        out.append({
            "kind": "markdown_image",
            "image_id": "",
            "reference_id": "",
            "name": "",
            "alt": m.group("alt").strip(),
            "mime_type": "",
            "inline_base64": "",
            "inline_sha256": "",
            "url_candidates": [{"url": url, "source": "markdown_url"}],
            "placeholder_urls": [],
        })
    return out


def extract_generated_images_from_response(resp: dict[str, Any], chosen: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Extract deduplicated generated image candidates from one GraphQL response snapshot."""
    collected: list[dict[str, Any]] = []
    if isinstance(resp, dict):
        spr = resp.get("selectedParsedResponse")
        if isinstance(spr, dict):
            _walk_ast_for_images(spr.get("constrainedChildren"), collected)
        # Fallback: inspect non-AST top-level fields if Gemini surfaces generated images on resp/chosen
        for container in (chosen, resp):
            if not isinstance(container, dict):
                continue
            for key in ("generatedImages", "generatedImageContent", "generatedMedia"):
                val = container.get(key)
                if isinstance(val, list):
                    for it in val:
                        cand = _candidate_from_generated_item(it, kind="model_response_media")
                        if cand:
                            collected.append(cand)
            att = container.get("attachments")
            if isinstance(att, dict):
                for key in ("generatedImages", "generatedImageContent", "imageAttachments"):
                    val = att.get(key)
                    if isinstance(val, list):
                        for it in val:
                            cand = _candidate_from_generated_item(it, kind="attachment_media")
                            if cand:
                                collected.append(cand)
    return merge_image_entries([], collected)


def _curl_cfg_escape(val: str) -> str:
    return str(val).replace("\\", "\\\\").replace('"', '\\"').replace("\r", "").replace("\n", "")


def _split_headers(hdr_txt: str) -> tuple[str, dict[str, str]]:
    """Extract HTTP status code and lowercase headers from the final response block."""
    blocks = [b for b in re.split(r"\r?\n\r?\n", hdr_txt.strip()) if b.strip()]
    if not blocks:
        return "", {}
    last = blocks[-1]
    lines = last.splitlines()
    status = ""
    if lines:
        m = re.match(r"^HTTP/\S+\s+(\d{3})\b", lines[0])
        if m:
            status = m.group(1)
    hdrs: dict[str, str] = {}
    for line in lines[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            hdrs[k.strip().lower()] = v.strip()
    return status, hdrs


def download_google_image_bytes(
    url: str,
    *,
    cookie_str: str = "",
    mime_hint: str = "",
    timeout: int = 30,
) -> tuple[bytes, str]:
    """Download an allowlisted Google image URL using curl, validating redirects & magic bytes."""
    import agx_cli as ga

    cur_url = str(url or "").strip()
    proxy_url = ga._get_configured_proxy()
    ua = ga._get_effective_user_agent()
    origin = ga._get_origin()
    conn_to = min(ga._get_effective_connect_timeout(), max(1, int(timeout)))
    eff_cookie = _slim_google_image_cookie(cookie_str)

    for _ in range(6):
        if not is_allowed_google_image_url(cur_url):
            raise ValueError(f"Blocked non-allowlisted image URL: {cur_url[:120]}")
        parsed = urllib.parse.urlparse(cur_url)
        host = parsed.hostname or ""
        port = parsed.port or 443

        with tempfile.TemporaryDirectory(prefix="agx_genimg_") as tmpdir:
            try:
                os.chmod(tmpdir, 0o700)
            except OSError:
                pass
            tdir = Path(tmpdir)
            hdr_path = tdir / "headers.txt"
            out_path = tdir / "body.bin"
            cfg_path = tdir / "req.cfg"
            cfg_lines = [
                f'url = "{_curl_cfg_escape(cur_url)}"',
                f'user-agent = "{_curl_cfg_escape(ua)}"',
                'proto = "=https"',
                f'header = "Referer: {_curl_cfg_escape(origin)}/"',
                'header = "Accept: image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8,*/*;q=0.5"',
                f"connect-timeout = {conn_to}",
                f"max-time = {int(timeout)}",
                f"max-filesize = {MAX_GENERATED_IMAGE_BYTES}",
                f'dump-header = "{_curl_cfg_escape(str(hdr_path))}"',
                f'output = "{_curl_cfg_escape(str(out_path))}"',
                'write-out = "\\n__HTTP_STATUS__:%{http_code}"',
            ]
            if eff_cookie:
                cfg_lines.append(f'header = "Cookie: {_curl_cfg_escape(eff_cookie)}"')
            if proxy_url:
                cfg_lines.append(f'proxy = "{_curl_cfg_escape(proxy_url)}"')
            else:
                pinned_ip = ga._resolve_public_https_ip(host, port)
                resolve_entry = f"{host}:{port}:[{pinned_ip}]" if ":" in pinned_ip else f"{host}:{port}:{pinned_ip}"
                cfg_lines.append(f'resolve = "{_curl_cfg_escape(resolve_entry)}"')

            fd = os.open(str(cfg_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write("\n".join(cfg_lines) + "\n")

            proc = subprocess.run(
                ["curl", "-sS", "-K", str(cfg_path)],
                capture_output=True,
                timeout=timeout + 10,
            )
            if proc.returncode != 0:
                err = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
                raise ValueError(f"curl download failed: {err}")
            hdr_txt = hdr_path.read_text(encoding="utf-8", errors="replace") if hdr_path.exists() else ""
            status, hdrs = _split_headers(hdr_txt)
            if not status:
                stdout_txt = proc.stdout.decode("utf-8", errors="replace")
                status = stdout_txt.rpartition("__HTTP_STATUS__:")[2].strip() if "__HTTP_STATUS__" in stdout_txt else ""

            if status in ("301", "302", "303", "307", "308"):
                loc = hdrs.get("location", "").strip()
                if not loc:
                    raise ValueError(f"Redirect {status} without Location header.")
                next_url = urllib.parse.urljoin(cur_url, loc)
                if not is_allowed_google_image_url(next_url):
                    raise ValueError(f"Redirect target not allowlisted: {next_url[:120]}")
                cur_url = next_url
                continue

            if status != "200":
                raise ValueError(f"Image download returned HTTP {status or 'unknown'}.")

            raw = out_path.read_bytes() if out_path.exists() else b""
            if not raw or len(raw) > MAX_GENERATED_IMAGE_BYTES:
                raise ValueError("Downloaded image is empty or exceeds size limit.")
            ct = hdrs.get("content-type", "") or mime_hint
            norm_mime = _sniff_image_mime(raw, fallback=ct)
            if not norm_mime:
                raise ValueError(f"Response is not a valid raster image (Content-Type: {ct or 'unknown'}).")
            return raw, norm_mime
    raise ValueError("Too many redirects while downloading generated image.")


def default_output_dir() -> Path:
    """Return `<AGX_HOME>/generated_images` (or `ga.BASE_DIR / generated_images`)."""
    env_home = os.environ.get("AGX_HOME", "").strip()
    if env_home:
        return Path(env_home).expanduser().resolve() / "generated_images"
    import agx_cli as ga

    return Path(ga.BASE_DIR) / "generated_images"


def _write_image_file(out_dir: Path, stem: str, ext: str, raw: bytes) -> Path:
    import agx_cli as ga

    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(out_dir, 0o700)
    except OSError:
        pass
    safe_stem = _SAFE_STEM_RE.sub("_", stem).strip("._-")[:80] or "image"
    dest = out_dir / f"{safe_stem}{ext}"
    fd = os.open(str(dest), os.O_WRONLY | os.O_CREAT | os.O_TRUNC | _O_BINARY, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(raw)
    try:
        os.chmod(dest, 0o600)
    except OSError:
        pass
    try:
        ga._tighten_win32_user_acl(dest)
    except Exception:  # noqa: BLE001
        pass
    return dest


def materialize_generated_images(
    images: list[dict[str, Any]],
    *,
    cookie_str: str = "",
    authuser: str = "",
    conversation_id: str = "",
    out_dir: Path | None = None,
    save_to_disk: bool = True,
    timeout: int = 30,
) -> list[dict[str, Any]]:
    """Decode inline bytes or download allowlisted URLs, saving verified raster images to disk.

    Returns clean metadata dicts without keeping large base64 blobs in memory/JSON.
    """
    if not images:
        return []
    target_dir = Path(out_dir).expanduser().resolve() if out_dir is not None else default_output_dir()
    prefix = _SAFE_STEM_RE.sub("_", conversation_id).strip("_")[:24] if conversation_id else time.strftime("%Y%m%d_%H%M%S")
    results: list[dict[str, Any]] = []

    for idx, entry in enumerate(images, 1):
        if not isinstance(entry, dict):
            continue
        # Already materialized in an earlier pass
        if entry.get("path") and Path(str(entry["path"])).is_file() and entry.get("bytes"):
            results.append({k: v for k, v in entry.items() if k != "inline_base64"})
            continue

        raw = b""
        mime = str(entry.get("mime_type") or "")
        source = ""
        source_url = ""
        last_err = ""

        # 1. Prefer inline bytes if already present in the GraphQL frame
        if entry.get("inline_base64"):
            decoded = _decode_inline_bytes(entry["inline_base64"])
            sniffed = _sniff_image_mime(decoded, fallback=mime)
            if decoded and sniffed:
                raw, mime, source = decoded, sniffed, "inline_bytes"

        # 2. Otherwise try prioritized allowlisted URLs with authenticated cookie
        if not raw:
            for cand in entry.get("url_candidates") or []:
                if not isinstance(cand, dict):
                    continue
                u = str(cand.get("url") or "").strip()
                src_lbl = str(cand.get("source") or "url")
                if not u or not is_allowed_google_image_url(u):
                    continue
                for try_url in _prefer_fullres_google_image_url(u, authuser=authuser):
                    try:
                        raw, mime = download_google_image_bytes(
                            try_url,
                            cookie_str=cookie_str,
                            mime_hint=mime,
                            timeout=timeout,
                        )
                        source = src_lbl
                        source_url = try_url
                        break
                    except Exception as exc:  # noqa: BLE001
                        last_err = f"{type(exc).__name__}: {exc}"
                if raw:
                    break

        meta: dict[str, Any] = {
            "index": idx,
            "kind": str(entry.get("kind") or ""),
            "image_id": str(entry.get("image_id") or ""),
            "reference_id": str(entry.get("reference_id") or ""),
            "alt": str(entry.get("alt") or ""),
            "name": str(entry.get("name") or ""),
            "placeholder_urls": list(entry.get("placeholder_urls") or []),
        }
        if raw and mime:
            sha = hashlib.sha256(raw).hexdigest()
            w, h = read_image_dimensions(raw, mime)
            ext = _MIME_EXT.get(mime, ".png")
            meta.update({
                "mime_type": mime,
                "bytes": len(raw),
                "sha256": sha,
                "width": w,
                "height": h,
                "source": source,
            })
            if source_url:
                meta["source_url"] = source_url
            if save_to_disk:
                stem = f"gen_{prefix}_{idx}_{sha[:8]}"
                saved_path = _write_image_file(target_dir, stem, ext, raw)
                meta["path"] = str(saved_path)
        else:
            if not last_err and entry.get("placeholder_urls"):
                last_err = "Placeholder URL only; no downloadable image payload in response frame."
            elif not last_err:
                last_err = "No downloadable image URL or inline bytes found."
            meta["error"] = last_err
            if mime:
                meta["mime_type"] = mime
        results.append(meta)
    return results


def load_mcp_image_blocks(
    generated_images: list[dict[str, Any]],
    *,
    max_bytes: int = DEFAULT_MAX_MCP_IMAGE_BYTES,
) -> list[dict[str, str]]:
    """Load saved generated images as MCP `{"type": "image", ...}` content blocks."""
    blocks: list[dict[str, str]] = []
    for item in generated_images or []:
        if not isinstance(item, dict):
            continue
        path_s = str(item.get("path") or "").strip()
        mime = str(item.get("mime_type") or "").strip().lower()
        if not path_s or not mime.startswith("image/"):
            continue
        p = Path(path_s)
        if not p.is_file():
            continue
        try:
            size = p.stat().st_size
            if size <= 0 or size > max_bytes:
                continue
            raw = p.read_bytes()
            blocks.append({
                "type": "image",
                "data": base64.b64encode(raw).decode("ascii"),
                "mimeType": mime,
            })
        except OSError:
            continue
    return blocks
