import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from tapir import config as cfg
from tapir import hotkey, i18n
from tapir.ui.window import MainWindow


class FakeEmitter:
    def __init__(self):
        self.presses = 0

    def press(self, button):
        self.presses += 1

    def release(self, button):
        pass

    def close(self):
        pass


@pytest.fixture
def qt_app():
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    return app


@pytest.fixture
def make_window(qt_app, monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_PATH", tmp_path / "config.toml")
    monkeypatch.setattr(cfg, "save", lambda config, path=None: None)
    monkeypatch.setattr(hotkey, "on_hyprland", lambda: False)
    monkeypatch.setattr(hotkey.EvdevListener, "available", staticmethod(lambda: False))
    monkeypatch.setattr(i18n, "_language", "en")
    windows = []

    def _make(**kwargs):
        emitter = FakeEmitter()
        win = MainWindow(cfg.Config(**kwargs), emitter)
        windows.append(win)
        return win, emitter

    yield _make
    for win in windows:
        win.shutdown()
        win.close()


def test_interval_and_rate_hints_default(make_window):
    win, _ = make_window(milliseconds=100, hold_ms=50)
    assert win.interval_hint.text() == "150 ms between clicks"
    assert win.rate_hint.text() == "Est. 6.7 clicks/s · 400 clicks/min"


def test_interval_and_rate_hints_account_for_hold_time(make_window):
    win, _ = make_window(milliseconds=10, hold_ms=50)
    assert win.interval_hint.text() == "60 ms between clicks"
    assert win.rate_hint.text() == "Est. 16.7 clicks/s · 1,000 clicks/min"


def test_interval_and_rate_hints_account_for_double_click(make_window):
    win, _ = make_window(milliseconds=100, hold_ms=50, double_click=True)
    assert win.interval_hint.text() == "240 ms between clicks"
    assert win.rate_hint.text() == "Est. 8.3 clicks/s · 500 clicks/min"


def test_interval_and_rate_hints_update_when_hold_changes(make_window):
    win, _ = make_window(milliseconds=100, hold_ms=0)
    assert win.interval_hint.text() == "100 ms between clicks"
    assert win.rate_hint.text() == "Est. 10 clicks/s · 600 clicks/min"

    win._set("hold_ms", 50)
    assert win.interval_hint.text() == "150 ms between clicks"
    assert win.rate_hint.text() == "Est. 6.7 clicks/s · 400 clicks/min"

    win._set("hold_ms", 200)
    assert win.interval_hint.text() == "300 ms between clicks"
    assert win.rate_hint.text() == "Est. 3.3 clicks/s · 200 clicks/min"


def test_window_counts_total_clicks_for_double_click(make_window, qt_app):
    win, emitter = make_window(
        milliseconds=10, hold_ms=0, double_click=True, repeat_forever=False, repeat_count=3, start_delay_s=0
    )
    win.start(with_delay=False)
    deadline = time.monotonic() + 2
    while (win.clicker.active or win.count < 6) and time.monotonic() < deadline:
        qt_app.processEvents()
        time.sleep(0.01)
    qt_app.processEvents()
    assert emitter.presses == 6
    assert win.count == 6
    assert win.counter.text() == "Clicks: 6"
