"""Firebase ID Token authentication and email whitelist enforcement for VocabMaster Pro.

Uses lightweight `google-auth` (`verify_firebase_token`) with an in-memory TTL X.509
certificate cache instead of `firebase-admin` to fit cleanly inside 512 MB RAM on e2-micro
without requiring GCP Service Account credentials.
"""

import json
from dataclasses import dataclass
import logging
import os
import re
import threading
import time
from typing import Any, Dict, Optional

import requests
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

import app.database as app_db

logger = logging.getLogger(__name__)

_MAX_AGE_RE = re.compile(r"max-age=(\d+)", re.IGNORECASE)
_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
_MIN_CERT_TTL = 60.0
_DEFAULT_CERT_TTL = 3600.0
_MAX_CERT_TTL = 21600.0
_MAX_TOKEN_LEN = 8192


class AuthConfigError(Exception):
    """Raised when auth is enabled but server configuration is incomplete (fail-closed)."""


class AuthUnauthorizedError(Exception):
    """Raised when Bearer token is missing, malformed, forged, expired, or invalid."""


class AuthForbiddenError(Exception):
    """Raised when authenticated user is not verified or not on the email whitelist."""


@dataclass(frozen=True)
class AuthenticatedUser:
    uid: str
    email: str
    name: str = ""
    picture: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "uid": self.uid,
            "email": self.email,
            "name": self.name,
            "picture": self.picture,
        }


class _ImmutableCertResponse:
    """Thread-safe immutable snapshot of an HTTP response for google-auth transport."""

    def __init__(self, status_code: int, headers: Dict[str, str], content: bytes) -> None:
        self.status_code = status_code
        self.headers = dict(headers)
        self.content = content

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.content)

    def close(self) -> None:
        return None


class _CachedCertSession(requests.Session):
    """Thread-safe single-flight in-memory TTL cache for Google's X.509 public cert fetches.

    Caches immutable `(status_code, headers, bytes)` snapshots so worker threads never
    share mutable `requests.Session` or `requests.Response` instances, and performs
    zero disk writes (compatible with read-only `/app`).
    """

    def __init__(self, base_session: Optional[Any] = None) -> None:
        super().__init__()
        self._base_session = base_session
        self._lock = threading.Lock()
        self._fetch_lock = threading.Lock()
        self._cache: Dict[str, tuple[int, Dict[str, str], bytes, float]] = {}

    def invalidate(self) -> None:
        with self._lock:
            self._cache.clear()

    @staticmethod
    def _extract_ttl(headers: Any) -> float:
        cache_control = ""
        if headers:
            cache_control = str(headers.get("Cache-Control") or headers.get("cache-control") or "")
        match = _MAX_AGE_RE.search(cache_control)
        if not match:
            return _DEFAULT_CERT_TTL
        try:
            raw_ttl = float(int(match.group(1)))
            return max(_MIN_CERT_TTL, min(_MAX_CERT_TTL, raw_ttl))
        except ValueError:
            return _DEFAULT_CERT_TTL

    def get(self, url: str, **kwargs: Any) -> Any:
        return self.request("GET", url, **kwargs)

    def request(self, method: str, url: str, *args: Any, **kwargs: Any) -> Any:
        is_cacheable = method.upper() == "GET" and not kwargs.get("params")
        now = time.monotonic()
        if is_cacheable:
            with self._lock:
                entry = self._cache.get(url)
                if entry is not None and entry[3] > now:
                    return _ImmutableCertResponse(entry[0], entry[1], entry[2])

        with self._fetch_lock:
            now = time.monotonic()
            if is_cacheable:
                with self._lock:
                    entry = self._cache.get(url)
                    if entry is not None and entry[3] > now:
                        return _ImmutableCertResponse(entry[0], entry[1], entry[2])

            if self._base_session is not None:
                resp = (
                    self._base_session.get(url, **kwargs)
                    if method.upper() == "GET"
                    else self._base_session.request(method, url, *args, **kwargs)
                )
            else:
                kwargs.setdefault("timeout", 10)
                with requests.Session() as ephemeral:
                    resp = ephemeral.request(method, url, *args, **kwargs)

            status_code = int(getattr(resp, "status_code", 0))
            headers_dict = dict(getattr(resp, "headers", None) or {})
            raw_content = bytes(getattr(resp, "content", b"") or b"")
            if hasattr(resp, "close"):
                try:
                    resp.close()
                except Exception:
                    pass

            if is_cacheable and status_code == 200:
                ttl = self._extract_ttl(headers_dict)
                with self._lock:
                    if len(self._cache) >= 32:
                        self._cache.clear()
                    self._cache[url] = (status_code, headers_dict, raw_content, now + ttl)

            return _ImmutableCertResponse(status_code, headers_dict, raw_content)


_CERT_TRANSPORT_LOCK = threading.Lock()
_CERT_SESSION: Optional[_CachedCertSession] = None
_CERT_TRANSPORT_REQUEST: Optional[google_requests.Request] = None


def _get_cert_transport_request() -> google_requests.Request:
    global _CERT_SESSION, _CERT_TRANSPORT_REQUEST
    with _CERT_TRANSPORT_LOCK:
        if _CERT_TRANSPORT_REQUEST is None:
            _CERT_SESSION = _CachedCertSession()
            _CERT_TRANSPORT_REQUEST = google_requests.Request(session=_CERT_SESSION)
        return _CERT_TRANSPORT_REQUEST


def _invalidate_cert_cache() -> None:
    with _CERT_TRANSPORT_LOCK:
        if _CERT_SESSION is not None:
            _CERT_SESSION.invalidate()


def _verify_firebase_jwt_raw(
    token: str,
    request: Any,
    audience: Optional[str] = None,
    clock_skew_in_seconds: int = 60,
) -> Dict[str, Any]:
    """Thin wrapper over google.oauth2.id_token.verify_firebase_token for clean test mocking."""
    return google_id_token.verify_firebase_token(
        token,
        request,
        audience=audience,
        clock_skew_in_seconds=clock_skew_in_seconds,
    )


def is_auth_enabled() -> bool:
    """Return True unless DEV_NO_AUTH=1 or AUTH_ENABLED is explicitly disabled."""
    if os.environ.get("DEV_NO_AUTH", "").strip() == "1":
        return False
    raw = os.environ.get("AUTH_ENABLED", "").strip().lower()
    if raw in {"0", "false", "no", "off"}:
        return False
    return True


def get_firebase_project_id() -> str:
    return (os.environ.get("FIREBASE_PROJECT_ID") or "").strip()


def get_firebase_auth_domain() -> str:
    explicit = (os.environ.get("FIREBASE_AUTH_DOMAIN") or "").strip()
    if explicit:
        return explicit
    project_id = get_firebase_project_id()
    return f"{project_id}.firebaseapp.com" if project_id else ""


def get_safe_firebase_auth_origin() -> Optional[str]:
    """Return validated `https://<authDomain>` for CSP headers, or None if unset/invalid."""
    domain = get_firebase_auth_domain().strip().lower()
    if domain.startswith("https://"):
        domain = domain[len("https://"):]
    domain = domain.rstrip("/")
    if domain and _SAFE_HOST_RE.fullmatch(domain) and ".." not in domain:
        return f"https://{domain}"
    return None


def get_allowed_emails() -> set[str]:
    raw = os.environ.get("ALLOWED_EMAILS", "")
    return {
        item.strip().lower()
        for item in raw.split(",")
        if item and item.strip()
    }


def get_public_auth_config() -> Dict[str, Any]:
    """Return strictly public client-side Firebase config + auth_required flag.

    NEVER exposes ALLOWED_EMAILS, ADMIN_API_KEY, or any server secret.
    """
    auth_required = is_auth_enabled()
    project_id = get_firebase_project_id()
    firebase_cfg: Dict[str, str] = {}
    if auth_required:
        firebase_cfg = {
            "apiKey": (os.environ.get("FIREBASE_API_KEY") or "").strip(),
            "authDomain": get_firebase_auth_domain(),
            "projectId": project_id,
            "storageBucket": (os.environ.get("FIREBASE_STORAGE_BUCKET") or "").strip(),
            "messagingSenderId": (os.environ.get("FIREBASE_MESSAGING_SENDER_ID") or "").strip(),
            "appId": (os.environ.get("FIREBASE_APP_ID") or "").strip(),
        }
    return {
        "auth_required": auth_required,
        "firebase": firebase_cfg,
    }


def verify_firebase_id_token(token: str) -> Dict[str, Any]:
    """Verify Firebase ID token signature, audience, issuer, and sub."""
    project_id = get_firebase_project_id()
    if not project_id:
        raise AuthConfigError("FIREBASE_PROJECT_ID is not configured.")

    if not isinstance(token, str):
        raise AuthUnauthorizedError("Invalid token type.")
    clean_token = token.strip()
    if (
        not clean_token
        or len(clean_token) > _MAX_TOKEN_LEN
        or any(ch.isspace() for ch in clean_token)
    ):
        raise AuthUnauthorizedError("Malformed Bearer token.")

    try:
        claims = _verify_firebase_jwt_raw(
            clean_token,
            _get_cert_transport_request(),
            audience=project_id,
            clock_skew_in_seconds=60,
        )
    except AuthConfigError:
        raise
    except Exception as exc:
        # Handle early Google public key rotation: invalidate cert cache once on unknown kid
        if "could not find" in str(exc).lower() or "cert" in str(exc).lower():
            _invalidate_cert_cache()
            try:
                claims = _verify_firebase_jwt_raw(
                    clean_token,
                    _get_cert_transport_request(),
                    audience=project_id,
                    clock_skew_in_seconds=60,
                )
            except Exception as retry_exc:
                logger.debug("Firebase ID token verification retry failed: %s", type(retry_exc).__name__)
                raise AuthUnauthorizedError("Invalid or expired Firebase ID token.") from retry_exc
        else:
            logger.debug("Firebase ID token verification failed: %s", type(exc).__name__)
            raise AuthUnauthorizedError("Invalid or expired Firebase ID token.") from exc

    if not isinstance(claims, dict):
        raise AuthUnauthorizedError("Invalid token claims.")

    # Defense-in-depth explicit claim verification
    if claims.get("aud") != project_id:
        raise AuthUnauthorizedError("Token audience mismatch.")
    expected_iss = f"https://securetoken.google.com/{project_id}"
    if claims.get("iss") != expected_iss:
        raise AuthUnauthorizedError("Token issuer mismatch.")

    sub = claims.get("sub")
    try:
        app_db.validate_user_id(sub)
    except ValueError as exc:
        raise AuthUnauthorizedError("Invalid subject UID in token.") from exc

    return claims


def authenticate_bearer_header(auth_header: Optional[str]) -> AuthenticatedUser:
    """Validate Authorization Bearer header against Firebase and ALLOWED_EMAILS (fail-closed)."""
    project_id = get_firebase_project_id()
    allowed_emails = get_allowed_emails()
    if not project_id or not allowed_emails:
        raise AuthConfigError("FIREBASE_PROJECT_ID and ALLOWED_EMAILS must be configured.")

    if not auth_header or not isinstance(auth_header, str):
        raise AuthUnauthorizedError("Missing Authorization header.")

    parts = auth_header.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AuthUnauthorizedError("Invalid Authorization header format.")

    claims = verify_firebase_id_token(parts[1].strip())

    if claims.get("email_verified") is not True:
        raise AuthForbiddenError("Google account email is not verified.")

    email = str(claims.get("email") or "").strip().lower()
    if not email or ("*" not in allowed_emails and email not in allowed_emails):
        raise AuthForbiddenError("Email is not on the allowed group whitelist.")

    uid = app_db.validate_user_id(str(claims["sub"]))
    return AuthenticatedUser(
        uid=uid,
        email=email,
        name=str(claims.get("name") or "").strip(),
        picture=str(claims.get("picture") or "").strip(),
    )
