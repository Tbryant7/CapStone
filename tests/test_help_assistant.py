"""Help assistant (Sprint 4): the answer engine and the "?" help bubble.

The engine answers from built-in topics and from the app's current state;
the bubble sits in the Main Menu's bottom-right corner, opens into a chat
panel, and minimizes back to the bubble. No network, no AI service."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assistant import AppContext, HelpAssistant  # noqa: E402
from assistant.knowledge import STARTER_SUGGESTIONS, TOPICS  # noqa: E402

SAMPLES = ROOT / "samples"


@pytest.fixture(scope="module")
def helper():
    return HelpAssistant()


# ------------------------------------------------------------------ topics


@pytest.mark.parametrize("topic", TOPICS, ids=[t.id for t in TOPICS])
def test_every_topic_answers_its_own_question(helper, topic):
    assert helper.best_topic(topic.question) is topic


def test_topic_ids_are_unique_and_related_ids_exist():
    ids = [t.id for t in TOPICS]
    assert len(ids) == len(set(ids))
    for topic in TOPICS:
        assert topic.keywords and topic.answer
        assert set(topic.related) <= set(ids), topic.id


def test_starter_suggestions_all_have_answers(helper):
    for question in STARTER_SUGGESTIONS:
        assert helper.answer(question).topic != "unknown"


@pytest.mark.parametrize("question, topic", [
    ("how do i make a ramp", "ramp"),
    ("can I load a csv?", "import"),
    ("what units should my file be in", "units"),
    ("how to change the amplitude", "edit-values"),
    ("how do I stop", "stop"),
    ("my file wont import", "import-errors"),
    ("how do i connect", "connect"),
    ("What does SIMULATED mean?", "simulated"),
    ("how do I save", "save"),
    ("where are the logs", "log"),
    ("can i pause and continue later", "resume"),
    ("how do I add another channel", "add-channel"),
    ("which mode should i use", "mode-choice"),
    ("what happens if I unplug the cable", "lost-connection"),
    ("what's the time step?", "time-step"),
    ("can frequency change?", "frequency"),
    ("how do blocks work", "blocks"),
    ("drag and drop", "blocks"),
    ("how do I export to matlab", "export"),
    ("HOW DO I RUN IT", "run"),
    ("what can you do", "assistant"),
])
def test_everyday_questions_find_the_right_topic(helper, question, topic):
    assert helper.answer(question).topic == topic


def test_unknown_question_says_so_and_offers_suggestions(helper):
    reply = helper.answer("asdf qwerty zzz")
    assert reply.topic == "unknown"
    assert "not sure" in reply.text
    assert reply.suggestions == STARTER_SUGGESTIONS


@pytest.mark.parametrize("text", ["hi", "Hello!", "thanks", "thank you!", ""])
def test_small_talk_and_empty(helper, text):
    assert helper.answer(text).topic == "smalltalk"


def test_answers_link_to_follow_up_questions(helper):
    reply = helper.answer("how do I make a ramp")
    assert reply.suggestions
    assert all(helper.best_topic(q) is not None for q in reply.suggestions)


# ---------------------------------------------------------------- live answers


def failing():
    return AppContext(program_name="Unsafe amplitude (demo)", file_name="unsafe_amplitude.json",
                      channels=[1, 2], validation_passed=False,
                      problems=["Channel 2 amplitude 40 mA is above the 3 mA limit."],
                      connected=True, device_channels=4, can_run=False,
                      run_reason="This program failed validation, so it can't run.")


def passing(**kw):
    values = dict(program_name="Ramp", file_name="ramp.mat", channels=[1, 2], validation_passed=True,
                  time_series_points=201, duration_s=4.0, time_step_ms=20, connected=True,
                  device_channels=4, can_run=True)
    values.update(kw)
    return AppContext(**values)


@pytest.mark.parametrize("question", ["Why can't I run?", "why is run greyed out", "the run button is disabled",
                                      "why cant i run this", "Why won’t it run?"])
def test_why_cant_i_run_lists_the_open_programs_problems(helper, question):
    reply = helper.answer(question, failing())
    assert reply.topic == "context:run"
    assert "**Unsafe amplitude (demo)** didn't pass the safety checks" in reply.text
    assert "- Channel 2 amplitude 40 mA is above the 3 mA limit." in reply.text


def test_why_cant_i_run_with_nothing_open(helper):
    assert "No program is open yet" in helper.answer("why can't I run", AppContext()).text
    assert "No program is open yet" in helper.answer("why can't I run", None).text


def test_why_cant_i_run_when_nothing_blocks_it(helper):
    reply = helper.answer("why can't I run?", passing())
    assert reply.text.startswith("Nothing is blocking it")
    assert "Connect" not in reply.text
    assert "click **Connect** first" in helper.answer("why can't I run?", passing(connected=False)).text


def test_why_cant_i_run_on_a_channel_mismatch_gives_the_reason(helper):
    context = passing(can_run=False, run_reason="Passed validation, but channels 3, 4 aren't available.")
    reply = helper.answer("why can't I run", context)
    assert "channels 3, 4 aren't available" in reply.text
    assert "Why does it say a channel isn't available?" in reply.suggestions


def test_without_any_wss_connection_it_says_how_to_start(helper):
    context = passing(can_run=False, connected=None, run_reason="No WSS connection is set up.")
    assert "run_menu.py --fake" in helper.answer("why can't I run", context).text


def test_whats_open(helper):
    reply = helper.answer("what's open?", passing())
    assert reply.topic == "context:program"
    assert "**Ramp** (ramp.mat)" in reply.text
    assert "201 steps, 4 s, every 20 ms" in reply.text
    assert "**passed**" in reply.text
    assert "No program is open" in helper.answer("what program is open", None).text


def test_whats_wrong(helper):
    assert "40 mA is above the 3 mA limit" in helper.answer("what's wrong?", failing()).text
    assert "passed every safety check" in helper.answer("what's wrong", passing()).text


def test_am_i_connected(helper):
    assert helper.answer("am I connected?", passing()).text.startswith("Yes, the WSS is connected. It has 4")
    assert "**simulated**" in helper.answer("am I connected?", passing()).text
    reply = helper.answer("is the wss connected", passing(connected=False, connection_text="WSS: Not connected"))
    assert reply.text.startswith("No, the WSS isn't connected.")
    assert "No WSS connection is set up" in helper.answer("am i connected", AppContext()).text


def test_how_to_connect_is_a_topic_not_a_status(helper):
    assert helper.answer("how do I get connected?", passing()).topic == "connect"


def test_answering_never_changes_the_context(helper):
    context = failing()
    before = repr(context)
    for question in ("why can't I run", "what's wrong", "fix it", "lower the amplitude"):
        helper.answer(question, context)
    assert repr(context) == before


# ------------------------------------------------------------------ bubble


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6.QtWidgets")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def host(app):
    from PySide6.QtWidgets import QWidget

    widget = QWidget()
    widget.resize(900, 700)
    widget.show()
    yield widget
    widget.close()


def make_bubble(host, context=None):
    from ui.help_bubble import HelpBubble

    return HelpBubble(host, context_provider=context)


def test_bubble_starts_small_in_the_bottom_right_corner(host):
    from ui.help_bubble import BUBBLE_SIZE, MARGIN_BOTTOM, MARGIN_RIGHT

    bubble = make_bubble(host)
    assert not bubble.is_expanded
    assert bubble.width() == BUBBLE_SIZE and bubble.height() == BUBBLE_SIZE
    assert bubble.geometry().right() == host.width() - MARGIN_RIGHT - 1
    assert bubble.geometry().bottom() == host.height() - MARGIN_BOTTOM - 1


def test_tap_opens_the_panel_with_a_greeting_and_suggestions(host, app):
    bubble = make_bubble(host)
    bubble.bubble_button.click()
    app.processEvents()
    assert bubble.is_expanded
    assert bubble.bubble_button.isHidden()
    assert "I can help you use the app" in bubble.transcript.toPlainText()
    assert [b.text() for b in bubble.suggestion_buttons] == list(STARTER_SUGGESTIONS)
    assert bubble.geometry().right() == host.width() - 14 - 1  # still in the corner


def test_minimize_goes_back_to_the_bubble_and_keeps_the_chat(host, app):
    bubble = make_bubble(host)
    bubble.expand()
    bubble.ask("how do I make a ramp")
    bubble.minimize_button.click()
    assert not bubble.is_expanded and bubble.bubble_button.isVisible()
    bubble.expand()
    text = bubble.transcript.toPlainText()
    assert "how do I make a ramp" in text and "ramp to" in text
    assert text.count("I can help you use the app") == 1  # greeted once


def test_escape_minimizes(host, app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    bubble = make_bubble(host)
    bubble.expand()
    host.activateWindow()
    bubble.input.setFocus()
    QTest.keyClick(bubble.input, Qt.Key_Escape)
    app.processEvents()
    assert not bubble.is_expanded


def test_typing_a_question_and_pressing_enter(host, app):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    bubble = make_bubble(host)
    bubble.expand()
    assert not bubble.send_button.isEnabled()
    QTest.keyClicks(bubble.input, "how do I stop")
    assert bubble.send_button.isEnabled()
    QTest.keyClick(bubble.input, Qt.Key_Return)
    assert bubble.input.text() == ""
    assert "STOP STIMULATION" in bubble.transcript.toPlainText()


def test_suggestion_buttons_ask_their_question(host, app):
    bubble = make_bubble(host)
    bubble.expand()
    bubble.suggestion_buttons[0].click()
    app.processEvents()
    assert "Import Program / MATLAB File" in bubble.transcript.toPlainText()
    assert len(bubble.suggestion_buttons) <= 3
    assert all(b.isVisible() for b in bubble.suggestion_buttons)


def test_bubble_uses_the_live_context(host):
    bubble = make_bubble(host, failing)
    reply = bubble.ask("why can't I run?")
    assert reply.topic == "context:run"
    assert "Channel 2 amplitude 40 mA" in bubble.transcript.toPlainText()


def test_a_broken_context_provider_never_breaks_the_help(host):
    def broken():
        raise RuntimeError("boom")

    bubble = make_bubble(host, broken)
    assert "No program is open yet" in bubble.ask("why can't I run").text


def test_bubble_follows_the_window_when_resized(host, app):
    bubble = make_bubble(host)
    host.resize(1200, 800)
    app.processEvents()
    assert bubble.geometry().right() == 1200 - 14 - 1
    assert bubble.geometry().bottom() == 800 - 6 - 1


def test_answer_markup_is_rendered_and_escaped():
    from ui.help_bubble import _to_html

    assert _to_html("**Run** <now>\n- one") == "<b>Run</b> &lt;now&gt;<br>&nbsp;&nbsp;•&nbsp;one"


# ------------------------------------------------------------------ main menu


@pytest.fixture
def menu(app, tmp_path):
    from comms import FakeCommunicationAdapter
    from files import ProgramFileManager
    from ui.main_menu import MainMenuWindow

    adapter = FakeCommunicationAdapter()
    with patch("ui.main_menu.RECENT_PROGRAMS_FILE", tmp_path / "recent.json"):
        window = MainMenuWindow(ProgramFileManager(), adapter)
        window.resize(1100, 900)
        window.show()
        app.processEvents()
        yield window, adapter
        window.close()


def test_main_menu_has_the_bubble_and_it_does_not_cover_run(menu, app):
    window, _ = menu
    bubble = window.help_bubble
    assert not bubble.is_expanded
    run = window.run_button
    run_rect = run.rect().translated(run.mapTo(window._pages, run.rect().topLeft()))
    assert not bubble.geometry().intersects(run_rect)


def test_documentation_help_button_opens_the_assistant(menu, app):
    window, _ = menu
    window.help_button.click()
    assert window.help_bubble.is_expanded


def test_main_menu_context_for_a_failing_program(menu, app):
    window, adapter = menu
    adapter.connect()
    window.open_program_file(SAMPLES / "unsafe_amplitude.json")
    context = window.help_context()
    assert context.program_name == "Unsafe amplitude (demo)"
    assert context.file_name == "unsafe_amplitude.json"
    assert context.validation_passed is False
    assert context.problems == ["Channel 2 amplitude 40 mA is above the 3 mA limit."]
    assert context.can_run is False and context.connected is True and context.device_channels == 4
    reply = window.help_bubble.ask("why can't I run?")
    assert "40 mA is above the 3 mA limit" in reply.text


def test_main_menu_context_for_a_time_series_that_can_run(menu, app):
    window, adapter = menu
    adapter.connect()
    window.open_program_file(SAMPLES / "matlab" / "ramp_2ch.mat")
    context = window.help_context()
    assert context.validation_passed and context.can_run
    assert context.time_series_points == 201 and context.duration_s == pytest.approx(4.0)
    assert window.help_bubble.ask("why can't I run?").text.startswith("Nothing is blocking it")


def test_main_menu_context_with_nothing_open(menu):
    window, _ = menu
    context = window.help_context()
    assert context.program_name is None and context.connected is False


def test_long_chats_scroll_with_bar_wheel_and_keyboard(host, app):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest

    bubble = make_bubble(host)
    bubble.expand()
    for question in ("how do I make a ramp", "what units do files use", "how do I import a MATLAB file",
                     "what does Resume do", "how do I save", "which file layouts can I import"):
        bubble.ask(question)
        app.processEvents()
    bar = bubble.transcript.verticalScrollBar()
    assert bubble.transcript.verticalScrollBarPolicy() == Qt.ScrollBarAlwaysOn
    assert bar.isVisible()
    assert bar.maximum() > 0  # more chat than fits: it scrolls

    bar.setValue(bar.maximum())
    viewport = bubble.transcript.viewport()
    center = QPointF(viewport.width() / 2, viewport.height() / 2)
    wheel_up = QWheelEvent(center, viewport.mapToGlobal(center), QPoint(), QPoint(0, 120),
                           Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    app.sendEvent(viewport, wheel_up)
    assert bar.value() < bar.maximum()  # mouse wheel / touchpad scrolls up

    bar.setValue(bar.maximum())
    QTest.keyClick(bubble.transcript, Qt.Key_PageUp)
    assert bar.value() < bar.maximum()  # Page Up too

    bar.setValue(0)
    assert "I can help you use the app" in bubble.transcript.toPlainText()  # the start is still there


def test_panel_has_no_graphics_effect():
    """A graphics effect on the panel breaks scrolling and repainting on Windows."""
    from PySide6.QtWidgets import QApplication, QWidget

    QApplication.instance() or QApplication([])
    from ui.help_bubble import HelpBubble

    host = QWidget()
    bubble = HelpBubble(host)
    assert bubble.panel.graphicsEffect() is None
    host.close()
