""""Last run" in the Main Menu's recent list updates when a program is run:
the time when it starts, then the time and how it ended."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from comms import FakeCommunicationAdapter  # noqa: E402
from files import ProgramFileManager  # noqa: E402

STAMP = r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def menu(app, tmp_path):
    from ui.main_menu import MainMenuWindow

    adapter = FakeCommunicationAdapter()
    adapter.connect()
    recent = tmp_path / "recent.json"
    with patch("ui.main_menu.RECENT_PROGRAMS_FILE", recent):
        window = MainMenuWindow(ProgramFileManager(), adapter)
        window.show()
        yield window, recent
        if window.execution_window is not None:
            window.execution_window.close()
        window.close()


def last_run(recent: Path, name: str) -> str:
    programs = json.loads(recent.read_text())["recent_programs"]
    return next(p["last_run"] for p in programs if p["name"] == name)


def open_and_start(window, sample):
    assert window.open_program_file(ROOT / "samples" / sample)
    window.open_execution_screen()
    screen = window.execution_window
    screen._timer.setInterval(10**6)  # the test steps it by hand
    screen.run()
    return screen


def test_complete_run_updates_last_run(menu):
    window, recent = menu
    window.open_program_file(ROOT / "samples" / "matlab" / "ramp_2ch.mat")
    name = window.program_panel.opened.program.name
    assert last_run(recent, name) == "Not run yet"

    screen = open_and_start(window, "matlab/ramp_2ch.mat")
    assert re.fullmatch(STAMP, last_run(recent, name))  # recorded as soon as it starts
    while screen.runner.step():
        pass
    screen.refresh()
    assert re.fullmatch(STAMP + ", Complete", last_run(recent, name))
    assert re.search(r"Last run: " + STAMP + ", Complete", window.recent_list.item(0).text())


def test_stopped_run_says_stopped(menu):
    window, recent = menu
    screen = open_and_start(window, "matlab/ramp_2ch.mat")
    screen._tick()
    screen.stop()
    assert last_run(recent, screen.opened.program.name).endswith(", Stopped")


def test_closing_the_screen_mid_run_is_recorded_as_stopped(menu):
    window, recent = menu
    screen = open_and_start(window, "matlab/ramp_2ch.mat")
    screen.close()
    assert last_run(recent, screen.opened.program.name).endswith(", Stopped")


def test_a_lost_connection_is_recorded_as_error(menu, app):
    window, recent = menu
    screen = open_and_start(window, "matlab/ramp_2ch.mat")
    window.adapter.simulate_disconnect("cable pulled")
    app.processEvents()
    assert last_run(recent, screen.opened.program.name).endswith(", Error")


def test_a_refused_run_changes_nothing(menu):
    window, recent = menu
    screen = open_and_start(window, "unsafe_amplitude.json")
    assert last_run(recent, screen.opened.program.name) == "Not run yet"


def test_reopening_keeps_the_last_run(menu):
    window, recent = menu
    screen = open_and_start(window, "matlab/ramp_2ch.mat")
    screen.stop()
    name = screen.opened.program.name
    before = last_run(recent, name)
    window.open_program_file(ROOT / "samples" / "valid_4_channel.json")
    window.open_program_file(ROOT / "samples" / "matlab" / "ramp_2ch.mat")
    assert last_run(recent, name) == before


def test_closed_run_screens_stop_listening_to_the_wss(menu, app, capfd):
    """Closed screens used to stay registered and log 'Status listener failed'
    every time the WSS connected or disconnected afterwards."""
    window, _ = menu
    adapter = window.adapter
    before = len(adapter._listeners)
    for _ in range(3):
        screen = open_and_start(window, "matlab/ramp_2ch.mat")
        screen.close()
    assert len(adapter._listeners) == before
    adapter.disconnect()
    adapter.connect()
    app.processEvents()
    assert "Status listener failed" not in capfd.readouterr().err


def test_remove_status_listener_ignores_unknown_callbacks():
    adapter = FakeCommunicationAdapter()
    seen = []
    adapter.add_status_listener(seen.append)
    adapter.remove_status_listener(print)  # never added: nothing happens
    adapter.connect()
    assert seen
