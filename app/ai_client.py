"""
Unified multi-provider AI client for VocabMaster Pro.
Supports Google Gemini and OpenAI-compatible providers (OpenAI, Groq, OpenRouter, DeepSeek, Custom).
Must NOT import app.vocab_engine or app.main to avoid circular imports.
"""
import os
import re
import json
import time
import socket
import logging
import ipaddress
import threading
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"

ALLOWED_GEMINI_MODELS = {
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-4-hydrogen",
    "gemini-4-neon",
    "gemini-4-argon",
    "gemini-4-carbon",
}

FALLBACK_GEMINI_MODELS: Tuple[str, ...] = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-4-hydrogen",
    "gemini-4-neon",
)

LEGACY_GEMINI_MODEL_ALIASES: Dict[str, str] = {
    "gemini-1.5-flash": "gemini-3.8-flash",
    "gemini-1.5-pro": "gemini-4-argon",
    "gemini-2.0-flash": "gemini-3.8-flash",
    "gemini-2.0-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.5-flash": "gemini-3.8-flash",
    "gemini-2.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini-2.5-pro": "gemini-4-argon",
}

AI_PROVIDERS: Dict[str, Dict[str, Any]] = {
    "gemini": {
        "id": "gemini",
        "name": "Google Gemini",
        "default_model": "gemini-3.8-flash",
        "models": [
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-4-hydrogen",
            "gemini-4-neon",
            "gemini-4-argon",
            "gemini-4-carbon",
        ],
        "base_url": "",
        "env_var": "GEMINI_API_KEY",
        "docs_url": "https://aistudio.google.com/apikey",
        "placeholder": "AIzaSy...",
        "requires_key": True,
    },
    "openai": {
        "id": "openai",
        "name": "OpenAI",
        "default_model": "gpt-6-luna",
        "models": [
            "gpt-6-luna",
            "gpt-6.1-terra",
            "gpt-6.2-sol",
            "gpt-6.2-astra",
        ],
        "base_url": "https://api.openai.com/v1",
        "env_var": "OPENAI_API_KEY",
        "docs_url": "https://platform.openai.com/api-keys",
        "placeholder": "sk-...",
        "requires_key": True,
    },
    "groq": {
        "id": "groq",
        "name": "Groq",
        "default_model": "openai/gpt-oss-20b",
        "models": [
            "openai/gpt-oss-20b",
            "openai/gpt-oss-120b",
            "qwen/qwen3.8-27b",
            "qwen/qwen3-32b",
        ],
        "base_url": "https://api.groq.com/openai/v1",
        "env_var": "GROQ_API_KEY",
        "docs_url": "https://console.groq.com/keys",
        "placeholder": "gsk_...",
        "requires_key": True,
    },
    "openrouter": {
        "id": "openrouter",
        "name": "OpenRouter",
        "default_model": "openrouter/free",
        "models": [
            "openrouter/free",
            "google/gemini-3.8-flash",
            "openai/gpt-6.2-sol",
            "deepseek/deepseek-flash",
        ],
        "base_url": "https://openrouter.ai/api/v1",
        "env_var": "OPENROUTER_API_KEY",
        "docs_url": "https://openrouter.ai/keys",
        "placeholder": "sk-or-...",
        "requires_key": True,
    },
    "deepseek": {
        "id": "deepseek",
        "name": "DeepSeek",
        "default_model": "deepseek-flash",
        "models": [
            "deepseek-flash",
            "deepseek-v4-pro",
        ],
        "base_url": "https://api.deepseek.com/v1",
        "env_var": "DEEPSEEK_API_KEY",
        "docs_url": "https://platform.deepseek.com/api_keys",
        "placeholder": "sk-...",
        "requires_key": True,
    },
    "custom": {
        "id": "custom",
        "name": "Custom (OpenAI-Compatible)",
        "default_model": "llama3.2",
        "models": [],
        "base_url": "",
        "env_var": "CUSTOM_AI_API_KEY",
        "docs_url": "",
        "placeholder": "Optional API Key...",
        "requires_key": False,
    },
}

_MODEL_ID_REGEX = re.compile(r"^[a-zA-Z0-9._:/-]{2,120}$")
_ZERO_WIDTH_CHARS_RE = re.compile(r"[\u200b-\u200d\ufeff]")
_BLOCKED_METADATA_HOSTS = {
    "169.254.169.254",
    "169.254.170.2",
    "metadata.google.internal",
    "metadata.goog",
    "fd00:ec2::254",
}
_BLOCKED_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("100.100.100.200"),
    ipaddress.ip_address("fd00:ec2::254"),
}


MAX_AI_RESPONSE_BYTES = 2 * 1024 * 1024
_STREAM_CHUNK_SIZE = 65536
_LINK_LOCAL_V4 = ipaddress.ip_network("169.254.0.0/16")
_LINK_LOCAL_V6 = ipaddress.ip_network("fe80::/10")


class _ResponseTooLargeError(ValueError):
    """Raised when an upstream AI HTTP response exceeds MAX_AI_RESPONSE_BYTES."""


def _allow_local_ai() -> bool:
    return (
        os.getenv("ALLOW_LOCAL_AI", "").strip() == "1"
        and os.getenv("BLOCK_LOCAL_AI", "").strip() != "1"
    )


def _is_blocked_ip(ip_obj: ipaddress._BaseAddress) -> bool:
    """Default-deny non-global IPs unless ALLOW_LOCAL_AI=1; always block link-local/metadata."""
    mapped = getattr(ip_obj, "ipv4_mapped", None)
    if mapped is not None:
        ip_obj = mapped
    if (
        ip_obj in _BLOCKED_METADATA_IPS
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_unspecified
        or (isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _LINK_LOCAL_V4)
        or (isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj in _LINK_LOCAL_V6)
    ):
        return True
    if not ip_obj.is_global:
        return not _allow_local_ai()
    return False


def _close_response(resp: Any) -> None:
    close_fn = getattr(resp, "close", None)
    if callable(close_fn):
        try:
            close_fn()
        except Exception:
            pass


def _read_bounded_bytes(resp: Any, max_bytes: int = MAX_AI_RESPONSE_BYTES) -> bytes:
    """Stream response in chunks with strict byte limit, checking Content-Length early."""
    try:
        headers = getattr(resp, "headers", None) or {}
        cl_raw = headers.get("Content-Length") or headers.get("content-length") if hasattr(headers, "get") else None
        if cl_raw is not None:
            try:
                if int(str(cl_raw).strip()) > max_bytes:
                    raise _ResponseTooLargeError("Phản hồi từ nhà cung cấp AI vượt quá giới hạn kích thước cho phép.")
            except ValueError as exc:
                if isinstance(exc, _ResponseTooLargeError):
                    raise

        if hasattr(resp, "iter_content"):
            buf = bytearray()
            for chunk in resp.iter_content(chunk_size=_STREAM_CHUNK_SIZE):
                if not chunk:
                    continue
                buf.extend(chunk)
                if len(buf) > max_bytes:
                    raise _ResponseTooLargeError("Phản hồi từ nhà cung cấp AI vượt quá giới hạn kích thước cho phép.")
            return bytes(buf)

        raw_content = getattr(resp, "content", None)
        if isinstance(raw_content, (bytes, bytearray)):
            if len(raw_content) > max_bytes:
                raise _ResponseTooLargeError("Phản hồi từ nhà cung cấp AI vượt quá giới hạn kích thước cho phép.")
            return bytes(raw_content)

        raw_text = getattr(resp, "text", "") or ""
        encoded = raw_text.encode("utf-8", errors="replace")
        if len(encoded) > max_bytes:
            raise _ResponseTooLargeError("Phản hồi từ nhà cung cấp AI vượt quá giới hạn kích thước cho phép.")
        return encoded
    finally:
        _close_response(resp)


def _read_bounded_text(resp: Any, max_bytes: int = MAX_AI_RESPONSE_BYTES) -> str:
    return _read_bounded_bytes(resp, max_bytes=max_bytes).decode("utf-8", errors="replace")


def _parse_bounded_json(resp: Any, max_bytes: int = MAX_AI_RESPONSE_BYTES) -> Any:
    raw = _read_bounded_bytes(resp, max_bytes=max_bytes)
    if not raw:
        return {}
    return json.loads(raw.decode("utf-8", errors="replace"))


_DEFAULT_SESSION: Optional[requests.Session] = None
_DEFAULT_SESSION_LOCK = threading.Lock()


def _get_default_session() -> requests.Session:
    """Return a shared fallback requests.Session if caller did not pass one."""
    global _DEFAULT_SESSION
    if _DEFAULT_SESSION is None:
        with _DEFAULT_SESSION_LOCK:
            if _DEFAULT_SESSION is None:
                sess = requests.Session()
                sess.max_redirects = 0
                _DEFAULT_SESSION = sess
    return _DEFAULT_SESSION


def sanitize_api_key(raw_key: Optional[str]) -> str:
    """Strip quotes, whitespace, zero-width chars, CR/LF, and leading Bearer; reject non-printable ASCII."""
    if raw_key is None:
        return ""
    s = str(raw_key)
    s = _ZERO_WIDTH_CHARS_RE.sub("", s)
    s = s.replace("\r", "").replace("\n", "").strip()
    s = s.strip("'\"").strip()
    if s.lower().startswith("bearer "):
        s = s[7:].strip().strip("'\"").strip()
    elif s.lower() == "bearer":
        s = ""

    if not s:
        return ""

    for ch in s:
        code = ord(ch)
        if code < 32 or code > 126:
            raise ValueError("API Key chứa ký tự không hợp lệ (chỉ hỗ trợ ký tự ASCII in được).")
    if any(ch.isspace() for ch in s):
        raise ValueError("API Key không được chứa khoảng trắng.")
    return s


def redact_secret(text: str, secret: Optional[str]) -> str:
    """Redact API key occurrences from text to prevent secret leakage."""
    if not text:
        return ""
    out = str(text)
    if not secret:
        return out
    raw = str(secret)
    stripped = raw.strip().strip("'\"")
    for candidate in (raw, stripped):
        if candidate and len(candidate) >= 4:
            out = out.replace(candidate, "[REDACTED_API_KEY]")
    return out


def normalize_provider(provider: Optional[str]) -> str:
    """Lowercase provider ID and default unknown values to 'gemini'."""
    p = (provider or "").strip().lower()
    return p if p in AI_PROVIDERS else "gemini"


def normalize_model(provider: str, model: Optional[str]) -> str:
    """Normalize model ID per provider, mapping legacy Gemini aliases and validating custom model IDs."""
    p = normalize_provider(provider)
    default_model = AI_PROVIDERS[p]["default_model"]
    m = (model or "").strip()
    if not m:
        return default_model

    if p == "gemini":
        m_lower = m.lower()
        if m_lower in LEGACY_GEMINI_MODEL_ALIASES:
            return LEGACY_GEMINI_MODEL_ALIASES[m_lower]
        if re.match(r"^gemini-(?:1\.[05]|2\.[05])", m_lower):
            if "lite" in m_lower:
                return "gemini-3.5-flash-lite"
            if "pro" in m_lower:
                return "gemini-4-argon"
            return DEFAULT_GEMINI_MODEL
        if m in ALLOWED_GEMINI_MODELS:
            return m

    if _MODEL_ID_REGEX.match(m) and ".." not in m:
        return m
    return default_model


def resolve_gemini_fallback_models(model: Optional[str], max_models: int = 3) -> List[str]:
    """Return ordered list of Gemini models starting with preferred normalized model."""
    pref = normalize_model("gemini", model)
    models = [pref]
    for m in FALLBACK_GEMINI_MODELS:
        if m not in models:
            models.append(m)
    return models[:max(1, max_models)]


def validate_base_url(base_url: Optional[str]) -> Optional[str]:
    """Validate and normalize custom OpenAI-compatible base URL, blocking cloud metadata endpoints."""
    if base_url is None:
        return None
    raw = str(base_url).strip()
    if not raw:
        return None
    if any(ch in raw for ch in ("\r", "\n", "\x00")):
        raise ValueError("Base URL chứa ký tự điều khiển không hợp lệ.")

    parsed = urllib.parse.urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError("Base URL chỉ hỗ trợ giao thức http hoặc https.")

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        raise ValueError("Base URL thiếu tên miền hoặc địa chỉ máy chủ hợp lệ.")
    if parsed.username or parsed.password:
        raise ValueError("Base URL không được chứa thông tin xác thực trong URL.")

    if hostname in _BLOCKED_METADATA_HOSTS:
        raise ValueError("Base URL trỏ tới địa chỉ metadata bị chặn vì lý do bảo mật.")

    allow_local = _allow_local_ai()
    if hostname in ("localhost", "localhost.localdomain"):
        if not allow_local:
            raise ValueError("Base URL trỏ tới địa chỉ nội bộ bị chặn vì lý do bảo mật.")
    else:
        ip_literal: Optional[ipaddress._BaseAddress] = None
        try:
            ip_literal = ipaddress.ip_address(hostname)
        except ValueError:
            ip_literal = None

        if ip_literal is not None:
            if _is_blocked_ip(ip_literal):
                raise ValueError("Base URL trỏ tới địa chỉ metadata hoặc mạng nội bộ bị chặn vì lý do bảo mật.")
        else:
            try:
                infos = socket.getaddrinfo(
                    hostname,
                    parsed.port or (443 if scheme == "https" else 80),
                    proto=socket.IPPROTO_TCP,
                )
            except (socket.gaierror, OSError):
                raise ValueError("Base URL không thể phân giải tên miền.")
            if not infos:
                raise ValueError("Base URL không thể phân giải tên miền.")
            for info in infos:
                raw_ip = info[4][0].split("%")[0]
                if _is_blocked_ip(ipaddress.ip_address(raw_ip)):
                    raise ValueError("Base URL phân giải tới địa chỉ bị chặn vì lý do bảo mật.")

    clean_path = parsed.path.rstrip("/")
    normalized = parsed._replace(
        scheme=scheme,
        path=clean_path,
        params="",
        query="",
        fragment="",
    ).geturl()
    return normalized.rstrip("/")


def resolve_effective_ai_config(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve effective provider, model, base_url, and sanitized key (client or env fallback)."""
    eff_provider = normalize_provider(provider)
    eff_model = normalize_model(eff_provider, model)
    provider_cfg = AI_PROVIDERS[eff_provider]

    config_error: Optional[str] = None
    eff_key = ""
    key_source = "none"

    client_base_raw = str(base_url).strip() if (base_url is not None and str(base_url).strip()) else ""
    env_base_raw = (os.environ.get("CUSTOM_AI_BASE_URL") or "").strip()
    client_overrides_custom_base = bool(
        eff_provider == "custom"
        and client_base_raw
        and client_base_raw.rstrip("/") != env_base_raw.rstrip("/")
    )

    has_client_key_input = api_key is not None and str(api_key).strip() != ""
    if has_client_key_input:
        try:
            eff_key = sanitize_api_key(api_key)
            if eff_key:
                key_source = "client"
        except ValueError as e:
            config_error = str(e)
    elif not client_overrides_custom_base:
        env_raw = os.environ.get(provider_cfg["env_var"], "")
        if env_raw and env_raw.strip():
            try:
                eff_key = sanitize_api_key(env_raw)
                if eff_key:
                    key_source = "env"
            except ValueError as e:
                config_error = str(e)

    eff_base_url: Optional[str] = None
    if eff_provider == "custom":
        raw_base = client_base_raw or env_base_raw
        if raw_base:
            try:
                eff_base_url = validate_base_url(raw_base)
            except ValueError as e:
                if not config_error:
                    config_error = str(e)
    elif provider_cfg["base_url"]:
        eff_base_url = provider_cfg["base_url"]

    is_configured = bool(
        not config_error
        and (eff_key or (eff_provider == "custom" and eff_base_url))
    )

    return {
        "provider": eff_provider,
        "model": eff_model,
        "api_key": eff_key,
        "base_url": eff_base_url,
        "is_configured": is_configured,
        "key_source": key_source,
        "config_error": config_error,
    }


def extract_gemini_text(data: dict) -> str:
    """Safely extract non-thought text from Gemini generateContent JSON response."""
    if not isinstance(data, dict):
        return ""
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return ""
    first_cand = candidates[0]
    if not isinstance(first_cand, dict):
        return ""
    content = first_cand.get("content")
    if not isinstance(content, dict):
        return ""
    parts = content.get("parts")
    if not isinstance(parts, list) or not parts:
        return ""

    non_thought_texts = []
    fallback_texts = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        txt = part.get("text")
        if isinstance(txt, str) and txt.strip():
            fallback_texts.append(txt)
            if not part.get("thought"):
                non_thought_texts.append(txt)

    chosen = non_thought_texts if non_thought_texts else fallback_texts
    return "".join(chosen).strip()


def parse_json_from_llm(raw_text: str) -> Any:
    """Strip markdown code fences / surrounding prose and parse JSON from an LLM output string."""
    if not raw_text or not isinstance(raw_text, str):
        raise ValueError("Phản hồi từ AI rỗng.")

    text = raw_text.strip()

    # 1. Extract content inside markdown fenced blocks if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    candidates: List[str] = []
    if fence_match:
        candidates.append(fence_match.group(1).strip())
    stripped = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    stripped = re.sub(r"\s*```$", "", stripped).strip()
    if stripped not in candidates:
        candidates.append(stripped)
    if text not in candidates:
        candidates.append(text)

    for cand in candidates:
        try:
            return json.loads(cand)
        except (json.JSONDecodeError, TypeError):
            pass

    # 2. Extract outermost {...} or [...] block if prose surrounds the JSON
    obj_start = text.find("{")
    obj_end = text.rfind("}")
    arr_start = text.find("[")
    arr_end = text.rfind("]")

    slices: List[Tuple[int, str]] = []
    if obj_start != -1 and obj_end > obj_start:
        slices.append((obj_start, text[obj_start:obj_end + 1]))
    if arr_start != -1 and arr_end > arr_start:
        slices.append((arr_start, text[arr_start:arr_end + 1]))
    slices.sort(key=lambda item: item[0])

    for _, snippet in slices:
        try:
            return json.loads(snippet)
        except (json.JSONDecodeError, TypeError):
            pass

    raise ValueError("AI trả về dữ liệu không đúng định dạng JSON.")


def _extract_google_error_info(resp: Any, body_text: Optional[str] = None) -> Tuple[str, str, str]:
    """Extract (status, message, raw_text) from a Google Gemini error response for internal classification."""
    raw_text = body_text if body_text is not None else ""
    if body_text is None:
        try:
            raw_text = _read_bounded_text(resp)
        except Exception:
            raw_text = ""
    try:
        payload = json.loads(raw_text) if raw_text else {}
        if isinstance(payload, dict):
            err = payload.get("error") or {}
            if isinstance(err, dict):
                status = str(err.get("status") or "")
                msg = str(err.get("message") or "")
                details = str(err.get("details") or "")
                combined = f"{msg} {details}".strip()
                return status, combined, raw_text
    except Exception:
        pass
    return "", "", raw_text


def _is_gemini_auth_error(resp: Any, body_text: Optional[str] = None) -> bool:
    """Return True if Gemini response indicates an invalid/rejected API key (stop fallbacks immediately)."""
    if resp.status_code in (401, 403):
        if body_text is None:
            _close_response(resp)
        return True
    if resp.status_code == 400:
        status, combined, raw_text = _extract_google_error_info(resp, body_text=body_text)
        blob = f"{status} {combined} {raw_text}"
        if "API_KEY_INVALID" in blob or "API key not valid" in blob or "API key expired" in blob:
            return True
    return False


def _map_openai_compat_error(status_code: int, resp_text: str, provider_name: str, model: str, secret: Optional[str] = None) -> str:
    """Map OpenAI-compatible HTTP status codes to generic Vietnamese error messages without leaking upstream bodies."""
    if resp_text:
        logger.warning(
            "Upstream %s HTTP %s: %s",
            provider_name,
            status_code,
            redact_secret(resp_text[:300], secret),
        )
    if status_code == 401:
        return f"API Key {provider_name} không hợp lệ hoặc đã hết hạn (401)."
    if status_code == 402:
        return f"Tài khoản {provider_name} đã hết số dư hoặc chưa nạp tín dụng (402)."
    if status_code == 403:
        return f"API Key {provider_name} không có quyền truy cập (403)."
    if status_code == 404:
        return f"Không tìm thấy model '{model}' hoặc endpoint không đúng trên {provider_name} (404)."
    if status_code == 429:
        return f"{provider_name} đã vượt giới hạn tần suất / hạn mức (429). Vui lòng thử lại sau."
    return f"Lỗi từ {provider_name} (HTTP {status_code})."


def call_ai_json(
    prompt: str,
    provider: Optional[str] = "gemini",
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: float = 15.0,
    temperature: float = 0.2,
    system_prompt: Optional[str] = None,
    session: Optional[requests.Session] = None,
) -> Tuple[Optional[Any], Optional[str], Optional[str]]:
    """
    Call the configured AI provider and return (parsed_json, used_model, error_message).
    All returned error messages are redacted against the provided/resolved API key.
    """
    cfg = resolve_effective_ai_config(provider, api_key, model, base_url)
    eff_provider = cfg["provider"]
    eff_model = cfg["model"]
    eff_key = cfg["api_key"]
    eff_base_url = cfg["base_url"]

    if cfg["config_error"]:
        return None, None, redact_secret(cfg["config_error"], api_key)
    if not cfg["is_configured"]:
        return None, None, "Chưa cấu hình API Key hoặc Base URL cho AI."

    http = session or _get_default_session()

    if eff_provider == "gemini":
        models_to_try = resolve_gemini_fallback_models(eff_model, max_models=5)
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": eff_key,
        }
        last_error = ""
        saw_404 = False
        tried = set()
        for cand_model in models_to_try:
            tried.add(cand_model)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent"
            try:
                resp = http.post(url, json=payload, headers=headers, timeout=timeout, allow_redirects=False, stream=True)
                if 300 <= resp.status_code < 400:
                    _close_response(resp)
                    return None, None, f"Google Gemini chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật."
                if resp.status_code == 200:
                    raw_text = extract_gemini_text(_parse_bounded_json(resp))
                    if not raw_text:
                        last_error = f"Model {cand_model} trả về phản hồi rỗng."
                        continue
                    try:
                        parsed = parse_json_from_llm(raw_text)
                        return parsed, cand_model, None
                    except ValueError as pe:
                        last_error = str(pe)
                        continue

                err_body = _read_bounded_text(resp)
                if _is_gemini_auth_error(resp, body_text=err_body):
                    msg = f"AUTH_ERROR: API Key Gemini không hợp lệ hoặc bị từ chối ({resp.status_code})."
                    return None, None, redact_secret(msg, eff_key)

                if resp.status_code == 429:
                    last_error = f"Model {cand_model} vượt hạn mức (429)."
                    continue
                if resp.status_code == 404:
                    saw_404 = True
                    last_error = f"Model {cand_model} tạm thời không khả dụng (404)."
                    continue
                if resp.status_code in (500, 503):
                    last_error = f"Model {cand_model} tạm thời không khả dụng ({resp.status_code})."
                    continue

                logger.warning("Gemini HTTP %s (%s): %s", resp.status_code, cand_model, redact_secret(err_body[:300], eff_key))
                last_error = f"Lỗi Google Gemini (HTTP {resp.status_code})."
            except _ResponseTooLargeError as e:
                return None, None, str(e)
            except Exception as e:
                logger.warning("Gemini connection error (%s): %s", cand_model, redact_secret(str(e), eff_key))
                last_error = "Lỗi kết nối đến Google Gemini."
                continue

        # Self-healing on 404: discover live Gemini models and retry up to 2 untried models
        if saw_404:
            live_res = list_provider_models("gemini", eff_key, session=http)
            if live_res.get("success"):
                for disc_model in [m for m in live_res.get("models", []) if m not in tried][:2]:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{disc_model}:generateContent"
                    try:
                        resp = http.post(url, json=payload, headers=headers, timeout=timeout, allow_redirects=False, stream=True)
                        if 300 <= resp.status_code < 400:
                            _close_response(resp)
                            return None, None, f"Google Gemini chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật."
                        if resp.status_code == 200:
                            raw_text = extract_gemini_text(_parse_bounded_json(resp))
                            if raw_text:
                                try:
                                    parsed = parse_json_from_llm(raw_text)
                                    return parsed, disc_model, None
                                except ValueError as pe:
                                    last_error = str(pe)
                                    continue
                        else:
                            err_body = _read_bounded_text(resp)
                            if _is_gemini_auth_error(resp, body_text=err_body):
                                msg = f"AUTH_ERROR: API Key Gemini không hợp lệ hoặc bị từ chối ({resp.status_code})."
                                return None, None, redact_secret(msg, eff_key)
                    except _ResponseTooLargeError as e:
                        return None, None, str(e)
                    except Exception as e:
                        logger.warning("Gemini self-heal error (%s): %s", disc_model, redact_secret(str(e), eff_key))

        return None, None, redact_secret(last_error or "Không thể kết nối đến Google Gemini.", eff_key)

    # OpenAI-compatible providers (openai, groq, openrouter, deepseek, custom)
    provider_name = AI_PROVIDERS[eff_provider]["name"]
    if not eff_base_url:
        return None, None, f"Thiếu Base URL hợp lệ cho {provider_name}."

    clean_base = eff_base_url.rstrip("/")
    url = clean_base if clean_base.endswith("/chat/completions") else f"{clean_base}/chat/completions"

    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if eff_key:
        headers["Authorization"] = f"Bearer {eff_key}"
    if eff_provider == "openrouter":
        headers["HTTP-Referer"] = "https://vocabmaster.local"
        headers["X-Title"] = "VocabMaster Pro"

    messages: List[Dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    prompt_lower = (prompt or "").lower()
    expects_array = ("json array" in prompt_lower) and ("json object" not in prompt_lower)

    body: Dict[str, Any] = {
        "model": eff_model,
        "messages": messages,
        "temperature": temperature,
    }
    if not expects_array:
        body["response_format"] = {"type": "json_object"}

    try:
        req_kwargs: Dict[str, Any] = {"allow_redirects": False, "stream": True}
        resp = http.post(url, json=body, headers=headers, timeout=timeout, **req_kwargs)
        if 300 <= resp.status_code < 400:
            _close_response(resp)
            return None, None, f"{provider_name} chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật."
        if resp.status_code == 400 and "response_format" in body:
            err_lower = _read_bounded_text(resp).lower()
            if any(tok in err_lower for tok in ("response_format", "json_object", "structured", "unsupported")):
                retry_body = dict(body)
                retry_body.pop("response_format", None)
                resp = http.post(url, json=retry_body, headers=headers, timeout=timeout, **req_kwargs)
                if 300 <= resp.status_code < 400:
                    _close_response(resp)
                    return None, None, f"{provider_name} chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật."
            else:
                err_msg = _map_openai_compat_error(400, err_lower, provider_name, eff_model, secret=eff_key)
                return None, None, redact_secret(err_msg, eff_key)

        if resp.status_code == 200:
            data = _parse_bounded_json(resp)
            choices = data.get("choices") if isinstance(data, dict) else None
            if not isinstance(choices, list) or not choices:
                return None, None, f"{provider_name} không trả về kết quả."
            msg_obj = (choices[0] or {}).get("message") or {}
            content = msg_obj.get("content")
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "") for part in content if isinstance(part, dict)
                )
            if not content or not isinstance(content, str):
                return None, None, f"{provider_name} trả về nội dung rỗng."
            try:
                parsed = parse_json_from_llm(content)
            except ValueError as pe:
                return None, None, str(pe)
            return parsed, eff_model, None

        err_text = _read_bounded_text(resp)
        err_msg = _map_openai_compat_error(resp.status_code, err_text, provider_name, eff_model, secret=eff_key)
        if resp.status_code in (401, 403):
            err_msg = f"AUTH_ERROR: {err_msg}"
        return None, None, redact_secret(err_msg, eff_key)
    except _ResponseTooLargeError as e:
        return None, None, str(e)
    except Exception as e:
        logger.warning("Upstream %s call_ai_json failed: %s", provider_name, redact_secret(str(e), eff_key))
        return None, None, f"Lỗi kết nối đến {provider_name}."


_GEMINI_MODEL_EXCLUDES = (
    "embedding",
    "aqa",
    "imagen",
    "veo",
    "tts",
    "transcribe",
    "live",
    "nano-banana",
    "robotics",
    "computer-use",
    "deep-research",
    "-image",
    "lyria",
    "antigravity",
    "customtools",
    "gemini-1.0",
    "gemini-1.5",
    "gemini-2.0",
)
_OPENAI_COMPAT_MODEL_EXCLUDES = (
    "whisper",
    "tts",
    "embedding",
    "moderation",
    "dall-e",
    "gpt-image",
    "prompt-guard",
    "safeguard",
    "audio",
    "realtime",
    "transcribe",
    "babbage",
    "davinci",
)


def _gemini_model_sort_key(model_id: str, curated_order: Dict[str, int]) -> Tuple[int, int, str]:
    """Sort Gemini models so active Gemini 3.x / Gemini 4 models rank ahead of older tiers."""
    if model_id in curated_order:
        return (0, curated_order[model_id], model_id)
    ml = model_id.lower()
    if ml.startswith("gemini-4"):
        return (1, 0, ml)
    if ml.startswith("gemini-3.8"):
        return (1, 1, ml)
    if ml.startswith("gemini-3.6") or ml.startswith("gemini-3.5"):
        return (1, 2, ml)
    if ml.startswith("gemini-3"):
        return (1, 3, ml)
    if ml.startswith("gemini-2.5"):
        return (2, 0, ml)
    return (3, 0, ml)


def list_provider_models(
    provider: Optional[str] = "gemini",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    session: Optional[requests.Session] = None,
) -> Dict[str, Any]:
    """Fetch currently available chat/text models live from the provider's /models endpoint."""
    cfg = resolve_effective_ai_config(provider=provider, api_key=api_key, base_url=base_url)
    eff_provider = cfg["provider"]
    eff_key = cfg["api_key"]
    eff_base_url = cfg["base_url"]
    provider_cfg = AI_PROVIDERS[eff_provider]
    provider_name = provider_cfg["name"]
    default_models = list(provider_cfg["models"])

    if cfg["config_error"]:
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": redact_secret(cfg["config_error"], api_key),
        }

    if not cfg["is_configured"]:
        msg = (
            "Vui lòng nhập Base URL để tải danh sách model."
            if eff_provider == "custom"
            else "Vui lòng nhập API Key để tải danh sách model trực tiếp từ nhà cung cấp."
        )
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": msg,
        }

    http = session or _get_default_session()

    if eff_provider == "gemini":
        url = "https://generativelanguage.googleapis.com/v1beta/models?pageSize=100"
        headers = {"x-goog-api-key": eff_key}
        try:
            resp = http.get(url, headers=headers, timeout=10, allow_redirects=False, stream=True)
            if 300 <= resp.status_code < 400:
                _close_response(resp)
                return {
                    "success": False,
                    "provider": "gemini",
                    "models": default_models,
                    "source": "default",
                    "message": f"Google Gemini chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật.",
                }
            if resp.status_code == 200:
                payload = _parse_bounded_json(resp)
                raw_models = payload.get("models") if isinstance(payload, dict) else []
                discovered: List[str] = []
                seen = set()
                for item in (raw_models or []):
                    if not isinstance(item, dict):
                        continue
                    methods = item.get("supportedGenerationMethods") or []
                    if isinstance(methods, list) and methods and "generateContent" not in methods:
                        continue
                    name = str(item.get("name") or "").strip()
                    if name.startswith("models/"):
                        name = name[len("models/"):]
                    if not name or name in seen:
                        continue
                    nl = name.lower()
                    if any(excl in nl for excl in _GEMINI_MODEL_EXCLUDES):
                        continue
                    seen.add(name)
                    discovered.append(name)

                curated_order = {m: idx for idx, m in enumerate(default_models)}
                discovered.sort(key=lambda m: _gemini_model_sort_key(m, curated_order))
                discovered = discovered[:80]
                if not discovered:
                    return {
                        "success": True,
                        "provider": "gemini",
                        "models": default_models,
                        "source": "default",
                        "message": "Không tìm thấy model phù hợp từ API, sử dụng danh sách mặc định.",
                    }
                return {
                    "success": True,
                    "provider": "gemini",
                    "models": discovered,
                    "source": "live",
                    "message": f"Đã tải {len(discovered)} model mới nhất từ Google Gemini.",
                }

            err_body = _read_bounded_text(resp)
            if _is_gemini_auth_error(resp, body_text=err_body):
                err_msg = "API Key Gemini không hợp lệ hoặc bị từ chối khi tải danh sách model."
            else:
                logger.warning("Gemini list models HTTP %s: %s", resp.status_code, redact_secret(err_body[:300], eff_key))
                err_msg = f"Không thể tải danh sách model Gemini (HTTP {resp.status_code})."
            return {
                "success": False,
                "provider": "gemini",
                "models": default_models,
                "source": "default",
                "message": redact_secret(err_msg, eff_key),
            }
        except _ResponseTooLargeError as e:
            return {
                "success": False,
                "provider": "gemini",
                "models": default_models,
                "source": "default",
                "message": str(e),
            }
        except Exception as e:
            logger.warning("Gemini list models error: %s", redact_secret(str(e), eff_key))
            return {
                "success": False,
                "provider": "gemini",
                "models": default_models,
                "source": "default",
                "message": "Lỗi kết nối khi tải danh sách model Gemini.",
            }

    # OpenAI-compatible /models discovery
    if not eff_base_url:
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": f"Thiếu Base URL cho {provider_name}.",
        }

    clean_base = eff_base_url.rstrip("/")
    if clean_base.endswith("/chat/completions"):
        clean_base = clean_base[:-len("/chat/completions")].rstrip("/")
    url = f"{clean_base}/models"

    headers: Dict[str, str] = {}
    if eff_key:
        headers["Authorization"] = f"Bearer {eff_key}"
    if eff_provider == "openrouter":
        headers["HTTP-Referer"] = "https://vocabmaster.local"
        headers["X-Title"] = "VocabMaster Pro"

    try:
        req_kwargs: Dict[str, Any] = {"allow_redirects": False, "stream": True}
        resp = http.get(url, headers=headers, timeout=10, **req_kwargs)
        if 300 <= resp.status_code < 400:
            _close_response(resp)
            return {
                "success": False,
                "provider": eff_provider,
                "models": default_models,
                "source": "default",
                "message": f"{provider_name} chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật.",
            }
        if resp.status_code == 200:
            payload = _parse_bounded_json(resp)
            raw_items = None
            if isinstance(payload, dict):
                raw_items = payload.get("data")
                if not isinstance(raw_items, list):
                    raw_items = payload.get("models")
            elif isinstance(payload, list):
                raw_items = payload

            discovered = []
            seen = set()
            for item in (raw_items or []):
                if isinstance(item, dict):
                    mid = str(item.get("id") or item.get("name") or "").strip()
                elif isinstance(item, str):
                    mid = item.strip()
                else:
                    mid = ""
                if not mid or mid in seen:
                    continue
                ml = mid.lower()
                if any(excl in ml for excl in _OPENAI_COMPAT_MODEL_EXCLUDES):
                    continue
                seen.add(mid)
                discovered.append(mid)

            curated_order = {m: idx for idx, m in enumerate(default_models)}
            discovered.sort(key=lambda m: (0 if m in curated_order else 1, curated_order.get(m, 0), m.lower()))
            discovered = discovered[:80]
            if not discovered:
                return {
                    "success": True,
                    "provider": eff_provider,
                    "models": default_models,
                    "source": "default",
                    "message": f"Không tìm thấy model phù hợp từ {provider_name}, dùng danh sách mặc định.",
                }
            return {
                "success": True,
                "provider": eff_provider,
                "models": discovered,
                "source": "live",
                "message": f"Đã tải {len(discovered)} model mới nhất từ {provider_name}.",
            }

        err_text = _read_bounded_text(resp)
        err_msg = _map_openai_compat_error(resp.status_code, err_text, provider_name, eff_provider, secret=eff_key)
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": redact_secret(err_msg, eff_key),
        }
    except _ResponseTooLargeError as e:
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": str(e),
        }
    except Exception as e:
        logger.warning("Upstream %s list_provider_models failed: %s", provider_name, redact_secret(str(e), eff_key))
        return {
            "success": False,
            "provider": eff_provider,
            "models": default_models,
            "source": "default",
            "message": f"Lỗi kết nối khi tải model từ {provider_name}.",
        }


def test_ai_connection(
    provider: Optional[str] = "gemini",
    api_key: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    session: Optional[requests.Session] = None,
) -> Dict[str, Any]:
    """Validate credentials & test connectivity for the selected AI provider."""
    eff_provider = normalize_provider(provider)
    eff_model = normalize_model(eff_provider, model)
    provider_cfg = AI_PROVIDERS[eff_provider]
    provider_name = provider_cfg["name"]

    try:
        clean_key = sanitize_api_key(api_key)
    except ValueError as e:
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": 0,
            "message": redact_secret(str(e), api_key),
        }

    eff_base_url: Optional[str] = None
    if eff_provider == "custom":
        if base_url is None or not str(base_url).strip():
            return {
                "valid": False,
                "provider": eff_provider,
                "model": eff_model,
                "latency_ms": 0,
                "message": "Vui lòng nhập Base URL cho Custom OpenAI-compatible endpoint.",
            }
        try:
            eff_base_url = validate_base_url(base_url)
        except ValueError as e:
            return {
                "valid": False,
                "provider": eff_provider,
                "model": eff_model,
                "latency_ms": 0,
                "message": redact_secret(str(e), clean_key),
            }
    else:
        eff_base_url = provider_cfg["base_url"] or None

    if provider_cfg["requires_key"] and not clean_key:
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": 0,
            "message": "Vui lòng nhập API Key để kiểm tra.",
        }

    http = session or _get_default_session()
    start = time.perf_counter()

    if eff_provider == "gemini":
        models = resolve_gemini_fallback_models(eff_model, max_models=5)
        body = {
            "contents": [{"parts": [{"text": "Reply with OK"}]}],
            "generationConfig": {"maxOutputTokens": 64},
        }
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": clean_key,
        }
        last_error = ""
        saw_quota = False
        saw_404 = False
        tried = set()

        for cand_model in models:
            tried.add(cand_model)
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{cand_model}:generateContent"
            try:
                resp = http.post(url, headers=headers, json=body, timeout=8, allow_redirects=False, stream=True)
                latency_ms = int((time.perf_counter() - start) * 1000)

                if 300 <= resp.status_code < 400:
                    _close_response(resp)
                    return {
                        "valid": False,
                        "provider": "gemini",
                        "model": cand_model,
                        "latency_ms": latency_ms,
                        "message": f"Google Gemini chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật.",
                    }

                if resp.status_code == 200:
                    _read_bounded_bytes(resp)
                    note = "" if cand_model == eff_model else f" (tự động chuyển từ {eff_model})"
                    return {
                        "valid": True,
                        "provider": "gemini",
                        "model": cand_model,
                        "latency_ms": latency_ms,
                        "message": f"Gemini API Key hợp lệ và hoạt động tốt (Model: {cand_model}){note}!",
                    }

                err_body = _read_bounded_text(resp)
                if _is_gemini_auth_error(resp, body_text=err_body):
                    if resp.status_code == 403:
                        msg = "API Key bị từ chối (403). Hãy đảm bảo bạn đã bật Generative Language API trên dự án Google Cloud."
                    elif resp.status_code == 401:
                        msg = "API Key không hợp lệ hoặc không được cấp quyền (401)."
                    else:
                        msg = "API Key không hợp lệ. Vui lòng kiểm tra lại mã khóa từ Google AI Studio (thường bắt đầu bằng AIzaSy...)."
                    return {
                        "valid": False,
                        "provider": "gemini",
                        "model": cand_model,
                        "latency_ms": latency_ms,
                        "message": redact_secret(msg, clean_key),
                    }

                if resp.status_code == 429:
                    saw_quota = True
                    last_error = "API Key đã vượt hạn mức miễn phí (429 Quota Exceeded). Vui lòng thử lại sau hoặc dùng key khác."
                    continue

                if resp.status_code == 404:
                    saw_404 = True
                    last_error = f"Model {cand_model} không khả dụng (404)."
                    continue

                logger.warning("Gemini test HTTP %s (%s): %s", resp.status_code, cand_model, redact_secret(err_body[:300], clean_key))
                last_error = f"Lỗi Google Gemini (HTTP {resp.status_code})."
            except _ResponseTooLargeError as e:
                return {
                    "valid": False,
                    "provider": "gemini",
                    "model": cand_model,
                    "latency_ms": int((time.perf_counter() - start) * 1000),
                    "message": str(e),
                }
            except Exception as e:
                logger.warning("Gemini test connection error (%s): %s", cand_model, redact_secret(str(e), clean_key))
                last_error = "Lỗi kết nối mạng đến Google Gemini."

        # Self-healing: if static fallback models returned 404, discover live models from Gemini API
        if saw_404:
            live_res = list_provider_models("gemini", clean_key, session=http)
            if live_res.get("success"):
                extra_candidates = [m for m in live_res.get("models", []) if m not in tried][:2]
                for disc_model in extra_candidates:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{disc_model}:generateContent"
                    try:
                        resp = http.post(url, headers=headers, json=body, timeout=10, allow_redirects=False, stream=True)
                        latency_ms = int((time.perf_counter() - start) * 1000)
                        if 300 <= resp.status_code < 400:
                            _close_response(resp)
                            return {
                                "valid": False,
                                "provider": "gemini",
                                "model": disc_model,
                                "latency_ms": latency_ms,
                                "message": f"Google Gemini chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật.",
                            }
                        if resp.status_code == 200:
                            _read_bounded_bytes(resp)
                            return {
                                "valid": True,
                                "provider": "gemini",
                                "model": disc_model,
                                "latency_ms": latency_ms,
                                "message": f"Gemini API Key hợp lệ (tự động chọn model khả dụng: {disc_model})!",
                            }
                        err_body = _read_bounded_text(resp)
                        if _is_gemini_auth_error(resp, body_text=err_body):
                            return {
                                "valid": False,
                                "provider": "gemini",
                                "model": disc_model,
                                "latency_ms": latency_ms,
                                "message": "API Key không hợp lệ hoặc bị từ chối.",
                            }
                    except _ResponseTooLargeError as e:
                        return {
                            "valid": False,
                            "provider": "gemini",
                            "model": disc_model,
                            "latency_ms": int((time.perf_counter() - start) * 1000),
                            "message": str(e),
                        }
                    except Exception as e:
                        logger.warning("Gemini self-heal test error (%s): %s", disc_model, redact_secret(str(e), clean_key))

        latency_ms = int((time.perf_counter() - start) * 1000)
        if saw_quota and not last_error:
            last_error = "API Key đã vượt hạn mức miễn phí (429 Quota Exceeded). Vui lòng thử lại sau hoặc dùng key khác."
        return {
            "valid": False,
            "provider": "gemini",
            "model": eff_model,
            "latency_ms": latency_ms,
            "message": redact_secret(last_error or "Không thể kết nối đến Google Gemini.", clean_key),
        }

    # OpenAI-compatible provider test
    if not eff_base_url:
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": 0,
            "message": f"Thiếu Base URL cho {provider_name}.",
        }

    clean_base = eff_base_url.rstrip("/")
    url = clean_base if clean_base.endswith("/chat/completions") else f"{clean_base}/chat/completions"

    headers: Dict[str, str] = {"Content-Type": "application/json"}
    if clean_key:
        headers["Authorization"] = f"Bearer {clean_key}"
    if eff_provider == "openrouter":
        headers["HTTP-Referer"] = "https://vocabmaster.local"
        headers["X-Title"] = "VocabMaster Pro"

    body = {
        "model": eff_model,
        "messages": [{"role": "user", "content": "Reply with OK"}],
        "max_tokens": 16,
    }

    try:
        req_kwargs: Dict[str, Any] = {"allow_redirects": False, "stream": True}
        resp = http.post(url, headers=headers, json=body, timeout=10, **req_kwargs)
        if 300 <= resp.status_code < 400:
            _close_response(resp)
            return {
                "valid": False,
                "provider": eff_provider,
                "model": eff_model,
                "latency_ms": int((time.perf_counter() - start) * 1000),
                "message": f"{provider_name} chuyển hướng (HTTP {resp.status_code}) bị chặn vì lý do bảo mật.",
            }
        latency_ms = int((time.perf_counter() - start) * 1000)
        if resp.status_code == 200:
            _read_bounded_bytes(resp)
            return {
                "valid": True,
                "provider": eff_provider,
                "model": eff_model,
                "latency_ms": latency_ms,
                "message": f"{provider_name} kết nối thành công (Model: {eff_model}, {latency_ms}ms)!",
            }
        err_text = _read_bounded_text(resp)
        err_msg = _map_openai_compat_error(resp.status_code, err_text, provider_name, eff_model, secret=clean_key)
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": latency_ms,
            "message": redact_secret(err_msg, clean_key),
        }
    except _ResponseTooLargeError as e:
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": int((time.perf_counter() - start) * 1000),
            "message": str(e),
        }
    except Exception as e:
        latency_ms = int((time.perf_counter() - start) * 1000)
        logger.warning("Upstream %s test_ai_connection failed: %s", provider_name, redact_secret(str(e), clean_key))
        return {
            "valid": False,
            "provider": eff_provider,
            "model": eff_model,
            "latency_ms": latency_ms,
            "message": f"Lỗi kết nối đến {provider_name}.",
        }


def get_providers_metadata() -> Dict[str, Any]:
    """Return provider metadata and boolean server key status (never exposing raw keys)."""
    providers_list = []
    server_keys_configured = {}
    for p_id, cfg in AI_PROVIDERS.items():
        env_val = os.environ.get(cfg["env_var"], "")
        server_keys_configured[p_id] = bool(env_val and env_val.strip())
        providers_list.append({
            "id": cfg["id"],
            "name": cfg["name"],
            "default_model": cfg["default_model"],
            "models": list(cfg["models"]),
            "base_url": cfg["base_url"],
            "docs_url": cfg["docs_url"],
            "placeholder": cfg["placeholder"],
            "requires_key": cfg["requires_key"],
        })

    return {
        "providers": providers_list,
        "default_provider": "gemini",
        "server_keys_configured": server_keys_configured,
    }
