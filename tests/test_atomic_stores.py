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


@pytest.mark.parametrize("store, read", [
    (PortfolioStore, "trades"),
    (AlertStore, "list"),
    (DeadLetterQueue, "list"),
])
def test_reader_waits_for_replace(tmp_path, monkeypatch, store, read):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    obj = store(tmp_path / "store.json")
    replacing, release, started = Event(), Event(), Event()
    replace = os.replace

    def pause(src, dst):
        replacing.set()
        assert release.wait(5)
        replace(src, dst)

    def reader():
        started.set()
        return getattr(obj, read)()

    monkeypatch.setattr(os, "replace", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        writer = pool.submit(obj.clear)
        try:
            assert replacing.wait(5)
            result = pool.submit(reader)
            assert started.wait(5)
            with pytest.raises(TimeoutError):
                result.result(timeout=0.1)
        finally:
            release.set()
        writer.result(timeout=5)
        assert result.result(timeout=5) == []
