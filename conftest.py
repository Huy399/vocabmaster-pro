"""Pytest session isolation for VocabMaster Pro.

Ensures `VOCAB_DATA_DIR` points to an isolated temporary directory BEFORE any
test module imports `app.database` or `app.main`, so running bare `pytest`
never touches the production `vocab.db`. Also resets the in-memory rate limiter
between test modules so faster full-suite runs do not trip per-minute limits.
"""

import os
import tempfile
import pytest

# Force isolated temp data dir before any `app.*` module import resolves DB_PATH.
if not os.environ.get("VOCAB_DATA_DIR") or os.path.abspath(
    os.environ["VOCAB_DATA_DIR"]
) == os.path.dirname(os.path.abspath(__file__)):
    _pytest_tmp_dir = tempfile.mkdtemp(prefix="vocabmaster_pytest_")
    os.environ["VOCAB_DATA_DIR"] = _pytest_tmp_dir

# Keep legacy tests passing without admin credentials; security tests explicitly delenv this.
os.environ.setdefault("DEV_NO_AUTH", "1")


@pytest.fixture(autouse=True, scope="module")
def _reset_rate_limit_between_modules():
    """Clear rate-limit buckets and provider circuit breakers once per test module."""
    try:
        from app.main import _RATE_LIMIT_STORE
        _RATE_LIMIT_STORE.clear()
    except Exception:
        pass
    try:
        from app.vocab_engine import reset_provider_circuits
        reset_provider_circuits()
    except Exception:
        pass
    yield
