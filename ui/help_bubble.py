"""Help bubble (Sprint 4): a small round "?" in the bottom-right corner of a
window that opens the help assistant as a chat panel.

- Tap the bubble (or press F1, or the Main Menu's Documentation / Help
  button) to open it.
- The "–" button, Esc, or F1 again shrinks it back to the bubble. The
  conversation is kept.
- It floats over the window's corner, so it takes no space in the layout.
  The Main Menu leaves room for it at the end of the Run row, so it never
  covers a button.

Answers come from ``assistant.HelpAssistant``. The bubble passes it a
snapshot of the app (``context_provider``) so it can answer "why can't I
run?" for the program that's open right now.

    bubble = HelpBubble(window.centralWidget(), context_provider=window.help_context)
"""

from __future__ import annotations

import html
import re
from typing import Callable

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from assistant import AppContext, HelpAssistant, Reply

BUBBLE_SIZE = 48
PANEL_WIDTH, PANEL_HEIGHT = 370, 480
MARGIN_RIGHT, MARGIN_BOTTOM = 14, 6
#: Width a host layout should leave free in its bottom-right corner.
RESERVED_WIDTH = BUBBLE_SIZE + MARGIN_RIGHT + 6

NAVY, TEAL, TINT = "#2e4055", "#1f6f66", "#eef2f5"

STYLE = f"""
#helpBubbleButton {{
    background: {NAVY}; color: white; border: none; border-radius: {BUBBLE_SIZE // 2}px;
    font-size: 22px; font-weight: bold;
}}
#helpBubbleButton:hover {{ background: #3d5670; }}
#helpPanel {{ background: white; border: 1px solid #9aa8b6; border-radius: 10px; }}
#helpHeader {{ background: {NAVY}; border-top-left-radius: 10px; border-top-right-radius: 10px; }}
#helpTitle {{ color: white; font-size: 15px; font-weight: bold; }}
#helpSubtitle {{ color: #c9d6e3; font-size: 12px; }}
#helpMinimize {{
    background: transparent; color: white; border: 1px solid #7f93a8; border-radius: 4px;
    font-size: 16px; font-weight: bold; padding: 0;
}}
#helpMinimize:hover {{ background: #3d5670; }}
#helpTranscript {{ border: none; background: white; color: #222222; font-size: 13px; }}
/* Drawn by us so it is always visible (the Windows 11 style hides it until hover). */
#helpTranscript QScrollBar:vertical {{ background: #eeeeee; width: 12px; margin: 0; border: none; }}
#helpTranscript QScrollBar::handle:vertical {{
    background: #9e9e9e; min-height: 30px; border-radius: 5px; margin: 1px;
}}
#helpTranscript QScrollBar::handle:vertical:hover {{ background: #757575; }}
#helpTranscript QScrollBar::add-line:vertical, #helpTranscript QScrollBar::sub-line:vertical {{
    height: 0; border: none; background: none;
}}
#helpTranscript QScrollBar::add-page:vertical, #helpTranscript QScrollBar::sub-page:vertical {{
    background: none;
}}
#helpSuggestion {{
    background: #e8f3f1; color: {TEAL}; border: 1px solid #b9dad4; border-radius: 12px;
    padding: 4px 10px; text-align: left; font-size: 12px;
}}
#helpSuggestion:hover {{ background: #d6ece8; }}
#helpInput {{
    border: 1px solid #c5ced8; border-radius: 6px; padding: 6px 8px; color: #222222;
    background: white; font-size: 13px;
}}
#helpSend {{
    background: {TEAL}; color: white; border: none; border-radius: 6px; padding: 6px 12px;
    font-weight: bold;
}}
#helpSend:disabled {{ background: #a9c4c0; }}
"""


class HelpBubble(QWidget):
    def __init__(
        self,
        host: QWidget,
        assistant: HelpAssistant | None = None,
        context_provider: Callable[[], AppContext | None] | None = None,
    ) -> None:
        super().__init__(host)
        self.setObjectName("helpBubble")
        self.assistant = assistant or HelpAssistant()
        self._context = context_provider or (lambda: None)
        self._host = host
        self._started = False
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # -- collapsed: the round bubble
        self.bubble_button = QPushButton("?")
        self.bubble_button.setObjectName("helpBubbleButton")
        self.bubble_button.setFixedSize(BUBBLE_SIZE, BUBBLE_SIZE)
        self.bubble_button.setCursor(Qt.PointingHandCursor)
        self.bubble_button.setToolTip("Help assistant (F1)")
        self.bubble_button.setAccessibleName("Open help assistant")
        self.bubble_button.clicked.connect(self.expand)
        self.bubble_button.setGraphicsEffect(_shadow())
        layout.addWidget(self.bubble_button, 0, Qt.AlignRight | Qt.AlignBottom)

        # -- expanded: the chat panel
        self.panel = QFrame()
        self.panel.setObjectName("helpPanel")
        self.panel.setFixedSize(PANEL_WIDTH, PANEL_HEIGHT)
        # No drop shadow here: a graphics effect on a widget that contains a
        # scroll area breaks scrolling and repainting on Windows.
        panel_layout = QVBoxLayout(self.panel)
        panel_layout.setContentsMargins(0, 0, 0, 10)
        panel_layout.setSpacing(8)

        header = QWidget()
        header.setObjectName("helpHeader")
        header.setAttribute(Qt.WA_StyledBackground, True)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(14, 10, 10, 10)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Help assistant")
        title.setObjectName("helpTitle")
        subtitle = QLabel("Ask how to use the app")
        subtitle.setObjectName("helpSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header_layout.addLayout(titles, 1)
        self.minimize_button = QPushButton("–")
        self.minimize_button.setObjectName("helpMinimize")
        self.minimize_button.setFixedSize(28, 28)
        self.minimize_button.setCursor(Qt.PointingHandCursor)
        self.minimize_button.setToolTip("Minimize (Esc)")
        self.minimize_button.setAccessibleName("Minimize help assistant")
        self.minimize_button.clicked.connect(self.collapse)
        header_layout.addWidget(self.minimize_button, 0, Qt.AlignTop)
        panel_layout.addWidget(header)

        self.transcript = QTextBrowser()
        self.transcript.setObjectName("helpTranscript")
        self.transcript.setOpenLinks(False)
        self.transcript.setReadOnly(True)
        # Scroll up and down through the whole conversation: an always-visible
        # bar, mouse wheel / touchpad, and the keyboard (PgUp / PgDn).
        self.transcript.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.transcript.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.transcript.setLineWrapMode(QTextBrowser.WidgetWidth)
        self.transcript.verticalScrollBar().setSingleStep(20)
        self.transcript.setFocusPolicy(Qt.StrongFocus)
        self.transcript.document().setDocumentMargin(10)
        panel_layout.addWidget(self.transcript, 1)

        self._suggestion_box = QVBoxLayout()
        self._suggestion_box.setContentsMargins(12, 0, 12, 0)
        self._suggestion_box.setSpacing(4)
        panel_layout.addLayout(self._suggestion_box)
        self.suggestion_buttons: list[QPushButton] = []

        input_row = QHBoxLayout()
        input_row.setContentsMargins(12, 0, 12, 0)
        self.input = QLineEdit()
        self.input.setObjectName("helpInput")
        self.input.setPlaceholderText("Ask a question...")
        self.input.returnPressed.connect(lambda: self.ask())
        self.input.textChanged.connect(lambda t: self.send_button.setEnabled(bool(t.strip())))
        input_row.addWidget(self.input, 1)
        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("helpSend")
        self.send_button.setEnabled(False)
        self.send_button.setCursor(Qt.PointingHandCursor)
        self.send_button.clicked.connect(lambda: self.ask())
        input_row.addWidget(self.send_button)
        panel_layout.addLayout(input_row)

        layout.addWidget(self.panel)
        self.panel.hide()

        host.installEventFilter(self)
        self._reposition()
        self.show()  # also when the host window is already on screen

    # ------------------------------------------------------------ open / close

    @property
    def is_expanded(self) -> bool:
        return not self.panel.isHidden()

    def expand(self) -> None:
        if not self._started:
            self._started = True
            self._show_reply(self.assistant.greeting())
        self.bubble_button.hide()
        self.panel.show()
        self._reposition()
        self.input.setFocus()

    def collapse(self) -> None:
        self.panel.hide()
        self.bubble_button.show()
        self._reposition()

    def toggle(self) -> None:
        self.collapse() if self.is_expanded else self.expand()

    # ------------------------------------------------------------ chat

    def ask(self, question: str | None = None) -> Reply | None:
        """Ask a question (typed in the box when none is given) and show the answer."""
        text = (question if question is not None else self.input.text()).strip()
        if not text:
            return None
        if not self.is_expanded:
            self.expand()
        self.input.clear()
        start = self._end_position()
        self._add_message(text, from_user=True)
        try:
            context = self._context()
        except Exception:  # the help must never break the app
            context = None
        reply = self.assistant.answer(text, context)
        self._show_reply(reply, start)
        return reply

    def _show_reply(self, reply: Reply, start: int | None = None) -> None:
        if start is None:
            start = self._end_position()
        self._add_message(reply.text, from_user=False)
        self._set_suggestions(reply.suggestions)
        # After the text is laid out (the scroll range updates a moment later).
        QTimer.singleShot(0, lambda: self._scroll_to(start))

    def _end_position(self) -> int:
        cursor = QTextCursor(self.transcript.document())
        cursor.movePosition(QTextCursor.End)
        return cursor.position()

    def _scroll_to(self, position: int) -> None:
        """Show the latest question and its answer from the top (long answers read from the start)."""
        cursor = QTextCursor(self.transcript.document())
        cursor.setPosition(min(position + 1, self._end_position()))
        bar = self.transcript.verticalScrollBar()
        bar.setValue(bar.value() + self.transcript.cursorRect(cursor).top() - 6)

    def _add_message(self, text: str, from_user: bool) -> None:
        body = _to_html(text)
        if from_user:
            block = (f'<table width="100%" cellspacing="0" cellpadding="0"><tr><td width="22%"></td>'
                     f'<td bgcolor="{TEAL}" style="color:white; padding:7px 10px;">{body}</td></tr></table>')
        else:
            block = (f'<table width="100%" cellspacing="0" cellpadding="0"><tr>'
                     f'<td bgcolor="{TINT}" style="color:#222222; padding:7px 10px;">{body}</td>'
                     f'<td width="8%"></td></tr></table>')
        self.transcript.append(block)

    def _set_suggestions(self, suggestions) -> None:
        for button in self.suggestion_buttons:
            self._suggestion_box.removeWidget(button)
            button.hide()
            button.setParent(None)
            button.deleteLater()
        self.suggestion_buttons = []
        for text in list(suggestions)[:3]:
            button = QPushButton(text)
            button.setObjectName("helpSuggestion")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda _=False, q=text: self.ask(q))
            self._suggestion_box.addWidget(button)
            self.suggestion_buttons.append(button)

    def keyPressEvent(self, event) -> None:  # noqa: N802 (Qt name)
        """Esc anywhere in the panel minimizes it."""
        if event.key() == Qt.Key_Escape and self.is_expanded:
            self.collapse()
            event.accept()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------ placement

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt name)
        if obj is self._host and event.type() in (QEvent.Resize, QEvent.Show, QEvent.LayoutRequest):
            self._reposition()
        return False

    def _reposition(self) -> None:
        """Keep it in the host's bottom-right corner, on top of everything."""
        size = self.panel.size() if self.is_expanded else self.bubble_button.size()
        w, h = size.width(), size.height()
        x = max(0, self._host.width() - w - MARGIN_RIGHT)
        y = max(0, self._host.height() - h - MARGIN_BOTTOM)
        self.setGeometry(x, y, w, h)
        self.raise_()


def _shadow() -> QGraphicsDropShadowEffect:
    effect = QGraphicsDropShadowEffect()
    effect.setBlurRadius(18)
    effect.setOffset(0, 3)
    effect.setColor(QColor(0, 0, 0, 70))
    return effect


def _to_html(text: str) -> str:
    """The answers' light markup: **bold** and "- " list lines."""
    lines = []
    for line in html.escape(text).split("\n"):
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        if line.startswith("- "):
            line = "&nbsp;&nbsp;•&nbsp;" + line[2:]
        lines.append(line)
    return "<br>".join(lines)
