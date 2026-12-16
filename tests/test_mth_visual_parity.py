"""Visual-parity probes for the DSH Web shell-chrome audit (2026-12-09).

Each probe pins one rendered-surface verdict from the fresh re-capture:
composer copy/chips, context-meter-at-zero, hero top-right chrome, sidebar
density/pins/removed bottom footer, workspace display names, draft-row timestamps,
the build-version chip, and the branded connection popup.
"""

from __future__ import annotations

import contextlib
import inspect
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pytest
from nicegui import ui

import nicegui_ai.mth.brand as brand_module
from nicegui_ai.mth.app import MthApp
from nicegui_ai.mth.brand import spark_lockup_html
from nicegui_ai.mth.composer import MthComposer
from nicegui_ai.mth.context_meter import MthContextMeter
from nicegui_ai.mth.plugins import BUILTIN_UI_PLUGINS, MthUiPlugin
from nicegui_ai.mth.session_drawer import MthSessionDrawer, MthSessionRow
from nicegui_ai.mth.state import (
    MthAppState,
    MthCapabilities,
    MthContextOccupancy,
    MthSession,
    workspace_display_name,
)
from nicegui_ai.mth.theme import MTH_THEME_CSS
from nicegui_ai.mth.timeline import MthTimeline

COMPOSER_PLACEHOLDER = (
    "Describe what you want to build, $ skills, / commands, @ files or sessions"
)


def _label_texts(element: object) -> list[str]:
    return [
        str(descendant.text)
        for descendant in element.descendants()  # type: ignore[attr-defined]
        if isinstance(descendant, ui.label)
    ]


def _noop_render(_app: object, _container: object) -> None:
    return None


def test_spark_lockup_carries_analogous_build_version_chip() -> None:
    """The brand header carries a version chip (DSH: build string under brand)."""
    with_version = spark_lockup_html(version="0.2.3")
    assert "0.2.3" in with_version
    assert "MAGITECH" in with_version
    assert "0.2.3" not in spark_lockup_html()


def test_drawer_shows_build_version_without_workspace_counts() -> None:
    """Workspaces header/row carry no count badges (DSH density)."""
    sessions = [
        MthSession(id=f"s{i}", title=f"Session {i}", workspace="default")
        for i in range(7)
    ]
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=sessions,
            active_session_id="s0",
            build_version="9.9.9",
            on_navigate=lambda _target: None,
        )
    texts = _label_texts(drawer)
    html_contents = [
        str(getattr(element, "content", "") or element._props.get("content", ""))
        for element in drawer.descendants()
        if isinstance(element, ui.html)
    ]
    assert drawer.build_version == "9.9.9"
    assert any("9.9.9" in content for content in html_contents)
    assert "7" not in texts
    assert "Workspaces" in texts


def test_drawer_has_no_bottom_footer_more_button_or_status_dot() -> None:
    """The redundant bottom footer is gone; the top More row carries navigation."""
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[MthSession(id="s0", title="Session 0")],
            on_navigate=lambda _target: None,
        )
    more_buttons = [
        button
        for button in drawer.descendants()
        if isinstance(button, ui.button) and "More" in _label_texts(button)
    ]
    assert more_buttons == []
    tooltips = [
        str(descendant.text)
        for descendant in drawer.descendants()
        if isinstance(descendant, ui.label)
    ]
    assert "Settings & Shortcuts" not in tooltips
    footer_dots = [
        element
        for element in drawer.descendants()
        if isinstance(element, ui.element)
        and "rounded-full" in element.classes
        and "w-2" in element.classes
    ]
    assert footer_dots == []


def test_drawer_nav_pin_unpins_panel_into_more_menu() -> None:
    """Automation-tasks style panels carry a pin; unpinning moves them to More.

    The fixed `plugins` panel can never be unpinned (DSH FIXED_PANEL_ID).
    The pin button is a sibling of the clickable nav row, so clicking it
    unpins without navigating (review finding on PR #40).
    """
    plugins = [
        MthUiPlugin("plugins", "Plugins", "extension", _noop_render),
        MthUiPlugin("automations", "Automation tasks", "schedule", _noop_render),
    ]
    navigated: list[str] = []
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[MthSession(id="s0", title="Session 0")],
            ui_plugins=plugins,
            capabilities=MthCapabilities(plugins=True, automations=True),
            on_navigate=navigated.append,
        )
        assert drawer.unpinned_panels == set()
        assert "automations" in drawer._pin_buttons

        pin_btn = drawer._pin_buttons["automations"]
        assert pin_btn not in list(drawer._nav_rows["automations"].descendants())
        click_handlers = [
            listener.handler
            for listener in pin_btn._event_listeners.values()
            if listener.type == "click"
        ]
        assert len(click_handlers) == 1
        click_handlers[0](None)
        assert navigated == []
        assert drawer.unpinned_panels == {"automations"}
        # Gone from the primary nav, still reachable (label + Pin) in More.
        assert "automations" not in drawer._nav_rows
        assert "automations" not in drawer._pin_buttons
        assert "Automation tasks" in _label_texts(drawer)
        assert "Pin Automation tasks" in _label_texts(drawer)

        # Re-pinning restores the primary launcher and clears the More entry.
        drawer._pin_panel("automations")
        assert drawer.unpinned_panels == set()
        assert "automations" in drawer._nav_rows
        assert "automations" in drawer._pin_buttons
        assert "Pin Automation tasks" not in _label_texts(drawer)

        drawer._unpin_panel("plugins")
        assert drawer.unpinned_panels == set()


def test_builtin_plugins_have_no_dead_stub_panels() -> None:
    """Automations/liveshare are host-owned inline views, not built-in dead stubs (#30)."""
    assert [plugin.id for plugin in BUILTIN_UI_PLUGINS] == ["plugins"]


def test_composer_placeholder_copy() -> None:
    default = inspect.signature(MthComposer.__init__).parameters["placeholder"].default
    assert default == COMPOSER_PLACEHOLDER
    with ui.column():
        composer = MthComposer()
    assert composer.input._props.get("placeholder") == COMPOSER_PLACEHOLDER


def test_composer_has_no_preset_chip_but_roster_still_applies() -> None:
    """DSH seats the preset above the box (hero), never as a composer chip."""
    seen: list[str] = []
    with ui.column():
        composer = MthComposer(
            agent_presets=[],
            on_preset_change=seen.append,
        )
        assert composer.preset_btn is None
        composer.set_agent_presets(
            [
                {"id": "standard", "name": "Standard"},
                {"id": "minimal", "name": "Minimal"},
            ],
            current="standard",
        )
        assert composer.agent_preset == "standard"
        assert composer.preset_btn is None
        composer._select_preset("minimal")
    assert composer.agent_preset == "minimal"
    assert seen == ["minimal"]


def test_context_meter_hidden_until_capacity_reported() -> None:
    """DSH renders nothing until a provider reports pressure and capacity."""
    with ui.column():
        meter = MthContextMeter()
        assert meter.visible is False
        meter.set_occupancy(MthContextOccupancy(used_tokens=500, context_window=10_000))
        assert meter.visible is True
        assert meter.pct_label.text == "5%"


def test_permission_label_humanizes_host_values() -> None:
    with ui.column():
        composer = MthComposer()
        composer.set_permission_presets(
            [{"value": "workspace-write"}], current="workspace-write"
        )
    assert composer._permission_label("workspace-write") == "Workspace Write"
    assert composer._permission_label("read-only") == "Read Only"

    # magimoire catalogs send name equal to the wire value; that is not a
    # display name, so the known DSH labels win.
    with ui.column():
        composer2 = MthComposer()
        composer2.set_permission_presets(
            [{"value": "workspace-write", "name": "workspace-write"}],
            current="workspace-write",
        )
    assert composer2._permission_label("workspace-write") == "Workspace Write"

    # Unknown values humanize; host label/title keys are honored.
    with ui.column():
        composer3 = MthComposer()
        composer3.set_permission_presets(
            [
                {"value": "team-write"},
                {"value": "pair-write", "label": "Pair Write"},
                {"value": "duo-write", "title": "Duo Write"},
            ],
            current="team-write",
        )
    assert composer3._permission_label("team-write") == "Team Write"
    assert composer3._permission_label("pair-write") == "Pair Write"
    assert composer3._permission_label("duo-write") == "Duo Write"


def test_hero_chrome_shows_only_the_panel_toggle_until_first_turn() -> None:
    """Empty hero: single panel toggle top-right; conversation keeps the cluster."""
    with ui.column():
        app = MthApp()
        assert app.session_panel_btn.visible is False
        assert app.more_menu_btn.visible is False
        assert app.inspector_toggle_btn.visible is True

        app.state.add_turn("hello")
        app._sync_header_chrome()
        assert app.session_panel_btn.visible is True
        assert app.more_menu_btn.visible is True
        assert app.inspector_toggle_btn.visible is True


def test_active_top_right_matches_dsh_three_controls_in_order() -> None:
    """DSH active header: Session panel, More actions, Open right sidebar.

    No Background-jobs briefcase button (DSH jobs live inside the Session
    Panel, which ours also has); the More menu carries Download session log
    (DSH More-actions entry wired to the existing export seam).
    """
    exported: list[bool] = []
    with ui.column():
        app = MthApp(on_export_session=lambda: exported.append(True))
        app.state.add_turn("hello")
        app._sync_header_chrome()

        assert not hasattr(app, "jobs_header_btn")
        header_buttons = [
            element
            for element in app.conversation_header.descendants()
            if isinstance(element, ui.button)
        ]
        header_icons = [str(button._props.get("icon", "")) for button in header_buttons]
        assert "work_outline" not in header_icons
        assert (
            sum(
                icon in {"dashboard", "more_horiz", "vertical_split"}
                for icon in header_icons
            )
            == 3
        )
        buttons = [
            element
            for element in app.conversation_header.descendants()
            if isinstance(element, ui.button)
        ]
        positions = {id(button): index for index, button in enumerate(buttons)}
        assert (
            positions[id(app.session_panel_btn)]
            < positions[id(app.more_menu_btn)]
            < positions[id(app.inspector_toggle_btn)]
        )

        menu_items = [
            element
            for element in app.more_menu_btn.descendants()
            if isinstance(element, ui.menu_item)
        ]

        def _menu_item_text(item: ui.menu_item) -> str:
            for child in item.descendants():
                text = getattr(child, "text", "")
                if text:
                    return str(text)
            return ""

        download = [
            item
            for item in menu_items
            if _menu_item_text(item) == "Download session log"
        ]
        assert len(download) == 1
        handlers = [
            listener.handler
            for listener in download[0]._event_listeners.values()
            if listener.type == "click"
        ]
        assert handlers
        # MenuItem registers an internal click handler alongside ours; invoke
        # each the way the client would (internal ones may need a live event).
        for handler in handlers:
            with contextlib.suppress(Exception):
                handler(None)
    assert exported == [True]


def test_workspace_chooser_shows_display_name() -> None:
    """Active-header workspace pill shows the directory name, not the raw root."""
    with ui.column():
        app = MthApp()
        assert app.workspace_chooser.text == Path(".").resolve().name
        app.set_workspace_root("/a/b/magiplace")
    assert app.workspace_chooser.text == "magiplace"


def test_workspace_display_name() -> None:
    assert workspace_display_name(".") == Path(".").resolve().name
    assert workspace_display_name("./") == Path(".").resolve().name
    assert workspace_display_name("") == Path(".").resolve().name
    assert workspace_display_name("/a/b/magiplace") == "magiplace"
    assert workspace_display_name("default") == "default"
    assert workspace_display_name("/") == "/"


def test_timeline_hero_uses_workspace_display_name() -> None:
    with ui.column():
        timeline = MthTimeline(workspace_name=".")
        timeline.set_centered_empty_mode(True)
    texts = _label_texts(timeline)
    # The hero workspace pill (first label after the heading row) shows the
    # directory name, not the raw "." root.
    assert texts[2] == Path(".").resolve().name


def test_draft_session_row_hides_relative_time() -> None:
    """DSH blank/draft rows carry no timestamp; real sessions keep theirs."""
    state = MthAppState()
    draft = state.create_session(title="New Session")
    real = MthSession(id="real-1", title="Real session")
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[draft, real],
            active_session_id=draft.id,
            on_navigate=lambda _target: None,
        )
    rows = [
        element
        for element in drawer.descendants()
        if isinstance(element, MthSessionRow)
    ]
    by_title = {row.session.title: row for row in rows}
    assert "just now" not in _label_texts(by_title["New Session"])
    assert "just now" in _label_texts(by_title["Real session"])

    state.add_turn("first prompt")
    assert draft.draft is False


def test_more_row_stays_highlighted_for_any_more_section_view() -> None:
    """All more-section plugins share the More row; any of them active keeps
    it selected (per-id toggling used to let the last id clear it)."""
    plugins = [
        MthUiPlugin("plugins", "Plugins", "extension", _noop_render),
        MthUiPlugin("workflow", "Workflow", "account_tree", _noop_render, "more"),
        MthUiPlugin("liveshare", "Liveshare", "share", _noop_render, "more"),
    ]
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[MthSession(id="s0", title="Session 0")],
            ui_plugins=plugins,
            capabilities=MthCapabilities(plugins=True, liveshare=True),
            on_navigate=lambda _target: None,
        )
    more_row = drawer._nav_rows["liveshare"]
    assert drawer._nav_rows["workflow"] is more_row

    drawer.set_active_view("workflow")
    assert "mth-row-selected" in more_row.classes

    drawer.set_active_view("plugins")
    assert "mth-row-selected" not in more_row.classes
    assert "mth-row-selected" in drawer._nav_rows["plugins"].classes


def test_theme_brands_connection_popup() -> None:
    assert ".nicegui-error-popup" in MTH_THEME_CSS
    assert "--mg-surface-elevated" in MTH_THEME_CSS


def test_fork_turn_uses_host_instead_of_a_local_copy() -> None:
    """Turn fork delegates to the host; no local 'Branch of' ghost is made (#32)."""
    forked: list[tuple[str, str]] = []
    with ui.column():
        app = MthApp(on_fork_session=lambda sid, tid: forked.append((sid, tid or "")))
        origin = app.state.create_session(title="Origin")
        turn = app.state.add_turn("first prompt")
        app._handle_fork_turn(turn.turn_id)
    assert forked == [(origin.id, turn.turn_id)]
    assert len(app.state.sessions) == 1


def test_app_forwards_build_version_to_drawer() -> None:
    with ui.column():
        app = MthApp(build_version="3.2.1")
    assert app.session_drawer.build_version == "3.2.1"


def test_drawer_empty_build_version_hides_chip() -> None:
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[MthSession(id="s0", title="Session 0")],
            build_version="",
            on_navigate=lambda _target: None,
        )
    html_contents = [
        str(getattr(element, "content", "") or element._props.get("content", ""))
        for element in drawer.descendants()
        if isinstance(element, ui.html)
    ]
    assert drawer.build_version == ""
    assert all("margin-left:28px" not in content for content in html_contents)


def test_installed_build_version_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    def _missing(_name: str) -> str:
        raise PackageNotFoundError("nicegui-ai")

    monkeypatch.setattr(brand_module, "version", _missing)
    assert brand_module.installed_build_version() == ""


def test_build_chip_escapes_version_html() -> None:
    chip = brand_module.build_chip_html("<b>1.0</b>")
    assert "<b>1.0</b>" not in chip
    assert "&lt;b&gt;1.0&lt;/b&gt;" in chip


def test_collapsed_rail_respects_unpinned_panels() -> None:
    plugins = [
        MthUiPlugin("plugins", "Plugins", "extension", _noop_render),
        MthUiPlugin("automations", "Automation tasks", "schedule", _noop_render),
    ]
    with ui.column():
        drawer = MthSessionDrawer(
            sessions=[MthSession(id="s0", title="Session 0")],
            collapsed=True,
            ui_plugins=plugins,
            capabilities=MthCapabilities(plugins=True, automations=True),
            on_navigate=lambda _target: None,
        )

        def _rail_icons() -> list[str]:
            return [
                str(element._props.get("icon", ""))
                for element in drawer.descendants()
                if isinstance(element, ui.button)
            ]

        assert "schedule" in _rail_icons()
        drawer._unpin_panel("automations")
        assert "schedule" not in _rail_icons()
        assert "extension" in _rail_icons()
