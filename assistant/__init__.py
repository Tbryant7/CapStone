"""In-app help assistant (Sprint 4): answers questions about using the app.

It works offline: answers come from a built-in list of topics written from
the project's docs (``knowledge.py``), plus live answers about the app's
current state ("why can't I run?", "what's open?", "am I connected?").

Everything goes through one call, so a smarter model (e.g. an AI chatbot)
can replace the matching later without changing the screens::

    reply = HelpAssistant().answer("how do I import a MATLAB file?", context)
    reply.text          # the answer
    reply.suggestions   # follow-up questions to offer

The assistant only explains. It never changes a program or touches the WSS.
"""

from .engine import AppContext, HelpAssistant, Reply

__all__ = ["AppContext", "HelpAssistant", "Reply"]
