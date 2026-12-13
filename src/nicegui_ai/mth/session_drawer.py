"""DSH-parity Left Sidebar (100vh) & Directory-Browser Workspace/Session Navigation."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from nicegui import ui

from .brand import installed_build_version, spark_lockup_html, spark_mark_html
from .live_search import bind_live_search
from .plugins import MthUiPlugin
from .state import MthCapabilities, MthSession, format_relative_time

#: Panel that can never be unpinned (DSH `FIXED_PANEL_ID` parity).
FIXED_PANEL_ID = "plugins"

#: Built-in navigation plugin ids gated behind host capability flags.
#: External plugins (not in this map) are never capability-gated and always show.
_PLUGIN_CAPABILITY: dict[str, str] = {
    "plugins": "plugins",
    "automations": "automations",
    "liveshare": "liveshare",
}


class MthSessionRow(ui.row):
    """Single interactive session row with DSH state precedence and hover actions."""

    def __init__(
        self,
        session: MthSession,
        is_active: bool,
        on_select: Callable[[str], Any],
        on_pin: Callable[[str], Any] | None = None,
        on_rename: Callable[[str, str], Any] | None = None,
        on_fork: Callable[[str], Any] | None = None,
        on_archive: Callable[[str], Any] | None = None,
        on_delete: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        self.is_active = is_active
        self.on_select = on_select
        self.on_pin = on_pin
        self.on_rename = on_rename
        self.on_fork = on_fork
        self.on_archive = on_archive
        self.on_delete = on_delete

        row_cls = (
            "mth-row-selected mth-ink-primary border"
            if is_active
            else "mth-ink-secondary mth-row-hover border border-transparent"
        )
        self.classes(
            f"group w-full min-w-0 max-w-full flex-nowrap overflow-hidden items-center justify-between px-2 py-1.5 rounded-xl cursor-pointer text-xs {row_cls} transition-colors"
        )
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            # 1. Left Cluster: DSH precedence (Pending -> Running -> Unread -> Pinned; NO idle dot)
            with (
                ui.row()
                .classes(
                    "items-center gap-2 overflow-hidden flex-grow min-w-0 flex-nowrap"
                )
                .on("click", lambda _: self.on_select(self.session.id))
            ):
                if self.session.pending_interaction:
                    ui.element("div").classes(
                        "w-2 h-2 rounded-full animate-pulse shrink-0"
                    ).style("background: var(--mg-status-warn-fg);")
                elif self.session.status == "running":
                    ui.element("div").classes(
                        "w-2 h-2 rounded-full animate-pulse shrink-0"
                    ).style("background: var(--mg-accent-primary);")
                elif self.session.unread:
                    dot_bg = (
                        "var(--mg-status-danger-fg)"
                        if self.session.status == "failed"
                        else "var(--mg-status-pass-fg)"
                    )
                    ui.element("div").classes("w-2 h-2 rounded-full shrink-0").style(
                        f"background: {dot_bg};"
                    )
                elif self.session.pinned:
                    ui.icon("push_pin", size="12px").classes("shrink-0").style(
                        "color: var(--mg-accent-solar-text);"
                    )

                title_lbl = ui.label(self.session.title).classes(
                    "truncate font-medium flex-grow mth-ink-primary"
                    if self.is_active
                    else "truncate font-medium flex-grow"
                )
                with title_lbl:
                    ui.tooltip(self.session.title).classes("text-xs")

            # 2. Right Cluster: Status badge / Relative time + Hover action menu
            with ui.row().classes("items-center gap-1 shrink-0 flex-nowrap"):
                with ui.row().classes(
                    "items-center gap-1 mth-session-ts text-[11px] mth-ink-muted mth-font-mono"
                ):
                    if self.session.pending_interaction:
                        ui.label(self.session.pending_interaction).classes(
                            "text-[10px] mth-font-mono px-1.5 py-0.5 rounded mth-ink-warn mth-recessed"
                        )
                    elif not self.session.draft:
                        ui.label(format_relative_time(self.session.updated_at))

                # Reveal is theme-CSS driven (mth-session-actions): hover and
                # focus-within show it, and hover-less devices always show
                # it. Tailwind group-hover utilities are gated behind
                # @media (hover: hover) and would strand these actions.
                with ui.row().classes(
                    "items-center gap-0.5 mth-session-actions flex-nowrap"
                ):
                    pin_icon = "push_pin" if not self.session.pinned else "keep_off"
                    ui.button(
                        icon=pin_icon,
                        on_click=lambda _: self._handle_pin(),
                    ).props("dense flat round size=xs").classes(
                        "mth-ink-secondary hover:mth-ink-primary"
                    )

                    with (
                        ui.button(icon="more_horiz")
                        .props("dense flat round size=xs")
                        .classes("mth-ink-secondary hover:mth-ink-primary")
                    ):
                        with ui.menu().classes(
                            "mth-menu-surface text-xs p-1 min-w-[150px]"
                        ):
                            ui.menu_item(
                                "Unpin" if self.session.pinned else "Pin",
                                on_click=self._handle_pin,
                            ).classes("mth-row-hover text-xs py-1.5 px-3 rounded-lg")
                            ui.menu_item(
                                "Rename",
                                on_click=self._show_rename_dialog,
                            ).classes("mth-row-hover text-xs py-1.5 px-3 rounded-lg")
                            ui.menu_item(
                                "Fork Branch",
                                on_click=self._handle_fork,
                            ).classes("mth-row-hover text-xs py-1.5 px-3 rounded-lg")
                            ui.menu_item(
                                "Unarchive" if self.session.archived else "Archive",
                                on_click=self._handle_archive,
                            ).classes("mth-row-hover text-xs py-1.5 px-3 rounded-lg")
                            ui.separator().classes("my-1 opacity-30")
                            ui.menu_item(
                                "Delete",
                                on_click=self._show_delete_dialog,
                            ).classes(
                                "mth-row-hover mth-ink-danger text-xs py-1.5 px-3 rounded-lg"
                            )

    def _handle_pin(self) -> None:
        if self.on_pin:
            self.on_pin(self.session.id)

    def _handle_fork(self) -> None:
        if self.on_fork:
            self.on_fork(self.session.id)

    def _handle_archive(self) -> None:
        if self.on_archive:
            self.on_archive(self.session.id)

    def _show_rename_dialog(self) -> None:
        # Create under the row (self), not the menu item's slot: the menu
        # unmounts on close, which deletes a dialog parented there (via
        # NiceGUI's dialog canary) before it can appear.
        with (
            self,
            ui.dialog() as dialog,
            ui.card().classes("mth-elevated p-4 min-w-[340px] rounded-2xl gap-3"),
        ):
            ui.label("Rename Session").classes("font-semibold text-sm mth-ink-primary")
            inp = (
                ui.input(value=self.session.title)
                .props("dense outlined autofocus")
                .classes("w-full text-xs mth-ink-primary")
            )

            def _submit() -> None:
                new_title = (inp.value or "").strip()
                if new_title and self.on_rename:
                    self.on_rename(self.session.id, new_title)
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")
                ui.button("Save", on_click=_submit).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-4")
        dialog.open()

    def _show_delete_dialog(self) -> None:
        # See _show_rename_dialog: parent under the row so the dialog
        # survives the menu unmounting on close.
        with (
            self,
            ui.dialog() as dialog,
            ui.card().classes("mth-elevated p-4 min-w-[320px] rounded-2xl gap-2"),
        ):
            ui.label("Delete Session").classes("font-semibold text-sm mth-ink-primary")
            ui.label(
                f"Permanently delete '{self.session.title}'? This action cannot be undone."
            ).classes("text-xs mth-ink-secondary mb-2")

            def _confirm() -> None:
                if self.on_delete:
                    self.on_delete(self.session.id)
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")
                ui.button("Delete", on_click=_confirm).props(
                    "dense unelevated no-caps size=sm"
                ).style(
                    "background: var(--mg-status-danger-fg); color: var(--mg-surface-canvas); border-radius: 10px;"
                ).classes("px-4 font-semibold")
        dialog.open()


class MthSessionDrawer(ui.element):
    """Full-height (100vh) Left Sidebar matching DSH structure + Magitech brand."""

    def __init__(
        self,
        sessions: list[MthSession],
        active_session_id: str | None = None,
        collapsed: bool = False,
        active_workspace: str = "default",
        active_view: str = "conversation",
        ui_plugins: list[MthUiPlugin] | None = None,
        on_select_session: Callable[[str], Any] | None = None,
        on_new_session: Callable[[str], Any] | None = None,
        on_pin_session: Callable[[str], Any] | None = None,
        on_rename_session: Callable[[str, str], Any] | None = None,
        on_fork_session: Callable[[str, str | None], Any] | None = None,
        on_archive_session: Callable[[str], Any] | None = None,
        on_delete_session: Callable[[str], Any] | None = None,
        on_toggle_collapsed: Callable[[bool], Any] | None = None,
        on_open_settings: Callable[[], Any] | None = None,
        on_open_shortcuts: Callable[[], Any] | None = None,
        on_navigate: Callable[[str], Any] | None = None,
        on_theme_change: Callable[[str], Any] | None = None,
        on_list_dir: Callable[[str], Any] | None = None,
        on_create_dir: Callable[[str], Any] | None = None,
        connection_status: str = "connected",
        capabilities: MthCapabilities | None = None,
        build_version: str | None = None,
    ) -> None:
        super().__init__("aside")
        self.sessions = sessions
        self.active_session_id = active_session_id
        self.collapsed = collapsed
        self.active_workspace = active_workspace
        self.active_view = active_view
        self.ui_plugins = ui_plugins or []
        self.capabilities = capabilities or MthCapabilities()
        self.on_select_session = on_select_session
        self.on_new_session = on_new_session
        self.on_pin_session = on_pin_session
        self.on_rename_session = on_rename_session
        self.on_fork_session = on_fork_session
        self.on_archive_session = on_archive_session
        self.on_delete_session = on_delete_session
        self.on_toggle_collapsed = on_toggle_collapsed
        self.on_open_settings = on_open_settings
        self.on_open_shortcuts = on_open_shortcuts
        self.on_navigate = on_navigate
        self.on_theme_change = on_theme_change
        self.on_list_dir = on_list_dir
        self.on_create_dir = on_create_dir
        self.connection_status = connection_status
        # None resolves the installed nicegui-ai build; '' hides the chip.
        self.build_version = (
            installed_build_version() if build_version is None else build_version
        )
        #: Primary panels the user unpinned (DSH panel-pin parity); in-memory.
        self.unpinned_panels: set[str] = set()

        # View and filter state (DSH 3-section View Options parity)
        self.search_filter = ""
        self.group_by: str = "workspace"  # "workspace" | "tree" | "flat"
        self.order_by: str = "updated"  # "updated" | "manual"
        self.filter_archived: str = "hide"  # "hide" | "show" | "only"
        self.show_search_input: bool = False
        self.collapsed_folders: set[str] = set()

        self._update_classes()
        self._build_ui()

    def _update_classes(self) -> None:
        width_cls = "w-14 p-2 items-center" if self.collapsed else "w-[280px] p-3"
        self.classes(
            replace=f"{width_cls} h-screen h-full mth-sidebar border-r mth-border-seam flex flex-col justify-between shrink-0 transition-all duration-150 overflow-hidden select-none"
        )

    def _plugin_enabled(self, plugin: MthUiPlugin) -> bool:
        """A built-in nav entry shows only when its host capability is enabled.

        External plugins (not in :data:`_PLUGIN_CAPABILITY`) are never
        capability-gated and always show.
        """
        capability = _PLUGIN_CAPABILITY.get(plugin.id)
        if capability is None:
            return True
        return bool(getattr(self.capabilities, capability, False))

    def set_capabilities(self, capabilities: MthCapabilities) -> None:
        """Apply live host capability flags and rebuild gated nav chrome."""
        self.capabilities = capabilities
        self._build_ui()

    def _build_ui(self) -> None:
        self._nav_rows: dict[str, Any] = {}
        self._pin_buttons: dict[str, Any] = {}
        self.clear()
        with self:
            if self.collapsed:
                self._build_collapsed_rail()
            else:
                self._build_expanded_drawer()

    def _build_collapsed_rail(self) -> None:
        """Render 56px Rail Mode with bare Spark mark, New Session, Search, Nav & Footer."""
        with ui.column().classes(
            "w-full items-center gap-2.5 flex-grow overflow-hidden"
        ):
            with (
                ui.button(on_click=self.toggle)
                .props("dense flat round size=sm")
                .classes(
                    "w-9 h-9 flex items-center justify-center mth-row-hover rounded-xl"
                )
                .tooltip("Expand sidebar (Ctrl+B)")
            ):
                ui.html(spark_mark_html(size=22))

            ui.button(icon="add", on_click=self.create_new).props(
                "dense flat round size=sm"
            ).classes("w-9 h-9 mth-btn-neutral").tooltip("New Session (Ctrl+N)")

            ui.button(icon="search", on_click=self._handle_rail_search).props(
                "dense flat round size=sm"
            ).classes("w-9 h-9 mth-ink-secondary mth-row-hover rounded-xl").tooltip(
                "Search sessions"
            )

            if self.on_navigate is not None:
                for plugin in self.ui_plugins:
                    if plugin.section != "primary":
                        continue
                    if not self._plugin_enabled(plugin):
                        continue
                    if (
                        plugin.id in self.unpinned_panels
                        and plugin.id != FIXED_PANEL_ID
                    ):
                        continue
                    ui.button(
                        icon=plugin.icon,
                        on_click=lambda _e=None, pid=plugin.id: self._handle_navigate(
                            pid
                        ),
                    ).props("dense flat round size=sm").classes(
                        "w-9 h-9 mth-ink-secondary mth-row-hover rounded-xl"
                    ).tooltip(plugin.title)

            with ui.column().classes(
                "w-full items-center gap-1.5 pt-2 border-t mth-border-seam overflow-y-auto flex-grow"
            ):
                for s in self.sessions:
                    is_active = s.id == self.active_session_id
                    if s.pinned:
                        dot_bg = "var(--mg-accent-solar)"
                    elif is_active:
                        dot_bg = "var(--mg-accent-primary)"
                    else:
                        dot_bg = "var(--mg-border-interactive)"
                    dot_btn = (
                        ui.button(on_click=lambda _, sid=s.id: self.select(sid))
                        .props("dense flat round size=xs")
                        .classes(
                            f"w-8 h-8 rounded-xl {'mth-row-selected border' if is_active else 'mth-row-hover'} flex items-center justify-center"
                        )
                    )
                    with dot_btn:
                        ui.element("div").classes("w-2 h-2 rounded-full").style(
                            f"background: {dot_bg};"
                        )
                        ui.tooltip(f"{s.title} ({s.workspace})").classes("text-xs")

        with ui.column().classes("w-full items-center pt-2 border-t mth-border-seam"):
            ui.button(icon="settings", on_click=self._handle_settings).props(
                "dense flat round size=sm"
            ).classes("w-9 h-9 mth-ink-secondary mth-row-hover rounded-xl").tooltip(
                "Settings (Ctrl+,)"
            )

    def _build_expanded_drawer(self) -> None:
        """Render 280px DSH-parity Left Sidebar with Magitech lockup, nav, workspaces, footer."""
        with ui.column().classes("w-full gap-2 flex-grow overflow-hidden"):
            # 1. Top Lockup & Sidebar Collapse Button
            with ui.row().classes("w-full items-center justify-between px-1 py-0.5"):
                with (
                    ui.row()
                    .classes("items-center cursor-pointer")
                    .on("click", lambda _: self._handle_navigate("conversation"))
                ):
                    ui.html(
                        spark_lockup_html(
                            mark_size=20, wordmark_height=16, version=self.build_version
                        )
                    )

                btn_collapse = (
                    ui.button(icon="chevron_left", on_click=self.toggle)
                    .props("dense flat round size=sm")
                    .classes("mth-ink-secondary mth-row-hover shrink-0")
                )
                with btn_collapse:
                    ui.tooltip("Collapse sidebar (Ctrl+B)").classes("text-xs")

            # 2. Neutral + New Session CTA (DSH parity)
            with (
                ui.button(on_click=self.create_new)
                .props("dense flat no-caps")
                .classes(
                    "w-full h-9 px-3 mth-btn-neutral mth-btn-spread text-xs font-medium"
                )
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("add", size="16px").classes("mth-ink-primary")
                    ui.label("New Session").classes("font-medium mth-ink-primary")
                ui.label("Ctrl+N").classes("mth-font-mono text-[10px] mth-ink-muted")

            # 3. Primary Nav Entries: Plugins, Automation tasks, ... More
            if self.on_navigate is not None:
                with ui.column().classes("w-full gap-0.5"):
                    for plugin in self.ui_plugins:
                        if plugin.section != "primary":
                            continue
                        if not self._plugin_enabled(plugin):
                            continue
                        if (
                            plugin.id in self.unpinned_panels
                            and plugin.id != FIXED_PANEL_ID
                        ):
                            continue
                        is_curr = self.active_view == plugin.id
                        nav_cls = (
                            "mth-row-selected mth-ink-primary border"
                            if is_curr
                            else "mth-ink-secondary mth-row-hover border border-transparent"
                        )
                        # Wrapper row: the unpin button is a sibling of the
                        # clickable nav row (house pattern), so its click
                        # cannot bubble into navigation.
                        with ui.row().classes("w-full items-center gap-1 flex-nowrap"):
                            nav_row = (
                                ui.row()
                                .classes(
                                    f"flex-grow min-w-0 h-8 items-center gap-2.5 px-2.5 rounded-xl cursor-pointer text-xs {nav_cls}"
                                )
                                .on(
                                    "click",
                                    lambda _, pid=plugin.id: self._handle_navigate(pid),
                                )
                            )
                            self._nav_rows[plugin.id] = nav_row
                            with nav_row:
                                ui.icon(plugin.icon, size="16px")
                                ui.label(plugin.title).classes("font-medium")
                            if plugin.id != FIXED_PANEL_ID:
                                pin_btn = (
                                    ui.button(
                                        icon="push_pin",
                                        on_click=lambda _e=None, pid=plugin.id: (
                                            self._unpin_panel(pid)
                                        ),
                                    )
                                    .props("dense flat round size=xs")
                                    .classes("mth-ink-muted mth-row-hover shrink-0")
                                )
                                pin_btn.tooltip(f"Unpin {plugin.title}")
                                self._pin_buttons[plugin.id] = pin_btn

                    # More dropdown (Liveshare, Shortcuts, Settings)
                    more_row = ui.row().classes(
                        f"w-full h-8 items-center justify-between px-2.5 rounded-xl cursor-pointer text-xs {'mth-row-selected mth-ink-primary border' if self.active_view in {plugin.id for plugin in self.ui_plugins if plugin.section == 'more'} else 'mth-ink-secondary mth-row-hover border border-transparent'}"
                    )
                    for plugin in self.ui_plugins:
                        if plugin.section == "more":
                            if not self._plugin_enabled(plugin):
                                continue
                            self._nav_rows[plugin.id] = more_row
                    with more_row:
                        with ui.row().classes("items-center gap-2.5"):
                            ui.icon("more_horiz", size="16px")
                            ui.label("More").classes("font-medium")
                        ui.icon("chevron_right", size="15px").classes("mth-ink-muted")
                        with ui.menu().classes(
                            "mth-menu-surface p-1.5 text-xs min-w-[180px]"
                        ):
                            for plugin in self.ui_plugins:
                                if plugin.section != "more":
                                    continue
                                if not self._plugin_enabled(plugin):
                                    continue
                                ui.menu_item(
                                    plugin.title,
                                    on_click=lambda _e=None, pid=plugin.id: (
                                        self._handle_navigate(pid)
                                    ),
                                ).classes(
                                    "mth-row-hover rounded-lg px-3 py-1.5 text-xs"
                                )
                            # Unpinned primary panels live here (DSH PanelMoreMenu).
                            for plugin in self.ui_plugins:
                                if plugin.section != "primary":
                                    continue
                                if plugin.id == FIXED_PANEL_ID:
                                    continue
                                if plugin.id not in self.unpinned_panels:
                                    continue
                                if not self._plugin_enabled(plugin):
                                    continue
                                with ui.menu_item(
                                    on_click=lambda _e=None, pid=plugin.id: (
                                        self._handle_navigate(pid)
                                    )
                                ).classes(
                                    "mth-row-hover rounded-lg px-3 py-1.5 text-xs"
                                ):
                                    with ui.row().classes(
                                        "w-full items-center gap-2 flex-nowrap"
                                    ):
                                        ui.icon(plugin.icon, size="14px")
                                        ui.label(plugin.title)
                                with ui.menu_item(
                                    on_click=lambda _e=None, pid=plugin.id: (
                                        self._pin_panel(pid)
                                    )
                                ).classes(
                                    "mth-row-hover rounded-lg px-3 py-1.5 text-xs"
                                ):
                                    with ui.row().classes(
                                        "w-full items-center gap-2 flex-nowrap"
                                    ):
                                        ui.icon("push_pin", size="14px")
                                        ui.label(f"Pin {plugin.title}")
                            if self.on_open_shortcuts is not None:
                                ui.menu_item(
                                    "Keyboard Shortcuts",
                                    on_click=self._handle_shortcuts,
                                ).classes(
                                    "mth-row-hover rounded-lg px-3 py-1.5 text-xs"
                                )
                            ui.menu_item(
                                "Settings",
                                on_click=self._handle_settings,
                            ).classes("mth-row-hover rounded-lg px-3 py-1.5 text-xs")

            # 4. Workspaces Section Header (Title Case, 3 compact DSH actions)
            with ui.row().classes(
                "w-full items-center justify-between pt-2 border-t mth-border-seam"
            ):
                with ui.row().classes("items-center gap-1.5"):
                    ui.label("Workspaces").classes(
                        "text-xs font-semibold mth-ink-secondary"
                    )

                with ui.row().classes("items-center gap-0.5"):
                    ui.button(icon="search", on_click=self._toggle_search).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-secondary mth-row-hover").tooltip(
                        "Search conversations"
                    )

                    # 3-Section View Options Menu (View / Sort by / Show archived)
                    with (
                        ui.button(icon="tune")
                        .props("dense flat round size=xs")
                        .classes("mth-ink-secondary mth-row-hover")
                        .tooltip("View options")
                    ):
                        with ui.menu().classes(
                            "mth-menu-surface p-1.5 text-xs min-w-[190px]"
                        ):
                            ui.label("View").classes(
                                "text-[11px] font-semibold mth-ink-muted px-2.5 py-1"
                            )
                            for mode_key, mode_lbl in (
                                ("workspace", "Workspace"),
                                ("tree", "Workspace Tree"),
                                ("flat", "In one list"),
                            ):
                                self._render_menu_option(
                                    mode_lbl,
                                    selected=self.group_by == mode_key,
                                    on_click=self._bind_choice(
                                        self._set_group_by, mode_key
                                    ),
                                )

                            ui.separator().classes("my-1 opacity-30")
                            ui.label("Sort by").classes(
                                "text-[11px] font-semibold mth-ink-muted px-2.5 py-1"
                            )
                            for sort_key, sort_lbl in (
                                ("manual", "Manual"),
                                ("updated", "Last updated"),
                            ):
                                self._render_menu_option(
                                    sort_lbl,
                                    selected=self.order_by == sort_key,
                                    on_click=self._bind_choice(
                                        self._set_order_by, sort_key
                                    ),
                                )

                            ui.separator().classes("my-1 opacity-30")
                            ui.label("Show archived").classes(
                                "text-[11px] font-semibold mth-ink-muted px-2.5 py-1"
                            )
                            for arch_key, arch_lbl in (
                                ("hide", "Hide archived"),
                                ("show", "All conversations"),
                                ("only", "Archived only"),
                            ):
                                self._render_menu_option(
                                    arch_lbl,
                                    selected=self.filter_archived == arch_key,
                                    on_click=self._bind_choice(
                                        self._set_filter_archived, arch_key
                                    ),
                                )

                    ui.button(
                        icon="create_new_folder",
                        on_click=self._show_add_workspace_dialog,
                    ).props("dense flat round size=xs").classes(
                        "mth-ink-secondary mth-row-hover"
                    ).tooltip("Add workspace")

            # 5. Collapsible Search Box
            self.search_row = ui.row().classes(
                f"w-full items-center gap-1.5 mth-recessed rounded-xl px-2.5 py-0.5 {'hidden' if not self.show_search_input and not self.search_filter else ''}"
            )
            with self.search_row:
                ui.icon("search", size="14px").classes("mth-ink-muted shrink-0")
                self.search_input = (
                    ui.input(placeholder="Search conversations...")
                    .props("dense borderless")
                    .classes("flex-grow text-xs mth-ink-primary")
                )
                bind_live_search(self.search_input, self._handle_search)
                if self.search_filter:
                    self.search_input.set_value(self.search_filter)
                ui.button(icon="close", on_click=self._clear_search).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted hover:mth-ink-primary")

            # 6. Session List Container
            self.list_container = ui.column().classes(
                "w-full gap-1 overflow-y-auto flex-grow pr-0.5"
            )
            self._render_sessions()

        # 7. Single Bottom Footer (status + workspace + ... More menu)
        with ui.row().classes(
            "w-full items-center justify-start gap-2 pt-2 border-t mth-border-seam px-1"
        ):
            dot_color = (
                "var(--mg-status-pass-fg)"
                if self.connection_status == "connected"
                else (
                    "var(--mg-status-warn-fg)"
                    if self.connection_status == "reconnecting"
                    else "var(--mg-status-danger-fg)"
                )
            )
            ui.element("div").classes("w-2 h-2 rounded-full shrink-0").style(
                f"background: {dot_color};"
            )

            with (
                ui.button(icon="more_horiz")
                .props("dense flat no-caps size=sm")
                .classes("mth-ink-secondary mth-row-hover shrink-0")
                .tooltip("Settings & Shortcuts")
            ):
                ui.label("More").classes("text-xs font-medium")
                with ui.menu().classes("mth-menu-surface p-1.5 text-xs min-w-[200px]"):
                    ui.menu_item(
                        "Settings",
                        on_click=self._handle_settings,
                    ).classes("mth-row-hover rounded-lg px-3 py-1.5 text-xs")
                    if self.on_open_shortcuts is not None:
                        ui.menu_item(
                            "Keyboard Shortcuts",
                            on_click=self._handle_shortcuts,
                        ).classes("mth-row-hover rounded-lg px-3 py-1.5 text-xs")
                    if self.on_theme_change is not None:
                        ui.separator().classes("my-1 opacity-30")
                        ui.label("Theme").classes(
                            "text-[11px] font-semibold mth-ink-muted px-3 py-0.5"
                        )
                        for mode_val, mode_name in (
                            ("dark", "Dark"),
                            ("light", "Light"),
                            ("system", "System"),
                        ):
                            ui.menu_item(
                                mode_name,
                                on_click=lambda m=mode_val: self._handle_theme_change(
                                    m
                                ),
                            ).classes("mth-row-hover rounded-lg px-3 py-1 text-xs")

    @staticmethod
    def _bind_choice(fn: Callable[[str], Any], value: str) -> Callable[[], Any]:
        def _run() -> Any:
            return fn(value)

        return _run

    def _render_menu_option(
        self, label: str, *, selected: bool, on_click: Callable[[], Any]
    ) -> None:
        with ui.menu_item(on_click=on_click).classes(
            "mth-row-hover rounded-lg px-2.5 py-1.5 text-xs"
        ):
            with ui.row().classes("w-full items-center justify-between gap-3"):
                ui.label(label).classes(
                    "font-medium mth-ink-primary" if selected else "mth-ink-secondary"
                )
                if selected:
                    ui.icon("check", size="14px").classes("mth-ink-accent")

    def _get_filtered_sessions(self) -> list[MthSession]:
        query = self.search_filter.lower().strip()
        sessions = self.sessions

        if self.filter_archived == "hide":
            sessions = [s for s in sessions if not s.archived]
        elif self.filter_archived == "only":
            sessions = [s for s in sessions if s.archived]

        if query:
            sessions = [
                s
                for s in sessions
                if query in s.title.lower() or query in s.workspace.lower()
            ]

        if self.order_by == "manual":
            return sorted(sessions, key=lambda s: not s.pinned)
        return sorted(
            sessions, key=lambda s: (not s.pinned, s.updated_at), reverse=True
        )

    def _render_sessions(self) -> None:
        if self.collapsed:
            return
        self.list_container.clear()
        filtered = self._get_filtered_sessions()

        with self.list_container:
            if not filtered:
                with ui.column().classes(
                    "w-full items-center justify-center py-8 mth-ink-muted gap-1"
                ):
                    ui.icon("chat_bubble_outline", size="24px")
                    ui.label("No conversations").classes("text-xs")
                return

            if self.group_by == "flat":
                for s in filtered:
                    MthSessionRow(
                        session=s,
                        is_active=s.id == self.active_session_id,
                        on_select=self.select,
                        on_pin=self._handle_pin,
                        on_rename=self._handle_rename,
                        on_fork=self._handle_fork,
                        on_archive=self._handle_archive,
                        on_delete=self._handle_delete_session,
                    )
                return

            groups: dict[str, list[MthSession]] = {}
            for s in filtered:
                groups.setdefault(s.workspace, []).append(s)

            for ws_name, sess_list in groups.items():
                is_folder_collapsed = ws_name in self.collapsed_folders
                with ui.column().classes("w-full gap-0.5 mb-1"):
                    with (
                        ui.row()
                        .classes(
                            "w-full items-center justify-between px-2 py-1 rounded-lg mth-row-hover cursor-pointer"
                        )
                        .on(
                            "click",
                            lambda _, name=ws_name: self._toggle_folder(name),
                        )
                    ):
                        with ui.row().classes(
                            "items-center gap-1.5 overflow-hidden flex-grow"
                        ):
                            chevron = (
                                "keyboard_arrow_right"
                                if is_folder_collapsed
                                else "keyboard_arrow_down"
                            )
                            ui.icon(chevron, size="14px").classes(
                                "mth-ink-muted shrink-0"
                            )
                            folder_icon = (
                                "folder" if is_folder_collapsed else "folder_open"
                            )
                            ui.icon(folder_icon, size="14px").classes("shrink-0").style(
                                "color: var(--mg-accent-solar-text);"
                            )
                            ui.label(
                                Path(ws_name).name if "/" in ws_name else ws_name
                            ).classes(
                                "text-xs font-medium mth-ink-primary truncate"
                            ).tooltip(ws_name)
                        with ui.row().classes("items-center gap-1 shrink-0"):
                            ui.button(
                                icon="add",
                                on_click=lambda _, w=ws_name: self.create_new(
                                    workspace=w
                                ),
                            ).props("dense flat round size=xs").classes(
                                "mth-ink-muted hover:mth-ink-accent"
                            ).tooltip(f"New task in {ws_name}")

                    if not is_folder_collapsed:
                        indent_cls = (
                            "pl-2.5 border-l mth-border-seam ml-1.5 w-[calc(100%-6px)] min-w-0 overflow-hidden"
                            if self.group_by == "tree"
                            else "pl-2 border-l mth-border-seam ml-1 w-[calc(100%-4px)] min-w-0 overflow-hidden"
                        )
                        with ui.column().classes(f"gap-0.5 {indent_cls}"):
                            for s in sess_list:
                                MthSessionRow(
                                    session=s,
                                    is_active=s.id == self.active_session_id,
                                    on_select=self.select,
                                    on_pin=self._handle_pin,
                                    on_rename=self._handle_rename,
                                    on_fork=self._handle_fork,
                                    on_archive=self._handle_archive,
                                    on_delete=self._handle_delete_session,
                                )

    def _toggle_folder(self, ws_name: str) -> None:
        if ws_name in self.collapsed_folders:
            self.collapsed_folders.remove(ws_name)
        else:
            self.collapsed_folders.add(ws_name)
        self._render_sessions()

    def _toggle_search(self) -> None:
        self.show_search_input = not self.show_search_input
        if self.show_search_input:
            self.search_row.classes(remove="hidden")
        elif not self.search_filter:
            self.search_row.classes(add="hidden")

    def _clear_search(self) -> None:
        self.search_filter = ""
        self.search_input.set_value("")
        self.show_search_input = False
        self.search_row.classes(add="hidden")
        self._render_sessions()

    def _handle_rail_search(self) -> None:
        self.collapsed = False
        self.show_search_input = True
        self._update_classes()
        self._build_ui()
        if self.on_toggle_collapsed:
            self.on_toggle_collapsed(self.collapsed)

    def _handle_search(self, e: Any) -> None:
        self.search_filter = self.search_input.value or ""
        self._render_sessions()

    def _set_group_by(self, mode: str) -> None:
        self.group_by = mode
        self._build_ui()

    def _set_order_by(self, mode: str) -> None:
        self.order_by = mode
        self._build_ui()

    def _set_filter_archived(self, mode: str) -> None:
        self.filter_archived = mode
        self._build_ui()

    def _show_add_workspace_dialog(self) -> None:
        """DSH-parity interactive Directory Browser modal for adding/opening a workspace."""
        start_path = Path(self.active_workspace or ".")
        state: dict[str, Path] = {"current": start_path}

        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "mth-elevated p-5 w-[520px] max-w-[92vw] rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("folder_open", size="18px").classes("mth-ink-accent")
                    ui.label("Add workspace").classes(
                        "font-semibold text-sm mth-ink-primary"
                    )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            path_input = (
                ui.input(value=str(state["current"]), placeholder="/path/to/workspace")
                .props("dense outlined")
                .classes("w-full text-xs mth-font-mono")
            )

            dir_list = ui.column().classes(
                "w-full max-h-[260px] overflow-y-auto mth-recessed rounded-xl p-1.5 gap-0.5"
            )

            def _refresh_dirs(target: Path) -> None:
                state["current"] = target
                path_input.set_value(str(target))
                dir_list.clear()
                with dir_list:
                    parent = target.parent
                    if parent != target:
                        with (
                            ui.row()
                            .classes(
                                "w-full items-center gap-2 px-2.5 py-1.5 rounded-lg mth-row-hover cursor-pointer text-xs"
                            )
                            .on("click", lambda _, p=parent: _refresh_dirs(p))
                        ):
                            ui.icon("arrow_upward", size="14px").classes(
                                "mth-ink-muted"
                            )
                            ui.label("..").classes("mth-font-mono mth-ink-secondary")
                    subdirs: list[Path] = []
                    if self.on_list_dir is not None:
                        try:
                            listed = self.on_list_dir(str(target))
                            if isinstance(listed, list):
                                for entry in listed:
                                    if isinstance(entry, dict) and entry.get("is_dir"):
                                        name = str(entry.get("name") or "")
                                        if name and not name.startswith("."):
                                            subdirs.append(target / name)
                                    elif isinstance(entry, str) and entry:
                                        subdirs.append(target / entry)
                                subdirs.sort(key=lambda p: p.name.lower())
                                subdirs = subdirs[:60]
                        except Exception:
                            subdirs = []
                    if not subdirs:
                        ui.label("No subfolders").classes(
                            "text-xs mth-ink-muted px-3 py-4 text-center w-full"
                        )
                    for sub in subdirs:
                        with (
                            ui.row()
                            .classes(
                                "w-full items-center gap-2 px-2.5 py-1.5 rounded-lg mth-row-hover cursor-pointer text-xs"
                            )
                            .on("click", lambda _, p=sub: _refresh_dirs(p))
                        ):
                            ui.icon("folder", size="15px").style(
                                "color: var(--mg-accent-solar-text);"
                            )
                            ui.label(sub.name).classes(
                                "mth-font-mono mth-ink-primary truncate"
                            )

            _refresh_dirs(state["current"])

            def _submit() -> None:
                raw = (path_input.value or "").strip()
                if raw:
                    self.active_workspace = raw
                    self.create_new(workspace=raw)
                dialog.close()

            def _create_folder() -> None:
                with (
                    ui.dialog() as mk_dlg,
                    ui.card().classes("mth-elevated p-4 w-[320px] rounded-2xl gap-2"),
                ):
                    ui.label("Create new folder").classes(
                        "text-xs font-semibold mth-ink-primary"
                    )
                    name_in = (
                        ui.input(placeholder="folder-name")
                        .props("dense outlined autofocus")
                        .classes("w-full text-xs mth-font-mono")
                    )

                    def _do_mkdir() -> None:
                        fname = str(name_in.value or "").strip()
                        if (
                            fname
                            and "/" not in fname
                            and fname not in (".", "..")
                            and self.on_create_dir is not None
                        ):
                            target_dir = state["current"] / fname
                            try:
                                self.on_create_dir(str(target_dir))
                                _refresh_dirs(target_dir)
                            except Exception:
                                pass
                        mk_dlg.close()

                    with ui.row().classes("w-full justify-end gap-2 pt-1"):
                        ui.button("Cancel", on_click=mk_dlg.close).props(
                            "dense flat no-caps size=sm"
                        ).classes("mth-ink-secondary")
                        ui.button("Create", on_click=_do_mkdir).props(
                            "dense unelevated no-caps size=sm"
                        ).classes("mth-btn-accent px-3")
                mk_dlg.open()

            with ui.row().classes("w-full items-center justify-between pt-2"):
                with ui.row().classes("items-center gap-1.5"):
                    ui.button(
                        "Home",
                        on_click=lambda: _refresh_dirs(
                            Path(self.active_workspace or ".")
                        ),
                    ).props("dense flat no-caps size=sm").classes(
                        "mth-btn-neutral px-3"
                    )
                    ui.button(
                        "New folder",
                        icon="create_new_folder",
                        on_click=_create_folder,
                    ).props("dense flat no-caps size=sm").classes(
                        "mth-btn-neutral px-2.5"
                    )
                with ui.row().classes("items-center gap-2"):
                    ui.button("Cancel", on_click=dialog.close).props(
                        "dense flat no-caps size=sm"
                    ).classes("mth-ink-secondary")
                    ui.button("Select folder", on_click=_submit).props(
                        "dense unelevated no-caps size=sm"
                    ).classes("mth-btn-accent px-4")
        dialog.open()

    def _handle_pin(self, session_id: str) -> None:
        if self.on_pin_session:
            self.on_pin_session(session_id)
        self._render_sessions()

    def _handle_rename(self, session_id: str, new_title: str) -> None:
        if self.on_rename_session:
            self.on_rename_session(session_id, new_title)
        self._render_sessions()

    def _handle_fork(self, session_id: str) -> None:
        if self.on_fork_session:
            self.on_fork_session(session_id, None)
        self._render_sessions()

    def _handle_archive(self, session_id: str) -> None:
        if self.on_archive_session:
            self.on_archive_session(session_id)
        self._render_sessions()

    def _handle_delete_session(self, session_id: str) -> None:
        if self.on_delete_session:
            self.on_delete_session(session_id)
        self._render_sessions()

    def _handle_settings(self) -> None:
        if self.on_open_settings:
            self.on_open_settings()

    def _handle_shortcuts(self) -> None:
        if self.on_open_shortcuts:
            self.on_open_shortcuts()

    def _handle_navigate(self, target: str) -> None:
        self.active_view = target
        self._build_ui()
        if self.on_navigate:
            self.on_navigate(target)

    def _handle_theme_change(self, mode: str) -> None:
        if self.on_theme_change:
            self.on_theme_change(mode)

    def set_active_view(self, view: str) -> None:
        """Update the highlighted sidebar navigation item in-place without destroying slots."""
        self.active_view = view
        # Every more-section plugin maps to the one shared More row, so the
        # row is selected when the active view is any of them (per-id
        # toggling would let the last id clear the highlight).
        more_ids = {plugin.id for plugin in self.ui_plugins if plugin.section == "more"}
        for nav_id, row in self._nav_rows.items():
            if view == nav_id or (nav_id in more_ids and view in more_ids):
                row.classes(
                    remove="mth-ink-secondary mth-row-hover border-transparent",
                    add="mth-row-selected mth-ink-primary",
                )
            else:
                row.classes(
                    remove="mth-row-selected mth-ink-primary",
                    add="mth-ink-secondary mth-row-hover border-transparent",
                )

    def _unpin_panel(self, plugin_id: str) -> None:
        """Unpin a primary panel launcher into the More menu (DSH parity)."""
        if plugin_id == FIXED_PANEL_ID:
            return
        self.unpinned_panels.add(plugin_id)
        self._build_ui()

    def _pin_panel(self, plugin_id: str) -> None:
        """Re-pin a primary panel launcher back into the primary nav."""
        self.unpinned_panels.discard(plugin_id)
        self._build_ui()

    def toggle(self) -> None:
        """Toggle between expanded drawer and collapsed 56px rail."""
        self.collapsed = not self.collapsed
        self._update_classes()
        self._build_ui()
        if self.on_toggle_collapsed:
            self.on_toggle_collapsed(self.collapsed)

    def select(self, session_id: str) -> None:
        """Select and activate a session by id."""
        self.active_session_id = session_id
        self.active_view = "conversation"
        if self.collapsed:
            self._build_ui()
        else:
            self._render_sessions()
        if self.on_select_session:
            self.on_select_session(session_id)

    def create_new(self, workspace: str | None = None) -> None:
        """Trigger new session creation."""
        ws = workspace or self.active_workspace
        self.active_view = "conversation"
        if self.on_new_session:
            self.on_new_session(ws)
