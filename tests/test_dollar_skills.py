"""``$`` skill tags: the composer inserts ``$name``; ``/`` stays commands-only.

Parity counterpart to the ``@`` reference popover: a ``$`` at a token start
opens the skill popover mid-message, selecting a row swaps the typed token
for the settled ``$name `` tag, and multiple tags may appear in one draft.
``/`` popovers list commands only (no Skills section).
"""

from __future__ import annotations

from types import SimpleNamespace

from nicegui import ui

from nicegui_ai.mth.composer import (
    ACTIVE_PLACEHOLDER,
    DEFAULT_PLACEHOLDER,
    MthComposer,
)

CATALOG = [
    {"name": "adr-cli", "description": "Write ADRs", "modelInvocable": True},
    {"name": "android-cli", "description": "Android CLI help", "modelInvocable": True},
    {"name": "secret-one", "description": "Yours only", "modelInvocable": False},
    # Not user-invocable: a $tag can never activate it, so it is not offered.
    {
        "name": "hidden-one",
        "description": "Model only",
        "modelInvocable": True,
        "userInvocable": False,
    },
    # Outside the $tag charset: likewise never offered.
    {"name": "CamelCase", "description": "Bad charset", "modelInvocable": True},
]


def _composer(sent: list[str] | None = None) -> MthComposer:
    composer = MthComposer(on_send=sent.append if sent is not None else None)
    composer.set_skill_catalog(CATALOG)
    return composer


def _texts(element: object) -> list[str]:
    return [
        str(descendant.text)
        for descendant in element.descendants()  # type: ignore[attr-defined]
        if descendant.__class__.__name__ in ("Label", "Button")
    ]


def test_placeholders_advertise_dollar_skills() -> None:
    assert "$ skills" in DEFAULT_PLACEHOLDER
    assert "$ skills" in ACTIVE_PLACEHOLDER


def test_dollar_token_opens_skill_popover() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$adr")
        composer._handle_input_change(SimpleNamespace(args="$adr"))
        assert composer._skill_popover_open()
        assert "$adr-cli" in _texts(composer.skill_popover)
        assert "$secret-one" not in _texts(composer.skill_popover)


def test_dollar_token_mid_message_opens_skill_popover() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("write $tdd tests")
        composer._handle_input_change(SimpleNamespace(args="write $tdd"))
        assert composer._skill_popover_open()


def test_second_dollar_tag_opens_fresh_popover() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$adr-cli write $a")
        composer._handle_input_change(SimpleNamespace(args="$adr-cli write $a"))
        assert composer._skill_popover_open()
        assert composer._skill_query == "a"
        names = [row["name"] for row in composer._skill_rows]
        assert "adr-cli" in names and "android-cli" in names


def test_non_activatable_skills_are_not_offered() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$")
        composer._handle_input_change(SimpleNamespace(args="$"))
        texts = _texts(composer.skill_popover)
        assert "$hidden-one" not in texts
        assert "$CamelCase" not in texts
        assert "$secret-one" in texts  # user-only remains offerable


def test_tab_activates_skill_selection() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$adr")
        composer._handle_input_change(SimpleNamespace(args="$adr"))
        composer._ref_tab(None)
        assert composer.input.value == "$adr-cli "


def test_arrow_keys_route_to_skill_popover() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$a")
        composer._handle_input_change(SimpleNamespace(args="$a"))
        composer._move_popover_selection(1)
        assert composer._skill_selected == 1


def test_non_skill_dollars_do_not_open_popover() -> None:
    with ui.column():
        composer = _composer()
        for text in ("$5", "$HOME", "${HOME}", "cost is $5 today"):
            composer.input.set_value(text)
            composer._handle_input_change(SimpleNamespace(args=text))
            assert not composer._skill_popover_open(), text


def test_slash_popover_lists_commands_only() -> None:
    with ui.column():
        composer = _composer()
        composer._render_slash_popover("")
        texts = _texts(composer.slash_popover)
        assert "Commands" in texts
        assert "Skills" not in texts
        assert "adr-cli" not in texts


def test_insert_skill_replaces_typed_dollar_token() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("hello $adr")
        composer._insert_skill("adr-cli")
        assert composer.input.value == "hello $adr-cli "


def test_enter_activates_selected_skill() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$a")
        composer._handle_input_change(SimpleNamespace(args="$a"))
        index = next(
            i for i, row in enumerate(composer._skill_rows) if row["name"] == "adr-cli"
        )
        composer._skill_select(index)
        composer._handle_keydown(SimpleNamespace(args={}))
        assert composer.input.value == "$adr-cli "


def test_unknown_dollar_tag_sends_as_text() -> None:
    sent: list[str] = []
    with ui.column():
        composer = _composer(sent)
        composer.input.set_value("$nope-skill do the thing")
        composer.submit()
    assert sent == ["$nope-skill do the thing"]


def test_skill_selection_moves_and_clamps() -> None:
    with ui.column():
        composer = _composer()
        composer.input.set_value("$a")
        composer._handle_input_change(SimpleNamespace(args="$a"))
        composer._skill_move_selection(-1)
        assert composer._skill_selected == 0
        composer._skill_move_selection(99)
        assert composer._skill_selected == len(composer._skill_rows) - 1
