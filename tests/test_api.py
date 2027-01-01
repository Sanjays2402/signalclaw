from fastapi.testclient import TestClient
from signalclaw.api import create_app


def test_app_writes_cors_policy_to_its_own_directory(app, tmp_path):
    app.state.cors_policy_store.set_policy(enabled=False, origins=[])
    assert (tmp_path / "cors_policy.json").is_file()


def test_api_fixtures_do_not_start_background_pruning(app):
    assert not app.state.audit_pruner.enabled


def test_health():
    app = create_app()
    c = TestClient(app)
    assert c.get("/health").status_code == 200


def test_auth_required():
    app = create_app()
    c = TestClient(app)
    assert c.get("/watchlist").status_code == 401
    assert c.get("/watchlist", headers={"x-api-key": "test-key"}).status_code == 200


def test_disclaimer():
    app = create_app()
    c = TestClient(app)
    r = c.get("/disclaimer").json()
    assert "NOT financial advice" in r["text"]
