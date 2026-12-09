"""Main Menu on a short screen (a laptop with Windows display scaling): the
menu scrolls instead of squeezing the Opened Program panel until its text
is drawn on top of the table, and Run / Execute stays on screen."""

from __future__ import annotations

import os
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


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path):
    from ui.main_menu import MainMenuWindow

    adapter = FakeCommunicationAdapter()
    adapter.connect()
    with patch("ui.main_menu.RECENT_PROGRAMS_FILE", tmp_path / "recent.json"):
        w = MainMenuWindow(ProgramFileManager(), adapter)
        w.show()
        w.open_program_file(ROOT / "samples" / "unsafe_amplitude.json")
        yield w
        w.close()


@pytest.mark.parametrize("height", [900, 700, 620])
def test_panel_text_never_overlaps_the_table(window, app, height):
    window.resize(1100, height)
    app.processEvents()
    panel = window.program_panel
    assert panel.height() >= panel.minimumSizeHint().height()
    table_bottom = panel.table.geometry().bottom()
    for label in (panel.validation_label, panel.problems_label, panel.save_status_label):
        if label.isVisible() and label.text():
            assert label.geometry().top() > table_bottom, label.objectName()


def test_short_window_scrolls_and_keeps_run_on_screen(window, app):
    window.resize(1100, 620)
    app.processEvents()
    assert window.height() == 620  # fits a short screen
    assert window._body_scroll.verticalScrollBar().maximum() > 0  # the menu scrolls
    run = window.run_button
    bottom = run.mapTo(window, run.rect().bottomLeft()).y()
    assert bottom < window.height()  # Run / Execute is still visible


def test_window_fits_the_screen_it_opens_on(window):
    free = window.screen().availableGeometry()
    assert window.height() <= max(free.height(), 600)
    assert window.width() <= max(free.width(), 900)
