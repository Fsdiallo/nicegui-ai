"""Host command descriptors drive the composer `/` popover and dispatch.

The host owns slash semantics: descriptors (name/description/presentation)
come from ``commands/list``; interactive commands with arguments invoke the
host handler via ``on_command_invoke`` instead of being blocked as unhandled
or re-implemented locally. Presentation (dialogs/menus) stays in the composer.
"""

from __future__ import annotations

from nicegui import ui

from nicegui_ai.mth.composer import MthComposer, MthGoalState

DESCRIPTORS = [
    {"name": "plan", "description": "Toggle plan mode", "presentation": "interactive"},
    {"name": "goal", "description": "Set a goal", "presentation": "interactive"},
    {
        "name": "permission",
        "description": "Switch preset",
        "presentation": "interactive",
    },
    {"name": "compact", "description": "Compact history", "presentation": "headless"},
    {"name": "feedback", "description": "Record feedback", "presentation": "headless"},
]


def _texts(element: object) -> list[str]:
    return [
        str(descendant.text)
        for descendant in element.descendants()  # type: ignore[attr-defined]
        if descendant.__class__.__name__ in ("Label", "Button")
    ]


def _composer(
    sent: list[str] | None = None,
    invoked: list[tuple[str, str]] | None = None,
) -> MthComposer:
    composer = MthComposer(
        on_send=sent.append if sent is not None else None,
        on_command_invoke=(
            (lambda name, text: invoked.append((name, text)))
            if invoked is not None
            else None
        ),
    )
    composer.set_command_descriptors(DESCRIPTORS)
    return composer


def test_slash_popover_renders_host_descriptors() -> None:
    with ui.column():
        composer = _composer()
        composer._render_slash_popover("")
        texts = _texts(composer.slash_popover)
        assert "/feedback" in texts
        assert "Record feedback" in texts
        rows = {row["token"]: row for row in composer._slash_rows}
        assert rows["/feedback"]["presentation"] == "headless"
        assert rows["/plan"]["presentation"] == "interactive"


def test_headless_command_passes_to_send() -> None:
    sent: list[str] = []
    with ui.column():
        composer = _composer(sent=sent)
        composer.input.set_value("/compact")
        composer.submit()
    assert sent == ["/compact"]


def test_interactive_command_with_args_invokes_host() -> None:
    invoked: list[tuple[str, str]] = []
    sent: list[str] = []
    with ui.column():
        composer = _composer(sent=sent, invoked=invoked)
        composer.input.set_value("/goal ship the thing")
        composer.submit()
    assert invoked == [("goal", "ship the thing")]
    assert sent == []
    assert composer.input.value == ""


def test_plan_toggle_invokes_host_instead_of_local_callback() -> None:
    invoked: list[tuple[str, str]] = []
    toggled: list[bool] = []
    with ui.column():
        composer = MthComposer(
            on_plan_toggle=toggled.append,
            on_command_invoke=lambda name, text: invoked.append((name, text)),
        )
        composer.set_command_descriptors(DESCRIPTORS)
        composer._toggle_plan_mode()
    assert invoked == [("plan", "")]
    assert toggled == []


def test_unknown_bare_slash_still_blocked() -> None:
    sent: list[str] = []
    with ui.column():
        composer = _composer(sent=sent)
        composer.input.set_value("/nope")
        composer.submit()
    assert sent == []


def test_unknown_slash_sentence_still_sends() -> None:
    sent: list[str] = []
    with ui.column():
        composer = _composer(sent=sent)
        composer.input.set_value("/nope is a path do not run it")
        composer.submit()
    assert sent == ["/nope is a path do not run it"]


def test_help_dialog_derives_from_descriptors() -> None:
    with ui.column():
        composer = _composer()
        composer._open_help_dialog()
        texts = _texts(composer.help_dialog)
        assert any("/feedback" in t and "Record feedback" in t for t in texts)


def test_mth_app_forwards_command_invoke_to_composer() -> None:
    from nicegui_ai.mth.app import MthApp
    from nicegui_ai.mth.state import MthAppState

    invoked: list[tuple[str, str]] = []
    with ui.column():
        app = MthApp(
            state=MthAppState(),
            on_command_invoke=lambda n, t: invoked.append((n, t)),
        )
        app.composer._toggle_plan_mode()
    assert invoked == [("plan", "")]


def test_goal_pause_invokes_host_control_verb() -> None:
    invoked: list[tuple[str, str]] = []
    with ui.column():
        composer = _composer(invoked=invoked)
        composer.set_goal(
            MthGoalState(objective="ship", active=True),
            on_toggle_pause=composer._toggle_goal_pause,
            on_clear=composer._clear_goal,
        )
        composer._toggle_goal_pause()
    assert invoked == [("goal", "pause")]


def test_host_descriptors_keep_model_and_help() -> None:
    """Client-owned /model and /help survive a host list that omits them."""
    with ui.column():
        composer = MthComposer()
        composer.set_command_descriptors(DESCRIPTORS)  # no model/help rows
        composer._render_slash_popover("")
        texts = _texts(composer.slash_popover)
        assert "/model" in texts
        assert "/help" in texts
        by_token = {row["token"]: row for row in composer._slash_rows}
        assert by_token["/model"]["presentation"] == "interactive"
        assert by_token["/help"]["presentation"] == "interactive"
        assert "/model" in composer.slash_commands
