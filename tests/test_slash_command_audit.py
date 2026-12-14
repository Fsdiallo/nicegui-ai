"""Advertised-slash-command probes (nicegui-ai issue #29)."""

from __future__ import annotations

from typing import Any

from nicegui import ui

from nicegui_ai.mth.composer import (
    DEFAULT_SLASH_COMMANDS,
    HOST_SLASH_COMMANDS,
    MthComposer,
)


def test_default_slash_commands_are_all_wired(monkeypatch: Any) -> None:
    """Every advertised command presents or dispatches; absent ones are not advertised.

    Presentation is descriptor-driven: interactive commands present their
    dialog/menu, headless (/compact) dispatch declines presentation.
    """
    opened: list[str] = []
    with ui.column():
        composer = MthComposer()
        for name in (
            "_open_model_dialog",
            "_toggle_plan_mode",
            "_open_goal_dialog",
            "_open_help_dialog",
        ):
            monkeypatch.setattr(
                composer,
                name,
                lambda n=name: opened.append(n),  # type: ignore[no-untyped-def]
            )
        for command in DEFAULT_SLASH_COMMANDS:
            if command in HOST_SLASH_COMMANDS:
                assert composer._present_slash_command(command) is False
            else:
                assert composer._present_slash_command(command) is True
        assert composer._present_slash_command("/clear") is False
        assert composer.input.value == ""
    assert len(opened) == 4
    assert "/compact" in composer.slash_commands
    assert "/compact" in HOST_SLASH_COMMANDS
    assert "/clear" not in composer.slash_commands


def test_slash_menu_and_submit_consume_export_with_trailing_space() -> None:
    """The menu's `'/export '` insertion and typed input both call the host, not the LLM."""
    calls: list[str] = []
    with ui.column():
        composer = MthComposer(on_export=lambda: calls.append("export"))
        composer._select_slash_command("/export")
        assert calls == ["export"]
        assert composer.input.value == ""

        composer.input.value = "/export "
        composer.submit()
        assert calls == ["export", "export"]
        assert composer.input.value == ""


def test_permission_and_help_slash_commands_do_real_local_work() -> None:
    """`/permission` opens the preset menu and `/help` lists every advertised command."""
    with ui.column():
        composer = MthComposer()
        composer._select_slash_command("/permission")
        assert composer._permission_menu.value is True

        composer._select_slash_command("/help")
        assert composer.help_dialog.value is True
        labels = [
            str(getattr(element, "text", ""))
            for element in composer.help_dialog.descendants()
            if element.__class__.__name__ == "Label"
        ]
        assert any("/help" in text for text in labels)
        assert any("/model" in text for text in labels)


def test_unhandled_slash_commands_are_intercepted_not_sent(
    monkeypatch: Any,
) -> None:
    """Bare unknown tokens never reach on_send; known commands dispatch by presentation (#29)."""
    notices: list[str] = []
    sent: list[str] = []
    monkeypatch.setattr(ui, "notify", lambda msg, **kwargs: notices.append(str(msg)))
    with ui.column():
        composer = MthComposer(on_send=sent.append)
        for text in ("/clear", "/unknown"):
            composer.input.value = text
            composer.submit()
            assert composer.input.value == text  # draft preserved for editing
        # Interactive commands with arguments present their UI when no host
        # invoke callback is wired (embedder fallback) — never unhandled.
        composer.input.value = "/model gpt-4"
        composer.submit()
        assert composer.input.value == ""
        # Headless commands pass through to on_send for the host registry.
        composer.input.value = "/compact"
        composer.submit()
        composer.input.value = "please run /compact later"
        composer.submit()
        composer.input.value = "/usr/bin/python script.py"
        composer.submit()
    assert sent == [
        "/compact",
        "please run /compact later",
        "/usr/bin/python script.py",
    ]
    assert notices == [
        "Unhandled slash command: /clear",
        "Unhandled slash command: /unknown",
    ]


def test_host_slash_command_menu_selection_dispatches_immediately() -> None:
    """Selecting /compact from the menu sends it to the host without a second Enter."""
    sent: list[str] = []
    with ui.column():
        composer = MthComposer(on_send=sent.append)
        composer._select_slash_command("/compact")
        assert sent == ["/compact"]
        assert composer.input.value == ""
