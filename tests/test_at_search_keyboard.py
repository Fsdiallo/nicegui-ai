"""Recursive typed @ search + popover keyboard selection (dsh parity).

Bare typed queries fuzzy-search the whole workspace via the host searcher;
drilled/path queries list one directory. Arrow keys move the selection,
Enter settles the selected row, Tab drills a selected folder.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from nicegui import app, ui
from nicegui.testing import User

from nicegui_ai.mth.composer import MthComposer

app.config.add_run_config(
    reload=False,
    title="probe",
    viewport="width=device-width",
    dark=True,
    language=None,
    binding_refresh_interval=0.1,
    reconnect_timeout=3.0,
    message_history_length=100,
    tailwind=True,
    unocss="mini",
    prod_js=True,
    show_welcome_message=False,
    markdown=False,
    favicon=None,
)

TREE: dict[str, list[dict[str, Any]]] = {
    "": [
        {"name": "src", "type": "directory", "target": {"displayPath": "/ws/src"}},
        {
            "name": "README.md",
            "type": "file",
            "target": {"displayPath": "/ws/README.md"},
        },
    ],
    "src": [
        {
            "name": "main.py",
            "type": "file",
            "target": {"displayPath": "/ws/src/main.py"},
        }
    ],
    "animas/src": [
        {
            "name": "core.py",
            "type": "file",
            "target": {"displayPath": "/ws/animas/src/core.py"},
        }
    ],
}

SEARCH_RESULTS: list[dict[str, Any]] = [
    {"path": "animas/src", "type": "directory", "displayPath": "/ws/animas/src"},
    {"path": "src", "type": "directory", "displayPath": "/ws/src"},
    {"path": "src/main.py", "type": "file", "displayPath": "/ws/src/main.py"},
]


async def _lister(dir_rel: str) -> list[dict[str, Any]]:
    return [dict(entry) for entry in TREE.get(dir_rel, [])]


async def _searcher(query: str) -> list[dict[str, Any]]:
    return [dict(entry) for entry in SEARCH_RESULTS]


async def _flush() -> None:
    for _ in range(3):
        await asyncio.sleep(0)


def _all_text(user: User) -> str:
    parts: list[str] = []
    for query in (ui.label, ui.button, ui.html, ui.code):
        try:
            elements = list(user.find(query).elements)
        except AssertionError:
            continue
        for element in elements:
            for attr in ("text", "content"):
                value = getattr(element, attr, None)
                if isinstance(value, str):
                    parts.append(value)
            props = getattr(element, "_props", {})
            if isinstance(props, dict) and isinstance(props.get("text"), str):
                parts.append(props["text"])
    return "\n".join(parts)


_PROBE: list[MthComposer] = []


@ui.page("/at-search-probe")
def _probe() -> None:
    composer = MthComposer()
    composer.set_file_lister(_lister)
    composer.set_file_searcher(_searcher)
    composer.set_autocomplete_sources(sessions=["src-session", "web-session"])
    _PROBE.append(composer)
    ui.label("at-search-probe")


@pytest.fixture
async def at_gui() -> AsyncIterator[tuple[User, MthComposer]]:
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            user = User(client)
            await user.open("/at-search-probe")
            yield user, _PROBE[-1]


async def _type(composer: MthComposer, user: User, text: str) -> None:
    with user:
        composer.input.set_value(text)
        composer._handle_input_change(SimpleNamespace(args=text))
    await _flush()


async def test_bare_query_uses_recursive_search(at_gui: Any) -> None:
    user, composer = at_gui
    await _type(composer, user, "@src")
    content = _all_text(user)
    # Nested hit from search, with its parent path as description.
    assert "animas" in content
    assert "src/" in content
    assert "main.py" in content
    assert "src-session" in content


async def test_search_failure_keeps_sessions(at_gui: Any) -> None:
    user, composer = at_gui

    async def failing(query: str) -> list[dict[str, Any]]:
        raise RuntimeError("host down")

    with user:
        composer.set_file_searcher(failing)
        await _type(composer, user, "@src")
    content = _all_text(user)
    assert "Loading…" not in content
    assert "src-session" in content


async def test_keyboard_move_and_enter_settles(at_gui: Any) -> None:
    user, composer = at_gui
    await _type(composer, user, "@src")
    assert composer._ref_selected == 0
    with user:
        composer._ref_move_selection(1)
    assert composer._ref_selected == 1
    with user:
        composer._handle_keydown(SimpleNamespace(args={}))
    # Row 1 is the "src" directory entry; Enter settles it (absolute).
    assert composer.input.value == "@/ws/src/ "


async def test_keyboard_clamps_at_ends(at_gui: Any) -> None:
    user, composer = at_gui
    await _type(composer, user, "@src")
    with user:
        composer._ref_move_selection(-1)
    assert composer._ref_selected == 0
    with user:
        composer._ref_move_selection(99)
    assert composer._ref_selected == len(composer._ref_rows) - 1


async def test_tab_drills_selected_folder(at_gui: Any) -> None:
    user, composer = at_gui
    await _type(composer, user, "@src")
    with user:
        composer._ref_tab(None)
    await _flush()
    assert composer.input.value == "@animas/src/"
    content = _all_text(user)
    assert "Workspace" in content
    assert "core.py" in content


async def test_tab_on_file_settles(at_gui: Any) -> None:
    user, composer = at_gui
    await _type(composer, user, "@src")
    with user:
        composer._ref_move_selection(2)
        composer._ref_tab(None)
    assert composer.input.value == "@/ws/src/main.py "


async def test_drilled_query_uses_listing_not_search(at_gui: Any) -> None:
    user, composer = at_gui
    with user:
        composer.input.set_value("@")
        composer._drill_ref_to("src")
    await _flush()
    content = _all_text(user)
    assert "main.py" in content
    # Search-only hit (animas/src) must not appear in a drilled listing.
    assert "animas" not in content
