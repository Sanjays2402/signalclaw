import json
import os
import tempfile

import pytest

# Importing signalclaw.api builds the default app during collection.
# Keep even that instance away from the developer's data directory.
_collection_dir = tempfile.TemporaryDirectory(prefix="sc_test_")
os.environ["DATA_DIR"] = _collection_dir.name
# Webhook SSRF guard refuses unresolvable / private destinations by
# default. Tests use RFC 6761 reserved names (*.test) and "http://x"
# fixtures that intentionally do not resolve, so we opt out here.
# Production callers leave this unset and get the strict default.
os.environ.setdefault("SIGNALCLAW_WEBHOOK_ALLOW_PRIVATE", "1")


@pytest.fixture(autouse=True)
def isolated_settings(request, monkeypatch, tmp_path):
    """Modules can declare TEST_API_KEY and TEST_API_KEYS without changing the environment."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    # Ordinary API tests should not leave a daemon thread running per app.
    # The retention tests set their own configuration.
    monkeypatch.setenv("SIGNALCLAW_AUDIT_RETENTION_DAYS", "0")
    monkeypatch.setenv("SIGNALCLAW_API_KEY", getattr(request.module, "TEST_API_KEY", "test-key"))
    keys = getattr(request.module, "TEST_API_KEYS", [])
    monkeypatch.setenv("SIGNALCLAW_API_KEYS_JSON", json.dumps(keys))

    from signalclaw import cors_policy, network_policy
    from signalclaw.api import rate_limit
    from signalclaw.config import get_settings
    from signalclaw.quotas import reset_quota_store

    def reset():
        get_settings.cache_clear()
        rate_limit.reset_registry()
        rate_limit.set_user_key_store(None)
        cors_policy.reset_store_for_tests()
        network_policy.reset_store()
        reset_quota_store()

    reset()
    yield
    reset()


@pytest.fixture
def app(isolated_settings):
    """Build the stores and middleware after applying this test's settings."""
    from signalclaw.api import create_app

    return create_app()
