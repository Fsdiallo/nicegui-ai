"""Theme application regression: both roots must be stamped on a flip.

The light palette is scoped to ``html[data-ds-dark-theme="false"]`` (set by
the first-paint script). ``apply_theme_mode`` previously stamped only
``<body>``, so after flipping to dark the stale html attribute kept winning
the custom-property cascade and every surface stayed light. Both branches
(system + explicit) must stamp ``documentElement`` and ``body``.
"""

from __future__ import annotations

import inspect

from nicegui import ui

from nicegui_ai.mth.app import MthApp
from nicegui_ai.mth.state import MthAppState, MthSession
from nicegui_ai.mth.theme import apply_theme_mode


def test_apply_theme_mode_stamps_html_and_body() -> None:
    src = inspect.getsource(apply_theme_mode)
    assert src.count("document.documentElement.setAttribute('data-ds-dark-theme'") == 2
    assert src.count("document.body.setAttribute('data-ds-dark-theme'") == 2


def test_toggle_theme_routes_to_host_callback() -> None:
    seen: list[str] = []
    state = MthAppState(sessions=[MthSession(id="s1", title="Main")])
    with ui.column():
        app = MthApp(state=state, on_theme_change=seen.append)
        app.toggle_theme()
    assert seen == ["light"]
