"""Help topics the assistant can answer, written from the project docs
(README.md, COMMANDS.md, docs/MATLAB_IMPORT.md).

Each topic has the question it answers (also offered as a suggestion),
keywords that point to it, the answer, and related topics to suggest next.
Answers use ``**bold**`` and lines starting with ``- `` for lists.

To add a topic: append a Topic. tests/test_help_assistant.py checks that
every topic is reachable from its own question and that related ids exist.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Topic:
    id: str
    question: str
    keywords: tuple[str, ...]
    answer: str
    related: tuple[str, ...] = field(default_factory=tuple)


TOPICS: tuple[Topic, ...] = (
    Topic(
        "overview", "What can this app do?",
        ("what can", "overview", "getting started", "get started", "begin", "about", "what is this", "app do"),
        "This app lets you build, check and run stimulation programs for the COSMIIC WSS without writing code.\n"
        "- **Create** a program with blocks (New Program) or a time-step table (Advanced Mode)\n"
        "- **Import** MATLAB .mat, .txt or .csv files\n"
        "- **Check** every value against the safe limits\n"
        "- **Run** it, watch it live, and **STOP** at any time",
        ("new-program", "import", "run"),
    ),
    Topic(
        "import", "How do I import a MATLAB file?",
        ("import", "matlab", "mat", "csv", "txt", "load file", "open file", "load"),
        "Click **Import Program / MATLAB File** on the Main Menu and pick a .json, .mat, .csv or .txt file.\n"
        "The program opens in the **Opened Program** panel and is checked right away. If anything is wrong, "
        "nothing is loaded and you'll see why.",
        ("formats", "units", "import-errors"),
    ),
    Topic(
        "formats", "Which file layouts can I import?",
        ("layout", "format", "matrix", "stim", "variables", "pw1", "a1", "freq1", "columns", "rows", "structure"),
        "Three layouts work in .mat files (and the last one in .txt and .csv too):\n"
        "- **Stim matrix:** one matrix, (total time / time step + 1) rows x (channels x parameters) columns\n"
        "- **Separate variables:** time_s, amplitude_ma, pulse_width_us, frequency_hz\n"
        "- **One variable per channel:** t, pw1, a1, freq1, pw2, a2, freq2, ...\n"
        "Full details are in docs/MATLAB_IMPORT.md.",
        ("units", "import", "time-step"),
    ),
    Topic(
        "units", "What units do files use?",
        ("units", "unit", "seconds", "amps", "microseconds", "milliamps", "si", "us", "ma"),
        "Inside the app: pulse width in **µs**, amplitude in **mA**, frequency in **Hz**.\n"
        "Files with t, pw1, a1, freq1 are read in **seconds and amps** by default. Add units = 'us_mA' to the "
        "file (or name a variable pw1_us, a1_ma) if yours are in µs and mA. Values that look like a unit mix-up "
        "are refused instead of converted.",
        ("formats", "import"),
    ),
    Topic(
        "recent", "How do I open a recent program?",
        ("recent", "open selected", "previous", "last program", "history list", "reopen"),
        "Pick it in **Recent Stimulation Programs**, then click **Open Selected**. Its details show in the "
        "Description box when you select it.",
        ("import", "edit-values"),
    ),
    Topic(
        "new-program", "How do I create a new program?",
        ("new program", "create", "build", "make", "new", "from scratch", "start a program"),
        "Click **New Program**. Fill in the name, total time, number of active channels and time step, then "
        "drag blocks onto each channel tab (pulse width, amplitude, frequency, or **Starter** for all three). "
        "**Save Program...** turns on once everything passes the checks.",
        ("blocks", "ramp", "advanced"),
    ),
    Topic(
        "blocks", "How do the blocks work?",
        ("block", "blocks", "drag", "drop", "palette", "starter", "tab", "tabs", "scratch"),
        "In New Program, drag a block from the left onto a channel (or just click it).\n"
        "- **Starter** adds pulse width, amplitude and frequency at once\n"
        "- Type a number into a block to set it; the **x** removes it\n"
        "- **+** adds a channel tab; right-click a tab to duplicate it\n"
        "With a total time set, pulse width and amplitude blocks can **ramp to** an end value.",
        ("ramp", "new-program", "add-channel"),
    ),
    Topic(
        "ramp", "How do I make a ramp?",
        ("ramp", "ramp to", "ramping", "increase", "gradually", "slowly", "smooth", "ramp up", "ramp down"),
        "In **New Program**, set a **Total time**, then tick **ramp to** on a pulse width or amplitude block "
        "and enter the end value. The value changes evenly from start to end over the program.\n"
        "For any shape (up, hold, down), use **Advanced Mode** and set the values at every time step, or "
        "import a MATLAB file.",
        ("advanced", "time-step", "frequency"),
    ),
    Topic(
        "advanced", "What is Advanced Mode?",
        ("advanced", "advanced mode", "table", "expert", "every time step", "time step table", "spreadsheet"),
        "Advanced Mode (top left of the Main Menu) edits a program as a table: one row per time step, with "
        "pulse width and amplitude for every channel. Use **Add Time Step**, **Duplicate Time Step** and "
        "**Add Channel**. It's for exact control; Beginner Mode's blocks are quicker for simple programs.",
        ("mode-choice", "ramp", "save"),
    ),
    Topic(
        "mode-choice", "Should I use Beginner or Advanced Mode?",
        ("beginner", "which mode", "switch mode", "beginner mode", "mode"),
        "Start with **Beginner Mode**: open a file or build one with blocks. Switch to **Advanced Mode** when "
        "you need different values at specific time steps. Both check the same safe limits.",
        ("advanced", "new-program"),
    ),
    Topic(
        "edit-values", "How do I change a value in an open program?",
        ("change", "edit", "modify", "adjust", "set", "value", "values", "amplitude", "pulse width", "lower", "raise"),
        "In the **Opened Program** table, click a value, type the new one and press **Enter**. It's checked "
        "right away, and saved values must pass the safe limits. To set different values at each time "
        "step, use **Advanced Mode**.\n"
        "Imported files keep changes in the app until you click **Save as JSON...**.",
        ("save", "advanced", "validation"),
    ),
    Topic(
        "add-channel", "How do I add or remove a channel?",
        ("add channel", "remove channel", "delete channel", "more channels", "another channel", "duplicate channel"),
        "- **New Program:** change **Active channels**, click **+**, or right-click a tab to duplicate it; "
        "the tab's **x** removes it\n"
        "- **Advanced Mode:** **Add Channel** / **Remove Channel**\n"
        "A program can only run if the connected WSS has every channel it uses.",
        ("channels", "blocks"),
    ),
    Topic(
        "time-step", "What is the time step?",
        ("time step", "step", "total time", "timing", "real time", "ms per step", "rows"),
        "The time step is how often values are sent to the WSS (e.g. every 20 ms). A program with a total "
        "time has total time / time step + 1 steps. The time step has a minimum in the safe-limits file so "
        "it can't be set faster than the system can keep up with.",
        ("ramp", "formats", "limits"),
    ),
    Topic(
        "frequency", "Can frequency change over time?",
        ("frequency", "hz", "freq", "rate"),
        "Yes. Pulse width, amplitude and frequency can all change from one time step to the next. Imported "
        "files can give frequency per step (freq1, ...), and it's checked and sent step by step.",
        ("formats", "ramp"),
    ),
    Topic(
        "save", "How do I save a program?",
        ("save", "json", "save as", "keep changes", "store"),
        "- **New Program:** **Save Program...** (on once it passes the checks), then **Save** keeps "
        "writing to the same file\n"
        "- **Opened program:** edits to a .json save as you go; for an imported file use **Save as JSON...**\n"
        "- **Advanced Mode:** **Save Program...** or **Save a copy...**\n"
        "Unsafe programs can't be saved.",
        ("export", "validation"),
    ),
    Topic(
        "export", "How do I export to MATLAB?",
        ("export", "export mat", "to matlab", "send to matlab"),
        "Click **Export .mat...** in New Program or Advanced Mode. It writes the program as a stim matrix "
        "that MATLAB can load and that this app can import again.",
        ("formats", "save"),
    ),
    Topic(
        "validation", "What does validation check?",
        ("validation", "validate", "check", "checks", "checked", "passed", "safe", "safety"),
        "Every pulse width, amplitude, frequency and time step is checked against the safe limits, at every "
        "time step, when a program is opened, edited, saved and run. A program that fails can't be saved or "
        "run, and each problem is listed in words.",
        ("limits", "fix-failed", "run"),
    ),
    Topic(
        "limits", "Where do the safe limits come from?",
        ("limits", "limit", "ranges", "ranges json", "safe range", "maximum", "minimum", "max", "min", "allowed"),
        "All limits are in one file, **validation/ranges.json** (pulse width, amplitude, frequency, time "
        "step). The whole app reads it, and it won't start if the file is missing or damaged. "
        "COMMANDS.md section 7 shows how to check it.",
        ("validation", "fix-failed"),
    ),
    Topic(
        "fix-failed", "How do I fix a failed validation?",
        ("fix", "failed", "fail", "error", "errors", "problem", "problems", "above the limit", "below the limit", "red", "invalid"),
        "Read the list under **Validation: Failed**: each line says the channel, the value and the limit, "
        "e.g. \"Channel 2 amplitude 40 mA is above the 3 mA limit.\" Change those values (click them in the "
        "table, or fix the file and import it again). Ask me **what's wrong** to see the open program's list.",
        ("edit-values", "limits"),
    ),
    Topic(
        "import-errors", "Why won't my file import?",
        ("won't import", "wont import", "wont", "not importing", "can't import", "cant import", "could not import", "not loaded",
         "won't open", "wont open", "can't open", "cant open", "v7.3", "7.3"),
        "The message says exactly what's wrong. Common causes:\n"
        "- A .mat saved as v7.3: save with save(file, ..., '-v7')\n"
        "- A channel missing pw, a or freq\n"
        "- Columns with different lengths, empty values, or '...' instead of numbers\n"
        "- Values that look like a unit mix-up (see units)",
        ("formats", "units"),
    ),
    Topic(
        "connect", "How do I connect to the WSS?",
        ("connect", "connecting", "port", "com port", "plug", "plug in", "pair", "link"),
        "Click **Connect** in the status bar at the bottom. It says **WSS: Connected** when it works, along "
        "with how many channels the WSS has. **Disconnect** always stops stimulation first.",
        ("simulated", "status-bar", "lost-connection"),
    ),
    Topic(
        "simulated", "What does SIMULATED mean?",
        ("simulated", "fake", "simulation", "hardware", "real wss", "fake mode", "fake wss"),
        "**SIMULATED (fake mode)** means the app is talking to a pretend WSS that logs every command. "
        "Nothing reaches a person, so it's safe for learning and demos. Start it with "
        "python run_menu.py --fake.",
        ("connect", "start-app"),
    ),
    Topic(
        "channels", "Why does it say a channel isn't available?",
        ("not available", "isn't available", "isnt available", "not on this wss", "device channels", "mismatch", "channels on wss"),
        "The program uses a channel number the connected WSS doesn't have. The status bar shows both, e.g. "
        "\"Channels: 2 on WSS · program uses 4 · not on this WSS: 3, 4\". Use a WSS with more channels, or "
        "change the program's channel numbers.",
        ("add-channel", "status-bar"),
    ),
    Topic(
        "run", "How do I run a program?",
        ("run", "execute", "run execute", "start stimulation", "stimulate"),
        "Open a program that passed validation, then click **Run / Execute...**. On the Execution screen, "
        "click **Connect** if needed, then **Run**. You'll see each channel's values, the progress and a live "
        "log. Ask me **why can't I run?** if the button is off.",
        ("stop", "resume", "log"),
    ),
    Topic(
        "stop", "How do I stop stimulation?",
        ("stop", "emergency", "halt", "stop stimulation", "turn off", "abort", "kill"),
        "Press the big red **STOP STIMULATION** button on the Execution screen. It always works and turns "
        "output off immediately. Closing the screen or disconnecting also stops stimulation.",
        ("resume", "lost-connection"),
    ),
    Topic(
        "resume", "What does Resume do?",
        ("resume", "continue", "restart", "pause", "start over", "pick up"),
        "After a STOP part way through, you get two buttons:\n"
        "- **Resume from X s:** ramps the amplitude back up from 0 over 1 second, then continues\n"
        "- **Restart from 0 s:** starts over\n"
        "Resume isn't offered after a lost connection or an error.",
        ("stop", "run"),
    ),
    Topic(
        "lost-connection", "What happens if the WSS disconnects?",
        ("disconnect", "disconnects", "disconnected", "lost", "unplugged", "cable", "connection lost", "drop"),
        "Stimulation stops automatically, the run ends in the **Error** state, and the status bar says "
        "**WSS: Connection lost** with the reason. Reconnect, then start the program again.",
        ("connect", "stop"),
    ),
    Topic(
        "status-bar", "What does the status bar show?",
        ("status bar", "bottom bar", "status", "bottom"),
        "The bar at the bottom always shows whether the WSS is connected, how many channels it has, which "
        "channels the open program uses, and SIMULATED when you're not on real hardware.",
        ("connect", "channels"),
    ),
    Topic(
        "log", "Where is the command log?",
        ("log", "logs", "history", "commands sent", "record", "output log"),
        "The Execution screen shows every command live in **Live output log**. Each session is also saved "
        "to the logs folder as commands_<date>_<time>.log.",
        ("run",),
    ),
    Topic(
        "samples", "Are there example programs?",
        ("example", "examples", "sample", "samples", "demo", "try"),
        "Yes, in the samples folder:\n"
        "- valid_4_channel.json passes\n"
        "- unsafe_amplitude.json fails on purpose\n"
        "- samples/matlab has .mat, .txt and .csv examples, plus MATLAB scripts that make them",
        ("import", "formats"),
    ),
    Topic(
        "start-app", "How do I start the app?",
        ("start the app", "launch", "run_menu", "command", "terminal", "open the app", "start app"),
        "From the project folder: python run_menu.py --fake (simulated WSS). Add a file path to open it "
        "straight away. COMMANDS.md lists every command.",
        ("simulated", "samples"),
    ),
    Topic(
        "test-pulse", "What is the Test Pulse Window?",
        ("test pulse", "pulse window", "run_gui", "single pulse"),
        "A small lab tool (python run_gui.py) that sends one safe test pulse on channel 1 to check the WSS "
        "connection. Programs are run from the Main Menu instead.",
        ("connect", "run"),
    ),
    Topic(
        "assistant", "What can you help with?",
        ("help", "what can you", "who are you", "assistant", "chatbot", "you do"),
        "I can explain how to use the app: importing and building programs, ramps, validation, connecting, "
        "running and stopping. I can also look at the app right now: ask **why can't I run?**, "
        "**what's open?**, **what's wrong?** or **am I connected?**. I only explain; I never change a "
        "program or touch the WSS.",
        ("overview", "import", "run"),
    ),
)

#: Questions offered when the panel first opens.
STARTER_SUGGESTIONS = (
    "How do I import a MATLAB file?",
    "How do I make a ramp?",
    "Why can't I run?",
)
