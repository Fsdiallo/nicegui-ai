"""Session-row actions must be reachable regardless of hover capability.

Regression history:
1. ``hidden group-hover:flex`` lost the cascade to ``.hidden``.
2. ``group-hover:flex!`` fixed the cascade, but Tailwind v4 wraps
   ``hover:`` variants in ``@media (hover: hover)`` — on hover-less
   contexts (touch, some webviews, headless) the rules never apply and
   Pin/Rename/Fork/Archive/Delete are unreachable (no other reveal path).

The drawer now uses theme classes (``mth-session-actions`` /
``mth-session-ts``) whose CSS reveals on row hover *and* focus-within,
and always shows actions under ``@media (hover: none)``.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
import pytest
from nicegui import app, ui
from nicegui.testing import User

from nicegui_ai.mth.session_drawer import MthSessionRow
from nicegui_ai.mth.state import MthSession
from nicegui_ai.mth.theme import MTH_THEME_CSS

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


def _classes(element: object) -> list[str]:
    classes = getattr(element, "_classes", None)
    if classes:
        return list(classes)
    props = getattr(element, "_props", {}) or {}
    return (props.get("class") or "").split()


def _find_by_class(row: MthSessionRow, class_name: str) -> list[object]:
    return [element for element in row.descendants() if class_name in _classes(element)]


def test_session_row_actions_use_theme_reveal_classes() -> None:
    with ui.column():
        row = MthSessionRow(
            MthSession(id="s1", title="Session One"),
            is_active=False,
            on_select=lambda _id: None,
        )
    actions = _find_by_class(row, "mth-session-actions")
    assert actions, "session row should render a theme-classed actions container"
    timestamps = _find_by_class(row, "mth-session-ts")
    assert timestamps, "session row should render a theme-classed timestamp container"
    for element in actions:
        classes = _classes(element)
        # Reveal is CSS-driven now; the old Tailwind-only gating must be gone
        # so hover-less contexts are not stranded by @media (hover: hover).
        assert not any(c.startswith("group-hover") for c in classes)
        assert "hidden" not in classes


def test_theme_css_reveals_actions_on_hover_focus_and_touch() -> None:
    assert ".group:hover .mth-session-actions" in MTH_THEME_CSS
    assert ".group:focus-within .mth-session-actions" in MTH_THEME_CSS
    assert ".group .mth-session-actions" in MTH_THEME_CSS  # base hidden rule
    assert "@media (hover: none)" in MTH_THEME_CSS
    touch_block = MTH_THEME_CSS.split("@media (hover: none)", 1)[1]
    assert ".mth-session-actions" in touch_block


@pytest.fixture
async def row_gui() -> AsyncIterator[User]:
    @ui.page("/row-probe")
    def _probe_page() -> None:
        ui.label("row-probe")

    # Other test files' nicegui_main_file tests reset global app state
    # (app.reset() clears the run config), after which a hand-rolled
    # lifespan startup refuses to run. Re-assert it here.
    if not app.config.has_run_config:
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
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield User(client)


async def test_delete_dialog_survives_menu_unmount(row_gui: User) -> None:
    """Dialogs from menu items must survive the menu closing.

    Quasar unmounts .q-menu content on close (verified in a real
    Chrome). NiceGUI's Dialog creates a canary element in the current
    slot whose finalizer deletes the dialog when the canary's parent
    is deleted. Created from a menu-item handler, the canary's parent
    is the menu — so a trusted pointer click (menu closes before the
    server roundtrip lands) kills the dialog before it can appear.
    The dialog must be created under the row element instead.
    """
    import gc

    await row_gui.open("/row-probe")
    with row_gui:
        row = MthSessionRow(
            MthSession(id="s1", title="Session One"),
            is_active=False,
            on_select=lambda _id: None,
        )
        menu_items = [el for el in row.descendants() if isinstance(el, ui.menu_item)]
        assert menu_items, "row menu items not rendered"
        delete_item = menu_items[-1]  # Pin, Rename, Fork, Archive, Delete
        # Dispatch exactly like production: handle_event runs the handler
        # inside the sender's parent slot (the menu's slot).
        from nicegui.events import ClickEventArguments, handle_event

        for lst in delete_item._event_listeners.values():  # noqa: SLF001
            if lst.type == "click" and lst.handler is not None:
                handle_event(
                    lst.handler,
                    ClickEventArguments(sender=delete_item, client=delete_item.client),
                )
        layout = delete_item.client.layout
        dialogs = [el for el in layout.descendants() if isinstance(el, ui.dialog)]
        assert dialogs, "delete dialog was not created"
        menu_el = next(el for el in row.descendants() if isinstance(el, ui.menu))
        menu_el.delete()
        gc.collect()
        for dialog in dialogs:
            assert not dialog.is_deleted, (
                "delete dialog died with the menu (canary parented in menu)"
            )


def test_theme_css_keeps_anchor_layout_when_hidden() -> None:
    """Hidden actions must keep layout size (visibility, not display).

    The row menu is teleported to <body> by Quasar. Moving the pointer
    onto the popup drops the row's :hover (and focus lands in the
    teleported menu, outside .group), so a display:none actions box
    collapses the anchor button's rect to 0x0 and Quasar repositions
    the open menu off-viewport — the popup "disappears" when the user
    moves toward its items. visibility:hidden keeps the anchor box.
    """
    base = MTH_THEME_CSS.split(".group:hover .mth-session-actions")[0]
    base_rule = base.split(".group .mth-session-actions")[-1]
    assert "visibility: hidden" in base_rule
    assert "display: none" not in base_rule
    assert "visibility: visible" in MTH_THEME_CSS


def test_theme_css_keeps_actions_while_menu_open() -> None:
    """An open row menu must keep its anchor button rendered.

    The menu popup is teleported to <body>; moving the pointer onto it
    drops the row's :hover. If the anchor actions hide then, Quasar
    breaks the open menu mid-transfer (repositions it off-viewport /
    makes items non-clickable) — verified in a real Chrome. While any
    .q-menu exists in the body, actions stay visible.
    """
    assert "body:has(.q-menu) .mth-session-actions" in MTH_THEME_CSS
    assert "body:has(.q-menu) .mth-session-ts" in MTH_THEME_CSS
