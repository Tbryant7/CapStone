"""HelpAssistant: picks the best answer for a question.

Order of checks:

1. Small talk (hi, thanks).
2. Questions about the app right now, answered from an ``AppContext``:
   why Run is off, what's open, what's wrong with it, whether the WSS is
   connected.
3. The help topics in ``knowledge.py``, by keyword score.
4. Otherwise: "not sure", with suggestions.

To swap in a smarter model later, replace ``HelpAssistant.answer`` (same
arguments, same ``Reply``); the help bubble doesn't need to change.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .knowledge import STARTER_SUGGESTIONS, TOPICS, Topic

#: A topic needs at least this score to be the answer.
MIN_SCORE = 1.0

#: Words ignored when comparing a question with a topic's own question.
STOPWORDS = frozenset(
    "a an the how do does did i me my you your is are was it its this that to of in on for with can "
    "what which why when where should could would will be".split()
)


@dataclass(frozen=True)
class Reply:
    text: str
    suggestions: tuple[str, ...] = ()
    topic: str = ""  # topic id, "context:<kind>", "smalltalk" or "unknown"


@dataclass
class AppContext:
    """What the app looks like right now (filled in by the Main Menu)."""

    program_name: str | None = None
    file_name: str | None = None
    channels: list[int] = field(default_factory=list)
    validation_passed: bool | None = None
    problems: list[str] = field(default_factory=list)
    time_series_points: int = 0
    duration_s: float | None = None
    time_step_ms: float | None = None
    #: None when no WSS connection is set up at all.
    connected: bool | None = None
    connection_text: str = ""
    simulated: bool = True
    device_channels: int | None = None
    can_run: bool = False
    run_reason: str = ""
    mode: str = "Beginner"


# ---------------------------------------------------------------- text helpers


def normalize(text: str) -> str:
    text = text.lower().replace("’", "'").replace("‘", "'")
    text = re.sub(r"\b(can|won|isn|doesn|don|aren|didn|wasn)'t\b", lambda m: m.group(1) + "t", text)
    text = re.sub(r"[^a-z0-9.' ]+", " ", text)
    text = text.replace("'", "")
    return " " + re.sub(r"\s+", " ", text).strip() + " "


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def _tokens(text: str) -> set[str]:
    return {_stem(w.strip(".")) for w in text.split() if w.strip(".")}


def _has(text: str, *phrases: str) -> bool:
    return any(f" {normalize(p).strip()} " in text for p in phrases)


# ---------------------------------------------------------------- assistant


class HelpAssistant:
    def __init__(self, topics: tuple[Topic, ...] = TOPICS) -> None:
        self.topics = topics
        self._by_id = {t.id: t for t in topics}
        self._keys = [
            (t, [(normalize(k).strip(), _tokens(normalize(k))) for k in t.keywords],
             _tokens(normalize(t.question)) - STOPWORDS)
            for t in topics
        ]

    @property
    def starter_suggestions(self) -> tuple[str, ...]:
        return STARTER_SUGGESTIONS

    def greeting(self) -> Reply:
        return Reply(
            "Hi! I can help you use the app. Ask me a question, or tap one below.",
            STARTER_SUGGESTIONS, "smalltalk",
        )

    def answer(self, question: str, context: AppContext | None = None) -> Reply:
        text = normalize(question)
        if not text.strip():
            return self.greeting()

        small = self._small_talk(text)
        if small:
            return small

        live = self._about_now(text, context)
        if live:
            return live

        topic = self.best_topic(question)
        if topic is None:
            return Reply(
                "I'm not sure about that one. I can help with importing and building programs, ramps, "
                "safety checks, connecting, and running or stopping a program. Try one of these:",
                STARTER_SUGGESTIONS, "unknown",
            )
        return Reply(topic.answer, self._suggest(topic), topic.id)

    def best_topic(self, question: str) -> Topic | None:
        text = normalize(question)
        tokens = _tokens(text)
        best, best_score = None, 0.0
        content = tokens - STOPWORDS
        for topic, keys, question_words in self._keys:
            # Words shared with the topic's own question break ties.
            score = 0.3 * len(content & question_words)
            for phrase, words in keys:
                if " " in phrase:
                    if f" {phrase} " in text:
                        score += 1.0 + 0.5 * phrase.count(" ")
                elif words and words <= tokens:
                    score += 1.0
            if score > best_score:
                best, best_score = topic, score
        return best if best_score >= MIN_SCORE else None

    def _suggest(self, topic: Topic) -> tuple[str, ...]:
        return tuple(self._by_id[r].question for r in topic.related if r in self._by_id)[:3]

    # ------------------------------------------------------------ small talk

    def _small_talk(self, text: str) -> Reply | None:
        words = text.split()
        if words and len(words) <= 3 and words[0] in ("hi", "hello", "hey", "yo", "sup"):
            return self.greeting()
        if _has(text, "thanks", "thank you", "thx", "ty") and len(words) <= 5:
            return Reply("You're welcome! Ask me anything else about the app.", STARTER_SUGGESTIONS, "smalltalk")
        return None

    # ------------------------------------------------------------ live answers

    def _about_now(self, text: str, ctx: AppContext | None) -> Reply | None:
        why_run = (
            _has(text, "cant run", "cannot run", "wont run", "unable to run", "run button", "run is grey",
                 "run is gray", "run greyed", "run grayed", "run disabled", "run is disabled", "cant execute")
            or (_has(text, "why") and _has(text, "run", "execute", "disabled", "greyed", "grayed"))
        )
        if why_run:
            return self._why_not_run(ctx)
        if _has(text, "whats open", "what is open", "what program", "current program", "this program",
                "my program", "opened program", "which program", "program is open"):
            return self._program(ctx)
        if _has(text, "whats wrong", "what is wrong", "why did it fail", "why failed", "why does it fail",
                "what failed", "why is it failing", "list the problems", "show problems"):
            return self._problems(ctx)
        if _has(text, "am i connected", "is it connected", "is the wss connected", "connection status",
                "is wss connected", "are we connected", "connected"):
            if not _has(text, "how"):
                return self._connection(ctx)
        return None

    def _why_not_run(self, ctx: AppContext | None) -> Reply:
        if ctx is None or ctx.program_name is None:
            return Reply(
                "No program is open yet. Open one from **Recent Stimulation Programs**, import a file, or "
                "build one with **New Program**. Run turns on once a program passes the safety checks.",
                ("How do I import a MATLAB file?", "How do I create a new program?"), "context:run",
            )
        if ctx.can_run:
            extra = "" if ctx.connected else " On the Execution screen, click **Connect** first."
            return Reply(
                f"Nothing is blocking it: **{ctx.program_name}** passed the checks. Click "
                f"**Run / Execute...**, then **Run**.{extra}",
                ("How do I stop stimulation?", "What does Resume do?"), "context:run",
            )
        if ctx.validation_passed is False:
            lines = [f"**{ctx.program_name}** didn't pass the safety checks, so Run is off."]
        else:
            lines = [f"**{ctx.program_name}** can't run yet. {ctx.run_reason}".strip()]
        if ctx.validation_passed is False and ctx.problems:
            lines.append("Fix these first:")
            lines += [f"- {p}" for p in ctx.problems[:4]]
            if len(ctx.problems) > 4:
                lines.append(f"- ...and {len(ctx.problems) - 4} more")
            suggestions = ("How do I change a value in an open program?", "Where do the safe limits come from?")
        elif ctx.connected is None:
            lines.append("Start the app with python run_menu.py --fake to get a (simulated) WSS connection.")
            suggestions = ("How do I start the app?",)
        else:
            suggestions = ("Why does it say a channel isn't available?", "How do I connect to the WSS?")
        return Reply("\n".join(lines), suggestions, "context:run")

    def _program(self, ctx: AppContext | None) -> Reply:
        if ctx is None or ctx.program_name is None:
            return Reply("No program is open right now.", ("How do I open a recent program?",
                                                          "How do I import a MATLAB file?"), "context:program")
        channels = ", ".join(str(c) for c in ctx.channels) or "none"
        lines = [f"**{ctx.program_name}**" + (f" ({ctx.file_name})" if ctx.file_name else ""),
                 f"- Channels: {channels}"]
        if ctx.time_series_points:
            lines.append(f"- Changes over time: {ctx.time_series_points} steps, "
                         f"{ctx.duration_s:g} s, every {ctx.time_step_ms:g} ms")
        else:
            lines.append("- Constant values (sent once, held until STOP)")
        if ctx.validation_passed:
            lines.append("- Safety checks: **passed**")
        elif ctx.validation_passed is False:
            lines.append(f"- Safety checks: **failed** ({len(ctx.problems)} problem"
                         f"{'s' if len(ctx.problems) != 1 else ''}). Ask me **what's wrong?**")
        return Reply("\n".join(lines), ("Why can't I run?", "How do I change a value in an open program?"),
                     "context:program")

    def _problems(self, ctx: AppContext | None) -> Reply:
        if ctx is None or ctx.program_name is None:
            return Reply("No program is open, so there's nothing to check yet.",
                         ("How do I import a MATLAB file?",), "context:problems")
        if ctx.validation_passed:
            return Reply(f"Nothing: **{ctx.program_name}** passed every safety check.",
                         ("How do I run a program?",), "context:problems")
        lines = [f"**{ctx.program_name}** failed these checks:"]
        lines += [f"- {p}" for p in ctx.problems[:6]]
        if len(ctx.problems) > 6:
            lines.append(f"- ...and {len(ctx.problems) - 6} more (see the Opened Program panel)")
        return Reply("\n".join(lines), ("How do I change a value in an open program?",
                                        "Where do the safe limits come from?"), "context:problems")

    def _connection(self, ctx: AppContext | None) -> Reply:
        if ctx is None or ctx.connected is None:
            return Reply("No WSS connection is set up. Start the app with python run_menu.py --fake "
                         "(simulated) to get one.", ("How do I start the app?",), "context:connection")
        if ctx.connected:
            count = f" It has {ctx.device_channels} channels." if ctx.device_channels else ""
            sim = " This is the **simulated** WSS, so nothing reaches a person." if ctx.simulated else ""
            return Reply(f"Yes, the WSS is connected.{count}{sim}", ("How do I run a program?",),
                         "context:connection")
        status = f" The status bar says: {ctx.connection_text}." if ctx.connection_text else ""
        return Reply(f"No, the WSS isn't connected.{status} Click **Connect** in the status bar.",
                     ("How do I connect to the WSS?",), "context:connection")
