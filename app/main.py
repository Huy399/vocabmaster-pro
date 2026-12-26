"""
FastAPI Server for Vocabulary Learning Web Application.
"""
import os
import io
import re
import csv
import hmac
import json
import posixpath
import shutil
import time
import asyncio
import logging
import threading
import urllib.parse
from collections import defaultdict, OrderedDict
import copy
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, Request, File, UploadFile, Form, HTTPException, Query, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

import app.auth as app_auth
import app.database as app_db
import app.hf_sync as app_hf_sync
from app.database import (
    init_db, save_document, save_words, save_exam_words, get_all_words, count_words, get_due_words,
    get_decks_tree, get_trap_reversal_rate, enrich_word_thesaurus,
    update_srs_review, get_stats, delete_word_by_id, clear_all_words_db,
    get_all_documents, get_document_by_id, delete_document_by_id, clear_all_documents_db,
    check_words_saved_status
)
from app.vocab_import import ImportSource, detect_and_parse
from app.exam_quiz import generate_trap_quiz_batch
from app.parsers import (
    extract_text_from_pdf, extract_text_from_docx, extract_text_from_txt,
    extract_text_from_csv, clean_text
)
from fastapi.middleware.gzip import GZipMiddleware
from app.offline_full_dict import VN_CHAR_REGEX, ensure_fts_index
from app.vocab_engine import (
    process_document_vocabulary, clean_vietnamese_text, generate_smart_distractors,
    fetch_thesaurus, get_http_session, translate_smart_with_ai, search_topic_vocabulary, IDIOMS_MAP
)
from app.ai_client import (
    AI_PROVIDERS,
    ALLOWED_GEMINI_MODELS,
    DEFAULT_GEMINI_MODEL,
    LEGACY_GEMINI_MODEL_ALIASES,
    normalize_provider,
    normalize_model,
    sanitize_api_key,
    validate_base_url,
    resolve_effective_ai_config,
    test_ai_connection,
    list_provider_models,
    get_providers_metadata,
    redact_secret,
)

# IDIOMS_MAP được dùng chung từ app.vocab_engine

CONTRACTION_REPLACEMENTS = {
    r"\bcan['’]t\b": "can not",
    r"\bwon['’]t\b": "will not",
    r"\bshan['’]t\b": "shall not",
    r"\b([a-zA-Z]+)n['’]t\b": r"\1 not",
    r"\b([a-zA-Z]+)['’]ve\b": r"\1 have",
    r"\b([a-zA-Z]+)['’]re\b": r"\1 are",
    r"\b([a-zA-Z]+)['’]d\b": r"\1 would",
    r"\b([a-zA-Z]+)['’]ll\b": r"\1 will",
    r"\b([a-zA-Z]+)['’]m\b": r"\1 am",
    r"\b([a-zA-Z]+)['’]s\b": r"\1 is",
}

def _warn_if_ephemeral_data_dir(data_dir: str, mounts_path: str = "/proc/mounts") -> bool:
    """Warn on startup when VOCAB_DATA_DIR resides on ephemeral rootfs '/' in Render/container."""
    raw_dir = (data_dir or "").strip() or os.path.dirname(os.path.abspath(app_db.DB_PATH))
    resolved = os.path.realpath(raw_dir)
    on_render = bool((os.environ.get("RENDER") or "").strip())
    in_container_app = resolved == "/app" or resolved.startswith("/app/")
    if not on_render and not in_container_app:
        return False

    matched_mount = None
    try:
        if os.path.exists(mounts_path):
            with open(mounts_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) < 2:
                        continue
                    mp = parts[1].replace("\\040", " ")
                    if resolved == mp or (mp == "/" or resolved.startswith(mp.rstrip("/") + "/")):
                        if matched_mount is None or len(mp) > len(matched_mount):
                            matched_mount = mp
    except OSError:
        matched_mount = None

    if matched_mount is None:
        cur = resolved
        while True:
            if os.path.ismount(cur) or cur == "/":
                matched_mount = cur
                break
            parent = os.path.dirname(cur)
            if parent == cur:
                matched_mount = "/"
                break
            cur = parent

    if matched_mount == "/":
        logger.warning(
            "VOCAB_DATA_DIR (%s) is not mounted on a persistent disk; SQLite data may be lost on container restart.",
            raw_dir,
        )
        return True
    return False


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize DB, restore HF Dataset snapshot if enabled, verify FTS index, and flush on shutdown."""
    await run_in_threadpool(app_hf_sync.restore_from_hf)
    init_db()
    cleanup_adversarial_records()
    await run_in_threadpool(ensure_fts_index)
    effective_data_dir = (os.environ.get("VOCAB_DATA_DIR") or "").strip() or os.path.dirname(os.path.abspath(app_db.DB_PATH))
    if not app_hf_sync.is_hf_sync_enabled():
        _warn_if_ephemeral_data_dir(effective_data_dir)
    app_hf_sync.start_sync_worker()
    try:
        yield
    finally:
        await run_in_threadpool(app_hf_sync.stop_sync_worker)


app = FastAPI(
    title="VocabMaster - Smart Vocabulary Learning App",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
DEFAULT_CORS_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
]
_CORS_RENDER_PLACEHOLDER = "https://<service>.onrender.com"


def _resolve_cors_origins() -> list[str]:
    """Resolve allowed CORS/CSRF origins: explicit CORS_ORIGINS env, or defaults + RENDER_EXTERNAL_URL + PORT."""
    env_val = os.environ.get("CORS_ORIGINS", "")
    raw_explicit = [o.strip().rstrip("/") for o in env_val.split(",") if o.strip()]
    had_placeholder = any(o.lower() == _CORS_RENDER_PLACEHOLDER for o in raw_explicit)
    explicit = [o for o in raw_explicit if o.lower() != _CORS_RENDER_PLACEHOLDER]
    render_url = (os.environ.get("RENDER_EXTERNAL_URL") or "").strip().rstrip("/")
    if explicit:
        if had_placeholder and render_url and render_url not in explicit:
            explicit.append(render_url)
        return explicit
    domain_env = (os.environ.get("DOMAIN") or os.environ.get("SPACE_HOST") or "").strip().rstrip("/")
    if domain_env:
        clean_domain = re.sub(r"^https?://", "", domain_env, flags=re.IGNORECASE).strip("/")
        if clean_domain and "/" not in clean_domain and not any(ch.isspace() for ch in clean_domain):
            domain_origin = f"https://{clean_domain}"
            if os.environ.get("DEV_NO_AUTH", "").strip() != "1":
                origins = [domain_origin]
                if render_url and render_url not in origins:
                    origins.append(render_url)
                return origins
            origins = list(DEFAULT_CORS_ORIGINS)
            if domain_origin not in origins:
                origins.append(domain_origin)
        else:
            origins = list(DEFAULT_CORS_ORIGINS)
    else:
        origins = list(DEFAULT_CORS_ORIGINS)
    if render_url and render_url not in origins:
        origins.append(render_url)
    port = (os.environ.get("PORT") or "").strip()
    if port.isdigit():
        for local_origin in (f"http://localhost:{port}", f"http://127.0.0.1:{port}"):
            if local_origin not in origins:
                origins.append(local_origin)
    return origins


CORS_ORIGINS = _resolve_cors_origins()

_RATE_LIMIT_STORE: OrderedDict = OrderedDict()
_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_WINDOW = 60  # seconds
_LAST_RATE_LIMIT_CLEANUP = 0.0
MAX_RATE_LIMIT_KEYS = 4096
_STRICT_RATE_LIMIT = 25
_STRICT_RATE_LIMIT_GROUPS = {
    "/api/test-ai-key": "ai_key_test",
    "/api/test-gemini-key": "ai_key_test",
    "/api/ai/models": "ai_models",
    "/api/words/enrich-thesaurus": "enrich",
    "/api/translate-smart": "translate_smart",
    "/api/upload": "upload",
    "/api/upload-background": "upload",
}


def _classify_rate_limit(path: str) -> tuple[str, int]:
    norm_path = path.rstrip("/") or "/"
    strict_group = _STRICT_RATE_LIMIT_GROUPS.get(norm_path)
    if strict_group is not None:
        return strict_group, _STRICT_RATE_LIMIT
    if "/api/thesaurus" in norm_path or "/api/tts" in norm_path:
        return "medium", 180
    return "default", 350


def _record_rate_limit_hit(bucket_key: str, now: float, max_reqs: int) -> bool:
    """Record a rate-limit hit under bounded OrderedDict; returns True if allowed, False if 429."""
    global _LAST_RATE_LIMIT_CLEANUP
    with _RATE_LIMIT_LOCK:
        if (now - _LAST_RATE_LIMIT_CLEANUP > 60) or (len(_RATE_LIMIT_STORE) >= MAX_RATE_LIMIT_KEYS):
            _LAST_RATE_LIMIT_CLEANUP = now
            stale_keys = [
                k for k, ts in list(_RATE_LIMIT_STORE.items())
                if not ts or (now - ts[-1] >= _RATE_LIMIT_WINDOW)
            ]
            for k in stale_keys:
                _RATE_LIMIT_STORE.pop(k, None)

        existing = _RATE_LIMIT_STORE.get(bucket_key)
        timestamps = [t for t in existing if now - t < _RATE_LIMIT_WINDOW] if existing else []
        if len(timestamps) >= max_reqs:
            _RATE_LIMIT_STORE[bucket_key] = timestamps
            _RATE_LIMIT_STORE.move_to_end(bucket_key)
            return False

        if bucket_key not in _RATE_LIMIT_STORE:
            while len(_RATE_LIMIT_STORE) >= MAX_RATE_LIMIT_KEYS:
                _RATE_LIMIT_STORE.popitem(last=False)

        timestamps.append(now)
        _RATE_LIMIT_STORE[bucket_key] = timestamps
        _RATE_LIMIT_STORE.move_to_end(bucket_key)
        return True


@app.middleware("http")
async def rate_limit_middleware(request, call_next):
    # Bỏ qua preflight OPTIONS, static files và trang chủ
    if request.method.upper() == "OPTIONS":
        return await call_next(request)
    path = request.url.path
    if path.startswith("/static") or path == "/" or path == "/favicon.ico":
        return await call_next(request)

    client_ip = request.client.host if request.client else "127.0.0.1"
    group, max_reqs = _classify_rate_limit(path)
    active_uid = app_db.get_current_user_id()
    bucket_key = f"uid:{active_uid}:{group}" if active_uid else f"ip:{client_ip}:{group}"
    if not _record_rate_limit_hit(bucket_key, time.time(), max_reqs):
        return JSONResponse(
            status_code=429,
            content={"detail": "Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau 1 phút."}
        )
    return await call_next(request)


def _is_rate_limit_exceeded(bucket_key: str, now: float, max_reqs: int) -> bool:
    """Read-only check whether bucket_key is already saturated (prevents pre-auth CPU DoS)."""
    with _RATE_LIMIT_LOCK:
        existing = _RATE_LIMIT_STORE.get(bucket_key)
        if not existing:
            return False
        recent = [t for t in existing if now - t < _RATE_LIMIT_WINDOW]
        return len(recent) >= max_reqs


def _normalize_request_path(raw_path: str) -> str:
    """Normalize POSIX URL path to prevent `/static//uploads/` or `/static/css/../uploads/` bypasses."""
    if not raw_path:
        return "/"
    norm = posixpath.normpath(raw_path)
    if not norm.startswith("/"):
        norm = "/" + norm
    return norm


_AUTH_PUBLIC_PATHS = {"/", "/favicon.ico", "/api/health", "/api/auth/config"}
_AUTH_FAIL_RATE_LIMIT = 60


def _is_public_path(raw_path: str) -> bool:
    if "//" in raw_path or ".." in raw_path or "\\" in raw_path:
        return False
    norm = _normalize_request_path(raw_path).rstrip("/") or "/"
    if norm in _AUTH_PUBLIC_PATHS:
        return True
    if norm.startswith("/static/"):
        if norm == "/static/uploads" or norm.startswith("/static/uploads/"):
            return False
        return True
    return False


@app.middleware("http")
async def firebase_auth_middleware(request: Request, call_next):
    if request.method.upper() == "OPTIONS":
        return await call_next(request)
    if not app_auth.is_auth_enabled():
        return await call_next(request)

    raw_path = request.url.path
    norm_path = _normalize_request_path(raw_path).rstrip("/") or "/"
    if norm_path == "/static/uploads" or norm_path.startswith("/static/uploads/"):
        return JSONResponse(
            status_code=403,
            content={"detail": "Forbidden: use authenticated /api/uploads endpoint"},
        )
    if _is_public_path(raw_path):
        return await call_next(request)

    client_ip = request.client.host if request.client else "127.0.0.1"
    fail_bucket = f"authfail:{client_ip}"
    if _is_rate_limit_exceeded(fail_bucket, time.time(), _AUTH_FAIL_RATE_LIMIT):
        return JSONResponse(
            status_code=429,
            content={"detail": "Quá nhiều lần xác thực không hợp lệ. Vui lòng thử lại sau 1 phút."},
        )

    auth_header = request.headers.get("authorization")
    try:
        user = await run_in_threadpool(app_auth.authenticate_bearer_header, auth_header)
    except app_auth.AuthConfigError:
        return JSONResponse(
            status_code=503,
            content={"detail": "Hệ thống xác thực chưa được cấu hình đầy đủ."},
        )
    except app_auth.AuthUnauthorizedError:
        if not _record_rate_limit_hit(fail_bucket, time.time(), _AUTH_FAIL_RATE_LIMIT):
            return JSONResponse(
                status_code=429,
                content={"detail": "Quá nhiều lần xác thực không hợp lệ. Vui lòng thử lại sau 1 phút."},
            )
        return JSONResponse(
            status_code=401,
            content={"detail": "Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except app_auth.AuthForbiddenError:
        if not _record_rate_limit_hit(fail_bucket, time.time(), _AUTH_FAIL_RATE_LIMIT):
            return JSONResponse(
                status_code=429,
                content={"detail": "Quá nhiều yêu cầu bị từ chối. Vui lòng thử lại sau 1 phút."},
            )
        return JSONResponse(
            status_code=403,
            content={"detail": "Tài khoản của bạn chưa được cấp quyền truy cập nhóm này."},
        )

    request.state.user = user
    uid_token = app_db.set_current_user_id(user.uid)
    try:
        return await call_next(request)
    finally:
        app_db.reset_current_user_id(uid_token)

def _get_allowed_origins() -> set[str]:
    """Resolve allowed CORS/CSRF origins dynamically from env or defaults."""
    return {o.rstrip("/").lower() for o in _resolve_cors_origins()}


@app.middleware("http")
async def origin_csrf_middleware(request: Request, call_next):
    if request.method.upper() in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = (request.headers.get("origin") or "").strip()
        if origin and origin.rstrip("/").lower() not in _get_allowed_origins():
            return JSONResponse(status_code=403, content={"detail": "Forbidden: disallowed Origin"})
    return await call_next(request)


# Register CORSMiddleware AFTER rate_limit_middleware & origin_csrf_middleware (Starlette LIFO)
# so 429 and 403 responses still carry Access-Control-Allow-Origin headers.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def smart_cache_middleware(request, call_next):
    response = await call_next(request)
    path = request.url.path
    in_hf_space = bool((os.environ.get("SPACE_HOST") or "").strip())
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    if not in_hf_space:
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=(), microphone=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin-allow-popups")
    fb_origin = app_auth.get_safe_firebase_auth_origin()
    extra_fb = f" {fb_origin}" if fb_origin else ""
    frame_ancestors = "frame-ancestors 'self' https://huggingface.co" if in_hf_space else "frame-ancestors 'none'"
    response.headers.setdefault(
        "Content-Security-Policy-Report-Only",
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' https://www.gstatic.com https://apis.google.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' https: data: blob:; media-src 'self' blob: data:; "
        f"connect-src 'self' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com https://www.googleapis.com https://apis.google.com{extra_fb}; "
        f"frame-src 'self' https://accounts.google.com{extra_fb}; "
        f"{frame_ancestors}",
    )
    xf_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    if request.url.scheme == "https" or xf_proto == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if path.endswith(".html") or path == "/":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    elif path.endswith(".js") or path.endswith(".css"):
        if request.query_params.get("v"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
    elif path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "private, no-store")
    return response

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)

def _normalize_gemini_model(model: Optional[str]) -> str:
    """Normalize Gemini model name, delegating to app.ai_client.normalize_model."""
    return normalize_model("gemini", model)


def _extract_ai_request_config(
    x_ai_api_key: Optional[str] = None,
    x_gemini_api_key: Optional[str] = None,
    x_ai_provider: Optional[str] = None,
    x_ai_model: Optional[str] = None,
    x_ai_base_url: Optional[str] = None,
    param_provider: Optional[str] = None,
    param_api_key: Optional[str] = None,
    param_model: Optional[str] = None,
    param_base_url: Optional[str] = None,
) -> tuple[str, Optional[str], str, Optional[str]]:
    """
    Resolve (provider, api_key, model, base_url) prioritizing AI HTTP headers
    with fallback to form/query/body parameters.
    """
    eff_provider = normalize_provider(x_ai_provider or param_provider or "gemini")
    if x_ai_api_key is not None and str(x_ai_api_key).strip() != "":
        raw_key = x_ai_api_key
    elif eff_provider == "gemini" and x_gemini_api_key is not None and str(x_gemini_api_key).strip() != "":
        raw_key = x_gemini_api_key
    elif param_api_key is not None and str(param_api_key).strip() != "":
        raw_key = param_api_key
    else:
        raw_key = x_gemini_api_key

    eff_model = normalize_model(eff_provider, x_ai_model or param_model)
    raw_base_url = x_ai_base_url if (x_ai_base_url is not None and str(x_ai_base_url).strip() != "") else param_base_url
    return eff_provider, raw_key, eff_model, raw_base_url


def _require_admin_key(x_admin_key: Optional[str]) -> None:
    """Authorize destructive actions: authenticated Firebase users own their isolated workspace;
    legacy single-tenant mode enforces X-Admin-Key fail-closed unless DEV_NO_AUTH=1."""
    if app_auth.is_auth_enabled():
        if app_db.get_current_user_id() is not None:
            return
        raise HTTPException(status_code=403, detail="Forbidden: authentication required")
    admin_key = (os.environ.get("ADMIN_API_KEY") or "").strip()
    if admin_key:
        if not x_admin_key or not hmac.compare_digest(
            x_admin_key.encode("utf-8"), admin_key.encode("utf-8")
        ):
            raise HTTPException(status_code=403, detail="Forbidden: invalid or missing X-Admin-Key")
        return
    if os.environ.get("DEV_NO_AUTH", "").strip() == "1":
        return
    raise HTTPException(status_code=403, detail="Admin API key required.")


def get_uploads_dir() -> str:
    """Return custom background uploads directory, isolated per user when authenticated."""
    uid = app_db.get_current_user_id()
    if uid is not None:
        user_dir = app_db.get_user_data_dir(uid)
        uploads_candidate = os.path.join(user_dir, "uploads")
        if os.path.islink(uploads_candidate):
            raise ValueError("Symlink uploads directory is not allowed")
        uploads_real = os.path.realpath(uploads_candidate)
        if os.path.commonpath([user_dir, uploads_real]) != user_dir or uploads_real == user_dir:
            raise ValueError("User uploads directory escapes user data directory")
        return uploads_real
    data_dir = (os.environ.get("VOCAB_DATA_DIR") or "").strip()
    if data_dir:
        return os.path.join(data_dir, "uploads")
    return os.path.join(STATIC_DIR, "uploads")


def cleanup_adversarial_records():
    """Dọn dẹp các bản ghi XSS payload thử nghiệm còn sót lại trong DB."""
    try:
        import sqlite3
        db_path = app_db.DB_PATH
        if db_path and os.path.exists(db_path):
            conn = sqlite3.connect(db_path)
            try:
                cur = conn.cursor()
                cur.execute(
                    "DELETE FROM words WHERE word LIKE '%<script%' OR word LIKE '%<img%' "
                    "OR word LIKE '%onerror%' OR meaning_vi LIKE '%<script%' OR meaning_vi LIKE '%onerror%'"
                )
                conn.commit()
            finally:
                conn.close()
    except Exception as e:
        logger.warning(f"Adversarial cleanup failed: {e}")

# Lifespan (startup) calls init_db() and cleanup_adversarial_records() above.

def sanitize_input_text(val: Optional[str], strip_tags: bool = True) -> str:
    """
    Khử độc an toàn dữ liệu đầu vào chống tấn công XSS, Script Injection, event handlers và HTML tags độc hại.
    """
    if not val:
        return ""
    s = str(val).strip()
    # Loại bỏ triệt để các thẻ thực thi mã độc và nội dung bên trong
    s = re.sub(r'(?is)<\s*(?:script|svg|iframe|style|object|embed|applet|form|base|meta)[^>]*>.*?<\s*/\s*(?:script|svg|iframe|style|object|embed|applet|form|base|meta)\s*>', '', s)
    s = re.sub(r'(?is)<\s*(?:script|svg|iframe|style|object|embed|applet|form|base|meta)[^>]*>', '', s)
    # Loại bỏ pseudo-protocols nguy hiểm
    s = re.sub(r'(?i)\b(?:javascript|vbscript|data\s*:\s*text\/html)\s*:', '', s)
    # Loại bỏ các event handlers HTML (onfoo=...)
    s = re.sub(r'(?i)\bon[a-z]+\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', '', s)
    if strip_tags:
        s = re.sub(r'<[^>]*>', '', s)
    return s.strip()

# Models
class ReviewPayload(BaseModel):
    word_id: int
    quality: int # 0 to 5
    mode: str = "flashcard"


class TrapAnswerPayload(BaseModel):
    word_id: int
    mode: str
    chosen_index: int = Field(..., ge=0, le=3)
    answer_index: int = Field(..., ge=0, le=3)
    trap_index: int = Field(..., ge=-1, le=3)
    ms: int = Field(..., ge=0)


class EnrichThesaurusPayload(BaseModel):
    deck: str
    limit: int = Field(20, ge=1, le=50)

class ManualWordPayload(BaseModel):
    word: str
    meaning_vi: Optional[str] = None
    definition: Optional[str] = None
    ipa: Optional[str] = ""
    pos: Optional[str] = "noun"
    example_sentence: Optional[str] = ""
    cefr_level: Optional[str] = "B1"

class BatchWordsPayload(BaseModel):
    words: List[ManualWordPayload]

class GeminiKeyPayload(BaseModel):
    api_key: Optional[str] = ""
    model: Optional[str] = DEFAULT_GEMINI_MODEL
    provider: Optional[str] = "gemini"
    base_url: Optional[str] = None


class AIKeyTestPayload(BaseModel):
    provider: str = "gemini"
    api_key: Optional[str] = ""
    model: Optional[str] = None
    base_url: Optional[str] = None


class AIModelsListPayload(BaseModel):
    provider: Optional[str] = "gemini"
    api_key: Optional[str] = ""
    base_url: Optional[str] = None


class SmartTranslatePayload(BaseModel):
    text: str
    source_lang: Optional[str] = "en"
    target_lang: Optional[str] = "vi"
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None


@app.get("/api/ai/providers")
def api_get_ai_providers():
    """Trả về metadata các nhà cung cấp AI và trạng thái server key (chỉ boolean)."""
    return get_providers_metadata()


@app.post("/api/ai/models")
def api_list_ai_models(
    payload: Optional[AIModelsListPayload] = None,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    """Tải danh sách model khả dụng trực tiếp từ nhà cung cấp AI."""
    eff_provider, raw_key, _, eff_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_base_url=x_ai_base_url,
        param_provider=payload.provider if payload else None,
        param_api_key=payload.api_key if payload else None,
        param_base_url=payload.base_url if payload else None,
    )
    result = list_provider_models(
        provider=eff_provider,
        api_key=raw_key,
        base_url=eff_base_url,
        session=get_http_session(),
    )
    result["message"] = redact_secret(result.get("message", ""), raw_key)
    return result

@app.get("/api/health")
async def api_health():
    return {"status": "ok", "service": "VocabMaster API", "version": "2.0.0"}


@app.get("/api/auth/config")
async def api_auth_config():
    """Public client configuration for Firebase Auth (never exposes ALLOWED_EMAILS or secrets)."""
    return app_auth.get_public_auth_config()


@app.get("/api/auth/me")
async def api_auth_me(request: Request):
    """Return authenticated user profile (protected when auth is enabled)."""
    user = getattr(request.state, "user", None)
    if user is not None:
        return user.to_dict()
    if not app_auth.is_auth_enabled():
        return {
            "uid": "local_dev",
            "email": "dev@localhost",
            "name": "Local Dev",
            "picture": "",
            "auth_required": False,
        }
    raise HTTPException(status_code=401, detail="Unauthorized")

@app.api_route("/", methods=["GET", "HEAD"])
def read_root():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "VocabMaster API is running. static/index.html not yet created."}

@app.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    gemini_api_key: Optional[str] = Form(None),
    gemini_model: Optional[str] = Form(DEFAULT_GEMINI_MODEL),
    ai_provider: Optional[str] = Form(None),
    ai_model: Optional[str] = Form(None),
    ai_base_url: Optional[str] = Form(None),
    max_words: Optional[str] = Form("all"),
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    eff_provider, effective_key, effective_model, effective_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
        param_provider=ai_provider,
        param_api_key=None,
        param_model=ai_model or gemini_model,
        param_base_url=None,
    )
    # Chống Path Traversal: chuẩn hóa tên tệp chỉ lấy phần tên cơ sở
    raw_filename = file.filename or "unknown"
    base_name = os.path.basename(raw_filename.replace("\\", "/")) or "unknown"
    clean_base = re.sub(r'[<>"\'/\\|?*:;]', '_', base_name)
    filename = sanitize_input_text(clean_base, strip_tags=True) or "unknown"
    ext = os.path.splitext(filename)[1].lower()

    # Stream chunks với giới hạn an toàn tối đa 25MB
    MAX_DOC_SIZE = 25 * 1024 * 1024
    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_DOC_SIZE:
            raise HTTPException(status_code=413, detail="Kích thước tài liệu không được vượt quá 25MB.")
        chunks.append(chunk)
    content = b"".join(chunks)

    # Offload việc bóc tách văn bản, tính toán CPU và ghi DB sang threadpool để không chặn event loop
    def _build_import_source(
        raw_text_val: str,
        preextracted_tables: Optional[List[List[List[str]]]] = None,
    ) -> ImportSource:
        src_lines = [ln for ln in (raw_text_val or "").splitlines() if ln.strip()]
        src_tables: List[List[List[str]]] = list(preextracted_tables or [])
        src_csv_rows = None

        if ext == ".csv":
            try:
                decoded_csv = extract_text_from_txt(content)
                if decoded_csv and decoded_csv.strip():
                    src_lines = [ln for ln in decoded_csv.splitlines() if ln.strip()]
                    sample = decoded_csv[:4096]
                    try:
                        dialect = csv.Sniffer().sniff(sample, delimiters=[",", ";", "\t", "|"])
                    except Exception:
                        dialect = "excel"
                    src_csv_rows = list(csv.DictReader(io.StringIO(decoded_csv), dialect=dialect))
            except Exception as csv_err:
                logger.debug(f"CSV DictReader inspection for import adapter failed: {csv_err}")

        return ImportSource(
            filename=filename,
            ext=ext,
            lines=src_lines,
            tables=src_tables,
            csv_rows=src_csv_rows,
        )

    def _sync_process_upload():
        # Kiểm tra Magic Bytes chống tải file giả mạo định dạng
        docx_tables: List[List[List[str]]] = []
        if ext == ".pdf":
            if not content.startswith(b"%PDF-"):
                raise HTTPException(status_code=400, detail="Tệp không phải là định dạng PDF hợp lệ (thiếu PDF header).")
            raw_text = extract_text_from_pdf(content)
            file_type = "pdf"
        elif ext == ".doc":
            raise HTTPException(
                status_code=400,
                detail="Định dạng Word cũ (.doc) chưa được hỗ trợ. Vui lòng lưu tệp dưới dạng .docx (Word 2007+) rồi tải lại.",
            )
        elif ext == ".docx":
            if not content.startswith(b"PK\x03\x04"):
                raise HTTPException(status_code=400, detail="Tệp không phải là định dạng Word .docx hợp lệ (thiếu ZIP/XML header).")
            from app.parsers import extract_docx_text_and_tables
            raw_text, docx_tables = extract_docx_text_and_tables(content)
            file_type = "docx"
        elif ext in [".txt", ".md"]:
            raw_text = extract_text_from_txt(content)
            if not raw_text or "\x00" in raw_text:
                raise HTTPException(status_code=400, detail="Tệp văn bản thuần chứa ký tự nhị phân không hợp lệ.")
            file_type = "txt"
        elif ext == ".csv":
            raw_text = extract_text_from_csv(content)
            if not raw_text or "\x00" in raw_text:
                raise HTTPException(status_code=400, detail="Tệp CSV chứa ký tự nhị phân không hợp lệ.")
            file_type = "csv"
        else:
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ file PDF (.pdf), Word (.docx), Text (.txt, .md) hoặc CSV (.csv)")

        cleaned = clean_text(raw_text)
        if len(cleaned.strip()) < 20:
            raise HTTPException(status_code=400, detail="Không tìm thấy nội dung văn bản hợp lệ trong tài liệu tải lên.")

        word_count = len(cleaned.split())

        # Thử nhận diện bộ nhập có cấu trúc (exam_card / table / csv / inline) trước khi rơi về engine cũ
        import_src = _build_import_source(raw_text, docx_tables)
        adapter_name, structured_entries, import_report = detect_and_parse(import_src)
        if adapter_name is not None and structured_entries:
            doc_id = save_document(filename, file_type, cleaned, word_count)
            saved_words = save_exam_words(doc_id, structured_entries)
            return {
                "success": True,
                "document_id": doc_id,
                "filename": filename,
                "word_count": word_count,
                "extracted_count": len(saved_words),
                "words": saved_words,
                "extraction_mode": "offline",
                "ai_provider": eff_provider,
                "ai_model": effective_model,
                "structured_import": True,
                "adapter": adapter_name,
                "import_report": import_report,
            }

        doc_id = save_document(filename, file_type, cleaned, word_count)

        # Xử lý giới hạn: "all" hoặc <= 0 nghĩa là trích xuất TOÀN BỘ từ vựng có trong file
        if max_words is None or str(max_words).strip().lower() in ["all", "0", "-1", "unlimited"]:
            limit = 0
        else:
            try:
                limit = max(0, int(max_words))
            except ValueError:
                limit = 0

        meta_out: Dict[str, Any] = {}
        extracted = process_document_vocabulary(
            text=cleaned,
            gemini_api_key=effective_key,
            gemini_model=effective_model,
            max_words=limit,
            ai_provider=eff_provider,
            ai_model=effective_model,
            ai_base_url=effective_base_url,
            meta_out=meta_out,
        )

        saved_words = save_words(doc_id, extracted)

        resp_payload: Dict[str, Any] = {
            "success": True,
            "document_id": doc_id,
            "filename": filename,
            "word_count": word_count,
            "extracted_count": len(saved_words),
            "words": saved_words,
            "extraction_mode": meta_out.get("extraction_mode", "offline"),
            "ai_provider": meta_out.get("ai_provider", eff_provider),
            "ai_model": meta_out.get("ai_model", effective_model),
        }
        if meta_out.get("ai_warning"):
            resp_payload["ai_warning"] = redact_secret(str(meta_out["ai_warning"]), effective_key)
        return resp_payload

    return await run_in_threadpool(_sync_process_upload)

_EXAM_DECK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,29}$")
_EXAM_SECTION_RE = re.compile(r"^[a-z0-9_]{1,30}$")
_EXAM_ALLOWED_GROUPS = {"phrase9"}


def _validate_exam_filters(
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    clean_deck = None
    if deck is not None and deck != "":
        if not _EXAM_DECK_RE.match(deck):
            raise HTTPException(status_code=422, detail="Tham số deck không hợp lệ")
        clean_deck = deck

    clean_section = None
    if section is not None and section != "":
        if not _EXAM_SECTION_RE.match(section):
            raise HTTPException(status_code=422, detail="Tham số section không hợp lệ")
        clean_section = section

    clean_group = None
    if group is not None and group != "":
        if group not in _EXAM_ALLOWED_GROUPS:
            raise HTTPException(status_code=422, detail="Tham số group không hợp lệ")
        clean_group = group

    return clean_deck, clean_section, clean_group


@app.get("/api/words")
def api_get_words(
    status: Optional[str] = None,
    search: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
):
    clean_deck, clean_section, clean_group = _validate_exam_filters(deck, section, group)
    words = get_all_words(
        filter_status=status,
        search=search,
        limit=limit,
        offset=offset,
        deck=clean_deck,
        section=clean_section,
        group=clean_group,
        cross_only=cross_only,
    )
    total_count = (
        count_words(
            filter_status=status,
            search=search,
            deck=clean_deck,
            section=clean_section,
            group=clean_group,
            cross_only=cross_only,
        )
        if limit is not None
        else len(words)
    )
    return {"words": words, "count": len(words), "total": total_count}


@app.get("/api/words/due")
def api_get_due_words(
    limit: int = 50,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
):
    clean_deck, clean_section, clean_group = _validate_exam_filters(deck, section, group)
    words = get_due_words(
        limit=limit,
        deck=clean_deck,
        section=clean_section,
        group=clean_group,
        cross_only=cross_only,
    )
    return {"words": words, "count": len(words)}


@app.get("/api/decks/tree")
def api_get_decks_tree():
    return get_decks_tree()


_TRAP_ALLOWED_MODES = {"closest", "opposite", "mixed"}


@app.get("/api/quiz/trap")
def api_get_trap_quiz(
    mode: str = "mixed",
    count: int = Query(10, ge=1, le=40),
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
):
    if mode not in _TRAP_ALLOWED_MODES:
        raise HTTPException(status_code=422, detail="Tham số mode chỉ chấp nhận closest, opposite hoặc mixed")
    clean_deck, clean_section, clean_group = _validate_exam_filters(deck, section, group)

    pool = get_all_words(
        deck=clean_deck,
        section=clean_section,
        group=clean_group,
        cross_only=cross_only,
    )
    if len(pool) < 4:
        return {
            "questions": [],
            "requested": count,
            "returned": 0,
            "reason": "not_enough_words",
        }

    from datetime import datetime, timezone
    now_iso = datetime.now(timezone.utc).isoformat()
    questions = generate_trap_quiz_batch(
        pool=pool,
        mode=mode,
        count=count,
        now=now_iso,
        filters=None,
    )
    return {
        "questions": questions,
        "requested": count,
        "returned": len(questions),
    }


@app.post("/api/quiz/trap/answer")
def api_submit_trap_answer(payload: TrapAnswerPayload):
    if payload.mode not in ("closest", "opposite"):
        raise HTTPException(status_code=422, detail="mode phải là closest hoặc opposite")

    correct = payload.chosen_index == payload.answer_index
    if correct and payload.ms < 4000:
        quality = 5
        trap_type = ""
    elif correct:
        quality = 4
        trap_type = ""
    elif payload.trap_index >= 0 and payload.chosen_index == payload.trap_index:
        quality = 1
        trap_type = "reversal"
    else:
        quality = 2
        trap_type = "distractor"

    try:
        updated = update_srs_review(
            payload.word_id,
            quality,
            mode=f"trap_{payload.mode}",
            trap_type=trap_type,
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng")
    except Exception as e:
        logger.error(f"Trap answer review error for word_id={payload.word_id}: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail="Không thể lưu kết quả ôn tập")

    return {
        "correct": correct,
        "quality": quality,
        "trap_type": trap_type,
        "word": updated,
    }

@app.post("/api/words/review")
def api_review_word(payload: ReviewPayload):
    try:
        updated = update_srs_review(payload.word_id, payload.quality, payload.mode)
        return {"success": True, "word": updated}
    except Exception as e:
        logger.error(f"Review error for word_id={payload.word_id}: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail="Không thể cập nhật ôn tập. Vui lòng thử lại.")

def _prepare_manual_word(payload: ManualWordPayload) -> Dict[str, Any]:
    """Validate, sanitize, and enrich a single manually added word payload."""
    if not payload.word or not payload.word.strip():
        raise HTTPException(status_code=422, detail="Vui lòng cung cấp từ vựng tiếng Anh hợp lệ")
    raw_w = payload.word.strip()
    if len(raw_w) > 100:
        raise HTTPException(status_code=422, detail="Từ vựng quá dài (tối đa 100 ký tự)")

    if bool(re.search(r'<\s*(?:script|img|svg|iframe|style|object|embed)[^>]*>', raw_w, re.IGNORECASE)) or '<' in raw_w or '>' in raw_w or 'onerror' in raw_w.lower():
        raise HTTPException(status_code=400, detail="Từ vựng không hợp lệ")

    clean_w = sanitize_input_text(raw_w, strip_tags=True)
    if not clean_w or not re.search(r'[a-zA-Z]', clean_w):
        raise HTTPException(status_code=400, detail="Từ vựng không hợp lệ")

    clean_w = re.sub(r"[\u2018\u2019\u02bc\u0060\u00b4]", "'", clean_w)
    clean_w = re.sub(r"[\u2013\u2014\u2010\u2011\u2012\u2015]", "-", clean_w)

    raw_meaning = (payload.meaning_vi or payload.definition or "").strip()
    if not raw_meaning:
        raise HTTPException(status_code=422, detail="Vui lòng cung cấp nghĩa từ vựng (meaning_vi hoặc definition)")
    if len(raw_meaning) > 1000:
        raise HTTPException(status_code=422, detail="Nghĩa từ vựng quá dài (tối đa 1000 ký tự)")

    clean_ipa = (payload.ipa or "").strip() or f"/{clean_w}/"
    clean_pos = (payload.pos or "").strip() or "vocabulary"
    clean_ex = (payload.example_sentence or "").strip() or f"This is an example for '{clean_w}'."
    clean_level = (payload.cefr_level or "").strip() or "B1"

    word_obj = {
        "word": clean_w,
        "ipa": clean_ipa,
        "pos": clean_pos,
        "meaning_vi": raw_meaning,
        "example_sentence": clean_ex,
        "cefr_level": clean_level,
    }
    word_obj["distractors"] = generate_smart_distractors(word_obj)
    return word_obj


@app.post("/api/words/manual")
def api_add_manual_word(payload: ManualWordPayload):
    word_obj = _prepare_manual_word(payload)
    saved = save_words(None, [word_obj])
    if saved:
        return {"success": True, "word": saved[0]}
    raise HTTPException(status_code=400, detail="Không thể lưu từ vựng")

@app.post("/api/words/batch")
def api_add_words_batch(payload: BatchWordsPayload):
    """Lưu hàng loạt tối đa 50 từ vựng trong một lần ghi SQLite (phục vụ bộ từ vựng mẫu)."""
    if not payload.words:
        raise HTTPException(status_code=422, detail="Danh sách từ vựng không được rỗng")
    if len(payload.words) > 50:
        raise HTTPException(status_code=422, detail="Mỗi lần chỉ hỗ trợ lưu tối đa 50 từ vựng")
    word_objs = [_prepare_manual_word(item) for item in payload.words]
    saved = save_words(None, word_objs)
    return {"success": True, "saved_count": len(saved), "words": saved}

@app.post("/api/words")
def api_add_word(payload: ManualWordPayload):
    """Bí danh cho endpoint thêm từ thủ công RESTful POST /api/words."""
    return api_add_manual_word(payload)

@app.delete("/api/words/{word_id}")
def api_delete_word(word_id: int, x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    _require_admin_key(x_admin_key)
    deleted = delete_word_by_id(word_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy từ vựng cần xóa")
    return {"success": True, "deleted_id": word_id}

@app.delete("/api/words")
def api_clear_all_words(x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    _require_admin_key(x_admin_key)
    clear_all_words_db()
    return {"success": True, "message": "Đã xóa toàn bộ từ vựng"}

ENRICH_MAX_CONCURRENCY = 5
ENRICH_TIME_BUDGET_SECONDS = 20.0


@app.post("/api/words/enrich-thesaurus")
async def api_enrich_thesaurus(
    payload: EnrichThesaurusPayload,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    """Tùy chọn bổ sung đồng/trái nghĩa còn thiếu cho một deck bằng fetch_thesaurus song song (tối đa 5 luồng, có giới hạn thời gian)."""
    if not payload.deck or not _EXAM_DECK_RE.match(payload.deck):
        raise HTTPException(status_code=422, detail="Tham số deck không hợp lệ")

    eff_provider, effective_key, effective_model, effective_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
    )

    deck_words = await run_in_threadpool(get_all_words, deck=payload.deck)
    candidates = [
        w for w in deck_words
        if (not w.get("synonyms") or not w.get("antonyms"))
    ][:payload.limit]

    if not candidates:
        return {
            "success": True,
            "deck": payload.deck,
            "checked": 0,
            "enriched_count": 0,
            "timed_out": False,
        }

    sem = asyncio.Semaphore(max(1, int(ENRICH_MAX_CONCURRENCY)))
    deadline = time.monotonic() + float(ENRICH_TIME_BUDGET_SECONDS)

    def _extract_terms(items, target_word: str):
        out = []
        for it in (items or []):
            val = it.get("word") if isinstance(it, dict) else str(it or "")
            val = str(val or "").strip()
            if val and val.lower() != target_word:
                out.append(val)
        return out

    async def _enrich_one(w: Dict[str, Any]) -> bool:
        word_text = (w.get("word") or "").strip().lower()
        if not word_text:
            return False
        async with sem:
            if time.monotonic() >= deadline:
                return False
            try:
                res = await run_in_threadpool(
                    fetch_thesaurus,
                    word_text,
                    gemini_api_key=effective_key,
                    gemini_model=effective_model,
                    context=(w.get("example_sentence") or "").strip()[:300] or None,
                    ai_provider=eff_provider,
                    ai_model=effective_model,
                    ai_base_url=effective_base_url,
                )
            except Exception as e:
                logger.warning(f"Enrich thesaurus failed for '{word_text}': {e}")
                return False

            fetched_syns = _extract_terms(res.get("synonyms"), word_text) if isinstance(res, dict) else []
            fetched_ants = _extract_terms(res.get("antonyms"), word_text) if isinstance(res, dict) else []

            existing_syns_low = {s.lower() for s in (w.get("synonyms") or [])}
            existing_ants_low = {a.lower() for a in (w.get("antonyms") or [])}
            clean_syns = [s for s in fetched_syns if s.lower() not in existing_ants_low]
            clean_syns_low = {s.lower() for s in clean_syns}
            clean_ants = [a for a in fetched_ants if a.lower() not in existing_syns_low and a.lower() not in clean_syns_low]

            return bool(await run_in_threadpool(enrich_word_thesaurus, w["id"], payload.deck, clean_syns, clean_ants))

    tasks = [asyncio.create_task(_enrich_one(w)) for w in candidates]
    pending = set(tasks)
    enriched_count = 0
    timed_out = False

    while pending:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            timed_out = True
            break
        done, pending = await asyncio.wait(pending, timeout=remaining, return_when=asyncio.FIRST_COMPLETED)
        if not done:
            timed_out = True
            break
        for task in done:
            try:
                if task.result():
                    enriched_count += 1
            except Exception as e:
                logger.warning(f"Enrich task exception: {e}")

    for task in pending:
        task.cancel()

    return {
        "success": True,
        "deck": payload.deck,
        "checked": len(candidates),
        "enriched_count": enriched_count,
        "timed_out": timed_out,
    }


@app.get("/api/stats")
def api_get_stats():
    stats = get_stats()
    due_reviews_count = stats.get("due_reviews", 0)
    stats["reviews_due"] = due_reviews_count
    stats["due_reviews"] = due_reviews_count
    stats["trap_reversal_rate"] = get_trap_reversal_rate()
    tree = get_decks_tree()
    stats["exam_progress"] = {
        "decks": [
            {
                "deck": d["deck"],
                "label": d["label"],
                "total": d["total"],
                "mastered": d["mastered"],
                "trap_ready": d["trap_ready"],
            }
            for d in tree.get("decks", [])
        ],
        "phrase9": tree.get("phrase9", {"total": 0, "new": 0, "learning": 0, "mastered": 0}),
        "cross_exam": tree.get("cross_exam", {"total": 0, "new": 0, "learning": 0, "mastered": 0}),
    }
    return stats

@app.get("/api/documents")
def api_get_documents():
    return {"documents": get_all_documents()}

@app.get("/api/documents/{doc_id}")
def api_get_document_detail(doc_id: int):
    doc = get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

@app.delete("/api/documents/{doc_id}")
def api_delete_document(doc_id: int, x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    _require_admin_key(x_admin_key)
    deleted = delete_document_by_id(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu cần xóa")
    return {"success": True, "deleted_doc_id": doc_id}

@app.delete("/api/documents")
def api_clear_all_documents(x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    _require_admin_key(x_admin_key)
    clear_all_documents_db()
    return {"success": True, "message": "Đã xóa toàn bộ tài liệu đã tải lên"}

class LRUCache:
    """Cache LRU thread-safe với OrderedDict, tự động loại bỏ entry cũ nhất khi đầy."""
    def __init__(self, maxsize=2000):
        self._cache = OrderedDict()
        self._maxsize = maxsize
        self._lock = threading.Lock()

    def get(self, key, default=None):
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            return default

    def __contains__(self, key):
        with self._lock:
            return key in self._cache

    def __getitem__(self, key):
        with self._lock:
            self._cache.move_to_end(key)
            return self._cache[key]

    def __setitem__(self, key, value):
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            self._cache[key] = value
            while len(self._cache) > self._maxsize:
                self._cache.popitem(last=False)

    def __len__(self):
        with self._lock:
            return len(self._cache)

_TRANSLATE_CACHE = LRUCache(maxsize=5000)

def translate_text_gtx_single(text: str, sl: str = "en", tl: str = "vi") -> str:
    """
    Dịch câu, đoạn văn hoặc cụm từ đa tầng:
    Tier 1: Google Translate Android Client (client=at) - Tốc độ cao, không bị rate-limit
    Tier 2: Google Translate Web Client (client=gtx)
    Tier 3: MyMemory Translation API
    Fallback: Bóc tách và dịch từng thành phần từ vựng qua kho từ điển 108K offline.
    Nếu thất bại hoặc kết quả dịch trùng với input tiếng Anh (proper nouns, gibberish), trả về rỗng "".
    """
    raw = (text or "").strip()
    if not raw:
        return ""

    # Tier 1: Google Translate Android API
    try:
        url_android = "https://translate.googleapis.com/translate_a/single"
        params_android = {"client": "at", "sl": sl, "tl": tl, "dt": "t"}
        headers_android = {
            "User-Agent": "GoogleTranslate/6.28.0.05.419074577 (Linux; U; Android 12; Pixel 6)"
        }
        res = get_http_session().post(url_android, params=params_android, headers=headers_android, data={"q": raw}, timeout=6)
        if res.status_code == 200:
            data = res.json()
            if data and isinstance(data, list) and len(data) > 0 and isinstance(data[0], list):
                translated = "".join([item[0] for item in data[0] if item and isinstance(item, list) and item[0]]).strip()
                if translated and translated.lower() != raw.lower():
                    return clean_vietnamese_text(translated)
    except Exception as e:
        logger.debug(f"translate_text_gtx_single Tier 1 failed: {e}")

    # Tier 2: Google Translate Web API (client=gtx)
    try:
        url_gtx = "https://translate.googleapis.com/translate_a/single"
        params_web = {"client": "gtx", "sl": sl, "tl": tl, "dt": "t", "q": raw}
        headers_web = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        res = get_http_session().get(url_gtx, params=params_web, headers=headers_web, timeout=6)
        if res.status_code == 200:
            data = res.json()
            if data and isinstance(data, list) and len(data) > 0 and isinstance(data[0], list):
                translated = "".join([item[0] for item in data[0] if item and isinstance(item, list) and item[0]]).strip()
                if translated and translated.lower() != raw.lower():
                    return clean_vietnamese_text(translated)
    except Exception as e:
        logger.debug(f"translate_text_gtx_single Tier 2 failed: {e}")

    # Tier 3: MyMemory Translation API
    try:
        url_mm = "https://api.mymemory.translated.net/get"
        params_mm = {"q": raw, "langpair": f"{sl}|{tl}"}
        res = get_http_session().get(url_mm, params=params_mm, timeout=4)
        if res.status_code == 200:
            t = res.json().get("responseData", {}).get("translatedText", "").strip()
            if t and t.lower() != raw.lower() and t != ".":
                tu = t.upper()
                if not (tu.startswith(("INVALID", "MYMEMORY", "PLEASE", "WARNING", "ERROR")) or "LANGUAGE PAIR" in tu):
                    return clean_vietnamese_text(t)
    except Exception as e:
        logger.debug(f"translate_text_gtx_single Tier 3 failed: {e}")

    # Fallback: Tra cứu từng thành phần từ vựng qua kho từ điển 108.000 từ Offline (SQLite O(1))
    try:
        from app.offline_full_dict import lookup_full_dict, lookup_full_dict_bulk
        from app.vocab_engine import BUILTIN_VOCAB_DB
        words = re.findall(r"\b[a-zA-Z0-9'-]+\b", raw)
        if words and len(words) > 1:
            bulk_map = lookup_full_dict_bulk([w.lower() for w in words])
            translated_parts = []
            for w in words:
                wl = w.lower()
                entry = bulk_map.get(wl) or lookup_full_dict(wl)
                if entry and entry.get("meaning_vi"):
                    first_meaning = entry["meaning_vi"].split(";")[0].split(",")[0].strip()
                    translated_parts.append(first_meaning if first_meaning else w)
                elif wl in BUILTIN_VOCAB_DB:
                    translated_parts.append(BUILTIN_VOCAB_DB[wl].get("vi", w))
                else:
                    translated_parts.append(w)
            if any(p.lower() != w.lower() for p, w in zip(translated_parts, words)):
                joined = clean_vietnamese_text(" ".join(translated_parts))
                if joined.lower() != raw.lower():
                    return joined
    except Exception as e:
        logger.debug(f"translate_text_gtx_single Fallback failed: {e}")

    return ""

@app.get("/api/translate")
def api_translate_word(
    request: Request,
    word: Optional[str] = None,
    text: Optional[str] = None,
):
    """
    Nâng cấp dịch toàn diện: Hỗ trợ cả ?word=... và ?text=...
    Hỗ trợ từ đơn, cụm từ (phrases) và câu dài (sentences).
    Tích hợp cache LRU, từ điển 108K SQLite O(1), Google Translate đa tầng và IDIOMS_MAP.
    """
    raw_input = (word or text or "").strip()

    if not raw_input:
        return {"word": "", "meaning_vi": ""}

    # 1. Khử độc và kiểm tra tính hợp lệ của đầu vào
    has_html_or_traversal = bool(
        re.search(r'<\s*(?:script|img|svg|iframe|style|object|embed)[^>]*>', raw_input, re.IGNORECASE)
        or '<' in raw_input or '>' in raw_input
        or '../' in raw_input or '..\\' in raw_input
    )
    has_alpha = bool(re.search(r'[a-zA-Zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]', raw_input))
    is_repeated_gibberish = len(raw_input) > 500 or bool(re.match(r'^(.)\1{400,}$', raw_input))

    clean_word_display = sanitize_input_text(raw_input, strip_tags=True)[:100]

    if has_html_or_traversal or not has_alpha or is_repeated_gibberish:
        return {
            "word": clean_word_display,
            "ipa": "",
            "meaning_vi": "(Từ không hợp lệ hoặc không có trong từ điển)",
            "pos": "unknown",
            "cefr_level": "B1",
            "untranslated": True
        }

    clean_word = clean_word_display.lower()

    # Kiểm tra ký tự kỹ thuật, mã code hoặc SQL injection
    is_tech_or_code = bool(
        re.match(r"^(?:c\+\+|a\+|c#)$", raw_input, re.IGNORECASE)
        or re.search(r'(\+\+|#|--|;\s*|\bDROP\s+TABLE\b)', raw_input, re.IGNORECASE)
        or any(c in raw_input for c in ['+', '#', ';'])
    )

    # Chuẩn hóa loại bỏ dấu câu thừa xung quanh
    stripped_word = re.sub(r"^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$", "", clean_word)
    stripped_word = re.sub(r"[\u2018\u2019\u02bc\u0060\u00b4]", "'", stripped_word)
    stripped_word = re.sub(r"[\u2013\u2014\u2010\u2011\u2012\u2015]", "-", stripped_word)
    lookup_word = stripped_word if stripped_word else clean_word

    is_single_letter_non_word = len(lookup_word) == 1 and lookup_word not in ('a', 'i')

    # Nếu là ký hiệu kỹ thuật (C++, C#, A+) hoặc chữ cái đơn lẻ không phải từ (b..z): không tra chữ số La Mã
    if is_tech_or_code or is_single_letter_non_word:
        return {
            "word": clean_word_display,
            "ipa": "",
            "meaning_vi": "(Từ riêng / Ký hiệu kỹ thuật)",
            "pos": "unknown",
            "cefr_level": "B1",
            "untranslated": True
        }

    # Cache hit — trả về tức thời (~0ms)
    cached = _TRANSLATE_CACHE.get(clean_word)
    if cached:
        return copy.deepcopy(cached)

    # 2. Kiểm tra thành ngữ trong IDIOMS_MAP
    word_tokens = lookup_word.split()
    # Nếu là từ đơn (chỉ có 1 từ sau khi bóc tách dấu câu), chắc chắn không phải câu
    is_sentence = len(word_tokens) > 3 or (len(word_tokens) > 1 and any(p in lookup_word for p in [".", "?", "!", ";"]))
    is_phrase = len(word_tokens) >= 2 and not is_sentence

    if lookup_word in IDIOMS_MAP or clean_word in IDIOMS_MAP:
        idiom_meaning = IDIOMS_MAP.get(lookup_word) or IDIOMS_MAP.get(clean_word)
        res = {
            "word": lookup_word if not is_sentence else raw_input,
            "ipa": "",
            "meaning_vi": idiom_meaning,
            "pos": "idiom",
            "cefr_level": "B2",
            "source": "idioms_map"
        }
        _TRANSLATE_CACHE[clean_word] = res
        _TRANSLATE_CACHE[lookup_word] = res
        return res

    from app.vocab_engine import BUILTIN_VOCAB_DB, infer_pos
    from app.offline_full_dict import lookup_full_dict

    result = None

    # 3. Nếu là từ đơn hoặc cụm từ ngắn: Tra cứu nhanh kho từ điển trước
    if not is_sentence:
        if lookup_word in BUILTIN_VOCAB_DB:
            info = BUILTIN_VOCAB_DB[lookup_word]
            result = {
                "word": lookup_word,
                "ipa": info.get("ipa", f"/{lookup_word}/"),
                "meaning_vi": clean_vietnamese_text(info.get("vi", lookup_word)),
                "pos": info.get("pos", "vocabulary"),
                "cefr_level": info.get("level", "B1"),
                "example_sentence": info.get("example", "") or info.get("example_sentence", ""),
                "source": "builtin_dict"
            }
        elif clean_word in BUILTIN_VOCAB_DB:
            info = BUILTIN_VOCAB_DB[clean_word]
            result = {
                "word": clean_word,
                "ipa": info.get("ipa", f"/{clean_word}/"),
                "meaning_vi": clean_vietnamese_text(info.get("vi", clean_word)),
                "pos": info.get("pos", "vocabulary"),
                "cefr_level": info.get("level", "B1"),
                "example_sentence": info.get("example", "") or info.get("example_sentence", ""),
                "source": "builtin_dict"
            }
        else:
            # Tra cứu siêu tốc từ điển Offline (O(1) SQLite): dùng ngay nếu có tiếng Việt,
            # ngược lại giữ làm fallback offline để vẫn dịch tiếng Việt qua bước 4 khi online.
            entry = lookup_full_dict(lookup_word) or lookup_full_dict(clean_word)
            if entry and entry.get("meaning_vi") and entry["meaning_vi"].strip().lower() != lookup_word:
                if VN_CHAR_REGEX.search(entry["meaning_vi"]):
                    result = {
                        "word": lookup_word,
                        "ipa": entry.get("ipa", f"/{lookup_word}/"),
                        "meaning_vi": clean_vietnamese_text(entry["meaning_vi"]),
                        "pos": entry.get("pos", infer_pos(lookup_word)),
                        "example_sentence": entry.get("example_sentence", ""),
                        "example_vi": entry.get("example_vi", ""),
                        "cefr_level": "B1" if len(lookup_word) <= 5 else "B2",
                        "source": "offline_dict_108k"
                    }
                else:
                    en_dict_fallback = entry

    # 4. Nếu là câu dài, cụm từ chưa có trong DB hoặc từ mới chưa thấy bản tiếng Việt: Dùng Google Translate đa tầng
    if not result:
        meaning = translate_text_gtx_single(raw_input)
        if not meaning or meaning.lower() == raw_input.lower():
            meaning = translate_text_gtx_single(lookup_word)

        # Nếu vẫn chưa dịch được: Thử tách gốc từ (lemmatization) với từ đơn
        if (not meaning or meaning.lower() == lookup_word.lower()) and not is_sentence and not is_phrase:
            for suffix in ["ly", "ing", "ed", "es", "s", "er", "est", "ness"]:
                if lookup_word.endswith(suffix) and len(lookup_word) > len(suffix) + 2:
                    stem = lookup_word[:-len(suffix)]
                    stem_entry = lookup_full_dict(stem)
                    if stem_entry and stem_entry.get("meaning_vi") and stem_entry["meaning_vi"].strip().lower() != stem:
                        meaning = f"({suffix}) {stem_entry['meaning_vi']}"
                        break

        # Kiểm tra xem có bản dịch hợp lệ không
        if meaning and meaning.lower() != raw_input.lower() and meaning.lower() != lookup_word.lower():
            pos_val = "sentence" if is_sentence else ("phrase" if is_phrase else infer_pos(lookup_word))
            if not is_sentence and not is_phrase and 'en_dict_fallback' in locals() and en_dict_fallback:
                fb_pos = en_dict_fallback.get("pos", "")
                if fb_pos and fb_pos != "vocabulary":
                    pos_val = fb_pos
            cefr_val = "C1" if (is_sentence and len(word_tokens) > 10) else ("B2" if (is_sentence or is_phrase) else ("B1" if len(lookup_word) <= 5 else "B2"))
            ipa_val = f"/{lookup_word}/" if len(lookup_word) <= 40 and not is_sentence else ""
            if not is_sentence and 'en_dict_fallback' in locals() and en_dict_fallback:
                fb_ipa = en_dict_fallback.get("ipa", "")
                if fb_ipa and fb_ipa != f"/{lookup_word}/":
                    ipa_val = fb_ipa

            result = {
                "word": lookup_word if not is_sentence else raw_input,
                "ipa": ipa_val,
                "meaning_vi": clean_vietnamese_text(meaning),
                "pos": pos_val,
                "cefr_level": cefr_val,
                "source": "translator_engine"
            }
            # Cache chỉ khi có bản dịch hợp lệ
            _TRANSLATE_CACHE[clean_word] = result
            if lookup_word != clean_word:
                _TRANSLATE_CACHE[lookup_word] = result
            return result
        elif 'en_dict_fallback' in locals() and en_dict_fallback:
            result = {
                "word": lookup_word,
                "ipa": en_dict_fallback.get("ipa", f"/{lookup_word}/"),
                "meaning_vi": clean_vietnamese_text(en_dict_fallback["meaning_vi"]),
                "pos": en_dict_fallback.get("pos", infer_pos(lookup_word)),
                "example_sentence": en_dict_fallback.get("example_sentence", ""),
                "example_vi": en_dict_fallback.get("example_vi", ""),
                "cefr_level": "B1" if len(lookup_word) <= 5 else "B2",
                "source": "offline_dict_108k"
            }
            _TRANSLATE_CACHE[clean_word] = result
            if lookup_word != clean_word:
                _TRANSLATE_CACHE[lookup_word] = result
            return result
        else:
            # Không tìm thấy bản dịch hoặc bản dịch trùng với input: KHÔNG cache, trả về thông báo rõ ràng
            return {
                "word": lookup_word if not is_sentence else raw_input,
                "ipa": f"/{lookup_word}/" if len(lookup_word) <= 40 and not is_sentence else "",
                "meaning_vi": "(Từ riêng / Không tìm thấy bản dịch tiếng Việt)",
                "pos": "unknown" if not is_sentence else "sentence",
                "cefr_level": "B1",
                "untranslated": True,
                "source": "translator_engine"
            }

    # Lưu cache cho các từ tìm thấy trong DB/108K
    _TRANSLATE_CACHE[clean_word] = result
    if lookup_word != clean_word:
        _TRANSLATE_CACHE[lookup_word] = result
    return result

@app.post("/api/translate-smart")
def api_translate_smart(
    payload: SmartTranslatePayload,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    """
    Endpoint Dịch thuật Thông minh & Phân tích Đoạn văn AI:
    - Nhận: { text, source_lang, target_lang, provider?, model?, base_url? } + AI headers.
    - Nếu AI được cấu hình: dịch sâu kèm ghi chú ngữ pháp/ngữ cảnh và trích xuất từ vựng.
    - Fallback: Bản dịch đa tầng GTX + Danh sách từ vựng từ 108K Dict.
    """
    raw_text = sanitize_input_text(payload.text or "", strip_tags=True)
    if not raw_text:
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp văn bản cần dịch")
    if len(raw_text) > 5000:
        raise HTTPException(status_code=400, detail="Văn bản quá dài (tối đa 5000 ký tự)")

    sl = (payload.source_lang or "en").lower().strip()
    tl = (payload.target_lang or "vi").lower().strip()

    # Kiểm tra mã ngôn ngữ hợp lệ (strict regex + whitelist)
    LANG_CODE_REGEX = r'^[a-z]{2}(-[A-Za-z]{2})?$'
    ALLOWED_BASE_LANGS = {"en", "vi", "auto"}

    if not re.match(LANG_CODE_REGEX, sl) or not re.match(LANG_CODE_REGEX, tl):
        raise HTTPException(status_code=400, detail="Mã ngôn ngữ không hợp lệ")

    sl_base = sl.split("-")[0]
    tl_base = tl.split("-")[0]
    if sl_base not in ALLOWED_BASE_LANGS or tl_base not in ALLOWED_BASE_LANGS:
        raise HTTPException(status_code=400, detail="Mã ngôn ngữ không hợp lệ")

    # Tự động nhận diện tiếng Việt
    is_vietnamese_input = bool(re.search(
        r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]',
        raw_text, re.IGNORECASE
    ))
    if is_vietnamese_input and (sl == "en" or tl == "vi"):
        sl = "vi"
        tl = "en"

    # Kiểm tra thành ngữ tiếng Anh trước
    cleaned_lower = raw_text.strip().lower()
    matched_idiom = IDIOMS_MAP.get(cleaned_lower)
    matched_idiom_key = cleaned_lower if matched_idiom else None
    if not matched_idiom:
        for idiom_phrase, vi_trans in IDIOMS_MAP.items():
            if idiom_phrase in cleaned_lower:
                matched_idiom = vi_trans
                matched_idiom_key = idiom_phrase
                break

    eff_provider, raw_key, eff_model, eff_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
        param_provider=payload.provider,
        param_api_key=None,
        param_model=payload.model,
        param_base_url=payload.base_url,
    )
    eff_cfg = resolve_effective_ai_config(
        provider=eff_provider,
        api_key=raw_key,
        model=eff_model,
        base_url=eff_base_url,
    )

    ai_warning: Optional[str] = None
    user_supplied_ai = bool(
        (raw_key and str(raw_key).strip())
        or (eff_provider == "custom" and eff_base_url and str(eff_base_url).strip())
    )
    if eff_cfg["config_error"] and user_supplied_ai:
        ai_warning = redact_secret(eff_cfg["config_error"], raw_key)

    if eff_cfg["is_configured"] and cleaned_lower not in IDIOMS_MAP:
        ai_res, used_model, ai_err = translate_smart_with_ai(
            text=raw_text,
            source_lang=sl,
            target_lang=tl,
            provider=eff_cfg["provider"],
            api_key=eff_cfg["api_key"],
            model=eff_cfg["model"],
            base_url=eff_cfg["base_url"],
        )
        if ai_res and ai_res.get("translated_text"):
            vocab_items = list(ai_res.get("vocabulary") or [])
            if matched_idiom and matched_idiom_key:
                existing_words = {str(v.get("word") or "").strip().lower() for v in vocab_items}
                if matched_idiom_key not in existing_words:
                    vocab_items.insert(0, {
                        "word": matched_idiom_key,
                        "ipa": "",
                        "pos": "idiom",
                        "meaning_vi": matched_idiom,
                        "cefr_level": "B2",
                    })
            return {
                "success": True,
                "original_text": raw_text,
                "translated_text": ai_res["translated_text"],
                "notes": ai_res.get("notes", ""),
                "source_lang": sl,
                "target_lang": tl,
                "vocabulary": vocab_items,
                "word_count": len(raw_text.split()),
                "engine": "ai",
                "ai_provider": eff_cfg["provider"],
                "ai_model": used_model or eff_cfg["model"],
            }
        elif ai_err and user_supplied_ai:
            ai_warning = redact_secret(ai_err, raw_key)

    if cleaned_lower in IDIOMS_MAP:
        translated_text = IDIOMS_MAP[cleaned_lower]
    else:
        # Dịch toàn bộ văn bản qua công cụ đa tầng
        translated_text = translate_text_gtx_single(raw_text, sl=sl, tl=tl)
        if not translated_text and is_vietnamese_input and tl == "en":
            translated_text = raw_text

    # Bóc tách từ vựng trọng tâm từ văn bản
    from app.offline_full_dict import lookup_full_dict_bulk, lookup_full_dict
    from app.vocab_engine import infer_pos, STOP_WORDS, is_valid_vocab_word, BUILTIN_VOCAB_DB

    # Lọc contractions trước khi trích xuất từ vựng (doesn't, don't, can't, won't, isn't, etc.)
    text_for_tokens = raw_text
    for pattern, repl in CONTRACTION_REPLACEMENTS.items():
        text_for_tokens = re.sub(pattern, repl, text_for_tokens, flags=re.IGNORECASE)

    raw_tokens = re.findall(r"\b[a-zA-Z]{3,}(?:-[a-zA-Z]{2,})*\b", text_for_tokens)
    CONTRACTION_FRAGMENTS = {"doesn", "don", "isn", "aren", "wasn", "weren", "haven", "hasn", "hadn", "wouldn", "couldn", "shouldn", "won", "shan", "mustn", "mightn", "needn"}

    seen = set()
    candidate_words = []
    for w in raw_tokens:
        wl = w.lower()
        if wl not in seen and wl not in CONTRACTION_FRAGMENTS and is_valid_vocab_word(wl):
            seen.add(wl)
            candidate_words.append(wl)
        if len(candidate_words) >= 40:
            break

    vocab_list = []
    # Nếu có thành ngữ trùng khớp, đưa vào danh sách từ vựng đầu tiên
    if matched_idiom:
        for idiom_k, idiom_v in IDIOMS_MAP.items():
            if idiom_k in cleaned_lower:
                vocab_list.append({
                    "word": idiom_k,
                    "ipa": "",
                    "pos": "idiom",
                    "meaning_vi": idiom_v,
                    "cefr_level": "B2"
                })
                break

    if candidate_words:
        bulk_entries = lookup_full_dict_bulk(candidate_words)
        network_fallback_count = 0
        MAX_NETWORK_FALLBACKS = 3  # Giới hạn số cuộc gọi mạng để tránh nghẽn hàng phút

        for w in candidate_words:
            entry = bulk_entries.get(w)
            if entry and entry.get("meaning_vi") and entry["meaning_vi"].strip().lower() != w:
                vocab_list.append({
                    "word": w,
                    "ipa": entry.get("ipa", f"/{w}/"),
                    "pos": entry.get("pos", "vocabulary"),
                    "meaning_vi": clean_vietnamese_text(entry.get("meaning_vi", "")),
                    "cefr_level": "B1" if len(w) <= 5 else ("B2" if len(w) <= 8 else "C1")
                })
            elif w in BUILTIN_VOCAB_DB:
                b_info = BUILTIN_VOCAB_DB[w]
                vocab_list.append({
                    "word": w,
                    "ipa": b_info.get("ipa", f"/{w}/"),
                    "pos": b_info.get("pos", "vocabulary"),
                    "meaning_vi": clean_vietnamese_text(b_info.get("vi", "")),
                    "cefr_level": b_info.get("level", "B1")
                })
            elif network_fallback_count < MAX_NETWORK_FALLBACKS:
                network_fallback_count += 1
                single_m = translate_text_gtx_single(w, sl="en", tl="vi")
                if single_m and single_m.lower() != w.lower():
                    vocab_list.append({
                        "word": w,
                        "ipa": f"/{w}/",
                        "pos": infer_pos(w),
                        "meaning_vi": single_m,
                        "cefr_level": "B1" if len(w) <= 5 else "B2"
                    })

    resp_data: Dict[str, Any] = {
        "success": True,
        "original_text": raw_text,
        "translated_text": translated_text,
        "notes": "",
        "source_lang": sl,
        "target_lang": tl,
        "vocabulary": vocab_list,
        "word_count": len(raw_text.split()),
        "engine": "offline",
    }
    if ai_warning:
        resp_data["ai_warning"] = ai_warning
    return resp_data

_FORBIDDEN_THESAURUS_QUERY_PARAMS = {"gemini_api_key", "api_key", "x_ai_api_key", "ai_base_url"}


@app.get("/api/thesaurus")
def api_thesaurus(
    request: Request,
    word: str,
    context: Optional[str] = None,
    gemini_model: Optional[str] = DEFAULT_GEMINI_MODEL,
    ai_provider: Optional[str] = None,
    ai_model: Optional[str] = None,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    """API Tra cứu Từ điển Đa chiều, Từ đồng nghĩa & Trái nghĩa kèm nghĩa Tiếng Việt."""
    if any(k.lower() in _FORBIDDEN_THESAURUS_QUERY_PARAMS for k in request.query_params.keys()):
        raise HTTPException(
            status_code=400,
            detail="Không được truyền API key hoặc Base URL qua query string; vui lòng gửi qua HTTP header.",
        )
    raw_input = (word or "").strip()
    if not raw_input:
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp từ tiếng Anh cần tra cứu")
    if len(raw_input) > 80:
        raise HTTPException(status_code=400, detail="Từ tra cứu quá dài (tối đa 80 ký tự)")
    # Chống HTML/Script injection và SQL injection - CHO PHÉP apostrophe (') để hỗ trợ don't, can't, o'clock
    if re.search(r'<[^>]*>', raw_input) or re.search(r'[;"]|--', raw_input):
        raise HTTPException(status_code=400, detail="Từ tra cứu chứa ký tự không hợp lệ hoặc mã độc")
    # Không nhận tiếng Việt có dấu trong ô tra cứu từ điển tiếng Anh
    if re.search(r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]', raw_input, re.IGNORECASE):
        raise HTTPException(status_code=400, detail="Hệ thống chỉ hỗ trợ tra cứu từ vựng tiếng Anh")
    # Chuẩn hóa các dạng dấu nháy đơn unicode (’ -> ') và gạch nối unicode (– -> -)
    normalized_input = re.sub(r"[\u2018\u2019\u02bc\u0060\u00b4]", "'", raw_input)
    normalized_input = re.sub(r"[\u2013\u2014\u2010\u2011\u2012\u2015]", "-", normalized_input)
    clean_word = normalized_input.strip().lower()
    if not re.match(r"^[a-zA-Z\s\-']+$", clean_word):
        raise HTTPException(status_code=400, detail="Từ tra cứu chỉ được chứa chữ cái tiếng Anh, khoảng trắng, dấu gạch ngang hoặc dấu nháy đơn")

    eff_provider, effective_key, effective_model, effective_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
        param_provider=ai_provider,
        param_api_key=None,
        param_model=ai_model or gemini_model,
        param_base_url=None,
    )
    clean_context = (context or "").strip()[:300]  # Giới hạn ngữ cảnh tối đa 300 ký tự
    result = copy.deepcopy(fetch_thesaurus(
        clean_word,
        gemini_api_key=effective_key,
        gemini_model=effective_model,
        context=clean_context if clean_context else None,
        ai_provider=eff_provider,
        ai_model=effective_model,
        ai_base_url=effective_base_url,
    ))

    # Kiểm tra trạng thái đã lưu với cơ chế try-except an toàn
    saved_status_map = {}
    try:
        all_query_words = [clean_word] + [s["word"] for s in result.get("synonyms", [])] + [a["word"] for a in result.get("antonyms", [])]
        saved_status_map = check_words_saved_status(all_query_words)
    except Exception as e:
        logger.warning(f"Could not check words saved status: {e}")

    result["is_saved"] = clean_word in saved_status_map
    if result["is_saved"]:
        saved_obj = saved_status_map[clean_word]
        result["saved_id"] = saved_obj.get("id")
        result["saved_status"] = saved_obj.get("status", "new")
    else:
        result["saved_id"] = None
        result["saved_status"] = None

    # Đánh dấu trạng thái đã lưu đồng nhất cho từng từ đồng nghĩa và trái nghĩa
    for s in result.get("synonyms", []):
        s_clean = s["word"].lower()
        s["is_saved"] = s_clean in saved_status_map
        if s["is_saved"]:
            s["saved_id"] = saved_status_map[s_clean].get("id")
            s["saved_status"] = saved_status_map[s_clean].get("status")
        else:
            s["saved_id"] = None
            s["saved_status"] = None

    for a in result.get("antonyms", []):
        a_clean = a["word"].lower()
        a["is_saved"] = a_clean in saved_status_map
        if a["is_saved"]:
            a["saved_id"] = saved_status_map[a_clean].get("id")
            a["saved_status"] = saved_status_map[a_clean].get("status")
        else:
            a["saved_id"] = None
            a["saved_status"] = None

    return result

@app.get("/api/topics/search")
async def api_search_topics(
    q: str = Query(..., min_length=1, max_length=100),
    pos: Optional[str] = "",
    cefr_only: bool = False,
    limit: int = Query(40, ge=1, le=60),
):
    """Tìm kiếm từ vựng theo chủ đề tự do (Anh/Việt) từ kho 208.867 từ + Datamuse."""
    clean_q = (q or "").strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="Vui lòng nhập chủ đề cần tìm")

    res = await run_in_threadpool(search_topic_vocabulary, clean_q, pos or "", cefr_only, limit)
    items = res.get("items") or []
    words = [it["word"] for it in items if it.get("word")]
    saved_map = {}
    if words:
        try:
            saved_map = await run_in_threadpool(check_words_saved_status, words)
        except Exception:
            saved_map = {}

    for it in items:
        wl = (it.get("word") or "").lower()
        it["is_saved"] = wl in saved_map

    return res


class ByteBoundedLRUCache:
    """Thread-safe OrderedDict LRU cache bounded by total byte size."""

    def __init__(self, max_bytes: int = 25 * 1024 * 1024):
        self._cache: OrderedDict = OrderedDict()
        self._max_bytes = max(1, int(max_bytes))
        self._total_bytes = 0
        self._lock = threading.Lock()

    @property
    def total_bytes(self) -> int:
        with self._lock:
            return self._total_bytes

    def get(self, key: str, default=None):
        with self._lock:
            val = self._cache.get(key)
            if val is not None:
                self._cache.move_to_end(key)
                return val
            return default

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._cache

    def __setitem__(self, key: str, value: bytes):
        if not isinstance(value, (bytes, bytearray)):
            return
        raw = bytes(value)
        item_size = len(raw)
        if item_size > self._max_bytes:
            return
        with self._lock:
            old = self._cache.pop(key, None)
            if old is not None:
                self._total_bytes -= len(old)
            self._cache[key] = raw
            self._total_bytes += item_size
            while self._total_bytes > self._max_bytes and self._cache:
                _, evicted = self._cache.popitem(last=False)
                self._total_bytes -= len(evicted)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._total_bytes = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._cache)


_TTS_CACHE = ByteBoundedLRUCache(max_bytes=25 * 1024 * 1024)

@app.api_route("/api/tts", methods=["GET", "HEAD"])
def api_text_to_speech(text: str, lang: str = "en"):
    """Phát âm chuẩn tiếng Anh (US/UK/AU) sử dụng Google TTS Engine với cache 25MB và chunking cho câu dài."""
    clean_text = text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text is required")
    if len(clean_text) > 500:
        raise HTTPException(status_code=400, detail="Text too long (max 500 chars)")

    target_lang = "en"
    l_lower = lang.lower()
    if "gb" in l_lower or "uk" in l_lower:
        target_lang = "en-gb"
    elif "au" in l_lower:
        target_lang = "en-au"

    cache_key = f"{target_lang}:{clean_text.lower()}"
    cached_data = _TTS_CACHE.get(cache_key)
    if cached_data is not None:
        return Response(
            content=cached_data,
            media_type="audio/mpeg",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(len(cached_data)),
                "Cache-Control": "public, max-age=86400"
            }
        )

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

    # Chia nhỏ văn bản nếu vượt quá 160 ký tự
    words = clean_text.split()
    chunks = []
    curr = []
    curr_len = 0
    for w in words:
        if curr_len + len(w) + 1 > 160:
            if curr:
                chunks.append(" ".join(curr))
            curr = [w]
            curr_len = len(w)
        else:
            curr.append(w)
            curr_len += len(w) + 1
    if curr:
        chunks.append(" ".join(curr))

    parts = []
    complete = True
    received_audio_chunk = False
    try:
        for chunk in chunks:
            url = "https://translate.google.com/translate_tts"
            params = {"ie": "UTF-8", "tl": target_lang, "client": "tw-ob", "q": chunk}
            res = get_http_session().get(url, params=params, headers=headers, timeout=6)
            if res.status_code == 200 and len(res.content) > 50:
                parts.append(res.content)
                received_audio_chunk = True
            else:
                complete = False
                break

        if complete and received_audio_chunk and len(parts) == len(chunks):
            full_audio = b"".join(parts)
            _TTS_CACHE[cache_key] = full_audio
            return Response(
                content=full_audio,
                media_type="audio/mpeg",
                headers={
                    "Accept-Ranges": "bytes",
                    "Content-Length": str(len(full_audio)),
                    "Cache-Control": "public, max-age=86400"
                }
            )
    except Exception as e:
        logger.error(f"TTS service request failed: {e}", exc_info=True)

    raise HTTPException(status_code=502, detail="TTS service unavailable")

@app.post("/api/test-ai-key")
def test_ai_key(
    payload: Optional[AIKeyTestPayload] = None,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    eff_provider, raw_key, eff_model, eff_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
        param_provider=payload.provider if payload else None,
        param_api_key=payload.api_key if payload else None,
        param_model=payload.model if payload else None,
        param_base_url=payload.base_url if payload else None,
    )
    result = test_ai_connection(
        provider=eff_provider,
        api_key=raw_key,
        model=eff_model,
        base_url=eff_base_url,
        session=get_http_session(),
    )
    result["message"] = redact_secret(result.get("message", ""), raw_key)
    return result


@app.post("/api/test-gemini-key")
def test_gemini_key(
    payload: Optional[GeminiKeyPayload] = None,
    x_gemini_api_key: Optional[str] = Header(None, alias="X-Gemini-API-Key"),
    x_ai_api_key: Optional[str] = Header(None, alias="X-AI-API-Key"),
    x_ai_provider: Optional[str] = Header(None, alias="X-AI-Provider"),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model"),
    x_ai_base_url: Optional[str] = Header(None, alias="X-AI-Base-URL"),
):
    eff_provider, raw_key, eff_model, eff_base_url = _extract_ai_request_config(
        x_ai_api_key=x_ai_api_key,
        x_gemini_api_key=x_gemini_api_key,
        x_ai_provider=x_ai_provider,
        x_ai_model=x_ai_model,
        x_ai_base_url=x_ai_base_url,
        param_provider=(payload.provider if payload else None) or "gemini",
        param_api_key=payload.api_key if payload else None,
        param_model=payload.model if payload else None,
        param_base_url=payload.base_url if payload else None,
    )
    result = test_ai_connection(
        provider=eff_provider,
        api_key=raw_key,
        model=eff_model,
        base_url=eff_base_url,
        session=get_http_session(),
    )
    result["message"] = redact_secret(result.get("message", ""), raw_key)
    return result

def _write_custom_background_sync(uploads_dir: str, filename: str, content: bytes) -> None:
    """Persist custom background atomically and prune obsolete background variants."""
    os.makedirs(uploads_dir, exist_ok=True)
    target_path = os.path.join(uploads_dir, filename)
    temp_target = os.path.join(uploads_dir, f".tmp_{filename}")
    with open(temp_target, "wb") as f:
        f.write(content)
    os.replace(temp_target, target_path)

    for old_file in os.listdir(uploads_dir):
        if old_file.startswith("custom_background") and old_file != filename:
            try:
                os.remove(os.path.join(uploads_dir, old_file))
            except OSError as e:
                logger.warning(f"Failed to remove obsolete background {old_file}: {e}")
            except Exception as e:
                logger.warning(f"Unexpected error removing background {old_file}: {e}")


@app.post("/api/upload-background")
async def api_upload_background(
    file: UploadFile = File(...),
    x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key"),
):
    _require_admin_key(x_admin_key)
    allowed_exts = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ""
    if ext not in allowed_exts:
        raise HTTPException(status_code=400, detail="Chỉ chấp nhận các định dạng ảnh: JPG, PNG, WEBP, GIF")

    uploads_dir = get_uploads_dir()

    # Stream chunks với giới hạn an toàn tối đa 10MB
    MAX_IMG_SIZE = 10 * 1024 * 1024
    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(512 * 1024)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_IMG_SIZE:
            raise HTTPException(status_code=413, detail="Kích thước ảnh không được vượt quá 10MB.")
        chunks.append(chunk)
    content = b"".join(chunks)

    # Xác thực Magic Bytes của hình ảnh
    is_valid_img = False
    if ext in [".jpg", ".jpeg"] and content.startswith(b"\xff\xd8\xff"):
        is_valid_img = True
    elif ext == ".png" and content.startswith(b"\x89PNG\r\n\x1a\n"):
        is_valid_img = True
    elif ext == ".webp" and content.startswith(b"RIFF") and b"WEBP" in content[:16]:
        is_valid_img = True
    elif ext == ".gif" and (content.startswith(b"GIF87a") or content.startswith(b"GIF89a")):
        is_valid_img = True

    if not is_valid_img:
        raise HTTPException(status_code=400, detail="Nội dung tệp không khớp với định dạng hình ảnh hợp lệ.")

    filename = f"custom_background{ext}"
    await run_in_threadpool(_write_custom_background_sync, uploads_dir, filename, content)
    app_hf_sync.mark_user_dirty(app_db.get_current_user_id())

    return {
        "success": True,
        "url": f"/api/uploads/{filename}?t={int(time.time())}"
    }

@app.delete("/api/delete-background")
def api_delete_background(x_admin_key: Optional[str] = Header(None, alias="X-Admin-Key")):
    _require_admin_key(x_admin_key)
    uploads_dir = get_uploads_dir()
    if os.path.exists(uploads_dir):
        for f in os.listdir(uploads_dir):
            if f.startswith("custom_background"):
                try:
                    os.remove(os.path.join(uploads_dir, f))
                except OSError as e:
                    logger.warning(f"Failed to delete background {f}: {e}")
                except Exception as e:
                    logger.warning(f"Unexpected error deleting background {f}: {e}")
    app_hf_sync.mark_user_dirty(app_db.get_current_user_id())
    return {"success": True, "message": "Đã xóa hình nền tùy chỉnh"}


def _serve_user_upload_file(filename: str) -> FileResponse:
    """Safely resolve and serve a file from the active user's uploads directory."""
    if (
        not filename
        or filename != os.path.basename(filename)
        or "/" in filename
        or "\\" in filename
        or ".." in filename
        or "\x00" in filename
    ):
        raise HTTPException(status_code=404, detail="File not found")

    uploads_dir = os.path.realpath(get_uploads_dir())
    candidate = os.path.join(uploads_dir, filename)
    if os.path.islink(candidate):
        raise HTTPException(status_code=404, detail="File not found")
    target_path = os.path.realpath(candidate)
    try:
        if os.path.commonpath([uploads_dir, target_path]) != uploads_dir or target_path == uploads_dir:
            raise HTTPException(status_code=404, detail="File not found")
    except ValueError:
        raise HTTPException(status_code=404, detail="File not found")

    if not os.path.isfile(target_path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(target_path, headers={"Cache-Control": "private, no-store"})


@app.get("/api/uploads/{filename}")
def serve_authenticated_upload(filename: str):
    """Serve per-user custom background files strictly inside the authenticated user's scope."""
    return _serve_user_upload_file(filename)


@app.get("/static/uploads/{filename}")
def serve_uploaded_file(filename: str):
    """Legacy static uploads route (disabled when authentication is enabled to prevent IDOR)."""
    if app_auth.is_auth_enabled():
        raise HTTPException(status_code=403, detail="Forbidden: use authenticated /api/uploads endpoint")
    return _serve_user_upload_file(filename)


# Mount static files
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
