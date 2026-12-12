"""Regression: switching to Trajectory/Stats must hide the timeline in the DOM.

``MthTimeline.set_centered_empty_mode`` replaces the timeline root classes on
every header sync. NiceGUI visibility is the ``hidden`` class, so the replace
silently un-hides the timeline after ``set_active_view`` hid it — Trajectory
and Stats rendered *below* the chat messages instead of replacing the pane
(dsh swaps the pane). Same class-clobber pattern guarded for the conversation
body while an inline (plugins/automations) view is shown.
"""

from __future__ import annotations

from nicegui import ui

from nicegui_ai.mth.app import MthApp
from nicegui_ai.mth.state import MthAppState, MthSession


def _rendered_hidden(element: ui.element) -> bool:
    return "hidden" in list(element._classes)  # noqa: SLF001 - rendered state is the point


def test_trajectory_and_stats_views_hide_timeline_root() -> None:
    session = MthSession(id="s1", title="Test")
    state = MthAppState(sessions=[session])
    state.add_turn("hey")
    with ui.column():
        app = MthApp(state=state)

    assert app.timeline.visible is True
    assert not _rendered_hidden(app.timeline)

    app.set_active_view("trajectory")
    assert app.timeline.visible is False
    assert _rendered_hidden(app.timeline)
    assert app.trajectory_view.visible is True
    assert not _rendered_hidden(app.trajectory_view)

    app.set_active_view("stats")
    assert app.timeline.visible is False
    assert _rendered_hidden(app.timeline)
    assert app.stats_view.visible is True
    assert not _rendered_hidden(app.stats_view)

    app.set_active_view("chat")
    assert app.timeline.visible is True
    assert not _rendered_hidden(app.timeline)


def test_inline_view_keeps_conversation_body_hidden_through_sync() -> None:
    session = MthSession(id="s1", title="Test")
    state = MthAppState(sessions=[session])
    state.add_turn("hey")
    with ui.column():
        app = MthApp(state=state)

    app.set_shell_view("plugins", lambda container: ui.label("plugins"))
    assert app.conversation_body.visible is False
    assert _rendered_hidden(app.conversation_body)

    # A later header sync (e.g. a settings/turn update) must not un-hide it.
    app._sync_header_chrome()  # noqa: SLF001
    assert app.conversation_body.visible is False
    assert _rendered_hidden(app.conversation_body)

    app.set_shell_view("conversation")
    assert app.conversation_body.visible is True
    assert not _rendered_hidden(app.conversation_body)
