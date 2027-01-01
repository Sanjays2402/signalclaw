"""MFA recovery codes: end-to-end proof for procurement reviewers.

Demonstrates:

1. /mfa/confirm returns a one-time batch of plaintext recovery codes.
2. A recovery code unlocks an admin route exactly once.
3. The same code is rejected on reuse (single-use, atomic burn).
4. Regenerating invalidates the prior batch and produces fresh codes.
5. The enrollments file on disk never contains the plaintext codes.
"""
from __future__ import annotations
import json
import os

from fastapi.testclient import TestClient

from signalclaw.mfa import generate_code

TEST_API_KEY = "mfa-test-key"
TEST_API_KEYS = [
    {"key": "mfa-admin-key", "scopes": ["read", "trade", "admin"], "label": "ci"},
]

ADMIN = {"x-api-key": "mfa-admin-key"}


def _enroll_and_confirm(client: TestClient) -> tuple[str, list[str]]:
    r = client.post("/mfa/enroll", headers=ADMIN, json={"label": "ci-laptop"})
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    r = client.post("/mfa/confirm", headers=ADMIN, json={"code": generate_code(secret)})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["enrolled"] is True
    codes = body["recovery_codes"]
    assert isinstance(codes, list) and len(codes) == 10
    # Format sanity: XXXXX-XXXXX, alphanumeric, no ambiguous chars.
    for c in codes:
        a, _, b = c.partition("-")
        assert len(a) == 5 and len(b) == 5
        assert set(a + b).isdisjoint({"0", "O", "1", "I"})
    return secret, codes


def test_recovery_code_unlocks_admin_route_once_and_disk_holds_no_plaintext(app):
    c = TestClient(app)
    secret, codes = _enroll_and_confirm(c)

    # status reports the issued count
    r = c.get("/mfa/status", headers=ADMIN)
    assert r.status_code == 200
    assert r.json()["recovery_codes_remaining"] == 10

    # /audit without any second factor: blocked
    r = c.get("/audit", headers=ADMIN)
    assert r.status_code == 401

    # Burn one recovery code: admin route opens
    one = codes[0]
    r = c.get("/audit", headers={**ADMIN, "x-mfa-recovery-code": one})
    assert r.status_code == 200, r.text

    # Same code on a second call: rejected
    r = c.get("/audit", headers={**ADMIN, "x-mfa-recovery-code": one})
    assert r.status_code == 401
    assert "recovery" in r.json()["detail"].lower()

    # Count decremented exactly by one
    r = c.get("/mfa/status", headers=ADMIN)
    assert r.json()["recovery_codes_remaining"] == 9

    # Plaintext codes must not live on disk anywhere under the app's
    # MFA store directory.
    mfa_dir = os.path.dirname(str(app.state.mfa_store._path))
    found_plain = False
    for root, _dirs, files in os.walk(mfa_dir):
        for name in files:
            try:
                blob = open(os.path.join(root, name), "rb").read()
            except OSError:
                continue
            for code in codes:
                if code.encode("ascii") in blob:
                    found_plain = True
    assert not found_plain, "plaintext recovery code leaked to disk"


def test_regenerate_invalidates_prior_batch(app):
    c = TestClient(app)
    secret, old_codes = _enroll_and_confirm(c)
    data = json.loads(app.state.mfa_store._path.read_text())
    last_step = data["enrollments"][0]["last_step"]
    import time as _t
    while int(_t.time() // 30) <= last_step:
        _t.sleep(0.5)
    code = generate_code(secret)
    r = c.post(
        "/mfa/recovery-codes/regenerate",
        headers={**ADMIN, "x-mfa-code": code},
    )
    assert r.status_code == 200, r.text
    new_codes = r.json()["recovery_codes"]
    assert len(new_codes) == 10
    r = c.get("/audit", headers={**ADMIN, "x-mfa-recovery-code": old_codes[0]})
    assert r.status_code == 401, r.text
    # Count is exactly 10 again (old batch was wiped).
    r = c.get("/mfa/status", headers=ADMIN)
    assert r.json()["recovery_codes_remaining"] == 10
