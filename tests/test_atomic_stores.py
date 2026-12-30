import json
import os

import pytest

from signalclaw.alerts.store import AlertStore
from signalclaw.notifier.retry import DeadLetterQueue
from signalclaw.portfolio.store import PortfolioStore


@pytest.mark.parametrize("store, read, write, key", [
    (PortfolioStore, "_read_trades", "_write_trades", "trades"),
    (AlertStore, "_read", "_write", "alerts"),
    (DeadLetterQueue, "_read", "_write", "items"),
])
def test_interrupted_replace_preserves_previous_contents(tmp_path, monkeypatch, store, read, write, key):
    path = tmp_path / "store.json"
    obj = store(path)
    original = json.dumps({key: [], "previous": True})
    path.write_text(original)

    def interrupt(src, dst):
        assert path.read_text() == original
        raise OSError("interrupted")

    monkeypatch.setattr(os, "replace", interrupt)
    with pytest.raises(OSError, match="interrupted"):
        getattr(obj, write)([])
    assert path.read_text() == original
    assert list(tmp_path.iterdir()) == [path]
    path.write_text("")
    with pytest.raises(json.JSONDecodeError):
        getattr(obj, read)()
