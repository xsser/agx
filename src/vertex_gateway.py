#!/usr/bin/env python3
"""Gemini Agent 的 Vertex AI 兼容 HTTP 网关、API Key 管理与协议转换器。

依赖要求：仅使用 Python 3 标准库并复用 `agx_cli.py` 的 BG3 流式核心。
"""

from __future__ import annotations

import argparse
import base64
import collections
import copy
import datetime
import hmac
import http.server
import json
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable

import account_pool as ap
import agx_cli as ga
import i18n
import model_bridge as mb

DEFAULT_GW_HOST = "127.0.0.1"
DEFAULT_GW_PORT = 18080
DEFAULT_GW_PROJECT = "agx-local"
DEFAULT_GW_LOCATION = "global"
DEFAULT_GW_API_VERSION = "v1beta1"
DEFAULT_GW_TIMEOUT = 600

_KEY_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

# 兼容标准 Vertex AI / Gemini 模型名的默认类别路由映射（若账号实时模型表已存在对应类别，会自动绑定其真实 modeId）
VERTEX_MODEL_ALIASES: dict[str, str] = {
    "gemini-4-carbon": "ultra",
    "gemini-4-neon": "pro",
    "gemini-4-hydrogen": "fast",
    "gemini-auto": "auto",
    "gemini-ultra": "ultra",
    "gemini-deep-think": "ultra",
    "gemini-pro": "pro",
    "gemini-2.5-pro": "pro",
    "gemini-2.5-pro-preview": "pro",
    "gemini-3-pro": "pro",
    "gemini-3-pro-preview": "pro",
    "gemini-flash": "fast",
    "gemini-2.5-flash": "fast",
    "gemini-2.5-flash-preview": "fast",
    "gemini-3-flash": "fast",
    "gemini-3-flash-preview": "fast",
    "gemini-2.5-flash-lite": "flash-lite",
    "gemini-flash-lite": "flash-lite",
    "gemini-flash-plus": "flash-plus",
    "gemini-thinking": "thinking",
}

_TEXT_MIME_TYPES = frozenset({
    "application/json",
    "application/xml",
    "application/javascript",
    "application/x-javascript",
    "application/yaml",
    "application/x-yaml",
    "application/csv",
})

_ROUTE_RE = re.compile(
    r"^"
    r"(?:/(?P<version>v1beta1|v1beta|v1))?"
    r"(?:/projects/(?P<project>[^/]+)/locations/(?P<location>[^/]+))?"
    r"(?:/(?:v1beta1|v1beta|v1))?"
    r"(?:/publishers/(?P<publisher_prefix>[^/]+))?"
    r"(?:/(?:v1beta1|v1beta|v1))?"
    r"(?:/publishers/(?P<publisher>[^/]+))?"
    r"/models(?:/(?P<model_and_action>.+))?$"
)


class VertexApiError(Exception):
    """标准 Google Cloud / Vertex AI 错误结构异常。"""

    def __init__(self, http_code: int, rpc_status: str, message: str) -> None:
        super().__init__(message)
        self.http_code = int(http_code)
        self.rpc_status = rpc_status
        self.message = message

    def to_payload(self) -> dict[str, Any]:
        return {
            "error": {
                "code": self.http_code,
                "message": self.message,
                "status": self.rpc_status,
            }
        }


def _gw_config_file() -> Path:
    return ga.BASE_DIR / "gateway_config.json"


def _gw_env_file() -> Path:
    return ga.BASE_DIR / "gateway.env"


def _gw_pid_file() -> Path:
    return ga.BASE_DIR / "gateway.pid"


def _gw_log_file() -> Path:
    return ga.BASE_DIR / "gateway.log"


def generate_vertex_api_key(style: str = "vertex") -> str:
    """生成高熵 Vertex AI 风格 API Key（vertex: AQ.xxx；aiza: AIzaSy...39位）。"""
    norm = (style or "vertex").strip().lower()
    if norm == "aiza":
        tail = "".join(secrets.choice(_KEY_ALPHABET) for _ in range(33))
        return f"AIzaSy{tail}"
    if norm == "vertex":
        return f"AQ.{secrets.token_urlsafe(36)}"
    raise ValueError(f"不支持的 Key 风格 '{style}'，可选: vertex / aiza")


def _new_key_record(name: str = "default", style: str = "vertex", custom_key: str = "") -> dict[str, Any]:
    raw_key = custom_key.strip() if custom_key.strip() else generate_vertex_api_key(style)
    return {
        "id": f"vk_{secrets.token_hex(4)}",
        "name": (name or "default").strip() or "default",
        "key": raw_key,
        "style": "custom" if custom_key.strip() else style,
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "enabled": True,
    }


def load_gateway_config() -> dict[str, Any]:
    """读取本地 Vertex 网关配置，不存在时返回空字典。"""
    cfg_path = _gw_config_file()
    if not cfg_path.exists():
        return {}
    try:
        loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def build_gateway_urls(cfg: dict[str, Any], actual_port: int | None = None) -> dict[str, str]:
    """根据网关配置构造完整的 Base URL 与 Vertex AI 各标准端点模板。"""
    bind_host = str(cfg.get("host") or DEFAULT_GW_HOST).strip() or DEFAULT_GW_HOST
    display_host = "127.0.0.1" if bind_host in ("0.0.0.0", "::", "") else bind_host
    port = int(actual_port if actual_port is not None else (cfg.get("port") or DEFAULT_GW_PORT))
    project = str(cfg.get("project") or DEFAULT_GW_PROJECT).strip() or DEFAULT_GW_PROJECT
    location = str(cfg.get("location") or DEFAULT_GW_LOCATION).strip() or DEFAULT_GW_LOCATION
    api_ver = str(cfg.get("api_version") or DEFAULT_GW_API_VERSION).strip() or DEFAULT_GW_API_VERSION

    base_url = f"http://{display_host}:{port}"
    vertex_project_base = f"{base_url}/v1/projects/{project}/locations/{location}"
    vertex_beta_project_base = f"{base_url}/v1beta1/projects/{project}/locations/{location}"
    vertex_express_base = f"{base_url}/{api_ver}/publishers/google"
    openai_base = f"{base_url}/v1"
    return {
        "bind_host": bind_host,
        "display_host": display_host,
        "port": str(port),
        "project": project,
        "location": location,
        "api_version": api_ver,
        "base_url": base_url,
        "openai_base_url": openai_base,
        "anthropic_base_url": base_url,
        "vertex_project_base": vertex_project_base,
        "vertex_beta_project_base": vertex_beta_project_base,
        "vertex_express_base": vertex_express_base,
        "generate_url_template": f"{vertex_project_base}/publishers/google/models/{{model}}:generateContent",
        "stream_url_template": f"{vertex_project_base}/publishers/google/models/{{model}}:streamGenerateContent?alt=sse",
        "express_generate_template": f"{vertex_express_base}/models/{{model}}:generateContent",
        "express_stream_template": f"{vertex_express_base}/models/{{model}}:streamGenerateContent?alt=sse",
        "models_url": f"{vertex_express_base}/models",
        "health_url": f"{base_url}/health",
    }


def get_primary_api_key(cfg: dict[str, Any]) -> str:
    """获取当前第一个已启用的网关 API Key。"""
    keys = cfg.get("keys")
    if isinstance(keys, list):
        for item in keys:
            if isinstance(item, dict) and item.get("enabled", True) and str(item.get("key") or "").strip():
                return str(item["key"]).strip()
    return ""


def save_gateway_env(cfg: dict[str, Any]) -> None:
    """写出 0600 权限的 gateway.env（避免设置 GOOGLE_CLOUD_PROJECT 抢占 google-genai API Key 认证）。"""
    urls = build_gateway_urls(cfg)
    primary_key = get_primary_api_key(cfg)
    lines = [
        "# 由 agx gateway 自动生成；source 后可直接零参数使用 google-genai / OpenAI / Anthropic SDK",
        'export GOOGLE_GENAI_USE_VERTEXAI="true"',
        f"export GOOGLE_API_KEY={ga.shlex.quote(primary_key)}",
        f"export GEMINI_API_KEY={ga.shlex.quote(primary_key)}",
        f"export GOOGLE_VERTEX_BASE_URL={ga.shlex.quote(urls['base_url'])}",
        f"export GOOGLE_GEMINI_BASE_URL={ga.shlex.quote(urls['base_url'])}",
        f"export GEMINI_VERTEX_API_KEY={ga.shlex.quote(primary_key)}",
        f"export GEMINI_VERTEX_BASE_URL={ga.shlex.quote(urls['base_url'])}",
        f"export GEMINI_VERTEX_PROJECT={ga.shlex.quote(urls['project'])}",
        f"export GEMINI_VERTEX_LOCATION={ga.shlex.quote(urls['location'])}",
        f"export GEMINI_VERTEX_ENDPOINT_BASE={ga.shlex.quote(urls['vertex_project_base'])}",
        f"export OPENAI_BASE_URL={ga.shlex.quote(urls['openai_base_url'])}",
        f"export OPENAI_API_KEY={ga.shlex.quote(primary_key)}",
        f"export ANTHROPIC_BASE_URL={ga.shlex.quote(urls['anthropic_base_url'])}",
        f"export ANTHROPIC_AUTH_TOKEN={ga.shlex.quote(primary_key)}",
    ]
    ga.write_secret_file(_gw_env_file(), "\n".join(lines) + "\n")


def save_gateway_config(cfg: dict[str, Any]) -> None:
    """以 0600 权限原子保存 gateway_config.json 并同步更新 gateway.env。"""
    ga.write_secret_file(
        _gw_config_file(),
        json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
    )
    save_gateway_env(cfg)


def ensure_gateway_config(
    *,
    host: str | None = None,
    port: int | None = None,
    project: str | None = None,
    location: str | None = None,
    api_version: str | None = None,
    default_model: str | None = None,
    default_effort: str | None = None,
    transport: str | None = None,
    feature_mode: str | None = None,
    key_style: str = "vertex",
    custom_key: str = "",
    force_new_key: bool = False,
) -> tuple[dict[str, Any], bool, str]:
    """初始化或更新本地 Vertex 网关配置；返回 (cfg, created_new_key, new_key_value)。"""
    cfg = load_gateway_config()
    changed = not cfg

    ucfg = ga._load_user_cfg()
    gw_ucfg = ucfg.get("gateway") if isinstance(ucfg.get("gateway"), dict) else {}
    def_host = str(gw_ucfg.get("host") or DEFAULT_GW_HOST).strip() or DEFAULT_GW_HOST
    def_port = int(gw_ucfg.get("port") or DEFAULT_GW_PORT) if isinstance(gw_ucfg.get("port"), int) else DEFAULT_GW_PORT
    def_proj = str(gw_ucfg.get("project") or DEFAULT_GW_PROJECT).strip() or DEFAULT_GW_PROJECT
    def_loc = str(gw_ucfg.get("location") or DEFAULT_GW_LOCATION).strip() or DEFAULT_GW_LOCATION

    if host is not None or "host" not in cfg:
        cfg["host"] = (host or cfg.get("host") or def_host).strip()
        changed = True
    if port is not None:
        port_i = int(port)
        if 1 <= port_i <= 65535:
            if cfg.get("port") != port_i:
                cfg["port"] = port_i
                changed = True
        elif port_i != 0:
            raise ValueError(f"无效端口号 '{port_i}'，必须为 1-65535（前台临时随机端口可传 0）")
    if "port" not in cfg or not isinstance(cfg.get("port"), int) or not (1 <= int(cfg["port"]) <= 65535):
        cfg["port"] = def_port
        changed = True
    if project is not None or "project" not in cfg:
        cfg["project"] = (project or cfg.get("project") or def_proj).strip()
        changed = True
    if location is not None or "location" not in cfg:
        cfg["location"] = (location or cfg.get("location") or def_loc).strip()
        changed = True
    if api_version is not None or "api_version" not in cfg:
        cfg["api_version"] = (api_version or cfg.get("api_version") or DEFAULT_GW_API_VERSION).strip()
        changed = True
    if default_model is not None or "default_model" not in cfg:
        cfg["default_model"] = str(default_model if default_model is not None else cfg.get("default_model", "")).strip()
        changed = True
    if default_effort is not None or "default_effort" not in cfg:
        cfg["default_effort"] = str(default_effort if default_effort is not None else cfg.get("default_effort", "")).strip()
        changed = True
    if transport is not None or "transport" not in cfg:
        cfg["transport"] = str(transport if transport is not None else cfg.get("transport", "")).strip()
        changed = True
    if feature_mode is not None or "feature_mode" not in cfg:
        cfg["feature_mode"] = str(feature_mode if feature_mode is not None else cfg.get("feature_mode", "")).strip()
        changed = True

    keys = cfg.get("keys")
    if not isinstance(keys, list):
        keys = []
        cfg["keys"] = keys

    created_new = False
    new_key_val = ""
    if force_new_key or custom_key.strip() or not get_primary_api_key(cfg):
        if force_new_key:
            for item in keys:
                if isinstance(item, dict):
                    item["enabled"] = False
        rec = _new_key_record(name="default", style=key_style, custom_key=custom_key)
        keys.insert(0, rec)
        created_new = True
        new_key_val = rec["key"]
        changed = True

    if changed or not _gw_config_file().exists() or not _gw_env_file().exists():
        cfg["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        save_gateway_config(cfg)

    return cfg, created_new, new_key_val


def create_api_key(name: str = "", style: str = "vertex", custom_key: str = "") -> tuple[dict[str, Any], dict[str, Any]]:
    """创建一个新的 Vertex AI 网关 API Key 并立即持久化。"""
    cfg, _, _ = ensure_gateway_config()
    rec = _new_key_record(name=name or f"key-{len(cfg.get('keys', [])) + 1}", style=style, custom_key=custom_key)
    cfg.setdefault("keys", []).append(rec)
    cfg["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_gateway_config(cfg)
    return cfg, rec


def rotate_api_key(style: str = "vertex", keep_old: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    """轮换主 API Key（默认禁用旧 Key，传 keep_old=True 可平滑过渡）。"""
    cfg, _, _ = ensure_gateway_config()
    if not keep_old:
        for item in cfg.get("keys", []):
            if isinstance(item, dict):
                item["enabled"] = False
    rec = _new_key_record(name="default", style=style)
    cfg.setdefault("keys", []).insert(0, rec)
    cfg["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save_gateway_config(cfg)
    return cfg, rec


def revoke_api_key(identifier: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """按 Key ID、名称或前缀（至少 6 字符）优先吊销仍处于启用状态的 API Key。"""
    cfg = load_gateway_config()
    target = (identifier or "").strip()
    if not target or not isinstance(cfg.get("keys"), list):
        return cfg, None

    items = [item for item in cfg["keys"] if isinstance(item, dict)]
    active_items = [item for item in items if item.get("enabled", True)]

    def _find_match(pool: list[dict[str, Any]]) -> dict[str, Any] | None:
        for item in pool:
            if item.get("id") == target:
                return item
        for item in pool:
            if item.get("name") == target:
                return item
        for item in pool:
            key_val = str(item.get("key") or "")
            if key_val and (key_val == target or (len(target) >= 6 and key_val.startswith(target))):
                return item
        return None

    matched = _find_match(active_items)
    if matched is not None:
        matched["enabled"] = False
        cfg["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        save_gateway_config(cfg)
    return cfg, matched


def verify_api_key(candidate: str, cfg: dict[str, Any]) -> bool:
    """常量时间比对客户端提交的 API Key 是否属于已启用密钥。"""
    cand = (candidate or "").strip()
    if not cand:
        return False
    keys = cfg.get("keys")
    if not isinstance(keys, list):
        return False
    matched = False
    for item in keys:
        if not isinstance(item, dict) or not item.get("enabled", True):
            continue
        secret = str(item.get("key") or "").strip()
        if secret and hmac.compare_digest(cand, secret):
            matched = True
    return matched


def _slugify_model_name(display_name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (display_name or "").strip().lower()).strip("-")
    if not cleaned:
        return ""
    if cleaned.startswith("gemini-"):
        return cleaned
    return f"gemini-{cleaned}"


def build_vertex_model_catalog(
    state: dict[str, Any],
    *,
    project: str = "",
    location: str = "",
    use_mldev_names: bool = False,
) -> list[dict[str, Any]]:
    """构造标准 Vertex AI / Gemini API 兼容的模型元数据列表。"""
    avail = state.get("available_models", [])
    if not isinstance(avail, list):
        avail = []

    entries: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()

    def _make_resource_name(slug: str) -> str:
        if use_mldev_names:
            return f"models/{slug}"
        if project and location:
            return f"projects/{project}/locations/{location}/publishers/google/models/{slug}"
        return f"publishers/google/models/{slug}"

    def _append_entry(slug: str, display: str, desc: str, mode_id: str = "", cat: str = "") -> None:
        if not slug or slug in seen_slugs:
            return
        seen_slugs.add(slug)
        entries.append({
            "name": _make_resource_name(slug),
            "baseModelId": slug,
            "versionId": "001",
            "version": "001",
            "displayName": display,
            "description": desc,
            "inputTokenLimit": 1048576,
            "outputTokenLimit": 65536,
            "supportedGenerationMethods": [
                "generateContent",
                "streamGenerateContent",
                "countTokens",
            ],
            "thinking": True,
            "labels": {
                "provider": "agx-gateway",
                **({"mode_id": mode_id} if mode_id else {}),
                **({"mode_category": cat.lower()} if cat else {}),
            },
        })

    for rec in avail:
        if not isinstance(rec, dict):
            continue
        disp = ga.model_display_name_from_record(rec)
        slug = _slugify_model_name(disp)
        mid = str(rec.get("id") or "").strip()
        cat = str(rec.get("mode_category") or "").strip()
        desc = str(rec.get("description") or disp or slug).strip()
        if slug:
            _append_entry(slug, disp or slug, desc, mode_id=mid, cat=cat)

    # 补充标准 Vertex AI 兼容别名（仅在账号未同步或确实拥有对应类别，或兼容通用 2.5 API 客户端时附带）
    owned_cats = {
        str(r.get("mode_category") or "").strip()
        for r in avail
        if isinstance(r, dict) and str(r.get("mode_category") or "").strip()
    }
    ucfg = ga._load_user_cfg()
    expose_presets = bool(((ucfg.get("gateway") or {}).get("expose_preset_aliases", True)))
    compat_specs = [
        ("gemini-4-carbon", "4 Carbon (Ultra)", "Maps to account Ultra / 4 Carbon tier", "MODE_CATEGORY_ULTRA"),
        ("gemini-4-neon", "4 Neon (Pro)", "Maps to account Pro / 4 Neon tier", "MODE_CATEGORY_PRO"),
        ("gemini-4-hydrogen", "4 Hydrogen (Fast)", "Maps to account Fast / 4 Hydrogen tier", "MODE_CATEGORY_FAST"),
        ("gemini-auto", "Auto", "Automatic model routing", "MODE_CATEGORY_AUTO"),
        ("gemini-2.5-pro", "Gemini 2.5 Pro (Compat -> Account Best/Pro)", "Vertex AI compatibility alias", "MODE_CATEGORY_PRO"),
        ("gemini-2.5-flash", "Gemini 2.5 Flash (Compat -> Account Fast)", "Vertex AI compatibility alias", "MODE_CATEGORY_FAST"),
        ("gemini-2.5-flash-lite", "Gemini 2.5 Flash Lite (Compat)", "Vertex AI compatibility alias", "MODE_CATEGORY_FLASH_LITE"),
    ]
    if expose_presets or not avail:
        for slug, disp, desc, cat in compat_specs:
            if not owned_cats or cat in owned_cats or slug.startswith("gemini-2.5-") or cat == "MODE_CATEGORY_AUTO":
                _append_entry(slug, disp, desc, cat=cat)

    return entries


def strip_model_resource_prefix(raw_model: str) -> str:
    """从 Vertex/MLDev 资源路径中提取裸模型标识（支持 projects/.../publishers/google/models/{m}）。"""
    m = urllib.parse.unquote((raw_model or "").strip()).strip("/")
    if "/models/" in m:
        m = m.rsplit("/models/", 1)[1]
    elif m.startswith("models/"):
        m = m[len("models/") :]
    return m.strip()


def resolve_vertex_model(
    raw_model: str,
    state: dict[str, Any],
    default_model: str = "",
) -> tuple[str, str, str]:
    """将 Vertex 请求中的模型名解析为 (bg3_model_arg, mode_id, canonical_model_version)。"""
    cleaned = strip_model_resource_prefix(raw_model)
    if not cleaned:
        cleaned = default_model or ga.get_effective_defaults(state)["model"]
    low = re.sub(r"[\s_]+", "-", cleaned.lower())

    # 1. 优先匹配账号实时 available_models 生成的 Vertex slug（保证精准命中账号真实 modeId）
    avail = state.get("available_models", [])
    if isinstance(avail, list):
        for rec in avail:
            if not isinstance(rec, dict):
                continue
            disp = ga.model_display_name_from_record(rec)
            slug = _slugify_model_name(disp)
            mid = str(rec.get("id") or "").strip()
            if low == slug or (mid and low == mid.lower()):
                cat_enum, _, resolved_id = ga.resolve_model_spec(mid or disp, "", state)
                return (mid or disp), resolved_id, (slug or cleaned)

    # 2. 尝试直接解析或去掉 gemini- 前缀解析（如 gemini-4-carbon -> 4-carbon / carbon）
    candidates = [cleaned]
    if low.startswith("gemini-"):
        candidates.append(low.removeprefix("gemini-"))
    if low in VERTEX_MODEL_ALIASES:
        candidates.append(VERTEX_MODEL_ALIASES[low])

    for cand in candidates:
        try:
            _, _, resolved_id = ga.resolve_model_spec(cand, "", state)
            canonical = low if low.startswith("gemini-") else _slugify_model_name(cleaned) or cleaned
            return cand, resolved_id, canonical
        except ValueError:
            continue

    catalog = build_vertex_model_catalog(state)
    avail_slugs = [item["baseModelId"] for item in catalog[:10]]
    raise VertexApiError(
        404,
        "NOT_FOUND",
        f"Model '{cleaned}' was not found. Available models: {', '.join(avail_slugs)}",
    )


def estimate_tokens(text: str) -> int:
    """确定性轻量 Token 估算器（CJK 字符按 1 token，英文/符号按 4 字符约 1 token）。"""
    if not text:
        return 0
    cjk_count = 0
    other_chars = 0
    for ch in text:
        cp = ord(ch)
        if (
            0x4E00 <= cp <= 0x9FFF
            or 0x3400 <= cp <= 0x4DBF
            or 0x3040 <= cp <= 0x30FF
            or 0xAC00 <= cp <= 0xD7AF
        ):
            cjk_count += 1
        elif not ch.isspace():
            other_chars += 1
    return max(1, cjk_count + (other_chars + 3) // 4)


def _extract_parts_text(
    parts: Any,
    *,
    skip_thoughts: bool = True,
    media_out: list[dict[str, Any]] | None = None,
) -> str:
    """提取 Vertex AI Content.parts 中的文本与图片媒体，兼容 text/* inlineData，显式拒绝非图片二进制媒体。"""
    if isinstance(parts, str):
        return parts
    if not isinstance(parts, list):
        return ""
    chunks: list[str] = []
    for part in parts:
        if isinstance(part, str):
            chunks.append(part)
            continue
        if not isinstance(part, dict):
            continue
        if skip_thoughts and part.get("thought") is True:
            continue
        if isinstance(part.get("text"), str):
            chunks.append(part["text"])
            continue
        inline = part.get("inlineData") or part.get("inline_data")
        if isinstance(inline, dict):
            mime = str(inline.get("mimeType") or inline.get("mime_type") or "").strip().lower()
            b64_data = str(inline.get("data") or "").strip()
            if mime.startswith("text/") or mime in _TEXT_MIME_TYPES:
                try:
                    decoded = base64.b64decode(b64_data).decode("utf-8", errors="replace")
                except Exception as exc:  # noqa: BLE001
                    raise VertexApiError(400, "INVALID_ARGUMENT", f"Invalid base64 in inlineData: {exc}") from exc
                chunks.append(f"[Attached {mime}]\n{decoded}")
                continue
            if mime.startswith("image/") or not mime:
                sink = media_out if media_out is not None else []
                idx = len(sink) + 1
                try:
                    media = ga.decode_base64_image(b64_data, mime_type=mime, filename=f"image_{idx}")
                except ValueError as exc:
                    raise VertexApiError(400, "INVALID_ARGUMENT", str(exc)) from exc
                sink.append(media)
                chunks.append(f"[Attached Image #{idx}: {media['filename']}]")
                continue
            raise VertexApiError(
                400,
                "INVALID_ARGUMENT",
                f"Unsupported binary inlineData mimeType '{mime or 'unknown'}': "
                "local BG3 gateway supports text parts, UTF-8 text/* inlineData, and image/* inlineData.",
            )
        file_data = part.get("fileData") or part.get("file_data")
        if isinstance(file_data, dict):
            file_uri = str(file_data.get("fileUri") or file_data.get("file_uri") or "").strip()
            mime = str(file_data.get("mimeType") or file_data.get("mime_type") or "").strip().lower()
            if file_uri.lower().startswith(("data:image/", "https://")) and (not mime or mime.startswith("image/")):
                sink = media_out if media_out is not None else []
                idx = len(sink) + 1
                try:
                    media = ga.resolve_image_source(file_uri, mime_type=mime, filename=f"image_{idx}")
                except ValueError as exc:
                    raise VertexApiError(400, "INVALID_ARGUMENT", str(exc)) from exc
                sink.append(media)
                chunks.append(f"[Attached Image #{idx}: {media['filename']}]")
                continue
            raise VertexApiError(
                400,
                "INVALID_ARGUMENT",
                "Only data:image/... or https:// image fileData URI references are supported by the local BG3 gateway.",
            )
        fn_call = part.get("functionCall") or part.get("function_call")
        if isinstance(fn_call, dict):
            sep = "\n" if chunks and not chunks[-1].endswith("\n") else ""
            chunks.append(f"{sep}[FunctionCall] {json.dumps(fn_call, ensure_ascii=False)}\n")
            continue
        fn_resp = part.get("functionResponse") or part.get("function_response")
        if isinstance(fn_resp, dict):
            sep = "\n" if chunks and not chunks[-1].endswith("\n") else ""
            chunks.append(f"{sep}[FunctionResponse] {json.dumps(fn_resp, ensure_ascii=False)}\n")
            continue
    return "".join(chunks)


def vertex_contents_to_prompt_and_media(
    body: dict[str, Any],
    *,
    tool_directive: str = "",
) -> tuple[str, list[dict[str, Any]]]:
    """将 Vertex AI 请求体转换为 (BG3 提示词, 待上传媒体列表)。"""
    if not isinstance(body, dict):
        raise VertexApiError(400, "INVALID_ARGUMENT", "Request body must be a JSON object.")

    media_items: list[dict[str, Any]] = []
    sys_instr_obj = body.get("systemInstruction") or body.get("system_instruction")
    sys_text = ""
    if isinstance(sys_instr_obj, str):
        sys_text = sys_instr_obj.strip()
    elif isinstance(sys_instr_obj, dict):
        sys_text = _extract_parts_text(sys_instr_obj.get("parts"), skip_thoughts=True, media_out=media_items).strip()
    elif isinstance(sys_instr_obj, list):
        sys_text = _extract_parts_text(sys_instr_obj, skip_thoughts=True, media_out=media_items).strip()

    raw_contents = body.get("contents")
    if isinstance(raw_contents, dict):
        contents_list = [raw_contents]
    elif isinstance(raw_contents, str) and raw_contents.strip():
        contents_list = [{"role": "user", "parts": [{"text": raw_contents}]}]
    elif isinstance(raw_contents, list) and raw_contents:
        contents_list = raw_contents
    else:
        raise VertexApiError(
            400,
            "INVALID_ARGUMENT",
            "Request field 'contents' is required and must be a non-empty list.",
        )

    turns: list[tuple[str, str]] = []
    for item in contents_list:
        if isinstance(item, str):
            txt = item.strip()
            if txt:
                turns.append(("user", txt))
            continue
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user").strip().lower()
        text = _extract_parts_text(item.get("parts"), skip_thoughts=True, media_out=media_items)
        if text:
            turns.append((role, text))

    if not turns:
        raise VertexApiError(
            400,
            "INVALID_ARGUMENT",
            "No usable text content found in 'contents'.",
        )

    gen_cfg = body.get("generationConfig") or body.get("generation_config") or {}
    extra_directives: list[str] = []
    if isinstance(gen_cfg, dict):
        resp_mime = str(gen_cfg.get("responseMimeType") or gen_cfg.get("response_mime_type") or "").strip().lower()
        resp_schema = (
            gen_cfg.get("responseJsonSchema")
            or gen_cfg.get("response_json_schema")
            or gen_cfg.get("responseSchema")
            or gen_cfg.get("response_schema")
        )
        if resp_mime == "application/json":
            if resp_schema:
                schema_txt = json.dumps(resp_schema, ensure_ascii=False)
                extra_directives.append(
                    f"Respond strictly with valid raw JSON matching this schema (no markdown fences): {schema_txt}"
                )
            else:
                extra_directives.append("Respond strictly with valid raw JSON (no markdown fences or extra prose).")

    if tool_directive:
        extra_directives.append(tool_directive)

    full_sys = "\n\n".join(part for part in (sys_text, *extra_directives) if part)

    if len(turns) == 1 and turns[0][0] == "user" and not full_sys:
        return turns[0][1], media_items

    sections: list[str] = []
    if full_sys:
        sections.append(f"[System Instruction]\n{full_sys}")
    if len(turns) == 1 and turns[0][0] == "user":
        sections.append(turns[0][1])
    else:
        for role, text in turns:
            role_label = "User" if role == "user" else ("Model" if role in ("model", "assistant") else role.capitalize())
            sections.append(f"[{role_label}]\n{text}")
    return "\n\n".join(sections), media_items


def vertex_contents_to_prompt(
    body: dict[str, Any],
    *,
    tool_directive: str = "",
) -> str:
    """将 Vertex AI 请求体 (systemInstruction + contents + generationConfig + tools) 转换为发往 BG3 的提示词。"""
    return vertex_contents_to_prompt_and_media(body, tool_directive=tool_directive)[0]


def extract_vertex_thinking_options(
    body: dict[str, Any],
    *,
    default_effort: str = "",
    header_effort: str = "",
) -> tuple[str, bool]:
    """从 generationConfig.thinkingConfig 与请求头解析 (bg3_effort, include_thoughts)。"""
    gen_cfg = body.get("generationConfig") or body.get("generation_config") or {}
    t_cfg = (gen_cfg.get("thinkingConfig") or gen_cfg.get("thinking_config") or {}) if isinstance(gen_cfg, dict) else {}
    include_thoughts = False
    effort = (header_effort or "").strip().lower()

    if isinstance(t_cfg, dict):
        inc = t_cfg.get("includeThoughts")
        if inc is None:
            inc = t_cfg.get("include_thoughts")
        include_thoughts = bool(inc)

        if not effort:
            raw_level = t_cfg.get("thinkingLevel") or t_cfg.get("thinking_level")
            if isinstance(raw_level, str) and raw_level.strip():
                lvl = raw_level.strip().upper().removeprefix("THINKING_LEVEL_")
                level_map = {
                    "MINIMAL": "low",
                    "LOW": "low",
                    "STANDARD": "low",
                    "MEDIUM": "medium",
                    "HIGH": "high",
                    "EXTENDED": "high",
                    "MAX": "max",
                    "XHIGH": "max",
                    "DEEP": "max",
                    "DEEP_THINK": "max",
                    "UNSPECIFIED": "auto",
                    "AUTO": "auto",
                    "NONE": "auto",
                }
                effort = level_map.get(lvl, "auto")
            else:
                budget = t_cfg.get("thinkingBudget")
                if budget is None:
                    budget = t_cfg.get("thinking_budget")
                if isinstance(budget, (int, float)):
                    b = int(budget)
                    if b <= 0:
                        effort = "auto"
                    elif b <= 2048:
                        effort = "low"
                    elif b <= 8192:
                        effort = "medium"
                    elif b <= 24576:
                        effort = "high"
                    else:
                        effort = "max"

    if not effort:
        effort = (default_effort or "").strip() or "auto"
    return effort, include_thoughts


def extract_stop_sequences(body: dict[str, Any]) -> list[str]:
    """提取 generationConfig.stopSequences 列表。"""
    gen_cfg = body.get("generationConfig") or body.get("generation_config") or {}
    if not isinstance(gen_cfg, dict):
        return []
    raw = gen_cfg.get("stopSequences") or gen_cfg.get("stop_sequences")
    if not isinstance(raw, list):
        return []
    return [s for s in raw if isinstance(s, str) and s]


class StopSequenceFilter:
    """增量流式 stopSequences 检测与安全截断缓冲器（支持跨分片边界匹配）。"""

    def __init__(self, stop_sequences: list[str]) -> None:
        self.stops = [s for s in stop_sequences if s]
        self.max_len = max((len(s) for s in self.stops), default=0)
        self.buf = ""
        self.stopped = False
        self.matched_sequence: str | None = None

    def push(self, delta: str) -> str:
        if self.stopped or not delta:
            return ""
        if not self.stops:
            return delta
        self.buf += delta
        earliest: int | None = None
        matched_seq: str | None = None
        for seq in self.stops:
            idx = self.buf.find(seq)
            if idx != -1 and (earliest is None or idx < earliest):
                earliest = idx
                matched_seq = seq
        if earliest is not None:
            out = self.buf[:earliest]
            self.buf = ""
            self.stopped = True
            self.matched_sequence = matched_seq
            return out
        keep = max(0, self.max_len - 1)
        if len(self.buf) <= keep:
            return ""
        emit_len = len(self.buf) - keep
        out = self.buf[:emit_len]
        self.buf = self.buf[emit_len:]
        return out

    def flush(self) -> str:
        if self.stopped or not self.buf:
            self.buf = ""
            return ""
        out = self.buf
        self.buf = ""
        return out


class IncrementalFrameDeltaTracker:
    """将 BG3 累积/修订快照帧精确转换为 Vertex AI 所需的增量 text/thought 分片。"""

    def __init__(self) -> None:
        self.emitted_text = ""
        self.thought_slots: list[str] = []
        self.emitted_thought = ""

    @staticmethod
    def _diff_revised_text(prev: str, curr: str) -> str:
        """当前缀发生 AST 标点/格式修订时，用尾部锚点定位真正新增后缀，避免整段丢弃或重复。"""
        if not curr:
            return ""
        if not prev:
            return curr
        if curr.startswith(prev):
            return curr[len(prev) :]

        # 优先在 prev 尾部取非空滑动锚点，在 curr 对应位置附近寻找匹配
        search_start = max(0, len(prev) - 48)
        for win in (24, 16, 10, 6, 4):
            if len(prev) >= win:
                anchor = prev[-win:]
                if anchor.strip():
                    pos = curr.find(anchor, search_start)
                    if pos != -1:
                        return curr[pos + win :]

        # 锚点本身也被修订时，若新文本更长则按长度差发出尾部增量
        if len(curr) > len(prev):
            return curr[len(prev) :]
        return ""

    def next_deltas(self, snap: dict[str, Any]) -> tuple[str, str]:
        thought_delta_parts: list[str] = []
        raw_thoughts = [str(t) for t in (snap.get("thoughts") or []) if t]
        if raw_thoughts:
            if not self.thought_slots:
                self.thought_slots = list(raw_thoughts)
                joined = "\n".join(raw_thoughts)
                thought_delta_parts.append(joined)
                self.emitted_thought = joined
            elif len(raw_thoughts) >= len(self.thought_slots):
                # 累积帧模式：仅对末尾活跃槽位发增量，对新增槽位追加，不乱序重发已修订的旧槽位
                last_idx = len(self.thought_slots) - 1
                for idx, item_s in enumerate(raw_thoughts):
                    if idx < last_idx:
                        self.thought_slots[idx] = item_s
                    elif idx == last_idx:
                        prev_s = self.thought_slots[idx]
                        if item_s != prev_s:
                            delta_s = self._diff_revised_text(prev_s, item_s)
                            if delta_s:
                                thought_delta_parts.append(delta_s)
                                self.emitted_thought += delta_s
                            self.thought_slots[idx] = item_s
                    else:
                        if item_s not in self.thought_slots:
                            sep = "\n" if self.emitted_thought and not self.emitted_thought.endswith("\n") else ""
                            thought_delta_parts.append(sep + item_s)
                            self.emitted_thought += sep + item_s
                            self.thought_slots.append(item_s)
            else:
                # 单条增量下发模式（每帧仅带当前新 thought）
                for item_s in raw_thoughts:
                    if item_s in self.thought_slots:
                        continue
                    prev_last = self.thought_slots[-1]
                    if item_s.startswith(prev_last):
                        sub = item_s[len(prev_last) :]
                        if sub:
                            thought_delta_parts.append(sub)
                            self.emitted_thought += sub
                        self.thought_slots[-1] = item_s
                    else:
                        sep = "\n" if self.emitted_thought and not self.emitted_thought.endswith("\n") else ""
                        thought_delta_parts.append(sep + item_s)
                        self.emitted_thought += sep + item_s
                        self.thought_slots.append(item_s)

        thought_delta = "".join(thought_delta_parts)

        text_delta = ""
        text = str(snap.get("text") or "")
        if text and text != self.emitted_text:
            text_delta = self._diff_revised_text(self.emitted_text, text)
            if text_delta or len(text) >= len(self.emitted_text):
                self.emitted_text = text

        return thought_delta, text_delta


def _utc_iso_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def build_vertex_generate_response(
    *,
    parts: list[dict[str, Any]],
    model_version: str,
    response_id: str,
    create_time: str,
    finish_reason: str | None = None,
    usage_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """组装完全符合 Vertex AI GenerateContentResponse 契约的 JSON 字典。"""
    candidate: dict[str, Any] = {
        "content": {
            "role": "model",
            "parts": parts,
        },
        "index": 0,
    }
    if finish_reason:
        candidate["finishReason"] = finish_reason

    payload: dict[str, Any] = {
        "candidates": [candidate],
        "modelVersion": model_version,
        "createTime": create_time,
        "responseId": response_id,
    }
    if usage_metadata is not None:
        payload["usageMetadata"] = usage_metadata
    return payload


def build_usage_metadata(prompt_text: str, answer_text: str, thought_text: str = "") -> dict[str, Any]:
    """构造 Vertex AI usageMetadata 对象。"""
    p_tok = estimate_tokens(prompt_text)
    c_tok = estimate_tokens(answer_text)
    t_tok = estimate_tokens(thought_text) if thought_text else 0
    meta: dict[str, Any] = {
        "promptTokenCount": p_tok,
        "candidatesTokenCount": c_tok,
        "totalTokenCount": p_tok + c_tok + t_tok,
    }
    if t_tok > 0:
        meta["thoughtsTokenCount"] = t_tok
    return meta


def map_upstream_error_to_vertex(result: dict[str, Any]) -> VertexApiError:
    """将 BG3 上游失败结果映射为标准 Google RPC / Vertex AI 错误。"""
    if result.get("timed_out"):
        return VertexApiError(504, "DEADLINE_EXCEEDED", "Upstream Gemini Agent request timed out.")
    if result.get("cancelled"):
        return VertexApiError(499, "CANCELLED", "Request was cancelled by client.")

    summary = result.get("summary") or {}
    errors = summary.get("errors") or []
    if errors:
        first = errors[0] if isinstance(errors[0], dict) else {"message": str(errors[0])}
        code_str = ga.format_error_code(first)
        msg = str(first.get("message") or json.dumps(first, ensure_ascii=False))
        hint = ga.error_hint_for_code(code_str)
        full_msg = f"Upstream BG3 error (code={code_str}): {msg}{hint}"
        if code_str in ("1061", "7", "16", "401", "UNAUTHENTICATED"):
            return VertexApiError(401, "UNAUTHENTICATED", full_msg)
        if code_str in ("403", "PERMISSION_DENIED"):
            return VertexApiError(403, "PERMISSION_DENIED", full_msg)
        if code_str in ("429", "8", "1030", "1037", "1087", "RESOURCE_EXHAUSTED"):
            return VertexApiError(429, "RESOURCE_EXHAUSTED", full_msg)
        return VertexApiError(502, "UNAVAILABLE", full_msg)

    http_status = str(result.get("http_status") or "").strip()
    stderr_text = str(result.get("stderr_text") or "").strip()
    raw_preview = str(result.get("raw_preview") or "").strip()
    if http_status in ("401",):
        return VertexApiError(401, "UNAUTHENTICATED", f"Upstream HTTP 401: {raw_preview[:240]}")
    if http_status in ("403",):
        return VertexApiError(403, "PERMISSION_DENIED", f"Upstream HTTP 403: {raw_preview[:240]}")
    if http_status in ("429",):
        return VertexApiError(429, "RESOURCE_EXHAUSTED", f"Upstream HTTP 429: {raw_preview[:240]}")
    detail = stderr_text or raw_preview[:240] or f"Upstream returned HTTP {http_status or 'unknown'} with empty payload"
    return VertexApiError(502, "UNAVAILABLE", f"Upstream Gemini Agent failure: {detail}")


def parse_vertex_route(raw_path: str) -> dict[str, Any] | None:
    """解析 OpenAI / Anthropic / Vertex AI / Express Mode / Gemini API URL 路径为标准化路由信息。"""
    path = urllib.parse.urlsplit(raw_path).path
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    if path in ("", "/", "/health", "/healthz"):
        return {"kind": "health", "path": path, "protocol": "vertex"}

    if path in ("/v1/chat/completions", "/chat/completions"):
        return {"kind": "openai_chat_completions", "path": path, "protocol": "openai"}

    if path in ("/v1/responses", "/responses"):
        return {"kind": "openai_responses", "path": path, "protocol": "openai"}

    if path in ("/v1/messages", "/messages"):
        return {"kind": "anthropic_messages", "path": path, "protocol": "anthropic"}

    if path in ("/v1/messages/count_tokens", "/messages/count_tokens"):
        return {"kind": "anthropic_count_tokens", "path": path, "protocol": "anthropic"}

    m = _ROUTE_RE.match(path)
    if not m:
        return None

    version = m.group("version") or ""
    project = urllib.parse.unquote(m.group("project") or "")
    location = urllib.parse.unquote(m.group("location") or "")
    publisher = urllib.parse.unquote(m.group("publisher") or m.group("publisher_prefix") or "")
    model_and_action = m.group("model_and_action") or ""

    if not model_and_action:
        return {
            "kind": "list_models",
            "version": version,
            "project": project,
            "location": location,
            "publisher": publisher,
        }

    # 检查 :generateContent / :streamGenerateContent / :countTokens
    if ":" in model_and_action:
        model_part, action = model_and_action.rsplit(":", 1)
        return {
            "kind": "model_action",
            "action": action,
            "model": urllib.parse.unquote(model_part),
            "version": version,
            "project": project,
            "location": location,
            "publisher": publisher,
        }

    return {
        "kind": "get_model",
        "model": urllib.parse.unquote(model_and_action),
        "version": version,
        "project": project,
        "location": location,
        "publisher": publisher,
    }


class _LiveRuntimeStore:
    """按文件 (mtime_ns, ino, size) 指纹热重载 cookie.txt、session_state.json 与 gateway_config.json（线程安全）。"""

    def __init__(self, initial_cfg: dict[str, Any]) -> None:
        self._lock = threading.RLock()
        self._cfg_sig: tuple[int, int, int] = (-1, -1, -1)
        self._cfg: dict[str, Any] = copy.deepcopy(initial_cfg)
        self._cookie_sig: tuple[int, int, int] = (-1, -1, -1)
        self._cookie: str = ""
        self._state_sig: tuple[int, int, int] = (-1, -1, -1)
        self._state: dict[str, Any] = {}
        self._last_chrome_probe_ts: float = 0.0

    @staticmethod
    def _safe_sig(path: Path) -> tuple[int, int, int]:
        try:
            st = path.stat()
            return (st.st_mtime_ns, st.st_ino, st.st_size)
        except OSError:
            return (-1, -1, -1)

    def get_config(self) -> dict[str, Any]:
        with self._lock:
            p = _gw_config_file()
            sig = self._safe_sig(p)
            if sig != self._cfg_sig and sig[0] >= 0:
                loaded = load_gateway_config()
                if loaded:
                    self._cfg = loaded
                self._cfg_sig = sig
            return copy.deepcopy(self._cfg)

    def get_auth_and_state(self) -> tuple[str, dict[str, Any]]:
        with self._lock:
            env_cookie = os.environ.get("GEMINI_COOKIE", "").strip()
            if env_cookie:
                cookie_str = ga.parse_cookie_input(env_cookie)
            else:
                csig = self._safe_sig(ga.COOKIE_FILE)
                if csig != self._cookie_sig:
                    self._cookie = ga.load_cookie()
                    self._cookie_sig = csig
                cookie_str = self._cookie

            ssig = self._safe_sig(ga.STATE_FILE)
            if ssig != self._state_sig:
                self._state = ga.load_state()
                self._state_sig = ssig

            if (not cookie_str or not self._state.get("logged_in")) and not env_cookie:
                pool_cands = ap.iter_candidate_accounts()
                for cand in pool_cands:
                    acct_ck, acct_st = ap.load_account_auth(cand["name"])
                    if acct_ck or acct_st.get("logged_in"):
                        return acct_ck, acct_st
                now_m = time.monotonic()
                if now_m - self._last_chrome_probe_ts >= 30.0:
                    self._last_chrome_probe_ts = now_m
                    try:
                        import chrome_cookie as _cc

                        ok_ref, new_ck, new_st = _cc.refresh_or_bootstrap_session(self._state)
                        if ok_ref and new_ck:
                            self._cookie = new_ck
                            self._state = new_st
                            self._cookie_sig = self._safe_sig(ga.COOKIE_FILE)
                            self._state_sig = self._safe_sig(ga.STATE_FILE)
                            cookie_str = new_ck
                    except Exception:  # noqa: BLE001
                        pass

            return cookie_str, copy.deepcopy(self._state)


class VertexThreadingHTTPServer(http.server.ThreadingHTTPServer):
    """带运行时上下文与热重载能力的并发 Vertex AI HTTP 服务器。"""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        runtime_store: _LiveRuntimeStore,
        *,
        allow_unauth_upstream: bool = False,
        default_model: str = "",
        default_effort: str = "",
        default_transport: str = "",
        default_feature_mode: str = "",
        upstream_timeout: int = DEFAULT_GW_TIMEOUT,
        on_log: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.runtime_store = runtime_store
        self.allow_unauth_upstream = allow_unauth_upstream
        self.default_model = default_model
        self.default_effort = default_effort
        self.default_transport = default_transport
        self.default_feature_mode = default_feature_mode
        self.upstream_timeout = upstream_timeout
        self.on_log = on_log
        self.started_at = time.time()
        self.stats_lock = threading.Lock()
        self.total_requests = 0
        self.active_requests = 0
        self.error_requests = 0
        self.recent_logs: collections.deque[dict[str, Any]] = collections.deque(maxlen=50)
        super().__init__(server_address, VertexGatewayRequestHandler)

    def handle_error(self, request: Any, client_address: Any) -> None:
        """静默吞掉客户端断连类异常，避免 socketserver 默认打印 traceback 污染 TUI 或终端。"""
        _, exc_val, _ = sys.exc_info()
        if isinstance(exc_val, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError, OSError)):
            return
        self.record_log({
            "time": time.strftime("%H:%M:%S"),
            "method": "ERR",
            "path": str(client_address),
            "model": "",
            "action": "socket_error",
            "status": 500,
            "elapsed": 0.0,
        })

    def record_log(self, entry: dict[str, Any]) -> None:
        with self.stats_lock:
            self.recent_logs.append(entry)
            if int(entry.get("status", 200)) >= 400:
                self.error_requests += 1
        if self.on_log is not None:
            try:
                self.on_log(entry)
            except Exception:  # noqa: BLE001
                pass


class VertexGatewayRequestHandler(http.server.BaseHTTPRequestHandler):
    """处理所有 Vertex AI / Express Mode / Gemini API HTTP 请求。"""

    protocol_version = "HTTP/1.1"
    server: VertexThreadingHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # 禁止向 stdout/stderr 打印默认日志，避免干扰 TUI 或结构化日志输出
        return

    def _add_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Authorization, x-api-key, api-key, anthropic-version, anthropic-beta, "
            "OpenAI-Beta, OpenAI-Organization, x-goog-api-key, x-goog-api-client, "
            "x-goog-user-project, x-agx-effort, x-agx-transport, "
            "x-agx-conversation-id, x-agx-account",
        )

    def _has_unread_request_body(self) -> bool:
        if getattr(self, "_body_consumed", False):
            return False
        if (self.headers.get("Transfer-Encoding") or "").strip():
            return True
        cl = (self.headers.get("Content-Length") or "").strip()
        try:
            return bool(cl) and int(cl) > 0
        except ValueError:
            return bool(cl)

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        force_close = self._has_unread_request_body()
        if force_close:
            self.close_connection = True
        self.send_response(status_code)
        self._add_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        if force_close:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(raw)
        self.wfile.flush()

    def _send_error_obj(self, err: VertexApiError) -> None:
        self._send_json(err.http_code, err.to_payload())

    def _extract_client_api_keys(self, query_params: dict[str, list[str]]) -> list[str]:
        cands: list[str] = []
        auth_hdr = (self.headers.get("Authorization") or "").strip()
        if auth_hdr.lower().startswith("bearer "):
            b_val = auth_hdr[7:].strip()
            if b_val:
                cands.append(b_val)
        for hdr_name in ("x-goog-api-key", "x-api-key", "api-key"):
            hdr_key = (self.headers.get(hdr_name) or "").strip()
            if hdr_key and hdr_key not in cands:
                cands.append(hdr_key)
        q_keys = query_params.get("key")
        if q_keys and q_keys[0].strip() and q_keys[0].strip() not in cands:
            cands.append(q_keys[0].strip())
        return cands

    def _check_auth(self, query_params: dict[str, list[str]], cfg: dict[str, Any]) -> None:
        cands = self._extract_client_api_keys(query_params)
        if not any(verify_api_key(c, cfg) for c in cands):
            raise VertexApiError(
                401,
                "UNAUTHENTICATED",
                "Request is missing or has an invalid API key. Pass a valid key via "
                "'x-goog-api-key' header, '?key=' query parameter, or 'Authorization: Bearer <key>'.",
            )

    def _read_json_body(self) -> dict[str, Any]:
        max_bytes = 64 * 1024 * 1024  # 64 MB 防护上限（兼容多张 Base64 图片）
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            chunks: list[bytes] = []
            total = 0
            while True:
                line = self.rfile.readline()
                if not line:
                    break
                size_str = line.split(b";", 1)[0].strip()
                try:
                    size = int(size_str, 16)
                except ValueError as exc:
                    raise VertexApiError(400, "INVALID_ARGUMENT", "Malformed chunked request body.") from exc
                if size == 0:
                    self.rfile.readline()
                    break
                total += size
                if total > max_bytes:
                    raise VertexApiError(413, "INVALID_ARGUMENT", "Request body exceeds 64 MB limit.")
                chunks.append(self.rfile.read(size))
                self.rfile.read(2)  # CRLF
            raw_bytes = b"".join(chunks)
            self._body_consumed = True
        else:
            cl_hdr = self.headers.get("Content-Length")
            if not cl_hdr:
                self._body_consumed = True
                return {}
            try:
                length = int(cl_hdr)
            except ValueError as exc:
                raise VertexApiError(400, "INVALID_ARGUMENT", "Invalid Content-Length header.") from exc
            if length < 0 or length > max_bytes:
                raise VertexApiError(413, "INVALID_ARGUMENT", "Request body size out of bounds.")
            raw_bytes = self.rfile.read(length) if length > 0 else b""
            self._body_consumed = True

        if not raw_bytes.strip():
            return {}
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise VertexApiError(400, "INVALID_ARGUMENT", f"Malformed JSON request body: {exc}") from exc
        if not isinstance(parsed, dict):
            raise VertexApiError(400, "INVALID_ARGUMENT", "JSON request body must be an object.")
        return parsed

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self._add_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET")

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST")

    def _dispatch(self, method: str) -> None:
        t0 = time.monotonic()
        self._body_consumed = method in ("GET", "HEAD", "OPTIONS")
        parsed_url = urllib.parse.urlsplit(self.path)
        query_params = urllib.parse.parse_qs(parsed_url.query)
        route = parse_vertex_route(self.path)
        status_code = 200
        model_label = ""
        action_label = ""
        self._selected_account = ""

        with self.server.stats_lock:
            self.server.total_requests += 1
            self.server.active_requests += 1

        try:
            cfg = self.server.runtime_store.get_config()
            if route is None:
                raise VertexApiError(
                    404,
                    "NOT_FOUND",
                    f"Unsupported Vertex AI gateway route: {method} {parsed_url.path}",
                )

            kind = route["kind"]
            if kind == "health":
                _, state = self.server.runtime_store.get_auth_and_state()
                urls = build_gateway_urls(cfg, actual_port=self.server.server_port)
                pool_cfg = ap.load_pool_config()
                pool_accts = [a for a in (pool_cfg.get("accounts") or []) if isinstance(a, dict) and a.get("enabled", True)]
                logged_in = bool(state.get("logged_in"))
                if not logged_in and pool_accts:
                    for pa in pool_accts:
                        p_ck, p_st = ap.load_account_auth(pa["name"])
                        if p_st.get("logged_in") or p_ck:
                            logged_in = True
                            break
                health_payload: dict[str, Any] = {
                    "status": "ok",
                    "service": "agx-vertex-gateway",
                    "protocols": ["vertex", "gemini", "openai-chat", "openai-responses", "anthropic-messages"],
                    "baseUrl": urls["base_url"],
                    "openaiBaseUrl": urls["openai_base_url"],
                    "anthropicBaseUrl": urls["anthropic_base_url"],
                    "vertexProjectBaseUrl": urls["vertex_project_base"],
                    "vertexExpressBaseUrl": urls["vertex_express_base"],
                    "project": urls["project"],
                    "location": urls["location"],
                    "loggedIn": logged_in,
                    "uptimeSeconds": round(time.time() - self.server.started_at, 1),
                }
                if pool_accts:
                    health_payload["accounts"] = len(pool_accts)
                    health_payload["activeAccount"] = str(pool_cfg.get("active") or "")
                self._send_json(200, health_payload)
                return

            # 所有业务端点强制 API Key 鉴权
            self._check_auth(query_params, cfg)
            cookie_str, state = self.server.runtime_store.get_auth_and_state()

            if kind == "openai_chat_completions":
                if method != "POST":
                    raise mb.ProtocolApiError("openai", 405, "invalid_request_error", "Use POST for /v1/chat/completions.")
                action_label = "chat.completions"
                body = self._read_json_body()
                model_label = str(body.get("model") or "")
                status_code = self._handle_openai_chat_completions(body, cfg, state, cookie_str)
                return

            if kind == "openai_responses":
                if method != "POST":
                    raise mb.ProtocolApiError("openai", 405, "invalid_request_error", "Use POST for /v1/responses.")
                action_label = "responses"
                body = self._read_json_body()
                model_label = str(body.get("model") or "")
                status_code = self._handle_openai_responses(body, cfg, state, cookie_str)
                return

            if kind == "anthropic_messages":
                if method != "POST":
                    raise mb.ProtocolApiError("anthropic", 405, "invalid_request_error", "Use POST for /v1/messages.")
                action_label = "messages"
                body = self._read_json_body()
                model_label = str(body.get("model") or "")
                status_code = self._handle_anthropic_messages(body, cfg, state, cookie_str)
                return

            if kind == "anthropic_count_tokens":
                if method != "POST":
                    raise mb.ProtocolApiError("anthropic", 405, "invalid_request_error", "Use POST for /v1/messages/count_tokens.")
                action_label = "messages.count_tokens"
                body = self._read_json_body()
                model_label = str(body.get("model") or "")
                default_model = self.server.default_model or str(cfg.get("default_model") or "")
                self._resolve_model_with_suffix(model_label, state, default_model)
                plan = mb.compile_anthropic_messages_to_prompt(body)
                self._send_json(200, {"input_tokens": estimate_tokens(plan["prompt"])})
                return

            if kind == "list_models":
                if method != "GET":
                    raise VertexApiError(405, "INVALID_ARGUMENT", "Use GET to list models.")
                use_mldev = not route.get("publisher") and not route.get("project")
                catalog_state = ap.merge_pool_available_models(state)
                models = build_vertex_model_catalog(
                    catalog_state,
                    project=route.get("project") or "",
                    location=route.get("location") or "",
                    use_mldev_names=use_mldev,
                )
                action_label = "listModels"
                if use_mldev:
                    # 统一兼容 OpenAI (`/v1/models` -> {object:"list", data:[...]}), Anthropic (`data`, `has_more`) 与 Gemini (`models`)
                    payload = mb.build_unified_models_payload(models, catalog_state)
                    payload["publisherModels"] = models
                    self._send_json(200, payload)
                else:
                    self._send_json(200, {"models": models, "publisherModels": models})
                return

            if kind == "get_model":
                if method != "GET":
                    raise VertexApiError(405, "INVALID_ARGUMENT", "Use GET to fetch model info.")
                model_label = route["model"]
                action_label = "getModel"
                catalog_state = ap.merge_pool_available_models(state)
                default_model = self.server.default_model or str(cfg.get("default_model") or "")
                _, _, canonical, _, base_canonical = self._resolve_model_with_suffix(
                    route["model"], catalog_state, default_model
                )
                use_mldev = not route.get("publisher") and not route.get("project")
                catalog = build_vertex_model_catalog(
                    catalog_state,
                    project=route.get("project") or "",
                    location=route.get("location") or "",
                    use_mldev_names=use_mldev,
                )
                for item in catalog:
                    if item["baseModelId"] in (canonical, base_canonical):
                        merged = dict(item)
                        merged.setdefault("id", canonical)
                        merged.setdefault("object", "model")
                        merged.setdefault("type", "model")
                        merged.setdefault("created", 1767225600)
                        merged.setdefault("owned_by", "agx")
                        self._send_json(200, merged)
                        return
                self._send_json(
                    200,
                    {
                        "id": canonical,
                        "object": "model",
                        "type": "model",
                        "created": 1767225600,
                        "owned_by": "agx",
                        "name": f"models/{canonical}" if use_mldev else f"publishers/google/models/{canonical}",
                        "baseModelId": canonical,
                        "displayName": canonical,
                        "versionId": "001",
                        "supportedGenerationMethods": ["generateContent", "streamGenerateContent", "countTokens"],
                    },
                )
                return

            if kind == "model_action":
                if method != "POST":
                    raise VertexApiError(405, "INVALID_ARGUMENT", f"Use POST for :{route['action']}.")
                action_label = route["action"]
                model_label = route["model"]
                body = self._read_json_body()

                if action_label == "countTokens":
                    default_model = self.server.default_model or str(cfg.get("default_model") or "")
                    self._resolve_model_with_suffix(route["model"], state, default_model)
                    prompt = vertex_contents_to_prompt(body)
                    self._send_json(
                        200,
                        {
                            "totalTokens": estimate_tokens(prompt),
                            "totalBillableCharacters": len(prompt),
                        },
                    )
                    return

                if action_label == "generateContent":
                    status_code = self._handle_generate_content(route, body, cfg, state, cookie_str)
                    return

                if action_label == "streamGenerateContent":
                    alt = (query_params.get("alt") or [""])[0].strip().lower()
                    status_code = self._handle_stream_generate_content(
                        route, body, cfg, state, cookie_str, sse=(alt == "sse")
                    )
                    return

                raise VertexApiError(
                    404,
                    "UNIMPLEMENTED",
                    f"Unsupported Vertex AI model action ':{action_label}'. "
                    "Supported actions: :generateContent, :streamGenerateContent, :countTokens.",
                )

        except mb.ProtocolApiError as exc:
            status_code = exc.http_code
            try:
                self._send_json(exc.http_code, exc.to_payload())
            except (BrokenPipeError, ConnectionResetError):
                pass
        except VertexApiError as exc:
            status_code = exc.http_code
            proto = (route or {}).get("protocol") or "vertex"
            try:
                if proto in ("openai", "anthropic"):
                    err_type = mb.map_http_code_to_error_type(proto, exc.http_code)
                    p_err = mb.ProtocolApiError(proto, exc.http_code, err_type, exc.message, code=exc.rpc_status.lower())
                    self._send_json(exc.http_code, p_err.to_payload())
                else:
                    self._send_error_obj(exc)
            except (BrokenPipeError, ConnectionResetError):
                pass
        except (BrokenPipeError, ConnectionResetError):
            status_code = 499
        except Exception as exc:  # noqa: BLE001
            status_code = 500
            proto = (route or {}).get("protocol") or "vertex"
            try:
                if proto in ("openai", "anthropic"):
                    p_err = mb.ProtocolApiError(proto, 500, "api_error", f"Gateway internal error: {exc}")
                    self._send_json(500, p_err.to_payload())
                else:
                    self._send_error_obj(VertexApiError(500, "INTERNAL", f"Gateway internal error: {exc}"))
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            elapsed = max(0.0, time.monotonic() - t0)
            with self.server.stats_lock:
                self.server.active_requests = max(0, self.server.active_requests - 1)
            if not (route and route["kind"] == "health"):
                self.server.record_log({
                    "time": time.strftime("%H:%M:%S"),
                    "method": method,
                    "path": parsed_url.path,
                    "model": model_label,
                    "action": action_label,
                    "account": getattr(self, "_selected_account", ""),
                    "status": status_code,
                    "elapsed": round(elapsed, 2),
                })

    def _resolve_model_with_suffix(
        self,
        raw_model: str,
        state: dict[str, Any],
        default_model: str = "",
    ) -> tuple[str, str, str, str, str]:
        return mb.split_model_and_effort_suffix(
            raw_model,
            lambda cand: resolve_vertex_model(cand, state, default_model=default_model),
        )

    def _resolve_transport_and_feature(
        self,
        cfg: dict[str, Any],
        state: dict[str, Any],
        effort: str,
        *,
        protocol: str = "vertex",
    ) -> tuple[str | None, str | None, str]:
        try:
            ga.resolve_effort_spec(effort)
        except ValueError as exc:
            if protocol in ("openai", "anthropic"):
                raise mb.ProtocolApiError(protocol, 400, "invalid_request_error", f"Invalid effort/thinking level '{effort}': {exc}") from exc
            raise VertexApiError(400, "INVALID_ARGUMENT", f"Invalid effort/thinking level '{effort}': {exc}") from exc

        transport = (
            (self.headers.get("x-agx-transport") or "").strip().lower()
            or self.server.default_transport
            or str(cfg.get("transport") or "")
            or None
        )
        if transport is not None and transport not in ("http", "webchannel"):
            raise VertexApiError(
                400,
                "INVALID_ARGUMENT",
                f"Invalid transport '{transport}'. Supported values: http, webchannel.",
            )
        raw_fm = (self.server.default_feature_mode or str(cfg.get("feature_mode") or "") or "").strip().lower() or None
        feature_mode = ga._normalize_feature_mode_key(raw_fm, state) if raw_fm == "auto" else raw_fm
        if feature_mode is not None and feature_mode not in ga.FEATURE_MODE_MAP:
            raise VertexApiError(
                400,
                "INVALID_ARGUMENT",
                f"Invalid feature_mode '{feature_mode}'. Supported values: {', '.join(ga.FEATURE_MODE_MAP)}.",
            )
        conv_id = (self.headers.get("x-agx-conversation-id") or "").strip()
        return transport, feature_mode, conv_id

    def _prepare_upstream_turn(
        self,
        route: dict[str, Any],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> dict[str, Any]:
        if not state.get("logged_in") and not cookie_str and not self.server.allow_unauth_upstream:
            raise VertexApiError(
                401,
                "UNAUTHENTICATED",
                "Gemini Agent backend is not logged in. Run `agx login` first.",
            )
        default_model = self.server.default_model or str(cfg.get("default_model") or "")
        bg3_model, mode_id, canonical_model, inferred_effort, _ = self._resolve_model_with_suffix(
            route["model"], state, default_model
        )
        v_tools, v_tool_mode, v_forced_tool = mb.normalize_vertex_tools(body)
        tool_nonce = mb.new_tool_call_nonce() if v_tools else ""
        tool_directive = mb.build_tool_protocol_directive(
            v_tools, nonce=tool_nonce, mode=v_tool_mode, forced_name=v_forced_tool
        )
        prompt, media_items = vertex_contents_to_prompt_and_media(body, tool_directive=tool_directive)
        default_effort = inferred_effort or self.server.default_effort or str(cfg.get("default_effort") or "")
        header_effort = (self.headers.get("x-agx-effort") or "").strip()
        effort, include_thoughts = extract_vertex_thinking_options(
            body,
            default_effort=default_effort,
            header_effort=header_effort,
        )
        transport, feature_mode, conv_id = self._resolve_transport_and_feature(cfg, state, effort, protocol="vertex")
        stop_sequences = extract_stop_sequences(body)
        return {
            "bg3_model": bg3_model,
            "mode_id": mode_id or None,
            "canonical_model": canonical_model,
            "prompt": prompt,
            "media_items": media_items,
            "effort": effort,
            "include_thoughts": include_thoughts,
            "transport": transport,
            "feature_mode": feature_mode,
            "conversation_id": conv_id,
            "stop_sequences": stop_sequences,
            "tool_nonce": tool_nonce,
            "allowed_tool_names": {t["name"] for t in v_tools},
        }

    def _upload_prep_attachments(
        self,
        prep: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        protocol: str = "vertex",
    ) -> tuple[list[dict[str, Any]], str]:
        media_items = prep.get("media_items") or []
        if not media_items:
            return [], cookie_str
        if not cookie_str:
            msg = "Gemini Agent backend is not logged in. Run `agx login` first."
            if protocol in ("openai", "anthropic"):
                raise mb.ProtocolApiError(protocol, 401, "authentication_error", msg)
            raise VertexApiError(401, "UNAUTHENTICATED", msg)
        try:
            attachments = ga.upload_media_attachments(
                media_items,
                state,
                cookie_str,
                timeout=min(60, max(15, int(self.server.upstream_timeout))),
            )
            refreshed_ck = str(state.pop("_refreshed_cookie", "") or "")
            if refreshed_ck:
                eff_cookie = refreshed_ck
            elif state.get("_cookie_file"):
                cf = Path(str(state["_cookie_file"]))
                eff_cookie = (ga.load_cookie(cf) if cf.exists() else "") or cookie_str
            else:
                eff_cookie = ga.load_cookie() or cookie_str
            return attachments, eff_cookie
        except ga.ScottyUploadError as exc:
            if exc.status_code in (401, 403):
                if protocol in ("openai", "anthropic"):
                    raise mb.ProtocolApiError(protocol, 401, "authentication_error", str(exc)) from exc
                raise VertexApiError(401, "UNAUTHENTICATED", str(exc)) from exc
            if protocol in ("openai", "anthropic"):
                raise mb.ProtocolApiError(protocol, 502, "api_error", str(exc)) from exc
            raise VertexApiError(502, "UNAVAILABLE", str(exc)) from exc
        except ValueError as exc:
            if protocol in ("openai", "anthropic"):
                raise mb.ProtocolApiError(protocol, 400, "invalid_request_error", str(exc)) from exc
            raise VertexApiError(400, "INVALID_ARGUMENT", str(exc)) from exc

    @staticmethod
    def _upstream_failed(result: dict[str, Any]) -> bool:
        """判断上游结果是否失败（含中途出错截断：存在 errors 且未正常 COMPLETED，或末阶段为 FAILED）。"""
        if not result.get("ok"):
            return True
        summary = result.get("summary") or {}
        phases = summary.get("phases") or []
        if phases and phases[-1] == "FAILED":
            return True
        if summary.get("errors") and (not phases or phases[-1] != "COMPLETED"):
            return True
        return False

    def _run_with_account_failover(
        self,
        state: dict[str, Any],
        cookie_str: str,
        attempt_fn: Callable[[dict[str, Any], str, str], int],
        *,
        committed_ref: list[bool] | None = None,
        model_hint: str = "",
    ) -> int:
        preferred = (self.headers.get("x-agx-account") or "").strip() or None
        candidates = ap.iter_candidate_accounts(preferred=preferred)
        if candidates and model_hint:
            candidates = ap.filter_candidates_for_model(candidates, model_hint)
        if not candidates:
            self._selected_account = str(state.get("_account_name") or "")
            return attempt_fn(state, cookie_str, self._selected_account)

        for idx, acct in enumerate(candidates):
            acct_name = str(acct["name"])
            is_last = idx == len(candidates) - 1
            acct_cookie, acct_state = ap.load_account_auth(acct_name)
            self._selected_account = acct_name
            if committed_ref is not None:
                committed_ref[0] = False
            try:
                status = attempt_fn(acct_state, acct_cookie, acct_name)
                if status >= 400:
                    should_cd, cd_sec = ap.is_failover_error(status)
                    if should_cd:
                        ap.mark_account_cooldown(acct_name, f"HTTP {status}", seconds=cd_sec)
                else:
                    ap.mark_account_healthy(acct_name)
                return status
            except (VertexApiError, mb.ProtocolApiError) as exc:
                if committed_ref is not None and committed_ref[0]:
                    raise
                should_failover, cd_sec = ap.is_failover_error(exc.http_code)
                if should_failover:
                    ap.mark_account_cooldown(acct_name, exc.message, seconds=cd_sec)
                    if not is_last:
                        continue
                raise
        raise VertexApiError(502, "UNAVAILABLE", "No candidate accounts available.")

    def _handle_generate_content(
        self,
        route: dict[str, Any],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> int:
        return self._run_with_account_failover(
            state,
            cookie_str,
            lambda st, ck, _acct: self._handle_generate_content_once(route, body, cfg, st, ck),
            model_hint=str(route.get("model") or ""),
        )

    def _handle_generate_content_once(
        self,
        route: dict[str, Any],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> int:
        prep = self._prepare_upstream_turn(route, body, cfg, state, cookie_str)
        attachments, cookie_str = self._upload_prep_attachments(prep, state, cookie_str, protocol="vertex")
        create_time = _utc_iso_now()
        result = ga.stream_gemini_turn(
            prep["prompt"],
            state,
            cookie_str,
            model=prep["bg3_model"],
            mode_id=prep["mode_id"],
            effort=prep["effort"],
            transport=prep["transport"],
            feature_mode=prep["feature_mode"],
            conversation_id=prep["conversation_id"],
            timeout=self.server.upstream_timeout,
            allow_unauth=self.server.allow_unauth_upstream,
            persist_conversation=False,
            attachments=attachments or None,
        )
        if self._upstream_failed(result):
            raise map_upstream_error_to_vertex(result)

        summary = result["summary"]
        answer_text = str(summary.get("text") or "")
        if prep["stop_sequences"]:
            sf = StopSequenceFilter(prep["stop_sequences"])
            answer_text = sf.push(answer_text) + sf.flush()
        thought_text = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)

        tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
        vis1, calls1 = tc_parser.feed(answer_text)
        vis2, calls2 = tc_parser.flush()
        clean_text = vis1 + vis2
        tool_calls = calls1 + calls2

        parts: list[dict[str, Any]] = []
        if prep["include_thoughts"] and thought_text:
            parts.append({"text": thought_text, "thought": True})
        if clean_text or not tool_calls:
            parts.append({"text": clean_text})
        for tc in tool_calls:
            parts.append({"functionCall": {"id": tc["id"], "name": tc["name"], "args": tc["arguments"]}})

        response_id = str(summary.get("responseId") or f"ga_{uuid.uuid4().hex[:16]}")
        payload = build_vertex_generate_response(
            parts=parts,
            model_version=prep["canonical_model"],
            response_id=response_id,
            create_time=create_time,
            finish_reason="STOP",
            usage_metadata=build_usage_metadata(prep["prompt"], answer_text, thought_text),
        )
        self._send_json(200, payload)
        return 200

    def _write_http_chunk(self, data: bytes, use_chunked: bool) -> None:
        if not data:
            return
        if use_chunked:
            self.wfile.write(f"{len(data):x}\r\n".encode("ascii"))
            self.wfile.write(data)
            self.wfile.write(b"\r\n")
        else:
            self.wfile.write(data)
        self.wfile.flush()

    def _handle_stream_generate_content(
        self,
        route: dict[str, Any],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        sse: bool,
    ) -> int:
        committed_ref = [False]
        return self._run_with_account_failover(
            state,
            cookie_str,
            lambda st, ck, _acct: self._handle_stream_generate_content_once(
                route, body, cfg, st, ck, sse=sse, committed_ref=committed_ref
            ),
            committed_ref=committed_ref,
            model_hint=str(route.get("model") or ""),
        )

    def _handle_stream_generate_content_once(
        self,
        route: dict[str, Any],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        sse: bool,
        committed_ref: list[bool] | None = None,
    ) -> int:
        prep = self._prepare_upstream_turn(route, body, cfg, state, cookie_str)
        attachments, cookie_str = self._upload_prep_attachments(prep, state, cookie_str, protocol="vertex")
        create_time = _utc_iso_now()
        response_id = f"ga_{uuid.uuid4().hex[:16]}"
        use_chunked = self.request_version >= "HTTP/1.1"

        tracker = IncrementalFrameDeltaTracker()
        stop_filter = StopSequenceFilter(prep["stop_sequences"])
        tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
        cancel_event = threading.Event()
        headers_committed = False
        first_array_item = True
        client_disconnected = False
        emitted_answer_parts: list[str] = []
        emitted_thought_parts: list[str] = []

        def _commit_stream_headers() -> None:
            nonlocal headers_committed
            if headers_committed:
                return
            self.send_response(200)
            self._add_cors_headers()
            if sse:
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            else:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            if use_chunked:
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Connection", "close")
            self.end_headers()
            headers_committed = True
            if committed_ref is not None:
                committed_ref[0] = True
            if not sse:
                self._write_http_chunk(b"[\n", use_chunked)

        def _emit_chunk(payload: dict[str, Any]) -> None:
            nonlocal first_array_item, client_disconnected
            _commit_stream_headers()
            encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            try:
                if sse:
                    self._write_http_chunk(f"data: {encoded}\r\n\r\n".encode("utf-8"), use_chunked)
                else:
                    prefix = "" if first_array_item else ",\n"
                    first_array_item = False
                    self._write_http_chunk(f"{prefix}{encoded}".encode("utf-8"), use_chunked)
            except (BrokenPipeError, ConnectionResetError, OSError):
                client_disconnected = True
                cancel_event.set()

        def _on_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            nonlocal response_id
            if cancel_event.is_set():
                return
            if snap.get("responseId"):
                response_id = str(snap["responseId"])
            thought_delta, text_delta = tracker.next_deltas(snap)
            if thought_delta:
                emitted_thought_parts.append(thought_delta)
            parts: list[dict[str, Any]] = []
            if prep["include_thoughts"] and thought_delta:
                parts.append({"text": thought_delta, "thought": True})
            if text_delta:
                filtered = stop_filter.push(text_delta)
                if filtered:
                    vis_delta, ready_calls = tc_parser.feed(filtered)
                    if vis_delta:
                        emitted_answer_parts.append(vis_delta)
                        parts.append({"text": vis_delta})
                    for tc in ready_calls:
                        parts.append({"functionCall": {"id": tc["id"], "name": tc["name"], "args": tc["arguments"]}})
                if stop_filter.stopped:
                    cancel_event.set()
            if parts:
                _emit_chunk(
                    build_vertex_generate_response(
                        parts=parts,
                        model_version=prep["canonical_model"],
                        response_id=response_id,
                        create_time=create_time,
                    )
                )

        result = ga.stream_gemini_turn(
            prep["prompt"],
            state,
            cookie_str,
            model=prep["bg3_model"],
            mode_id=prep["mode_id"],
            effort=prep["effort"],
            transport=prep["transport"],
            feature_mode=prep["feature_mode"],
            conversation_id=prep["conversation_id"],
            timeout=self.server.upstream_timeout,
            allow_unauth=self.server.allow_unauth_upstream,
            persist_conversation=False,
            attachments=attachments or None,
            on_frame=_on_frame,
            cancel_event=cancel_event,
        )

        if client_disconnected:
            self.close_connection = True
            return 499

        upstream_failed = self._upstream_failed(result) and not stop_filter.stopped
        # 若尚未提交 HTTP 200 头就失败，返回真正的 Vertex HTTP 错误码与 JSON 错误体
        if not headers_committed and upstream_failed:
            raise map_upstream_error_to_vertex(result)

        summary = result.get("summary") or {}
        if summary.get("responseId"):
            response_id = str(summary["responseId"])

        tail_raw_parts: list[str] = []
        if not stop_filter.stopped:
            summary_text = str(summary.get("text") or "")
            if summary_text:
                _, rem_delta = tracker.next_deltas({"text": summary_text})
                if rem_delta:
                    filtered_rem = stop_filter.push(rem_delta)
                    if filtered_rem:
                        tail_raw_parts.append(filtered_rem)
            flushed = stop_filter.flush()
            if flushed:
                tail_raw_parts.append(flushed)
            if not tracker.emitted_text and not tail_raw_parts and summary_text and not stop_filter.stopped:
                sf2 = StopSequenceFilter(prep["stop_sequences"])
                fallback_out = sf2.push(summary_text) + sf2.flush()
                if fallback_out:
                    tail_raw_parts.append(fallback_out)

        tail_vis_parts: list[str] = []
        tail_tool_calls: list[dict[str, Any]] = []
        raw_tail_joined = "".join(tail_raw_parts)
        if raw_tail_joined:
            v1, c1 = tc_parser.feed(raw_tail_joined)
            if v1:
                tail_vis_parts.append(v1)
            tail_tool_calls.extend(c1)
        v2, c2 = tc_parser.flush()
        if v2:
            tail_vis_parts.append(v2)
        tail_tool_calls.extend(c2)

        tail_text = "".join(tail_vis_parts)
        if tail_text:
            emitted_answer_parts.append(tail_text)

        full_answer = "".join(emitted_answer_parts)
        full_thought = "".join(emitted_thought_parts) or "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)
        final_parts: list[dict[str, Any]] = []
        if not headers_committed and prep["include_thoughts"] and full_thought:
            final_parts.append({"text": full_thought, "thought": True})
        if tail_text or (not headers_committed and not tail_tool_calls):
            final_parts.append({"text": tail_text})
        for tc in tail_tool_calls:
            final_parts.append({"functionCall": {"id": tc["id"], "name": tc["name"], "args": tc["arguments"]}})
        if not final_parts:
            final_parts.append({"text": ""})

        finish_reason = "OTHER" if upstream_failed else "STOP"
        _emit_chunk(
            build_vertex_generate_response(
                parts=final_parts,
                model_version=prep["canonical_model"],
                response_id=response_id,
                create_time=create_time,
                finish_reason=finish_reason,
                usage_metadata=build_usage_metadata(prep["prompt"], full_answer, full_thought),
            )
        )

        try:
            if not sse:
                self._write_http_chunk(b"\n]\n", use_chunked)
            if use_chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return 499

        if upstream_failed:
            return map_upstream_error_to_vertex(result).http_code
        return 200

    def _prepare_compat_protocol_turn(
        self,
        protocol: str,
        compile_fn: Callable[..., dict[str, Any]],
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> dict[str, Any]:
        if not state.get("logged_in") and not cookie_str and not self.server.allow_unauth_upstream:
            raise mb.ProtocolApiError(
                protocol,
                401,
                "authentication_error",
                "Gemini Agent backend is not logged in. Run `agx login` first.",
            )
        default_model = self.server.default_model or str(cfg.get("default_model") or "")
        raw_model = str(body.get("model") or "")
        bg3_model, mode_id, canonical_model, inferred_effort, _ = self._resolve_model_with_suffix(
            raw_model, state, default_model
        )
        default_effort = self.server.default_effort or str(cfg.get("default_effort") or "")
        header_effort = (self.headers.get("x-agx-effort") or "").strip()
        plan = compile_fn(
            body,
            default_effort=default_effort,
            header_effort=header_effort,
            model_inferred_effort=inferred_effort,
        )
        transport, feature_mode, conv_id = self._resolve_transport_and_feature(
            cfg, state, plan["effort"], protocol=protocol
        )
        return {
            **plan,
            "bg3_model": bg3_model,
            "mode_id": mode_id or None,
            "canonical_model": canonical_model,
            "transport": transport,
            "feature_mode": feature_mode,
            "conversation_id": conv_id,
        }

    def _handle_openai_chat_completions(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> int:
        committed_ref = [False]
        return self._run_with_account_failover(
            state,
            cookie_str,
            lambda st, ck, _acct: self._handle_openai_chat_completions_once(
                body, cfg, st, ck, committed_ref=committed_ref
            ),
            committed_ref=committed_ref,
            model_hint=str(body.get("model") or ""),
        )

    def _handle_openai_chat_completions_once(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        committed_ref: list[bool] | None = None,
    ) -> int:
        prep = self._prepare_compat_protocol_turn(
            "openai", mb.compile_openai_chat_to_prompt, body, cfg, state, cookie_str
        )
        attachments, cookie_str = self._upload_prep_attachments(prep, state, cookie_str, protocol="openai")
        chat_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created_ts = int(time.time())
        canonical_model = prep["canonical_model"]

        if not prep["stream"]:
            result = ga.stream_gemini_turn(
                prep["prompt"],
                state,
                cookie_str,
                model=prep["bg3_model"],
                mode_id=prep["mode_id"],
                effort=prep["effort"],
                transport=prep["transport"],
                feature_mode=prep["feature_mode"],
                conversation_id=prep["conversation_id"],
                timeout=self.server.upstream_timeout,
                allow_unauth=self.server.allow_unauth_upstream,
                persist_conversation=False,
                attachments=attachments or None,
            )
            if self._upstream_failed(result):
                raise map_upstream_error_to_vertex(result)

            summary = result["summary"]
            if summary.get("responseId"):
                chat_id = f"chatcmpl-{summary['responseId']}"
            raw_answer = str(summary.get("text") or "")
            if prep["stop_sequences"]:
                sf = StopSequenceFilter(prep["stop_sequences"])
                raw_answer = sf.push(raw_answer) + sf.flush()
            thought_text = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)

            tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
            v1, c1 = tc_parser.feed(raw_answer)
            v2, c2 = tc_parser.flush()
            clean_text = v1 + v2
            tool_calls = c1 + c2

            msg_obj: dict[str, Any] = {
                "role": "assistant",
                "content": clean_text if (clean_text or not tool_calls) else None,
            }
            if prep["include_thoughts"] and thought_text:
                msg_obj["reasoning_content"] = thought_text
            if tool_calls:
                msg_obj["tool_calls"] = [
                    {
                        "id": tc["id"],
                        "type": "function",
                        "function": {"name": tc["name"], "arguments": tc["arguments_json"]},
                    }
                    for tc in tool_calls
                ]

            p_tok = estimate_tokens(prep["prompt"])
            c_tok = estimate_tokens(clean_text) + sum(estimate_tokens(tc["arguments_json"]) for tc in tool_calls)
            t_tok = estimate_tokens(thought_text) if thought_text else 0
            payload = {
                "id": chat_id,
                "object": "chat.completion",
                "created": created_ts,
                "model": canonical_model,
                "choices": [
                    {
                        "index": 0,
                        "message": msg_obj,
                        "finish_reason": "tool_calls" if tool_calls else "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok + t_tok,
                    "total_tokens": p_tok + c_tok + t_tok,
                    "completion_tokens_details": {"reasoning_tokens": t_tok},
                },
            }
            self._send_json(200, payload)
            return 200

        # SSE 流式模式
        use_chunked = self.request_version >= "HTTP/1.1"
        tracker = IncrementalFrameDeltaTracker()
        stop_filter = StopSequenceFilter(prep["stop_sequences"])
        tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
        cancel_event = threading.Event()
        headers_committed = False
        client_disconnected = False
        emitted_answer_parts: list[str] = []
        emitted_thought_parts: list[str] = []
        next_tool_idx = 0

        def _commit_headers_and_role() -> None:
            nonlocal headers_committed
            if headers_committed:
                return
            self.send_response(200)
            self._add_cors_headers()
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Accel-Buffering", "no")
            if use_chunked:
                self.send_header("Transfer-Encoding", "chunked")
            else:
                self.send_header("Connection", "close")
            self.end_headers()
            headers_committed = True
            if committed_ref is not None:
                committed_ref[0] = True
            role_chunk = {
                "id": chat_id,
                "object": "chat.completion.chunk",
                "created": created_ts,
                "model": canonical_model,
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}],
            }
            enc = json.dumps(role_chunk, ensure_ascii=False, separators=(",", ":"))
            self._write_http_chunk(f"data: {enc}\n\n".encode("utf-8"), use_chunked)

        def _emit_delta(delta_obj: dict[str, Any], finish_reason: str | None = None) -> None:
            nonlocal client_disconnected
            if client_disconnected:
                return
            try:
                _commit_headers_and_role()
                chunk_payload = {
                    "id": chat_id,
                    "object": "chat.completion.chunk",
                    "created": created_ts,
                    "model": canonical_model,
                    "choices": [{"index": 0, "delta": delta_obj, "finish_reason": finish_reason}],
                }
                enc = json.dumps(chunk_payload, ensure_ascii=False, separators=(",", ":"))
                self._write_http_chunk(f"data: {enc}\n\n".encode("utf-8"), use_chunked)
            except (BrokenPipeError, ConnectionResetError, OSError):
                client_disconnected = True
                cancel_event.set()

        def _emit_tool_calls(calls: list[dict[str, Any]]) -> None:
            nonlocal next_tool_idx
            for tc in calls:
                _emit_delta({
                    "tool_calls": [
                        {
                            "index": next_tool_idx,
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["name"], "arguments": tc["arguments_json"]},
                        }
                    ]
                })
                next_tool_idx += 1

        def _on_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            if cancel_event.is_set():
                return
            thought_delta, text_delta = tracker.next_deltas(snap)
            if thought_delta:
                emitted_thought_parts.append(thought_delta)
                if prep["include_thoughts"]:
                    _emit_delta({"reasoning_content": thought_delta})
            if text_delta:
                filtered = stop_filter.push(text_delta)
                if filtered:
                    vis_delta, ready_calls = tc_parser.feed(filtered)
                    if vis_delta:
                        emitted_answer_parts.append(vis_delta)
                        _emit_delta({"content": vis_delta})
                    if ready_calls:
                        _emit_tool_calls(ready_calls)
                if stop_filter.stopped:
                    cancel_event.set()

        result = ga.stream_gemini_turn(
            prep["prompt"],
            state,
            cookie_str,
            model=prep["bg3_model"],
            mode_id=prep["mode_id"],
            effort=prep["effort"],
            transport=prep["transport"],
            feature_mode=prep["feature_mode"],
            conversation_id=prep["conversation_id"],
            timeout=self.server.upstream_timeout,
            allow_unauth=self.server.allow_unauth_upstream,
            persist_conversation=False,
            attachments=attachments or None,
            on_frame=_on_frame,
            cancel_event=cancel_event,
        )

        if client_disconnected:
            self.close_connection = True
            return 499

        upstream_failed = self._upstream_failed(result) and not stop_filter.stopped
        if not headers_committed and upstream_failed:
            raise map_upstream_error_to_vertex(result)

        summary = result.get("summary") or {}
        if not headers_committed and prep["include_thoughts"]:
            full_t = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)
            if full_t:
                emitted_thought_parts.append(full_t)
                _emit_delta({"reasoning_content": full_t})

        tail_raw: list[str] = []
        if not stop_filter.stopped:
            summary_text = str(summary.get("text") or "")
            if summary_text:
                _, rem_delta = tracker.next_deltas({"text": summary_text})
                if rem_delta:
                    f_rem = stop_filter.push(rem_delta)
                    if f_rem:
                        tail_raw.append(f_rem)
            flushed = stop_filter.flush()
            if flushed:
                tail_raw.append(flushed)
            if not tracker.emitted_text and not tail_raw and summary_text and not stop_filter.stopped:
                sf2 = StopSequenceFilter(prep["stop_sequences"])
                fb = sf2.push(summary_text) + sf2.flush()
                if fb:
                    tail_raw.append(fb)

        raw_joined = "".join(tail_raw)
        if raw_joined:
            v1, c1 = tc_parser.feed(raw_joined)
            if v1:
                emitted_answer_parts.append(v1)
                _emit_delta({"content": v1})
            if c1:
                _emit_tool_calls(c1)
        v2, c2 = tc_parser.flush()
        if v2:
            emitted_answer_parts.append(v2)
            _emit_delta({"content": v2})
        if c2:
            _emit_tool_calls(c2)

        if upstream_failed:
            v_err = map_upstream_error_to_vertex(result)
            err_chunk = {
                "error": {
                    "message": v_err.message,
                    "type": mb.map_http_code_to_error_type("openai", v_err.http_code),
                    "param": None,
                    "code": v_err.rpc_status.lower(),
                }
            }
            try:
                if not client_disconnected:
                    enc_e = json.dumps(err_chunk, ensure_ascii=False, separators=(",", ":"))
                    self._write_http_chunk(f"data: {enc_e}\n\n".encode("utf-8"), use_chunked)
                    self._write_http_chunk(b"data: [DONE]\n\n", use_chunked)
                    if use_chunked:
                        self.wfile.write(b"0\r\n\r\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                return 499
            return v_err.http_code

        finish_reason = "tool_calls" if tc_parser.all_calls else "stop"
        _emit_delta({}, finish_reason=finish_reason)

        if prep["include_usage"] and not client_disconnected:
            p_tok = estimate_tokens(prep["prompt"])
            c_tok = estimate_tokens("".join(emitted_answer_parts)) + sum(
                estimate_tokens(tc["arguments_json"]) for tc in tc_parser.all_calls
            )
            t_tok = estimate_tokens("".join(emitted_thought_parts)) if emitted_thought_parts else 0
            usage_chunk = {
                "id": chat_id,
                "object": "chat.completion.chunk",
                "created": created_ts,
                "model": canonical_model,
                "choices": [],
                "usage": {
                    "prompt_tokens": p_tok,
                    "completion_tokens": c_tok + t_tok,
                    "total_tokens": p_tok + c_tok + t_tok,
                    "completion_tokens_details": {"reasoning_tokens": t_tok},
                },
            }
            try:
                enc_u = json.dumps(usage_chunk, ensure_ascii=False, separators=(",", ":"))
                self._write_http_chunk(f"data: {enc_u}\n\n".encode("utf-8"), use_chunked)
            except (BrokenPipeError, ConnectionResetError, OSError):
                client_disconnected = True

        try:
            if not client_disconnected:
                self._write_http_chunk(b"data: [DONE]\n\n", use_chunked)
                if use_chunked:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return 499

        if upstream_failed:
            return map_upstream_error_to_vertex(result).http_code
        return 200

    def _handle_openai_responses(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> int:
        committed_ref = [False]
        return self._run_with_account_failover(
            state,
            cookie_str,
            lambda st, ck, _acct: self._handle_openai_responses_once(
                body, cfg, st, ck, committed_ref=committed_ref
            ),
            committed_ref=committed_ref,
            model_hint=str(body.get("model") or ""),
        )

    def _handle_openai_responses_once(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        committed_ref: list[bool] | None = None,
    ) -> int:
        prep = self._prepare_compat_protocol_turn(
            "openai", mb.compile_openai_responses_to_prompt, body, cfg, state, cookie_str
        )
        attachments, cookie_str = self._upload_prep_attachments(prep, state, cookie_str, protocol="openai")
        resp_id = f"resp_{uuid.uuid4().hex[:24]}"
        created_ts = int(time.time())
        canonical_model = prep["canonical_model"]

        def _build_full_response_payload(
            clean_text: str,
            thought_text: str,
            tool_calls: list[dict[str, Any]],
            *,
            rs_id: str = "",
            msg_id: str = "",
            fc_ids: list[str] | None = None,
        ) -> dict[str, Any]:
            output_items: list[dict[str, Any]] = []
            if prep["include_thoughts"] and thought_text:
                output_items.append({
                    "id": rs_id or f"rs_{uuid.uuid4().hex[:20]}",
                    "type": "reasoning",
                    "summary": [{"type": "summary_text", "text": thought_text}],
                })
            if clean_text or not tool_calls:
                output_items.append({
                    "id": msg_id or f"msg_{uuid.uuid4().hex[:20]}",
                    "type": "message",
                    "status": "completed",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": clean_text, "annotations": []}],
                })
            for idx, tc in enumerate(tool_calls):
                fid = (fc_ids[idx] if (fc_ids and idx < len(fc_ids)) else "") or f"fc_{uuid.uuid4().hex[:20]}"
                output_items.append({
                    "id": fid,
                    "type": "function_call",
                    "status": "completed",
                    "call_id": tc["id"],
                    "name": tc["name"],
                    "arguments": tc["arguments_json"],
                })
            p_tok = estimate_tokens(prep["prompt"])
            c_tok = estimate_tokens(clean_text) + sum(estimate_tokens(tc["arguments_json"]) for tc in tool_calls)
            t_tok = estimate_tokens(thought_text) if thought_text else 0
            return {
                "id": resp_id,
                "object": "response",
                "created_at": created_ts,
                "status": "completed",
                "model": canonical_model,
                "output": output_items,
                "output_text": clean_text,
                "usage": {
                    "input_tokens": p_tok,
                    "output_tokens": c_tok + t_tok,
                    "total_tokens": p_tok + c_tok + t_tok,
                    "output_tokens_details": {"reasoning_tokens": t_tok},
                },
            }

        if not prep["stream"]:
            result = ga.stream_gemini_turn(
                prep["prompt"],
                state,
                cookie_str,
                model=prep["bg3_model"],
                mode_id=prep["mode_id"],
                effort=prep["effort"],
                transport=prep["transport"],
                feature_mode=prep["feature_mode"],
                conversation_id=prep["conversation_id"],
                timeout=self.server.upstream_timeout,
                allow_unauth=self.server.allow_unauth_upstream,
                persist_conversation=False,
                attachments=attachments or None,
            )
            if self._upstream_failed(result):
                raise map_upstream_error_to_vertex(result)
            summary = result["summary"]
            raw_answer = str(summary.get("text") or "")
            matched_stop_seq: str | None = None
            if prep["stop_sequences"]:
                sf = StopSequenceFilter(prep["stop_sequences"])
                raw_answer = sf.push(raw_answer) + sf.flush()
                if sf.stopped:
                    matched_stop_seq = sf.matched_sequence
            thought_text = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)
            tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
            v1, c1 = tc_parser.feed(raw_answer)
            v2, c2 = tc_parser.flush()
            self._send_json(200, _build_full_response_payload(v1 + v2, thought_text, c1 + c2))
            return 200

        # OpenAI Responses SSE 流式模式
        use_chunked = self.request_version >= "HTTP/1.1"
        tracker = IncrementalFrameDeltaTracker()
        stop_filter = StopSequenceFilter(prep["stop_sequences"])
        tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
        cancel_event = threading.Event()
        headers_committed = False
        client_disconnected = False
        seq_num = 0
        out_idx = 0
        cur_rs_id = ""
        rs_open = False
        rs_idx = -1
        cur_rs_parts: list[str] = []
        cur_msg_id = ""
        msg_open = False
        msg_idx = -1
        cur_msg_parts: list[str] = []
        streamed_output_items: list[dict[str, Any]] = []
        emitted_thought_parts: list[str] = []
        emitted_answer_parts: list[str] = []

        def _send_event(ev_type: str, payload: dict[str, Any]) -> None:
            nonlocal headers_committed, client_disconnected, seq_num
            if client_disconnected:
                return
            try:
                if not headers_committed:
                    self.send_response(200)
                    self._add_cors_headers()
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("X-Accel-Buffering", "no")
                    if use_chunked:
                        self.send_header("Transfer-Encoding", "chunked")
                    else:
                        self.send_header("Connection", "close")
                    self.end_headers()
                    headers_committed = True
                    if committed_ref is not None:
                        committed_ref[0] = True
                    base_resp = {
                        "id": resp_id,
                        "object": "response",
                        "created_at": created_ts,
                        "status": "in_progress",
                        "model": canonical_model,
                        "output": [],
                    }
                    for init_ev in ("response.created", "response.in_progress"):
                        init_body = {"type": init_ev, "sequence_number": seq_num, "response": base_resp}
                        seq_num += 1
                        enc_i = json.dumps(init_body, ensure_ascii=False, separators=(",", ":"))
                        self._write_http_chunk(f"event: {init_ev}\ndata: {enc_i}\n\n".encode("utf-8"), use_chunked)

                event_obj = {"type": ev_type, "sequence_number": seq_num, **payload}
                seq_num += 1
                enc = json.dumps(event_obj, ensure_ascii=False, separators=(",", ":"))
                self._write_http_chunk(f"event: {ev_type}\ndata: {enc}\n\n".encode("utf-8"), use_chunked)
            except (BrokenPipeError, ConnectionResetError, OSError):
                client_disconnected = True
                cancel_event.set()

        def _close_reasoning_if_open() -> None:
            nonlocal rs_open
            if not rs_open:
                return
            seg_t = "".join(cur_rs_parts)
            done_item = {"id": cur_rs_id, "type": "reasoning", "summary": [{"type": "summary_text", "text": seg_t}]}
            _send_event("response.reasoning_summary_text.done", {"item_id": cur_rs_id, "output_index": rs_idx, "summary_index": 0, "text": seg_t})
            _send_event("response.reasoning_summary_part.done", {"item_id": cur_rs_id, "output_index": rs_idx, "summary_index": 0, "part": {"type": "summary_text", "text": seg_t}})
            _send_event("response.output_item.done", {"output_index": rs_idx, "item": done_item})
            streamed_output_items.append(done_item)
            cur_rs_parts.clear()
            rs_open = False

        def _close_message_if_open() -> None:
            nonlocal msg_open
            if not msg_open:
                return
            seg_a = "".join(cur_msg_parts)
            done_item = {"id": cur_msg_id, "type": "message", "status": "completed", "role": "assistant", "content": [{"type": "output_text", "text": seg_a, "annotations": []}]}
            _send_event("response.output_text.done", {"item_id": cur_msg_id, "output_index": msg_idx, "content_index": 0, "text": seg_a})
            _send_event("response.content_part.done", {"item_id": cur_msg_id, "output_index": msg_idx, "content_index": 0, "part": {"type": "output_text", "text": seg_a, "annotations": []}})
            _send_event("response.output_item.done", {"output_index": msg_idx, "item": done_item})
            streamed_output_items.append(done_item)
            cur_msg_parts.clear()
            msg_open = False

        def _emit_thought(delta_t: str) -> None:
            nonlocal rs_open, rs_idx, out_idx, cur_rs_id
            emitted_thought_parts.append(delta_t)
            if not prep["include_thoughts"]:
                return
            _close_message_if_open()
            if not rs_open:
                cur_rs_id = f"rs_{uuid.uuid4().hex[:20]}"
                rs_idx = out_idx
                out_idx += 1
                rs_open = True
                cur_rs_parts.clear()
                _send_event("response.output_item.added", {"output_index": rs_idx, "item": {"id": cur_rs_id, "type": "reasoning", "summary": []}})
                _send_event("response.reasoning_summary_part.added", {"item_id": cur_rs_id, "output_index": rs_idx, "summary_index": 0, "part": {"type": "summary_text", "text": ""}})
            cur_rs_parts.append(delta_t)
            _send_event("response.reasoning_summary_text.delta", {"item_id": cur_rs_id, "output_index": rs_idx, "summary_index": 0, "delta": delta_t})

        def _emit_text(delta_a: str) -> None:
            nonlocal msg_open, msg_idx, out_idx, cur_msg_id
            _close_reasoning_if_open()
            emitted_answer_parts.append(delta_a)
            if not msg_open:
                cur_msg_id = f"msg_{uuid.uuid4().hex[:20]}"
                msg_idx = out_idx
                out_idx += 1
                msg_open = True
                cur_msg_parts.clear()
                _send_event("response.output_item.added", {"output_index": msg_idx, "item": {"id": cur_msg_id, "type": "message", "status": "in_progress", "role": "assistant", "content": []}})
                _send_event("response.content_part.added", {"item_id": cur_msg_id, "output_index": msg_idx, "content_index": 0, "part": {"type": "output_text", "text": "", "annotations": []}})
            cur_msg_parts.append(delta_a)
            _send_event("response.output_text.delta", {"item_id": cur_msg_id, "output_index": msg_idx, "content_index": 0, "delta": delta_a})

        def _emit_fcalls(calls: list[dict[str, Any]]) -> None:
            nonlocal out_idx
            _close_reasoning_if_open()
            _close_message_if_open()
            for tc in calls:
                fid = f"fc_{uuid.uuid4().hex[:20]}"
                c_idx = out_idx
                out_idx += 1
                done_fc = {"id": fid, "type": "function_call", "status": "completed", "call_id": tc["id"], "name": tc["name"], "arguments": tc["arguments_json"]}
                _send_event("response.output_item.added", {"output_index": c_idx, "item": {"id": fid, "type": "function_call", "status": "in_progress", "call_id": tc["id"], "name": tc["name"], "arguments": ""}})
                _send_event("response.function_call_arguments.delta", {"item_id": fid, "output_index": c_idx, "delta": tc["arguments_json"]})
                _send_event("response.function_call_arguments.done", {"item_id": fid, "output_index": c_idx, "arguments": tc["arguments_json"]})
                _send_event("response.output_item.done", {"output_index": c_idx, "item": done_fc})
                streamed_output_items.append(done_fc)

        def _on_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            if cancel_event.is_set():
                return
            t_d, a_d = tracker.next_deltas(snap)
            if t_d:
                _emit_thought(t_d)
            if a_d:
                filtered = stop_filter.push(a_d)
                if filtered:
                    vis_d, r_calls = tc_parser.feed(filtered)
                    if vis_d:
                        _emit_text(vis_d)
                    if r_calls:
                        _emit_fcalls(r_calls)
                if stop_filter.stopped:
                    cancel_event.set()

        result = ga.stream_gemini_turn(
            prep["prompt"],
            state,
            cookie_str,
            model=prep["bg3_model"],
            mode_id=prep["mode_id"],
            effort=prep["effort"],
            transport=prep["transport"],
            feature_mode=prep["feature_mode"],
            conversation_id=prep["conversation_id"],
            timeout=self.server.upstream_timeout,
            allow_unauth=self.server.allow_unauth_upstream,
            persist_conversation=False,
            attachments=attachments or None,
            on_frame=_on_frame,
            cancel_event=cancel_event,
        )

        if client_disconnected:
            self.close_connection = True
            return 499

        upstream_failed = self._upstream_failed(result) and not stop_filter.stopped
        if not headers_committed and upstream_failed:
            raise map_upstream_error_to_vertex(result)

        summary = result.get("summary") or {}
        if not emitted_thought_parts and prep["include_thoughts"]:
            ft = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)
            if ft:
                _emit_thought(ft)

        tail_raw: list[str] = []
        if not stop_filter.stopped:
            summary_text = str(summary.get("text") or "")
            if summary_text:
                _, rem_delta = tracker.next_deltas({"text": summary_text})
                if rem_delta:
                    fr = stop_filter.push(rem_delta)
                    if fr:
                        tail_raw.append(fr)
            fl = stop_filter.flush()
            if fl:
                tail_raw.append(fl)
            if not tracker.emitted_text and not tail_raw and summary_text and not stop_filter.stopped:
                sf2 = StopSequenceFilter(prep["stop_sequences"])
                fb = sf2.push(summary_text) + sf2.flush()
                if fb:
                    tail_raw.append(fb)

        rj = "".join(tail_raw)
        if rj:
            v1, c1 = tc_parser.feed(rj)
            if v1:
                _emit_text(v1)
            if c1:
                _emit_fcalls(c1)
        v2, c2 = tc_parser.flush()
        if v2:
            _emit_text(v2)
        if c2:
            _emit_fcalls(c2)

        if upstream_failed:
            _close_reasoning_if_open()
            _close_message_if_open()
            v_err = map_upstream_error_to_vertex(result)
            failed_resp = {
                "id": resp_id,
                "object": "response",
                "created_at": created_ts,
                "status": "failed",
                "model": canonical_model,
                "output": streamed_output_items,
                "error": {
                    "code": v_err.rpc_status.lower(),
                    "message": v_err.message,
                },
            }
            _send_event("response.failed", {"response": failed_resp})
            try:
                if not client_disconnected and use_chunked:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                return 499
            return v_err.http_code

        if not streamed_output_items and not msg_open and not tc_parser.all_calls:
            _emit_text("")
        _close_reasoning_if_open()
        _close_message_if_open()

        final_resp = _build_full_response_payload(
            "".join(emitted_answer_parts),
            "".join(emitted_thought_parts),
            tc_parser.all_calls,
        )
        final_resp["output"] = streamed_output_items
        _send_event("response.completed", {"response": final_resp})

        try:
            if not client_disconnected and use_chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return 499

        if upstream_failed:
            return map_upstream_error_to_vertex(result).http_code
        return 200

    def _handle_anthropic_messages(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
    ) -> int:
        committed_ref = [False]
        return self._run_with_account_failover(
            state,
            cookie_str,
            lambda st, ck, _acct: self._handle_anthropic_messages_once(
                body, cfg, st, ck, committed_ref=committed_ref
            ),
            committed_ref=committed_ref,
            model_hint=str(body.get("model") or ""),
        )

    def _handle_anthropic_messages_once(
        self,
        body: dict[str, Any],
        cfg: dict[str, Any],
        state: dict[str, Any],
        cookie_str: str,
        *,
        committed_ref: list[bool] | None = None,
    ) -> int:
        prep = self._prepare_compat_protocol_turn(
            "anthropic", mb.compile_anthropic_messages_to_prompt, body, cfg, state, cookie_str
        )
        attachments, cookie_str = self._upload_prep_attachments(prep, state, cookie_str, protocol="anthropic")
        msg_id = f"msg_{uuid.uuid4().hex[:24]}"
        canonical_model = prep["canonical_model"]
        input_toks = estimate_tokens(prep["prompt"])

        if not prep["stream"]:
            result = ga.stream_gemini_turn(
                prep["prompt"],
                state,
                cookie_str,
                model=prep["bg3_model"],
                mode_id=prep["mode_id"],
                effort=prep["effort"],
                transport=prep["transport"],
                feature_mode=prep["feature_mode"],
                conversation_id=prep["conversation_id"],
                timeout=self.server.upstream_timeout,
                allow_unauth=self.server.allow_unauth_upstream,
                persist_conversation=False,
                attachments=attachments or None,
            )
            if self._upstream_failed(result):
                raise map_upstream_error_to_vertex(result)

            summary = result["summary"]
            raw_answer = str(summary.get("text") or "")
            matched_stop_seq: str | None = None
            if prep["stop_sequences"]:
                sf = StopSequenceFilter(prep["stop_sequences"])
                raw_answer = sf.push(raw_answer) + sf.flush()
                if sf.stopped:
                    matched_stop_seq = sf.matched_sequence
            thought_text = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)

            tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
            v1, c1 = tc_parser.feed(raw_answer)
            v2, c2 = tc_parser.flush()
            clean_text = v1 + v2
            tool_calls = c1 + c2

            content_blocks: list[dict[str, Any]] = []
            if prep["include_thoughts"] and thought_text:
                content_blocks.append({
                    "type": "thinking",
                    "thinking": thought_text,
                    "signature": "agx-sig-v1",
                })
            if clean_text or not tool_calls:
                content_blocks.append({"type": "text", "text": clean_text})
            for tc in tool_calls:
                content_blocks.append({
                    "type": "tool_use",
                    "id": tc["anthropic_id"],
                    "name": tc["name"],
                    "input": tc["arguments"],
                })

            out_toks = (
                estimate_tokens(clean_text)
                + (estimate_tokens(thought_text) if (prep["include_thoughts"] and thought_text) else 0)
                + sum(estimate_tokens(tc["arguments_json"]) for tc in tool_calls)
            )
            payload = {
                "id": msg_id,
                "type": "message",
                "role": "assistant",
                "model": canonical_model,
                "content": content_blocks,
                "stop_reason": "tool_use" if tool_calls else ("stop_sequence" if matched_stop_seq else "end_turn"),
                "stop_sequence": None if tool_calls else matched_stop_seq,
                "usage": {
                    "input_tokens": input_toks,
                    "output_tokens": max(1, out_toks),
                },
            }
            self._send_json(200, payload)
            return 200

        # Anthropic SSE 流式模式
        use_chunked = self.request_version >= "HTTP/1.1"
        tracker = IncrementalFrameDeltaTracker()
        stop_filter = StopSequenceFilter(prep["stop_sequences"])
        tc_parser = mb.StreamingToolCallParser(prep["tool_nonce"], prep["allowed_tool_names"])
        cancel_event = threading.Event()
        headers_committed = False
        client_disconnected = False
        next_block_idx = 0
        active_block_type: str | None = None
        active_block_idx: int = -1
        emitted_thought_parts: list[str] = []
        emitted_answer_parts: list[str] = []

        def _write_sse_event(ev_name: str, obj: dict[str, Any]) -> None:
            nonlocal headers_committed, client_disconnected
            if client_disconnected:
                return
            try:
                if not headers_committed:
                    self.send_response(200)
                    self._add_cors_headers()
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.send_header("X-Accel-Buffering", "no")
                    if use_chunked:
                        self.send_header("Transfer-Encoding", "chunked")
                    else:
                        self.send_header("Connection", "close")
                    self.end_headers()
                    headers_committed = True
                    if committed_ref is not None:
                        committed_ref[0] = True
                    msg_start = {
                        "type": "message_start",
                        "message": {
                            "id": msg_id,
                            "type": "message",
                            "role": "assistant",
                            "model": canonical_model,
                            "content": [],
                            "stop_reason": None,
                            "stop_sequence": None,
                            "usage": {"input_tokens": input_toks, "output_tokens": 1},
                        },
                    }
                    enc_ms = json.dumps(msg_start, ensure_ascii=False, separators=(",", ":"))
                    self._write_http_chunk(f"event: message_start\ndata: {enc_ms}\n\n".encode("utf-8"), use_chunked)
                    self._write_http_chunk(b'event: ping\ndata: {"type":"ping"}\n\n', use_chunked)

                enc = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                self._write_http_chunk(f"event: {ev_name}\ndata: {enc}\n\n".encode("utf-8"), use_chunked)
            except (BrokenPipeError, ConnectionResetError, OSError):
                client_disconnected = True
                cancel_event.set()

        def _close_active_block() -> None:
            nonlocal active_block_type, active_block_idx
            if active_block_type is None:
                return
            if active_block_type == "thinking":
                _write_sse_event(
                    "content_block_delta",
                    {
                        "type": "content_block_delta",
                        "index": active_block_idx,
                        "delta": {"type": "signature_delta", "signature": "agx-sig-v1"},
                    },
                )
            _write_sse_event("content_block_stop", {"type": "content_block_stop", "index": active_block_idx})
            active_block_type = None
            active_block_idx = -1

        def _emit_thinking_delta(td: str) -> None:
            nonlocal next_block_idx, active_block_type, active_block_idx
            emitted_thought_parts.append(td)
            if not prep["include_thoughts"]:
                return
            if active_block_type != "thinking":
                _close_active_block()
                active_block_idx = next_block_idx
                next_block_idx += 1
                active_block_type = "thinking"
                _write_sse_event(
                    "content_block_start",
                    {
                        "type": "content_block_start",
                        "index": active_block_idx,
                        "content_block": {"type": "thinking", "thinking": ""},
                    },
                )
            _write_sse_event(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": active_block_idx,
                    "delta": {"type": "thinking_delta", "thinking": td},
                },
            )

        def _emit_text_delta(ad: str) -> None:
            nonlocal next_block_idx, active_block_type, active_block_idx
            emitted_answer_parts.append(ad)
            if active_block_type != "text":
                _close_active_block()
                active_block_idx = next_block_idx
                next_block_idx += 1
                active_block_type = "text"
                _write_sse_event(
                    "content_block_start",
                    {
                        "type": "content_block_start",
                        "index": active_block_idx,
                        "content_block": {"type": "text", "text": ""},
                    },
                )
            _write_sse_event(
                "content_block_delta",
                {
                    "type": "content_block_delta",
                    "index": active_block_idx,
                    "delta": {"type": "text_delta", "text": ad},
                },
            )

        def _emit_tool_use_blocks(calls: list[dict[str, Any]]) -> None:
            nonlocal next_block_idx
            _close_active_block()
            for tc in calls:
                b_idx = next_block_idx
                next_block_idx += 1
                _write_sse_event(
                    "content_block_start",
                    {
                        "type": "content_block_start",
                        "index": b_idx,
                        "content_block": {
                            "type": "tool_use",
                            "id": tc["anthropic_id"],
                            "name": tc["name"],
                            "input": {},
                        },
                    },
                )
                _write_sse_event(
                    "content_block_delta",
                    {
                        "type": "content_block_delta",
                        "index": b_idx,
                        "delta": {"type": "input_json_delta", "partial_json": tc["arguments_json"]},
                    },
                )
                _write_sse_event("content_block_stop", {"type": "content_block_stop", "index": b_idx})

        def _on_frame(snap: dict[str, Any], _raw: dict[str, Any]) -> None:
            if cancel_event.is_set():
                return
            t_d, a_d = tracker.next_deltas(snap)
            if t_d:
                _emit_thinking_delta(t_d)
            if a_d:
                filtered = stop_filter.push(a_d)
                if filtered:
                    vis_d, r_calls = tc_parser.feed(filtered)
                    if vis_d:
                        _emit_text_delta(vis_d)
                    if r_calls:
                        _emit_tool_use_blocks(r_calls)
                if stop_filter.stopped:
                    cancel_event.set()

        result = ga.stream_gemini_turn(
            prep["prompt"],
            state,
            cookie_str,
            model=prep["bg3_model"],
            mode_id=prep["mode_id"],
            effort=prep["effort"],
            transport=prep["transport"],
            feature_mode=prep["feature_mode"],
            conversation_id=prep["conversation_id"],
            timeout=self.server.upstream_timeout,
            allow_unauth=self.server.allow_unauth_upstream,
            persist_conversation=False,
            attachments=attachments or None,
            on_frame=_on_frame,
            cancel_event=cancel_event,
        )

        if client_disconnected:
            self.close_connection = True
            return 499

        upstream_failed = self._upstream_failed(result) and not stop_filter.stopped
        if not headers_committed and upstream_failed:
            raise map_upstream_error_to_vertex(result)

        summary = result.get("summary") or {}
        if not emitted_thought_parts and prep["include_thoughts"]:
            ft = "\n".join(str(t) for t in (summary.get("thoughts") or []) if t)
            if ft:
                _emit_thinking_delta(ft)

        tail_raw: list[str] = []
        if not stop_filter.stopped:
            summary_text = str(summary.get("text") or "")
            if summary_text:
                _, rem_delta = tracker.next_deltas({"text": summary_text})
                if rem_delta:
                    fr = stop_filter.push(rem_delta)
                    if fr:
                        tail_raw.append(fr)
            fl = stop_filter.flush()
            if fl:
                tail_raw.append(fl)
            if not tracker.emitted_text and not tail_raw and summary_text and not stop_filter.stopped:
                sf2 = StopSequenceFilter(prep["stop_sequences"])
                fb = sf2.push(summary_text) + sf2.flush()
                if fb:
                    tail_raw.append(fb)

        rj = "".join(tail_raw)
        if rj:
            v1, c1 = tc_parser.feed(rj)
            if v1:
                _emit_text_delta(v1)
            if c1:
                _emit_tool_use_blocks(c1)
        v2, c2 = tc_parser.flush()
        if v2:
            _emit_text_delta(v2)
        if c2:
            _emit_tool_use_blocks(c2)

        if upstream_failed:
            _close_active_block()
            v_err = map_upstream_error_to_vertex(result)
            _write_sse_event(
                "error",
                {
                    "type": "error",
                    "error": {
                        "type": mb.map_http_code_to_error_type("anthropic", v_err.http_code),
                        "message": v_err.message,
                    },
                },
            )
            try:
                if not client_disconnected and use_chunked:
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                return 499
            return v_err.http_code

        if next_block_idx == 0:
            _emit_text_delta("")
        _close_active_block()

        out_toks = (
            estimate_tokens("".join(emitted_answer_parts))
            + (estimate_tokens("".join(emitted_thought_parts)) if (prep["include_thoughts"] and emitted_thought_parts) else 0)
            + sum(estimate_tokens(tc["arguments_json"]) for tc in tc_parser.all_calls)
        )
        matched_seq = None if tc_parser.all_calls else (stop_filter.matched_sequence if stop_filter.stopped else None)
        stop_reason = "tool_use" if tc_parser.all_calls else ("stop_sequence" if matched_seq else "end_turn")
        _write_sse_event(
            "message_delta",
            {
                "type": "message_delta",
                "delta": {"stop_reason": stop_reason, "stop_sequence": matched_seq},
                "usage": {"output_tokens": max(1, out_toks)},
            },
        )
        _write_sse_event("message_stop", {"type": "message_stop"})

        try:
            if not client_disconnected and use_chunked:
                self.wfile.write(b"0\r\n\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return 499

        if upstream_failed:
            return map_upstream_error_to_vertex(result).http_code
        return 200


class VertexGatewayController:
    """可嵌入 TUI 或 CLI 前台运行的本地 Vertex AI 网关生命周期控制器。"""

    def __init__(self, on_log: Callable[[dict[str, Any]], None] | None = None) -> None:
        self._lock = threading.RLock()
        self._server: VertexThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self._on_log = on_log
        self._cfg: dict[str, Any] = {}

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._server is not None and self._thread is not None and self._thread.is_alive()

    @property
    def bound_port(self) -> int:
        with self._lock:
            if self._server is not None:
                return int(self._server.server_port)
            return int(self._cfg.get("port") or DEFAULT_GW_PORT)

    def start(
        self,
        *,
        host: str | None = None,
        port: int | None = None,
        project: str | None = None,
        location: str | None = None,
        default_model: str = "",
        default_effort: str = "",
        default_transport: str = "",
        default_feature_mode: str = "",
        allow_unauth_upstream: bool = False,
        timeout: int = DEFAULT_GW_TIMEOUT,
    ) -> dict[str, Any]:
        with self._lock:
            if self.is_running:
                return self.status_snapshot()
            cfg, _, _ = ensure_gateway_config(
                host=host,
                port=port if (port is not None and port > 0) else None,
                project=project,
                location=location,
            )
            bind_host = host if host is not None else str(cfg.get("host") or DEFAULT_GW_HOST)
            bind_port = int(port if port is not None else (cfg.get("port") or DEFAULT_GW_PORT))
            if port is None and bind_port > 0:
                disp_h = "127.0.0.1" if bind_host in ("0.0.0.0", "::", "") else bind_host
                if probe_gateway_health(f"http://{disp_h}:{bind_port}", timeout=0.25) is None and not _is_tcp_port_bindable(bind_host, bind_port):
                    alt_port = pick_free_gateway_port(bind_host, bind_port)
                    if alt_port != bind_port:
                        cfg, _, _ = ensure_gateway_config(port=alt_port)
                        bind_port = alt_port
            store = _LiveRuntimeStore(cfg)
            srv = VertexThreadingHTTPServer(
                (bind_host, bind_port),
                store,
                allow_unauth_upstream=allow_unauth_upstream,
                default_model=default_model or str(cfg.get("default_model") or ""),
                default_effort=default_effort or str(cfg.get("default_effort") or ""),
                default_transport=default_transport or str(cfg.get("transport") or ""),
                default_feature_mode=default_feature_mode or str(cfg.get("feature_mode") or ""),
                upstream_timeout=timeout,
                on_log=self._on_log,
            )
            th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True, name="vertex-gw")
            th.start()
            self._server = srv
            self._thread = th
            self._cfg = cfg
            return self.status_snapshot()

    def stop(self) -> None:
        with self._lock:
            srv = self._server
            th = self._thread
            self._server = None
            self._thread = None
        if srv is not None:
            try:
                srv.shutdown()
            except Exception:  # noqa: BLE001
                pass
            try:
                srv.server_close()
            except Exception:  # noqa: BLE001
                pass
        if th is not None and th.is_alive():
            th.join(timeout=2.0)

    def status_snapshot(self) -> dict[str, Any]:
        with self._lock:
            cfg = load_gateway_config() or self._cfg
            running = self.is_running
            srv = self._server
            actual_port = srv.server_port if srv is not None else int(cfg.get("port") or DEFAULT_GW_PORT)
            urls = build_gateway_urls(cfg, actual_port=actual_port) if cfg else build_gateway_urls({}, actual_port=actual_port)
            recent: list[dict[str, Any]] = []
            total = 0
            active = 0
            errors = 0
            if srv is not None:
                with srv.stats_lock:
                    total = srv.total_requests
                    active = srv.active_requests
                    errors = srv.error_requests
                    recent = list(srv.recent_logs)[-8:]
            return {
                "running": running,
                "in_process": running,
                "urls": urls,
                "api_key": get_primary_api_key(cfg),
                "total_requests": total,
                "active_requests": active,
                "error_requests": errors,
                "recent_logs": recent,
                "config": cfg,
            }


def probe_gateway_health(base_url: str, timeout: float = 0.4) -> dict[str, Any] | None:
    """无侵入探测本地端口上是否已有运行中的 Vertex 网关实例。"""
    url = f"{base_url.rstrip('/')}/health"
    req = urllib.request.Request(url, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                if isinstance(data, dict) and data.get("service") == "agx-vertex-gateway":
                    return data
    except Exception:  # noqa: BLE001
        return None
    return None


def _pick_example_model(state: dict[str, Any]) -> str:
    catalog = build_vertex_model_catalog(state)
    if catalog:
        return catalog[0]["baseModelId"]
    return mb.resolve_tier_selector_slug("flagship", state)


def render_vertex_snippets(
    cfg: dict[str, Any],
    *,
    state: dict[str, Any] | None = None,
    model: str = "",
    lang: str = "all",
    show_secrets: bool = False,
    actual_port: int | None = None,
) -> str:
    """生成可直接运行的官方 Vertex AI 格式调用示例（curl / Python google-genai / Node / env）。"""
    urls = build_gateway_urls(cfg, actual_port=actual_port)
    raw_key = get_primary_api_key(cfg)
    key_display = raw_key if show_secrets else (ga.mask_secret(raw_key, False) if raw_key else "${GOOGLE_API_KEY}")
    st_obj = state or ga.load_state()
    mdl = model.strip() or _pick_example_model(st_obj)
    sel_mdl = model.strip() or mb.resolve_tier_selector_slug("flagship", st_obj)
    blocks: list[str] = []

    if lang in ("all", "openai"):
        hdr_oai = i18n.tr("OpenAI 兼容接口 (Cursor / Cherry Studio / OpenCode / Codex `/model` 直选 - curl):")
        blocks.append(
            f"{hdr_oai}\n"
            f'curl -sS -N -X POST "{urls["openai_base_url"]}/chat/completions" \\\n'
            f'  -H "Authorization: Bearer {key_display}" \\\n'
            '  -H "Content-Type: application/json" \\\n'
            f'  -d \'{{"model":"{sel_mdl}","stream":true,"messages":[{{"role":"user","content":"你好，用一句话介绍自己"}}]}} \''
        )

    if lang in ("all", "anthropic"):
        hdr_ant = i18n.tr("Anthropic 兼容接口 (Claude Code `/model` 直选 - curl):")
        blocks.append(
            f"{hdr_ant}\n"
            f'curl -sS -N -X POST "{urls["anthropic_base_url"]}/v1/messages" \\\n'
            f'  -H "x-api-key: {key_display}" \\\n'
            '  -H "anthropic-version: 2023-06-01" \\\n'
            '  -H "Content-Type: application/json" \\\n'
            f'  -d \'{{"model":"{sel_mdl}","max_tokens":4096,"stream":true,"messages":[{{"role":"user","content":"你好"}}]}} \''
        )

    if lang in ("all", "curl"):
        hdr_v1 = i18n.tr("Vertex AI REST (Project/Location 流式 SSE - curl):")
        blocks.append(
            f"{hdr_v1}\n"
            f'curl -sS -N -X POST "{urls["vertex_project_base"]}/publishers/google/models/{mdl}:streamGenerateContent?alt=sse" \\\n'
            f'  -H "x-goog-api-key: {key_display}" \\\n'
            '  -H "Content-Type: application/json" \\\n'
            '  -d \'{"contents":[{"role":"user","parts":[{"text":"你好，用一句话介绍自己"}]}],'
            '"generationConfig":{"thinkingConfig":{"thinkingLevel":"HIGH","includeThoughts":true}}}\''
        )
        hdr_v2 = i18n.tr("Vertex AI Express Mode (非流式 JSON - curl):")
        blocks.append(
            f"{hdr_v2}\n"
            f'curl -sS -X POST "{urls["vertex_express_base"]}/models/{mdl}:generateContent?key={key_display}" \\\n'
            '  -H "Content-Type: application/json" \\\n'
            '  -d \'{"contents":[{"role":"user","parts":[{"text":"1+1=?"}]}]}\''
        )

    if lang in ("all", "python"):
        hdr_py = i18n.tr("Python 官方 google-genai SDK (Vertex AI 模式):")
        blocks.append(
            f"{hdr_py}\n"
            "from google import genai\n"
            "from google.genai import types\n\n"
            "client = genai.Client(\n"
            "    vertexai=True,\n"
            f'    api_key="{key_display}",\n'
            f'    http_options=types.HttpOptions(base_url="{urls["base_url"]}"),\n'
            ")\n"
            "for chunk in client.models.generate_content_stream(\n"
            f'    model="{mdl}",\n'
            '    contents="帮我写一个快速排序",\n'
            "    config=types.GenerateContentConfig(\n"
            '        thinking_config=types.ThinkingConfig(thinking_level="HIGH", include_thoughts=True),\n'
            "    ),\n"
            "):\n"
            "    print(chunk.text or \"\", end=\"\", flush=True)"
        )

    if lang in ("all", "node"):
        hdr_node = i18n.tr("Node.js 官方 @google/genai SDK (Vertex AI 模式):")
        blocks.append(
            f"{hdr_node}\n"
            'import { GoogleGenAI } from "@google/genai";\n\n'
            "const ai = new GoogleGenAI({\n"
            "  vertexai: true,\n"
            f'  apiKey: "{key_display}",\n'
            f'  httpOptions: {{ baseUrl: "{urls["base_url"]}" }},\n'
            "});\n"
            f'const res = await ai.models.generateContent({{ model: "{mdl}", contents: "Hello!" }});\n'
            "console.log(res.text);"
        )

    if lang in ("all", "env"):
        hdr_env = i18n.tr(f"Shell 环境变量 (source {_gw_env_file()} 后可直接零参数使用 google-genai SDK):")
        blocks.append(
            f"{hdr_env}\n"
            'export GOOGLE_GENAI_USE_VERTEXAI="true"\n'
            f'export GOOGLE_API_KEY="{key_display}"\n'
            f'export GOOGLE_VERTEX_BASE_URL="{urls["base_url"]}"\n'
            f'export GOOGLE_GEMINI_BASE_URL="{urls["base_url"]}"\n'
            f'export GEMINI_VERTEX_BASE_URL="{urls["base_url"]}"\n'
            f'export GEMINI_VERTEX_ENDPOINT_BASE="{urls["vertex_project_base"]}"'
        )

    return "\n\n".join(blocks)


def _format_gateway_card_text(
    cfg: dict[str, Any],
    *,
    running: bool,
    actual_port: int | None = None,
    show_secrets: bool = False,
    state: dict[str, Any] | None = None,
) -> str:
    urls = build_gateway_urls(cfg, actual_port=actual_port)
    key = get_primary_api_key(cfg)
    key_str = key if show_secrets else ga.mask_secret(key, False)
    st = state if state is not None else ga.load_state()
    models = [m["baseModelId"] for m in build_vertex_model_catalog(st)[:6]]
    sel_slugs = [slug for slug, _d, _desc, _c in mb.build_account_selector_models(st)[:6]]
    run_lbl = i18n.tr("运行中") if running else i18n.tr("未运行")
    lines = [
        i18n.tr(f"网关状态: {run_lbl} (bind={urls['bind_host']}:{urls['port']})"),
        i18n.tr(f"OpenAI Base URL:    {urls['openai_base_url']}  (Cursor / Cherry Studio / OpenCode / Codex 模型选择器)"),
        i18n.tr(f"Anthropic Base URL: {urls['anthropic_base_url']}  (Claude Code `/model` 切换)"),
        i18n.tr(f"Gemini / Vertex:    {urls['base_url']}  (Antigravity CLI `agx launch agy` / google-genai SDK)"),
        f"Vertex Project URL: {urls['vertex_project_base']}",
        f"API Key:            {key_str}",
        i18n.tr("支持鉴权方式:        Authorization: Bearer <key> | x-api-key | x-goog-api-key | ?key="),
        i18n.tr("支持协议接口:        /v1/models | /v1/chat/completions | /v1/responses | /v1/messages | :generateContent (+双向工具调用)"),
        i18n.tr(f"当前账号可选模型:    {', '.join(sel_slugs or models[:5])}"),
        i18n.tr(f"配置文件:           {_gw_config_file()} (0600) | {_gw_env_file()} (0600)"),
    ]
    return "\n".join(lines)


def handle_inline_gateway_command(
    arg_text: str,
    *,
    state: dict[str, Any] | None = None,
    pal: ga.AnsiPalette | None = None,
) -> str:
    """供经典 REPL 内联调用的 /gw 命令（查看配置、初始化、生成/轮换 Key、输出代码片段）。"""
    parts = ga.shlex.split(arg_text) if arg_text.strip() else []
    sub = parts[0].lower() if parts else "status"
    st = state if state is not None else ga.load_state()

    if sub in ("init", "setup"):
        cfg, _, _ = ensure_gateway_config()
        return _format_gateway_card_text(cfg, running=False, show_secrets=True, state=st)
    if sub == "key":
        action = parts[1].lower() if len(parts) > 1 else "show"
        if action in ("new", "create"):
            name = parts[2] if len(parts) > 2 else ""
            style = "aiza" if "--aiza" in parts else "vertex"
            cfg, rec = create_api_key(name=name, style=style)
            return i18n.tr(f"已生成新 Vertex API Key ({rec['id']} / {rec['name']}):\n{rec['key']}\nBase URL: {build_gateway_urls(cfg)['base_url']}")
        if action == "rotate":
            cfg, rec = rotate_api_key()
            return i18n.tr(f"已轮换主 Vertex API Key ({rec['id']}):\n{rec['key']}\nBase URL: {build_gateway_urls(cfg)['base_url']}")
        cfg, _, _ = ensure_gateway_config()
        return i18n.tr(f"当前 Vertex API Key:\n{get_primary_api_key(cfg)}\nBase URL: {build_gateway_urls(cfg)['base_url']}")
    if sub in ("snippet", "code"):
        lang = parts[1].lower() if len(parts) > 1 else "all"
        cfg, _, _ = ensure_gateway_config()
        return render_vertex_snippets(cfg, state=st, lang=lang, show_secrets=True)
    if sub == "start":
        cfg, _, _ = ensure_gateway_config()
        return i18n.tr(
            "经典行式 REPL 不托管后台服务；请在全屏 TUI (`agx`) 中运行 `/gw start`，"
            f"或在终端执行 `agx gateway start`（默认端口 {cfg.get('port', DEFAULT_GW_PORT)}）。"
        )
    cfg = load_gateway_config()
    if not cfg:
        cfg, _, _ = ensure_gateway_config()
    urls = build_gateway_urls(cfg)
    alive = probe_gateway_health(urls["base_url"]) is not None
    return _format_gateway_card_text(cfg, running=alive, show_secrets=False, state=st)


def _read_pid_file() -> int | None:
    p = _gw_pid_file()
    if not p.exists():
        return None
    try:
        pid = int(p.read_text(encoding="utf-8").strip())
        return pid if pid > 0 else None
    except (OSError, ValueError):
        return None


def _is_pid_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            open_proc = kernel32.OpenProcess
            open_proc.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            open_proc.restype = wintypes.HANDLE
            get_exit = kernel32.GetExitCodeProcess
            get_exit.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
            get_exit.restype = wintypes.BOOL
            close_h = kernel32.CloseHandle
            close_h.argtypes = [wintypes.HANDLE]
            close_h.restype = wintypes.BOOL

            handle = open_proc(0x1000, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = wintypes.DWORD(0)
                if not get_exit(handle, ctypes.byref(exit_code)):
                    return False
                return int(exit_code.value) == 259
            finally:
                close_h(handle)
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _is_gateway_pid(pid: int) -> bool:
    """检查目标 PID 是否属于本工具的 Vertex 网关进程（防止 PID 复用误杀无关进程）。"""
    if sys.platform == "win32":
        if not _is_pid_alive(pid):
            return False
        try:
            import ctypes
            from ctypes import wintypes

            k32 = ctypes.windll.kernel32
            open_proc = k32.OpenProcess
            open_proc.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            open_proc.restype = wintypes.HANDLE
            query_img = k32.QueryFullProcessImageNameW
            query_img.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
            query_img.restype = wintypes.BOOL
            close_h = k32.CloseHandle
            close_h.argtypes = [wintypes.HANDLE]
            close_h.restype = wintypes.BOOL
            handle = open_proc(0x1000, False, int(pid))
            if not handle:
                return False
            try:
                buf_len = wintypes.DWORD(1024)
                buf = ctypes.create_unicode_buffer(1024)
                if not query_img(handle, 0, buf, ctypes.byref(buf_len)):
                    return False
                exe_name = Path(buf.value).name.lower()
                return "python" in exe_name or "agx" in exe_name
            finally:
                close_h(handle)
        except Exception:  # noqa: BLE001
            return False
    try:
        proc = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if proc.returncode != 0:
            return False
        cmd_line = proc.stdout.strip()
        return "agx" in cmd_line and ("gateway" in cmd_line or "gw" in cmd_line or "serve" in cmd_line)
    except Exception:  # noqa: BLE001
        return True


def _cmd_gw_init(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    if args.port is not None and not (1 <= int(args.port) <= 65535):
        print(pal.error(f"无效端口号 '{args.port}'：init 必须指定 1-65535 范围内的固定端口。"), file=sys.stderr)
        return 1
    cfg, created_new, _ = ensure_gateway_config(
        host=args.host,
        port=args.port,
        project=args.project,
        location=args.location,
        default_model=args.model,
        default_effort=args.effort,
        transport=args.mode,
        feature_mode=args.feature_mode,
        key_style=args.key_style,
        custom_key=args.key or "",
        force_new_key=bool(args.force_new_key),
    )
    print(pal.header("Vertex AI 兼容网关配置已生成"))
    print(_format_gateway_card_text(cfg, running=False, show_secrets=True))
    if created_new:
        print(pal.ok("\n✓ 已自动生成新的 Vertex AI API Key 并以 0600 权限写入本地配置。"))
    print("")
    print(pal.header("快速调用示例"))
    print(render_vertex_snippets(cfg, lang="python", show_secrets=True))
    return 0


def _is_tcp_port_bindable(host: str, port: int) -> bool:
    """无侵入探测本地 TCP 端口是否空闲可绑定（兼容 macOS 下对 0.0.0.0 已有监听的检测）。"""
    p_int = int(port)
    probe_targets: list[tuple[int, str]] = []
    if ":" in host:
        probe_targets.append((socket.AF_INET6, "::1" if host in ("::", "::1") else host))
    else:
        probe_targets.append((socket.AF_INET, "127.0.0.1" if host in ("", "0.0.0.0", "localhost") else host))
        if host in ("", "0.0.0.0", "localhost"):
            probe_targets.append((socket.AF_INET6, "::1"))

    for fam_p, addr_p in probe_targets:
        sp = socket.socket(fam_p, socket.SOCK_STREAM)
        try:
            sp.settimeout(0.15)
            if sp.connect_ex((addr_p, p_int)) == 0:
                return False
        except OSError:
            pass
        finally:
            sp.close()

    bind_h = "127.0.0.1" if host in ("", "localhost") else host
    fam = socket.AF_INET6 if ":" in bind_h else socket.AF_INET
    s = socket.socket(fam, socket.SOCK_STREAM)
    try:
        s.bind((bind_h, p_int))
        return True
    except OSError:
        return False
    finally:
        s.close()


def pick_free_gateway_port(host: str, preferred: int = DEFAULT_GW_PORT) -> int:
    """当默认端口被非 agx 进程（如 SSH 隧道）占用时，自动挑选邻近空闲端口（避开 MCP HTTP 端口）。"""
    ucfg = ga._load_user_cfg()
    mcp_p = int(((ucfg.get("mcp_http") or {}).get("port")) or 18088)
    candidates = [preferred] + [p for p in range(18081, 18100) if p not in (preferred, mcp_p)]
    for cand in candidates:
        disp_h = "127.0.0.1" if host in ("0.0.0.0", "::", "") else host
        if probe_gateway_health(f"http://{disp_h}:{cand}", timeout=0.25) is not None:
            return cand
        if _is_tcp_port_bindable(host, cand):
            return cand
    return preferred


def _cmd_gw_start(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    if args.port is not None:
        port_i = int(args.port)
        if args.daemon and not (1 <= port_i <= 65535):
            print(pal.error(f"后台守护模式 (--daemon) 需要固定端口 (1-65535)，不支持 --port {port_i}。"), file=sys.stderr)
            return 1
        if not args.daemon and not (0 <= port_i <= 65535):
            print(pal.error(f"无效端口号 '{port_i}'，支持 1-65535 或 0（系统随机分配）。"), file=sys.stderr)
            return 1
    cfg, _, _ = ensure_gateway_config(
        host=args.host,
        port=args.port if (args.port is not None and int(args.port) > 0) else None,
        project=args.project,
        location=args.location,
        default_model=args.model,
        default_effort=args.effort,
        transport=args.mode,
        feature_mode=args.feature_mode,
        key_style=args.key_style,
        custom_key=args.key or "",
    )
    bind_port = int(args.port) if args.port is not None else int(cfg["port"])
    urls = build_gateway_urls(cfg, actual_port=bind_port if bind_port > 0 else int(cfg["port"]))
    if args.port is None and bind_port > 0:
        if probe_gateway_health(urls["base_url"], timeout=0.3) is None and not _is_tcp_port_bindable(str(cfg["host"]), bind_port):
            new_port = pick_free_gateway_port(str(cfg["host"]), bind_port)
            if new_port != bind_port:
                old_port = bind_port
                cfg, _, _ = ensure_gateway_config(port=new_port)
                bind_port = new_port
                urls = build_gateway_urls(cfg, actual_port=bind_port)
                print(pal.warn(f"提示: 端口 {old_port} 已被其它进程占用，网关已自动切换并保存可用端口 {bind_port}。"))
    eff_gw_timeout = int(args.timeout) if args.timeout is not None else ga._get_effective_stream_timeout()
    if args.daemon:
        existing_pid = _read_pid_file()
        if existing_pid and _is_pid_alive(existing_pid) and probe_gateway_health(urls["base_url"]):
            print(pal.warn(f"Vertex 网关已在后台运行 (PID={existing_pid}, {urls['base_url']})"))
            return 0
        cmd = [
            sys.executable,
            str(ga.get_self_entrypoint_path()),
            "gateway",
            "start",
            "--host",
            str(cfg["host"]),
            "--port",
            str(bind_port),
            "--project",
            str(cfg["project"]),
            "--location",
            str(cfg["location"]),
            "--timeout",
            str(eff_gw_timeout),
        ]
        if args.model:
            cmd.extend(["-m", args.model])
        if args.effort:
            cmd.extend(["-e", args.effort])
        if args.mode:
            cmd.extend(["--mode", args.mode])
        if args.feature_mode:
            cmd.extend(["--feature-mode", args.feature_mode])
        if args.allow_unauth:
            cmd.append("--allow-unauth")

        log_path = _gw_log_file()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_fd = os.open(str(log_path), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.chmod(log_path, 0o600)
        except OSError:
            pass
        popen_extra: dict[str, Any] = (
            {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)}
            if sys.platform == "win32"
            else {"start_new_session": True}
        )
        with os.fdopen(log_fd, "ab") as log_fh:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=log_fh,
                stderr=log_fh,
                env=dict(os.environ),
                **popen_extra,
            )
        ga.write_secret_file(_gw_pid_file(), f"{proc.pid}\n")

        ready = False
        for _ in range(30):
            if proc.poll() is not None:
                break
            if probe_gateway_health(urls["base_url"], timeout=0.25):
                ready = True
                break
            time.sleep(0.1)

        if not ready:
            if proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:  # noqa: BLE001
                    try:
                        proc.kill()
                    except Exception:  # noqa: BLE001
                        pass
            try:
                if _read_pid_file() == proc.pid:
                    _gw_pid_file().unlink()
            except OSError:
                pass
            print(pal.error(f"后台 Vertex 网关启动失败，请检查日志: {log_path}"), file=sys.stderr)
            return 1

        print(pal.ok(f"✓ Vertex AI 兼容网关已在后台启动 (PID={proc.pid})"))
        print(_format_gateway_card_text(cfg, running=True, show_secrets=bool(args.show_secrets)))
        print(pal.meta(f"日志文件: {log_path}"))
        return 0

    def _print_access_log(entry: dict[str, Any]) -> None:
        st = int(entry.get("status", 200))
        badge = pal.ok(str(st)) if st < 400 else pal.error(str(st))
        mdl = f" [{entry['model']}]" if entry.get("model") else ""
        acct = f" @{entry['account']}" if entry.get("account") else ""
        print(
            f"{pal.meta(entry['time'])} {entry['method']} {entry['path']}{mdl}{acct} -> {badge} ({entry['elapsed']:.2f}s)",
            flush=True,
        )

    ctrl = VertexGatewayController(on_log=_print_access_log)
    try:
        snap = ctrl.start(
            host=str(cfg["host"]),
            port=bind_port,
            project=str(cfg["project"]),
            location=str(cfg["location"]),
            default_model=args.model or "",
            default_effort=args.effort or "",
            default_transport=args.mode or "",
            default_feature_mode=args.feature_mode or "",
            allow_unauth_upstream=bool(args.allow_unauth),
            timeout=eff_gw_timeout,
        )
    except OSError as exc:
        print(pal.error(f"无法监听 {cfg['host']}:{bind_port}: {exc}"), file=sys.stderr)
        return 1

    if str(cfg["host"]) not in ("127.0.0.1", "localhost", "::1"):
        print(pal.warn("安全提示: 当前监听非回环地址，请务必妥善保管 API Key 并做好防火墙隔离。"))

    print(pal.header("Gemini Agent -> Vertex AI 兼容网关已启动"))
    print(
        _format_gateway_card_text(
            cfg,
            running=True,
            actual_port=ctrl.bound_port,
            show_secrets=bool(args.show_secrets),
        )
    )
    print(pal.meta("\n按 Ctrl+C 优雅停止网关；可用 `agx gateway snippet --show-secrets` 复制调用代码。\n"), flush=True)

    stop_flag = threading.Event()

    def _on_sig(_signum: int, _frame: Any) -> None:
        stop_flag.set()

    prev_term = signal.signal(signal.SIGTERM, _on_sig)
    try:
        while not stop_flag.is_set():
            stop_flag.wait(0.3)
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGTERM, prev_term)
        ctrl.stop()
        print(pal.meta("\nVertex AI 兼容网关已停止。"))
    return 0


def _cmd_gw_stop(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    pid = _read_pid_file()
    if pid is None:
        print(pal.warn("未发现后台网关 PID 记录（若在前台或 TUI 中运行，请按 Ctrl+C 或输入 /gw stop）。"))
        return 0
    if not _is_pid_alive(pid):
        try:
            _gw_pid_file().unlink()
        except OSError:
            pass
        print(pal.meta(f"PID {pid} 已不存在，已清理过期 PID 文件。"))
        return 0
    if not _is_gateway_pid(pid):
        try:
            _gw_pid_file().unlink()
        except OSError:
            pass
        print(pal.warn(f"PID {pid} 对应的进程并非 agx 网关（可能 PID 已被系统复用），已安全清理过期 PID 文件。"))
        return 0
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as exc:
        print(pal.error(f"停止 PID {pid} 失败: {exc}"), file=sys.stderr)
        return 1
    for _ in range(30):
        if not _is_pid_alive(pid):
            break
        time.sleep(0.1)
    if _is_pid_alive(pid):
        try:
            os.kill(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
        except OSError:
            pass
        for _ in range(10):
            if not _is_pid_alive(pid):
                break
            time.sleep(0.05)
    if _is_pid_alive(pid):
        print(pal.error(f"未能停止 PID {pid}，请手动检查该进程。"), file=sys.stderr)
        return 1
    try:
        _gw_pid_file().unlink()
    except OSError:
        pass
    print(pal.ok(f"✓ 已停止后台 Vertex 网关 (PID={pid})"))
    return 0


def _cmd_gw_status(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    cfg = load_gateway_config()
    if not cfg:
        print(pal.warn("尚未初始化 Vertex 网关配置。运行 `agx gateway init` 或 `agx gateway start` 即可一键生成。"))
        return 0
    urls = build_gateway_urls(cfg)
    health = probe_gateway_health(urls["base_url"])
    pid = _read_pid_file()
    pid_alive = bool(pid and _is_pid_alive(pid))
    print(pal.header("Vertex AI 兼容网关状态"))
    print(_format_gateway_card_text(cfg, running=(health is not None), show_secrets=bool(args.show_secrets)))
    if pid_alive:
        print(i18n.tr(f"后台进程 PID:        {pid}"))
    if health:
        print(i18n.tr(f"健康探活:           {pal.ok('正常')} (uptime={health.get('uptimeSeconds', 0)}s, backendLoggedIn={health.get('loggedIn')})"))
    keys = cfg.get("keys") or []
    enabled_cnt = sum(1 for k in keys if isinstance(k, dict) and k.get("enabled", True))
    print(i18n.tr(f"API Key 数量:       共 {len(keys)} 个（已启用 {enabled_cnt} 个）"))
    return 0


def _cmd_gw_key(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    action = args.key_action
    if action == "create":
        cfg, rec = create_api_key(name=args.name or "", style=args.style, custom_key=args.key or "")
        print(pal.ok(f"✓ 已创建新 Vertex API Key ({rec['id']} / {rec['name']}):"))
        print(f"  API Key:  {pal.model(rec['key'])}")
        print(f"  Base URL: {build_gateway_urls(cfg)['base_url']}")
        return 0
    if action == "rotate":
        cfg, rec = rotate_api_key(style=args.style, keep_old=bool(args.keep_old))
        print(pal.ok(f"✓ 已轮换主 Vertex API Key ({rec['id']}):"))
        print(f"  API Key:  {pal.model(rec['key'])}")
        print(f"  Base URL: {build_gateway_urls(cfg)['base_url']}")
        return 0
    if action == "revoke":
        if not args.target:
            print(i18n.tr("请提供要吊销的 Key ID、名称或前缀。"), file=sys.stderr)
            return 1
        _, matched = revoke_api_key(args.target)
        if matched is None:
            print(pal.warn(f"未找到匹配的 API Key: {args.target}"), file=sys.stderr)
            return 1
        print(pal.ok(f"✓ 已吊销 API Key: {matched.get('id')} ({matched.get('name')})"))
        return 0

    cfg, _, _ = ensure_gateway_config()
    keys = cfg.get("keys") or []
    print(pal.header(f"Vertex AI 网关 API Keys (共 {len(keys)} 个)"))
    for item in keys:
        if not isinstance(item, dict):
            continue
        status = pal.ok("启用") if item.get("enabled", True) else pal.warn("已吊销")
        val = str(item.get("key") or "")
        disp = val if args.show_secrets else ga.mask_secret(val, False)
        print(
            f"  - {item.get('id', '-')} [{status}] name={item.get('name', '-')} "
            f"key={pal.model(disp)} created={pal.meta(str(item.get('created_at', '')))}"
        )
    return 0


def _cmd_gw_snippet(args: argparse.Namespace) -> int:
    pal = ga.get_palette(args)
    cfg, _, _ = ensure_gateway_config()
    print(pal.header("Vertex AI 兼容网关调用示例"))
    print(
        render_vertex_snippets(
            cfg,
            model=args.model or "",
            lang=args.lang,
            show_secrets=bool(args.show_secrets),
        )
    )
    return 0


def register_gateway_subparser(
    subparsers: argparse._SubParsersAction[Any],
    add_color_fn: Callable[[argparse.ArgumentParser], None],
) -> None:
    """向主 CLI 注册 `gateway`（别名 `gw` / `serve`）子命令树。"""
    p_gw = subparsers.add_parser(
        "gateway",
        aliases=["gw", "serve"],
        help="生成与运行 Vertex AI 兼容 API 网关（Base URL、Vertex 格式与 API Key 管理）",
    )
    add_color_fn(p_gw)
    gw_sub = p_gw.add_subparsers(dest="gw_command", required=False)

    def _add_gw_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--host", default=None, help=f"监听地址（默认 {DEFAULT_GW_HOST}）")
        sp.add_argument("--port", type=int, default=None, help=f"监听端口（默认 {DEFAULT_GW_PORT}）")
        sp.add_argument("--project", default=None, help=f"模拟 GCP Project ID（默认 {DEFAULT_GW_PROJECT}）")
        sp.add_argument("--location", default=None, help=f"模拟 Vertex Location（默认 {DEFAULT_GW_LOCATION}）")
        sp.add_argument("-m", "--model", default=None, help="默认回退模型")
        sp.add_argument("-e", "--effort", default=None, help="默认思考强度 (auto/low/medium/high/max)")
        sp.add_argument("--mode", choices=("http", "webchannel"), default=None, help="上游 BG3 传输通道")
        sp.add_argument("--feature-mode", choices=("auto", "remy", "janus", "vesper", "chat"), default=None, help="上游 Agent 子模式")
        sp.add_argument("--key-style", choices=("vertex", "aiza"), default="vertex", help="Key 风格: vertex(AQ.xxx) / aiza(AIzaSy...)")
        sp.add_argument("--key", default=None, help="自定义固定 API Key")
        add_color_fn(sp)

    p_init = gw_sub.add_parser("init", help="初始化网关配置、生成 Vertex Base URL 与 API Key（不启动服务）")
    _add_gw_common(p_init)
    p_init.add_argument("--force-new-key", action="store_true", help="强制生成并替换新的主 API Key")
    p_init.set_defaults(func=_cmd_gw_init)

    p_start = gw_sub.add_parser("start", aliases=["run"], help="启动 Vertex AI 兼容 HTTP 网关")
    _add_gw_common(p_start)
    p_start.add_argument("--daemon", action="store_true", help="后台守护模式运行（写入 gateway.pid 与 gateway.log）")
    p_start.add_argument("--timeout", type=int, default=None, help=f"单次上游请求超时秒数（默认读取 network.stream_timeout 或 {DEFAULT_GW_TIMEOUT}）")
    p_start.add_argument("--allow-unauth", action="store_true", help="允许上游无登录态探活测试")
    p_start.add_argument("--show-secrets", action="store_true", help="启动卡片中显示完整明文 API Key")
    p_start.set_defaults(func=_cmd_gw_start)

    p_stop = gw_sub.add_parser("stop", help="停止后台运行的 Vertex AI 网关")
    add_color_fn(p_stop)
    p_stop.set_defaults(func=_cmd_gw_stop)

    p_status = gw_sub.add_parser("status", help="查看网关运行状态、Base URL 与 Key 概要")
    p_status.add_argument("--show-secrets", action="store_true", help="显示明文 API Key")
    add_color_fn(p_status)
    p_status.set_defaults(func=_cmd_gw_status)

    p_key = gw_sub.add_parser("key", help="管理 Vertex AI 网关 API Key（list/create/rotate/revoke）")
    p_key.add_argument("key_action", nargs="?", default="list", choices=("list", "create", "rotate", "revoke"))
    p_key.add_argument("target", nargs="?", default="", help="revoke 时指定 Key ID、名称或前缀")
    p_key.add_argument("--name", default="", help="create 时指定 Key 名称")
    p_key.add_argument("--style", choices=("vertex", "aiza"), default="vertex", help="Key 格式: vertex(AQ.xxx) / aiza(AIzaSy...)")
    p_key.add_argument("--key", default="", help="create 时指定自定义 Key")
    p_key.add_argument("--keep-old", action="store_true", help="rotate 时保留旧 Key 不吊销")
    p_key.add_argument("--show-secrets", action="store_true", help="list 时显示完整明文 Key")
    add_color_fn(p_key)
    p_key.set_defaults(func=_cmd_gw_key)

    p_snip = gw_sub.add_parser("snippet", aliases=["code"], help="生成 OpenAI / Anthropic / Vertex AI 调用代码")
    p_snip.add_argument("--lang", choices=("all", "openai", "anthropic", "curl", "python", "node", "env"), default="all", help="代码或协议类型")
    p_snip.add_argument("-m", "--model", default="", help="示例使用的 Vertex 模型名")
    p_snip.add_argument("--show-secrets", action="store_true", help="示例中直接嵌入明文 API Key")
    add_color_fn(p_snip)
    p_snip.set_defaults(func=_cmd_gw_snippet)

    def _gw_default(args: argparse.Namespace) -> int:
        if not getattr(args, "gw_command", None):
            args.show_secrets = False
            return _cmd_gw_status(args)
        return 0

    p_gw.set_defaults(func=_gw_default)
