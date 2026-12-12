"""Slash-popover keyboard selection parity (arrows/enter/tab)."""

from __future__ import annotations

from types import SimpleNamespace

from nicegui import ui

from nicegui_ai.mth.composer import MthComposer

CATALOG = [
    {"name": "adr-cli", "description": "Write ADRs", "modelInvocable": True},
    {"name": "secret-one", "description": "Yours only", "modelInvocable": False},
]


def _composer() -> MthComposer:
    composer = MthComposer()
    composer.set_skill_catalog(CATALOG)
    composer.input.set_value("/a")
    composer._handle_input_change(SimpleNamespace(args="/a"))
    return composer


def _row_index(composer: MthComposer, kind: str, key: str) -> int:
    for index, row in enumerate(composer._slash_rows):
        if (
            row["kind"] == kind
            and row.get(kind == "skill" and "name" or "token") == key
        ):
            return index
    raise AssertionError(f"row {kind} {key} not found in {composer._slash_rows}")


def test_slash_selection_moves_and_clamps() -> None:
    with ui.column():
        composer = _composer()
        assert composer._slash_selected == 0
        composer._slash_move_selection(-1)
        assert composer._slash_selected == 0
        composer._slash_move_selection(99)
        assert composer._slash_selected == len(composer._slash_rows) - 1
        composer._slash_move_selection(1)
        assert composer._slash_selected == len(composer._slash_rows) - 1


def test_enter_activates_selected_skill() -> None:
    with ui.column():
        composer = _composer()
        composer._slash_select(_row_index(composer, "skill", "adr-cli"))
        composer._handle_keydown(SimpleNamespace(args={}))
        assert composer.input.value == "/adr-cli "


def test_enter_activates_selected_command() -> None:
    with ui.column():
        composer = _composer()
        composer._slash_select(_row_index(composer, "command", "/plan"))
        composer._handle_keydown(SimpleNamespace(args={}))
        assert composer.plan_mode is True


def test_tab_activates_slash_selection() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("/secret")
        composer._handle_input_change(SimpleNamespace(args="/secret"))
        composer._slash_select(_row_index(composer, "skill", "secret-one"))
        composer._ref_tab(None)
        assert composer.input.value == "/secret-one "


def test_closed_slash_popover_enter_does_not_activate() -> None:
    with ui.column():
        composer = _composer()
        composer.slash_popover.classes(add="hidden")
        composer._handle_keydown(SimpleNamespace(args={}))
        assert composer.input.value == "/a"
        assert composer.plan_mode is False
