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


_CAPABILITY_TAB_BUTTONS = (
    "term_btn",
    "jobs_btn",
    "browser_btn",
    "forge_btn",
    "timeline_btn",
    "inspector_btn",
)


def test_inspector_capability_off_tab_buttons_stay_hidden_in_dom() -> None:
    """Capability-off inspector tabs must stay hidden after class replaces."""
    from nicegui_ai.mth.inspector_drawer import MthInspectorDrawer
    from nicegui_ai.mth.state import MthCapabilities

    drawer = MthInspectorDrawer(capabilities=MthCapabilities())
    # Twice: the second pass proves same-value visibility survives the
    # replaces again (no visibility-change event fires to re-add hidden).
    for _ in range(2):
        drawer._update_tab_visibility()  # noqa: SLF001
        for name in _CAPABILITY_TAB_BUTTONS:
            btn = getattr(drawer, name)
            assert btn.visible is False, name
            assert _rendered_hidden(btn), name

    enabled = MthInspectorDrawer(
        capabilities=MthCapabilities(
            terminal=True,
            jobs=True,
            browser=True,
            github_forge=True,
            timeline=True,
            inspector=True,
        )
    )
    enabled._update_tab_visibility()  # noqa: SLF001
    for name in _CAPABILITY_TAB_BUTTONS:
        btn = getattr(enabled, name)
        assert btn.visible is True, name
        assert not _rendered_hidden(btn), name


def test_composer_recording_state_keeps_unavailable_mic_hidden() -> None:
    """set_recording must not un-hide the mic when STT is unavailable."""
    from nicegui_ai.mth.composer import MthComposer

    composer = MthComposer()
    composer.set_voice_available(False)
    composer.set_recording(False)
    assert composer.mic_btn.visible is False
    assert _rendered_hidden(composer.mic_btn)
    composer.set_recording(True)
    assert _rendered_hidden(composer.mic_btn)

    composer.set_voice_available(True)
    composer.set_recording(False)
    assert composer.mic_btn.visible is True
    assert not _rendered_hidden(composer.mic_btn)
