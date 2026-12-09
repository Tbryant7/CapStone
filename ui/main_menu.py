
"""Screen 1: COSMIIC Main Menu (SDS Figure 4.2)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from assistant import AppContext
from channels import channel_mismatch_message, program_channel_numbers, unavailable_channels
from comms import CommunicationAdapter
from files import ProgramFileError, ProgramFileManager
from editor.advanced_editor import AdvancedEditor
from ui.help_bubble import RESERVED_WIDTH, HelpBubble
from ui.program_panel import ProgramPanel
from ui.wss_status_bar import WssStatusBar

RECENT_PROGRAMS_FILE = (
    Path(__file__).resolve().parent.parent / "config" / "recent_programs.json"
)

STYLE_FILE = Path(__file__).resolve().parent / "main_menu.qss"

SAMPLES_FOLDER = Path(__file__).resolve().parent.parent / "samples"


class MainMenuWindow(QMainWindow):
    """Screen 1 main menu based on SDS Figure 4.2."""

    def __init__(
        self,
        file_manager: ProgramFileManager | None = None,
        adapter: CommunicationAdapter | None = None,
    ) -> None:
        super().__init__()
        self.adapter = adapter
        self._advanced_mode = False
        self._advanced_loaded = False

        self.setWindowTitle("COSMIIC - Main Menu")
        # Small enough for a laptop screen with Windows display scaling; when
        # the window is shorter than the menu, the menu scrolls (see _build).
        self.setMinimumSize(900, 600)
        self.resize(980, 900)

        self._recent_programs = []
        self.file_manager = file_manager or ProgramFileManager()

        self._build()
        self._load_recent_programs()
        self._fit_to_screen()

    def _build(self) -> None:
        root = QWidget(self)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Main header
        title = QLabel("COSMIIC Stimulation Software")
        title.setObjectName("mainHeader")
        title.setAlignment(Qt.AlignCenter)
        title.setFixedHeight(55)
        layout.addWidget(title)

        # Main content
        body = QWidget()
        body.setObjectName("mainMenuBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(15, 10, 15, 10)
        body_layout.setSpacing(10)

        # Beginner / Advanced mode
        mode_layout = QHBoxLayout()

        self.beginner_button = QPushButton("Beginner Mode")
        self.advanced_button = QPushButton("Advanced Mode")

        for button in (self.beginner_button, self.advanced_button):
            button.setCheckable(True)
            button.setFixedWidth(145)
            button.setFixedHeight(32)

        self.beginner_button.setChecked(True)

        self.beginner_button.clicked.connect(
            lambda: self._select_mode("Beginner")
        )
        self.advanced_button.clicked.connect(
            lambda: self._select_mode("Advanced")
        )

        mode_layout.addWidget(self.beginner_button)
        mode_layout.addWidget(self.advanced_button)
        mode_layout.addStretch()
        body_layout.addLayout(mode_layout)

        # Recent Programs and right panel
        content_layout = QHBoxLayout()
        content_layout.setSpacing(10)

        recent_group = QGroupBox("Recent Stimulation Programs")
        recent_layout = QVBoxLayout(recent_group)

        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentProgramsList")
        # Scroll smoothly by pixels, not a whole (tall) item at a time.
        # Per-item scrolling misbehaves with Windows touchpads / precision
        # mice, and the list could get stuck when scrolling back up.
        self.recent_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.recent_list.verticalScrollBar().setSingleStep(16)
        self.recent_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        recent_layout.addWidget(self.recent_list)

        self.recent_list.currentRowChanged.connect(
            self._show_program_details
        )

        content_layout.addWidget(recent_group, 3)

        # Description panel
        right_panel = QVBoxLayout()
        right_panel.setSpacing(15)

        description_group = QGroupBox("Description")
        self._description_group = description_group
        description_group.setFixedHeight(160)

        description_layout = QVBoxLayout(description_group)

        self.description_label = QLabel(
            "Select a recent program to view its details."
        )
        self.description_label.setWordWrap(True)
        self.description_label.setAlignment(Qt.AlignTop)

        description_layout.addWidget(self.description_label)
        right_panel.addWidget(description_group)

        # Four Main Menu buttons
        button_layout = QGridLayout()
        button_layout.setSpacing(10)

        self.new_button = QPushButton("New Program")
        self.import_button = QPushButton("Import Program / MATLAB File")
        self.open_button = QPushButton("Open Selected")
        self.help_button = QPushButton("Documentation / Help")

        # Names used by the QSS stylesheet
        self.new_button.setObjectName("newProgramButton")
        self.import_button.setObjectName("importProgramButton")
        self.open_button.setObjectName("openSelectedButton")
        self.help_button.setObjectName("helpButton")

        for button in (
            self.new_button,
            self.import_button,
            self.open_button,
            self.help_button,
        ):
            button.setFixedHeight(38)

        button_layout.addWidget(self.new_button, 0, 0)
        button_layout.addWidget(self.import_button, 0, 1)
        button_layout.addWidget(self.open_button, 1, 0)
        button_layout.addWidget(self.help_button, 1, 1)

        right_panel.addLayout(button_layout)
        right_panel.addStretch()

        content_layout.addLayout(right_panel, 2)
        self._body_layout = body_layout
        self._menu_widget = QWidget()
        self._menu_widget.setLayout(content_layout)
        body_layout.addWidget(self._menu_widget, 1)

        # The opened program: values can be edited and save to the file live
        self.program_panel = ProgramPanel(self.file_manager.engine.ranges, self.file_manager)
        self.program_panel.program_edited.connect(self._update_run_button)
        self.program_panel.program_saved_as.connect(self._remember_program)
        body_layout.addWidget(self.program_panel, 2)
        self.advanced_editor = AdvancedEditor(self.file_manager)
        self.advanced_editor.hide()
        self.advanced_editor.changed.connect(lambda: self._update_run_button())
        self.advanced_editor.program_saved.connect(self._remember_program)
        body_layout.addWidget(self.advanced_editor, 2)
        self.new_program_window = None

        # Open the Execution / Status screen (SDS Screen 4) for this program.
        run_bar = QWidget()
        run_bar.setObjectName("runBar")
        run_row = QHBoxLayout(run_bar)
        run_row.setContentsMargins(15, 6, 15, 10)
        self.run_hint = QLabel("Open a program to run it.")
        self.run_hint.setObjectName("runHint")
        self.run_hint.setWordWrap(True)
        run_row.addWidget(self.run_hint, 1)
        self.run_button = QPushButton("Run / Execute...")
        self.run_button.setObjectName("runProgramButton")
        self.run_button.setEnabled(False)
        self.run_button.clicked.connect(self.open_execution_screen)
        run_row.addWidget(self.run_button)
        # Room for the help bubble, which floats in the bottom-right corner.
        run_row.addSpacing(RESERVED_WIDTH - 15)
        # The Run row stays pinned below the scrolling menu (added after it).
        self.execution_window = None

        # The menu scrolls when the window is too short for it, instead of
        # squeezing the panels until their text overlaps (e.g. on a laptop
        # with Windows display scaling).
        self._body_scroll = QScrollArea()
        self._body_scroll.setObjectName("mainMenuScroll")
        self._body_scroll.setWidgetResizable(True)
        self._body_scroll.setFrameShape(QFrame.NoFrame)
        self._body_scroll.setWidget(body)
        layout.addWidget(self._body_scroll, 1)
        layout.addWidget(run_bar)

        # WSS status bar (SDS Screen 1: "a persistent status bar confirms
        # the WSS connection and channel count"). Without an adapter the
        # window still opens, and the bar says no WSS connection is set up.
        if self.adapter is not None:
            self.wss_status_bar = WssStatusBar(self.adapter, show_connect_button=True)
            self.setStatusBar(self.wss_status_bar)
            self.wss_status_bar._bridge.changed.connect(lambda _status: self._update_run_button())
        else:
            self.wss_status_bar = None
            self.statusBar().showMessage("WSS: no connection set up (start with run_menu.py)")

        self._main_menu_page = root
        self._pages = QStackedWidget()
        self._pages.addWidget(self._main_menu_page)
        self.setCentralWidget(self._pages)

        # Help assistant: a "?" bubble in the corner that opens a chat panel.
        self.help_bubble = HelpBubble(self._pages, context_provider=self.help_context)
        QShortcut(QKeySequence(Qt.Key_F1), self, self.help_bubble.toggle)

        # Load all styling from the separate QSS file
        if STYLE_FILE.exists():
            with STYLE_FILE.open("r", encoding="utf-8") as file:
                self.setStyleSheet(file.read())
        else:
            QMessageBox.warning(
                self,
                "Stylesheet Missing",
                "Could not find ui/main_menu.qss.",
            )

        # Connect the four buttons
        self.new_button.clicked.connect(self.open_new_program_screen)
        self.help_button.clicked.connect(self.open_help)
        self.import_button.clicked.connect(self._choose_program_file)
        self.open_button.clicked.connect(self._open_selected_program)

    def _select_mode(self, mode: str) -> None:
        """Keep the shared menu and switch only the program editor."""
        advanced = mode == "Advanced"
        if advanced and not self._advanced_loaded:
            opened = self.program_panel.opened
            if opened is not None and not self.advanced_editor.load_program(opened):
                self.advanced_button.setChecked(False)
                self.beginner_button.setChecked(True)
                return
            self._advanced_loaded = True
        self._advanced_mode = advanced
        self.beginner_button.setChecked(not advanced)
        self.advanced_button.setChecked(advanced)
        self.program_panel.setVisible(not advanced)
        self.advanced_editor.setVisible(advanced)
        self._description_group.setFixedHeight(120 if advanced else 160)
        self._menu_widget.setMaximumHeight(260 if advanced else 16777215)
        self._body_layout.setStretchFactor(self.advanced_editor, 3 if advanced else 2)
        self.setWindowTitle("COSMIIC - Advanced Mode" if advanced else "COSMIIC - Main Menu")
        self._update_run_button()

    def _fit_to_screen(self) -> None:
        """Open no bigger than the screen's free area (taskbar excluded)."""
        screen = self.screen()
        if screen is None:
            return
        free = screen.availableGeometry()
        frame = 40  # title bar and borders
        self.resize(min(self.width(), free.width()), min(self.height(), max(free.height() - frame, 600)))

    def open_help(self) -> None:
        """Documentation / Help: open the help assistant."""
        self.help_bubble.expand()

    def help_context(self) -> AppContext:
        """What the help assistant needs to know about the app right now."""
        context = AppContext(mode="Advanced" if self._advanced_mode else "Beginner")
        opened = None
        if self._advanced_mode:
            if self.advanced_editor.has_program:
                program = self.advanced_editor.program()
                validation = self.file_manager.engine.validate(program)
                opened = (program, validation, self.advanced_editor.path)
        elif self.program_panel.opened is not None:
            current = self.program_panel.opened
            opened = (current.program, current.validation, current.path)
        if opened is not None:
            program, validation, path = opened
            context.program_name = program.name or (Path(path).stem if path else "Untitled program")
            context.file_name = Path(path).name if path else None
            context.channels = program_channel_numbers(program)
            context.validation_passed = validation.is_valid
            context.problems = list(validation.failed_parameters)
            series = max((c.time_series for c in program.channels), key=len, default=[])
            if len(series) > 1:
                context.time_series_points = len(series)
                context.duration_s = series[-1].time_s
                context.time_step_ms = program.time_step_ms
        context.can_run = self.run_button.isEnabled()
        context.run_reason = "" if context.can_run else self.run_hint.text()
        if self.adapter is not None:
            context.connected = self.adapter.is_connected
            context.simulated = self.adapter.mode != "hardware"
            context.device_channels = self.adapter.channel_count() if context.connected else None
            if self.wss_status_bar is not None:
                context.connection_text = self.wss_status_bar.state_label.text()
        return context

    def _load_recent_programs(self) -> None:
        """Read saved recent programs and display them."""
        self.recent_list.clear()
        self._recent_programs = []

        if not RECENT_PROGRAMS_FILE.exists():
            return

        try:
            with RECENT_PROGRAMS_FILE.open(
                "r", encoding="utf-8"
            ) as file:
                settings = json.load(file)

            programs = settings.get("recent_programs", [])

            if not isinstance(programs, list):
                raise ValueError("Recent programs must be a list")

            self._recent_programs = [
                program
                for program in programs
                if isinstance(program, dict)
            ]

            for program in self._recent_programs:
                name = program.get("name", "Unknown Program")
                description = program.get(
                    "description", "No description"
                )
                last_run = program.get(
                    "last_run", "Not available"
                )

                self.recent_list.addItem(
                    f"{name}\n{description}\nLast run: {last_run}"
                )

        except (OSError, ValueError, TypeError):
            self._recent_programs = []
            self.recent_list.clear()

    def _show_program_details(self, row: int) -> None:
        """Show details when a recent program is selected."""
        if row < 0 or row >= len(self._recent_programs):
            self.description_label.setText(
                "Select a recent program to view its details."
            )
            return

        program = self._recent_programs[row]

        self.description_label.setText(
            f"Program: {program.get('name', 'Unknown')}\n\n"
            f"Description: {program.get('description', 'No description available.')}\n\n"
            f"Last Run: {program.get('last_run', 'Not available')}"
        )

    def _save_recent_program(
        self,
        name: str,
        description: str,
        last_run: str,
        file_path: str = "",
    ) -> None:
        """Save a recently opened program to the settings file."""
        try:
            programs = []

            if RECENT_PROGRAMS_FILE.exists():
                with RECENT_PROGRAMS_FILE.open(
                    "r", encoding="utf-8"
                ) as file:
                    settings = json.load(file)

                programs = settings.get("recent_programs", [])

                if not isinstance(programs, list):
                    raise ValueError("Recent programs must be a list")

            # Remove any older entry with the same name
            programs = [
                program
                for program in programs
                if isinstance(program, dict)
                and program.get("name") != name
            ]

            # Put the newest program at the top
            programs.insert(
                0,
                {
                    "name": name,
                    "description": description,
                    "last_run": last_run,
                    "file_path": file_path,
                },
            )

            RECENT_PROGRAMS_FILE.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with RECENT_PROGRAMS_FILE.open(
                "w", encoding="utf-8"
            ) as file:
                json.dump(
                    {"recent_programs": programs},
                    file,
                    indent=2,
                )

            self._load_recent_programs()

        except (OSError, ValueError, TypeError):
            QMessageBox.warning(
                self,
                "Save Error",
                "Unable to save the recent programs list.",
            )

    def _choose_program_file(self) -> None:
        """Open a file picker to select a program."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Program / MATLAB File",
            str(SAMPLES_FOLDER) if SAMPLES_FOLDER.is_dir() else "",
            "Program Files (*.json *.mat *.csv *.txt);;JSON Files (*.json);;"
            "MATLAB Files (*.mat);;CSV Files (*.csv);;Text Files (*.txt)",
        )

        if not file_path:
            return

        self.open_program_file(file_path)

    def open_program_file(self, file_path: str | Path) -> bool:
        """Load a program file and show it in the Opened Program panel.

        A damaged or incomplete file shows an error and changes nothing:
        whatever program was shown before stays on screen.
        """
        try:
            opened = self.file_manager.open(file_path)
        except ProgramFileError as ex:
            QMessageBox.warning(self, "Could not open program", str(ex))
            return False

        if self._advanced_mode:
            if not self.advanced_editor.confirm_discard():
                return False
            if not self.advanced_editor.load_program(opened):
                return False
            self._advanced_loaded = True
        else:
            # Keep an Advanced draft intact when browsing Beginner programs.
            if not self.advanced_editor.dirty:
                self._advanced_loaded = False
        self.program_panel.show_program(opened)
        self._update_run_button(opened)
        self._remember_program(opened)
        return True

    def _remember_program(self, opened) -> None:
        """Put an opened (or newly saved) program at the top of the recent list."""
        previous = next(
            (
                program
                for program in self._recent_programs
                if program.get("name") == opened.program.name
            ),
            {},
        )
        self._save_recent_program(
            opened.program.name,
            opened.program.description or "No description",
            previous.get("last_run", "Not run yet"),
            str(Path(opened.path).resolve()),
        )

    def _record_last_run(self, opened, text: str) -> None:
        """Update "Last run" in the recent list when a program runs."""
        if not opened.path:
            return  # never saved, so it isn't in the recent list
        self._save_recent_program(
            opened.program.name,
            opened.program.description or "No description",
            text,
            str(Path(opened.path).resolve()),
        )

    def open_new_program_screen(self) -> None:
        """Show the New Program screen. A saved program opens here, ready to edit."""
        if self._advanced_mode:
            if self.advanced_editor.confirm_discard():
                self.advanced_editor.new_program()
                self._advanced_loaded = True
            return
        from editor.new_program_window import NewProgramWindow

        if self.new_program_window is not None and self.new_program_window.isVisible():
            self.new_program_window.raise_()
            self.new_program_window.activateWindow()
            return
        self.new_program_window = NewProgramWindow(self.file_manager)
        self.new_program_window.program_saved.connect(self.open_program_file)
        self.new_program_window.show()

    def _open_selected_program(self) -> None:
        """Handle opening a selected recent program."""
        row = self.recent_list.currentRow()

        if row < 0 or row >= len(self._recent_programs):
            QMessageBox.information(
                self,
                "No Program Selected",
                "Please select a recent program first.",
            )
            return

        file_path = self._recent_programs[row].get("file_path", "")

        if not file_path:
            QMessageBox.information(
                self,
                "No File",
                "This recent program has no file saved with it. "
                "Use Import Program to open it.",
            )
            return

        self.open_program_file(file_path)

    def _update_run_button(self, opened=None) -> None:
        if self._advanced_mode:
            opened = self.advanced_editor.snapshot()
        else:
            opened = opened or self.program_panel.opened
        if opened is None:
            self.run_button.setEnabled(False)
            if self._advanced_mode and not self.advanced_editor.has_program:
                self.run_hint.setText("Open or create a program to run it.")
            else:
                self.run_hint.setText("Complete validation to open the execution screen.")
            if self.wss_status_bar is not None:
                program = self.advanced_editor.program() if self._advanced_mode else None
                self.wss_status_bar.set_program_channels(program_channel_numbers(program) if program else None)
            return
        if self.wss_status_bar is not None:
            self.wss_status_bar.set_program_channels(program_channel_numbers(opened.program))
        if self.adapter is None:
            self.run_button.setEnabled(False)
            self.run_hint.setText("No WSS connection is set up (start with run_menu.py --fake).")
        elif not opened.validation.is_valid:
            self.run_button.setEnabled(False)
            self.run_hint.setText("This program failed validation, so it can't run.")
        else:
            device = self.adapter.channel_count() if self.adapter.is_connected else None
            missing = unavailable_channels(opened.program, device)
            self.run_button.setEnabled(not missing)
            if missing:
                why = channel_mismatch_message(missing, device)
                self.run_hint.setText(f"Passed validation, but {why[0].lower()}{why[1:]} It can't run on this WSS.")
            else:
                self.run_hint.setText("Passed validation. Open the execution screen to run it.")

    def open_execution_screen(self) -> None:
        """Show the Execution / Status screen for the opened program."""
        opened = self.advanced_editor.snapshot() if self._advanced_mode else self.program_panel.opened
        if opened is None or self.adapter is None:
            return
        if self.execution_window is not None:
            self.execution_window.close()
        from ui.execution_window import ExecutionWindow

        # Run a copy: later edits in the panel must not change a program
        # that was validated and handed to the runner.
        snapshot = type(opened)(copy.deepcopy(opened.program), opened.validation, opened.path)
        self.execution_window = ExecutionWindow(snapshot, self.adapter)
        self.execution_window.run_recorded.connect(
            lambda text, program=snapshot: self._record_last_run(program, text)
        )
        self.execution_window.show()
        self.execution_window.raise_()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt name)
        """Stop the status bar timer and close the WSS link safely."""
        if not self.advanced_editor.confirm_discard():
            event.ignore()
            return
        if self.execution_window is not None:
            self.execution_window.close()
        if self.new_program_window is not None:
            self.new_program_window.close()
        if self.wss_status_bar is not None:
            self.wss_status_bar.stop()
        if self.adapter is not None and self.adapter.is_connected:
            try:
                self.adapter.disconnect()  # always stops stimulation first
            except Exception:
                pass
        super().closeEvent(event)
