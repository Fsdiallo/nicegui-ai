"""DSH-parity 3-Column Application Shell (`Sidebar 100vh | Center | Inspector/Panel`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from nicegui import ui

from .brand import PRODUCT_NAME
from .composer import ACTIVE_PLACEHOLDER, DEFAULT_PLACEHOLDER, MthComposer
from .inspector_drawer import MthInspectorDrawer
from .plugins import BUILTIN_UI_PLUGINS, MthUiPlugin, MthUiPluginRegistry
from .session_drawer import MthSessionDrawer
from .state import (
    MthAppState,
    MthAttachment,
    MthCapabilities,
    MthDeliverableItem,
    MthDiffItem,
    MthJobItem,
    MthRecommendationItem,
    MthSession,
    MthSharedTaskItem,
    MthSubagentItem,
    MthTodoItem,
    MthTrajectoryEntry,
    ToolExecutionStatus,
    iso_from_epoch,
    workspace_display_name,
)
from .stats_view import MthStatsView
from .theme import apply_font_sizes, apply_theme_mode, setup_mth_theme
from .timeline import MthTimeline, MthTrajectoryView
from .ui_bundles import (
    MthUiBundle,
    apply_mth_ui_bundles,
    discover_mth_ui_bundles,
)


class MthSessionPanel(ui.element):
    """Dockable right-gutter Session Panel (Environment, Subagents, Shared Tasks, Jobs)."""

    def __init__(
        self,
        state: MthAppState,
        on_close: Callable[[], Any] | None = None,
        on_kill_job: Callable[[str], Any] | None = None,
        on_recommendation_action: Callable[[MthRecommendationItem], Any] | None = None,
    ) -> None:
        super().__init__("aside")
        self.state = state
        self.on_close = on_close
        self.on_kill_job = on_kill_job
        self.on_recommendation_action = on_recommendation_action
        self.classes(
            "w-72 h-full mth-sidebar border-l mth-border-seam flex flex-col shrink-0 overflow-hidden"
        )
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full h-11 items-center justify-between px-3 border-b mth-border-seam shrink-0"
            ):
                with ui.row().classes("items-center gap-1.5"):
                    ui.icon("dashboard", size="16px").classes("mth-ink-accent")
                    ui.label("Session Panel").classes(
                        "text-xs font-semibold mth-ink-primary"
                    )
                ui.button(icon="close", on_click=self._handle_close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-secondary mth-row-hover")

            with ui.scroll_area().classes("w-full flex-grow p-3"):
                with ui.column().classes("w-full gap-3"):
                    with ui.column().classes(
                        "w-full mth-elevated rounded-2xl p-3 gap-1"
                    ):
                        ui.label("Environment").classes(
                            "text-xs font-semibold mth-ink-secondary"
                        )
                        with ui.row().classes("items-center gap-1.5 overflow-hidden"):
                            ui.icon("folder_open", size="14px").style(
                                "color: var(--mg-accent-solar-text);"
                            )
                            ui.label(self.state.workspace_root).classes(
                                "mth-font-mono text-xs mth-ink-primary truncate"
                            )

                    with ui.column().classes(
                        "w-full mth-elevated rounded-2xl p-3 gap-1.5"
                    ):
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label("Subagents").classes(
                                "text-xs font-semibold mth-ink-secondary"
                            )
                            ui.label(str(len(self.state.subagents))).classes(
                                "text-[10px] mth-font-mono mth-ink-muted mth-recessed px-1.5 py-0.2 rounded-full"
                            )
                        if not self.state.subagents:
                            ui.label("No active subagents").classes(
                                "text-xs mth-ink-muted"
                            )
                        else:
                            for sub in self.state.subagents[:5]:
                                dot_bg = (
                                    "var(--mg-accent-primary)"
                                    if sub.status == "running"
                                    else "var(--mg-status-pass-fg)"
                                )
                                with ui.row().classes(
                                    "w-full items-center justify-between text-xs"
                                ):
                                    with ui.row().classes(
                                        "items-center gap-1.5 overflow-hidden"
                                    ):
                                        ui.element("div").classes(
                                            "w-2 h-2 rounded-full shrink-0"
                                        ).style(f"background: {dot_bg};")
                                        ui.label(sub.title).classes(
                                            "mth-ink-primary truncate"
                                        )
                                    ui.label(f"{sub.duration_s:.0f}s").classes(
                                        "mth-font-mono text-[10px] mth-ink-muted"
                                    )

                    with ui.column().classes(
                        "w-full mth-elevated rounded-2xl p-3 gap-1.5"
                    ):
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label("Shared Tasks").classes(
                                "text-xs font-semibold mth-ink-secondary"
                            )
                            ui.label(str(len(self.state.shared_tasks))).classes(
                                "text-[10px] mth-font-mono mth-ink-muted mth-recessed px-1.5 py-0.2 rounded-full"
                            )
                        if not self.state.shared_tasks:
                            ui.label("No shared tasks").classes("text-xs mth-ink-muted")
                        else:
                            for task in self.state.shared_tasks[:5]:
                                with ui.row().classes(
                                    "w-full items-center justify-between text-xs"
                                ):
                                    ui.label(task.title).classes(
                                        "mth-ink-primary truncate"
                                    )
                                    ui.label(task.status).classes(
                                        "text-[10px] mth-font-mono mth-ink-secondary mth-recessed px-1.5 py-0.5 rounded"
                                    )

                    with ui.column().classes(
                        "w-full mth-elevated rounded-2xl p-3 gap-1.5"
                    ):
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label("Recommendations").classes(
                                "text-xs font-semibold mth-ink-secondary"
                            )
                            ui.label(str(len(self.state.recommendations))).classes(
                                "text-[10px] mth-font-mono mth-ink-muted mth-recessed px-1.5 py-0.2 rounded-full"
                            )
                        if not self.state.recommendations:
                            ui.label("No recommendations").classes(
                                "text-xs mth-ink-muted"
                            )
                        else:
                            for rec in self.state.recommendations[:5]:
                                with (
                                    ui.column()
                                    .classes(
                                        "w-full gap-0.5 rounded-lg px-2 py-1 mth-row-hover cursor-pointer"
                                        if rec.action
                                        else "w-full gap-0.5 px-2 py-1"
                                    )
                                    .on(
                                        "click",
                                        lambda _, item=rec: (
                                            self.on_recommendation_action(item)
                                            if self.on_recommendation_action is not None
                                            else None
                                        ),
                                    )
                                ):
                                    ui.label(rec.title).classes(
                                        "text-xs mth-ink-primary"
                                    )
                                    ui.label(rec.reason).classes(
                                        "text-[10px] mth-ink-muted"
                                    )

                    with ui.column().classes(
                        "w-full mth-elevated rounded-2xl p-3 gap-1.5"
                    ):
                        with ui.row().classes("w-full items-center justify-between"):
                            ui.label("Background Jobs").classes(
                                "text-xs font-semibold mth-ink-secondary"
                            )
                            ui.label(str(len(self.state.jobs))).classes(
                                "text-[10px] mth-font-mono mth-ink-muted mth-recessed px-1.5 py-0.2 rounded-full"
                            )
                        if not self.state.jobs:
                            ui.label("No background jobs").classes(
                                "text-xs mth-ink-muted"
                            )
                        else:
                            for job in self.state.jobs[:5]:
                                with ui.row().classes(
                                    "w-full items-center justify-between text-xs gap-1"
                                ):
                                    ui.label(job.command or job.job_id).classes(
                                        "mth-font-mono mth-ink-primary truncate flex-grow"
                                    )
                                    if job.status == "running" and self.on_kill_job:
                                        kill_cb = self.on_kill_job
                                        ui.button(
                                            "Stop",
                                            on_click=lambda _, jid=job.job_id, cb=kill_cb: (
                                                cb(jid)
                                            ),
                                        ).props("dense flat no-caps size=xs").classes(
                                            "text-[10px] mth-ink-danger"
                                        )

    def refresh(self) -> None:
        """Rebuild panel contents from current state."""
        self._build_ui()

    def _handle_close(self) -> None:
        if self.on_close:
            self.on_close()


class MthApp(ui.element):
    """Complete DSH-parity Shell Frame (`100vh Sidebar | Center Main | Inspector`)."""

    def __init__(
        self,
        state: MthAppState | None = None,
        animas_context: Any | None = None,
        ui_bundles: tuple[MthUiBundle, ...] = (),
        enabled_ui_bundles: tuple[str, ...] = (),
        on_send_prompt: Callable[[str], Any] | None = None,
        on_send_with_attachments: Callable[[str, list[dict[str, Any]]], Any]
        | None = None,
        on_abort_turn: Callable[[], Any] | None = None,
        on_run_terminal_command: Callable[[str], Any] | None = None,
        on_open_settings: Callable[[], Any] | None = None,
        on_open_shortcuts: Callable[[], Any] | None = None,
        on_navigate: Callable[[str], Any] | None = None,
        on_open_deliverable_host: Callable[[MthDeliverableItem], Any] | None = None,
        on_select_session: Callable[[str], Any] | None = None,
        on_new_session: Callable[[str], Any] | None = None,
        on_fork_session: Callable[[str, str | None], Any] | None = None,
        on_delete_session: Callable[[str], Any] | None = None,
        on_pin_session: Callable[[str], Any] | None = None,
        on_rename_session: Callable[[str, str], Any] | None = None,
        on_archive_session: Callable[[str], Any] | None = None,
        on_kill_job: Callable[[str], Any] | None = None,
        on_refresh_jobs: Callable[[], Any] | None = None,
        on_model_change: Callable[[str, str], Any] | None = None,
        on_permission_change: Callable[[str], Any] | None = None,
        on_preset_change: Callable[[str], Any] | None = None,
        on_plan_toggle: Callable[[bool], Any] | None = None,
        on_teamwork_toggle: Callable[[bool], Any] | None = None,
        on_feedback: Callable[[str, str], Any] | None = None,
        on_workspace_change: Callable[[str], Any] | None = None,
        on_mode_change: Callable[[str], Any] | None = None,
        on_retry_turn: Callable[[str], Any] | None = None,
        on_goal_change: Callable[[Any], Any] | None = None,
        on_approval_decision: Callable[[str, str], Any] | None = None,
        on_question_answer: Callable[[dict[str, Any]], Any] | None = None,
        on_refresh_changes: Callable[[], Any] | None = None,
        on_terminal_interrupt: Callable[[], Any] | None = None,
        on_list_dir: Callable[[str], Any] | None = None,
        on_create_dir: Callable[[str], Any] | None = None,
        on_recommendation_action: Callable[[MthRecommendationItem], Any] | None = None,
        on_copy_session_markdown: Callable[[], Any] | None = None,
        on_open_in_app: Callable[[str], Any] | None = None,
        on_read_file: Callable[[str], Any] | None = None,
        on_export_session: Callable[[], Any] | None = None,
        on_action_card_act: Callable[[str, str], Any] | None = None,
        on_voice_audio: Callable[[str], Any] | None = None,
        on_read_aloud: Callable[[str], Any] | None = None,
        on_draft_change: Callable[[str, str], Any] | None = None,
        on_command_invoke: Callable[[str, str], Any] | None = None,
        on_theme_change: Callable[[str], Any] | None = None,
        on_refresh_stats: Callable[[], Any] | None = None,
        on_refresh_forge: Callable[[], Any] | None = None,
        on_create_worktree: Callable[[str, str], Any] | None = None,
        on_enter_worktree: Callable[[str], Any] | None = None,
        on_exit_worktree: Callable[[bool], Any] | None = None,
        on_remove_worktree: Callable[[str], Any] | None = None,
        on_rerun_checks: Callable[[int | None], Any] | None = None,
        on_refresh_timeline: Callable[[], Any] | None = None,
        on_annotate_timeline: Callable[[str, str | None], Any] | None = None,
        on_refresh_inspector: Callable[[], Any] | None = None,
        build_version: str | None = None,
    ) -> None:
        super().__init__("div")
        self.state = state or MthAppState()
        self.ui_plugins = MthUiPluginRegistry()
        self.ui_bundle_service = None
        if animas_context is not None:
            from .plugins import builtins

            def _builtin_provider(
                ctx: Any, registry: MthUiPluginRegistry
            ) -> tuple[MthUiPlugin, ...]:
                del ctx, registry
                return builtins()

            base_bundle = MthUiBundle(
                id="magimoire-base-ui",
                title="Magimoire Base UI",
                providers=(_builtin_provider,),
            )
            all_bundles = (
                base_bundle,
                *discover_mth_ui_bundles(),
                *ui_bundles,
            )
            registered_ids: set[str] = set()
            self.ui_bundle_service = apply_mth_ui_bundles(
                animas_context,
                registry=self.ui_plugins,
                bundles=all_bundles,
            )
            requested_ids = set(enabled_ui_bundles) if enabled_ui_bundles else None
            for bundle in all_bundles:
                if bundle.id in registered_ids:
                    continue
                registered_ids.add(bundle.id)
                self.ui_bundle_service.register(bundle)
                if bundle.enabled and (
                    requested_ids is None or bundle.id in requested_ids
                ):
                    self.ui_bundle_service.mount(bundle.id)
        else:
            for plugin in BUILTIN_UI_PLUGINS:
                self.ui_plugins.register(plugin)
            self.ui_plugins.discover()
        self.on_workspace_change = on_workspace_change
        self.on_mode_change = on_mode_change
        self.on_retry_turn = on_retry_turn
        self.on_goal_change = on_goal_change
        self.on_approval_decision = on_approval_decision
        self.on_question_answer = on_question_answer
        self.on_refresh_changes = on_refresh_changes
        self.on_terminal_interrupt = on_terminal_interrupt
        self.on_list_dir = on_list_dir
        self.on_read_file = on_read_file
        self.on_export_session = on_export_session
        self.on_action_card_act = on_action_card_act
        self.on_voice_audio = on_voice_audio
        self.on_read_aloud = on_read_aloud
        self.on_draft_change = on_draft_change
        self.on_command_invoke = on_command_invoke
        self.on_theme_change = on_theme_change
        self._draft_key: str | None = None
        self.on_refresh_stats = on_refresh_stats
        self.on_refresh_forge = on_refresh_forge
        self.on_create_worktree = on_create_worktree
        self.on_enter_worktree = on_enter_worktree
        self.on_exit_worktree = on_exit_worktree
        self.on_remove_worktree = on_remove_worktree
        self.on_rerun_checks = on_rerun_checks
        self.on_refresh_timeline = on_refresh_timeline
        self.on_annotate_timeline = on_annotate_timeline
        self.on_refresh_inspector = on_refresh_inspector
        self.on_send_prompt = on_send_prompt
        self.on_send_with_attachments = on_send_with_attachments
        self.on_abort_turn = on_abort_turn
        self.on_run_terminal_command = on_run_terminal_command
        self.on_open_settings = on_open_settings or self._open_settings_dialog
        self.on_open_shortcuts = on_open_shortcuts or self._open_shortcuts_dialog
        self.on_navigate = on_navigate or self._handle_navigate
        self.on_open_deliverable_host = on_open_deliverable_host
        self.on_select_session = on_select_session
        self.on_new_session = on_new_session
        self.on_fork_session = on_fork_session
        self.on_delete_session = on_delete_session
        self.on_pin_session = on_pin_session
        self.on_rename_session = on_rename_session
        self.on_archive_session = on_archive_session
        self.on_kill_job = on_kill_job
        self.on_refresh_jobs = on_refresh_jobs
        self.on_model_change = on_model_change
        self.on_permission_change = on_permission_change
        self.on_preset_change = on_preset_change
        self.on_plan_toggle = on_plan_toggle
        self.on_teamwork_toggle = on_teamwork_toggle
        self.on_feedback = on_feedback
        self.on_create_dir = on_create_dir
        self.on_recommendation_action = on_recommendation_action
        self.on_copy_session_markdown = on_copy_session_markdown
        self.on_open_in_app = on_open_in_app
        self.open_in_apps: list[dict[str, Any]] = []
        self.shell_view = "conversation"
        self.build_version = build_version

        self.classes(
            "w-full h-screen overflow-hidden flex flex-row flex-nowrap mth-canvas"
        )
        setup_mth_theme(self.state.theme_mode)
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            # 1. Left Column: Full-height 100vh Sidebar
            self.session_drawer = MthSessionDrawer(
                sessions=self.state.sessions,
                active_session_id=self.state.active_session_id,
                collapsed=self.state.sidebar_collapsed,
                active_workspace=self.state.workspace_root,
                ui_plugins=self.ui_plugins.navigation(),
                capabilities=self.state.capabilities,
                on_select_session=self._handle_session_select,
                on_new_session=self._handle_new_session,
                on_pin_session=self._handle_pin_session,
                on_rename_session=self._handle_rename_session,
                on_fork_session=lambda sid, _tid: self._handle_fork_session(sid),
                on_archive_session=self._handle_archive_session,
                on_delete_session=self._handle_delete_session,
                on_toggle_collapsed=self._handle_sidebar_toggle,
                on_open_settings=self.on_open_settings,
                on_open_shortcuts=self.on_open_shortcuts,
                on_navigate=self.on_navigate,
                on_theme_change=(
                    self.on_theme_change
                    or (lambda m: self.apply_settings(theme_mode=m))
                ),
                on_list_dir=self.on_list_dir,
                on_create_dir=self.on_create_dir,
                connection_status=self.state.connection_status,
                build_version=self.build_version,
            )

            # 2. Center Column: Conditional Conversation Header + Timeline/Inline Views + Composer
            with ui.column().classes(
                "flex-grow h-full relative overflow-hidden flex flex-col justify-between min-w-0 mth-canvas"
            ):
                # 2a. Conversation Header (No redundant global brand bar; shows title/tabs on active turns)
                self.conversation_header = ui.column().classes(
                    "w-full shrink-0 px-4 pt-2 pb-1 gap-1"
                )
                with self.conversation_header:
                    with ui.row().classes(
                        "w-full items-center justify-between flex-nowrap min-h-[36px]"
                    ):
                        # Left cluster: Session Title + Mode selector (hidden cleanly on blank Hero)
                        self.header_left_cluster = ui.row().classes(
                            "items-center gap-2 min-w-0 flex-nowrap"
                        )
                        with self.header_left_cluster:
                            self.sidebar_toggle_btn = (
                                ui.button(icon="menu", on_click=self.toggle_sidebar)
                                .props("dense flat round size=sm")
                                .classes("mth-ink-secondary mth-row-hover md:hidden")
                            )
                            active_sess = self.state.get_active_session()
                            self.title_label = ui.label(
                                active_sess.title
                                if active_sess
                                else f"{PRODUCT_NAME} Session"
                            ).classes(
                                "text-sm font-semibold mth-ink-primary truncate max-w-md"
                            )
                            self.status_badge = ui.label("Idle").classes(
                                "hidden text-[10px] mth-font-mono mth-ink-muted mth-recessed px-1.5 py-0.5 rounded-full whitespace-nowrap shrink-0"
                            )
                            self._sync_status_badge()
                            self.workspace_chooser = (
                                ui.button(
                                    workspace_display_name(self.state.workspace_root),
                                    icon="folder",
                                    on_click=self._open_workspace_chooser,
                                )
                                .props("dense borderless no-caps")
                                .classes(
                                    "text-[11px] mth-font-mono mth-ink-secondary mth-row-hover mth-recessed rounded-lg px-2 shrink-0"
                                )
                            )
                            self.mode_chooser = (
                                ui.button(
                                    self.state.work_details_mode.title(),
                                    icon="tune",
                                    on_click=self._open_mode_chooser,
                                )
                                .props("dense borderless no-caps")
                                .classes(
                                    "text-[11px] mth-font-mono mth-ink-secondary mth-row-hover mth-recessed rounded-lg px-2 shrink-0"
                                )
                            )
                        # Right cluster (DSH active-header order): Session Panel,
                        # More actions, Open right sidebar. Background jobs live
                        # inside the Session Panel / inspector, not the header.
                        # ml-auto right-anchors these controls even when the left
                        # cluster is hidden on the blank hero (parity with dsh).
                        with ui.row().classes(
                            "ml-auto items-center gap-1 shrink-0 flex-nowrap"
                        ):
                            self.session_panel_btn = (
                                ui.button(
                                    icon="dashboard",
                                    on_click=self.toggle_session_panel,
                                )
                                .props("dense flat round size=sm")
                                .classes("mth-ink-secondary mth-row-hover")
                            )
                            with self.session_panel_btn:
                                ui.tooltip("Toggle session panel").classes("text-xs")

                            with (
                                ui.button(icon="more_horiz")
                                .props("dense flat round size=sm")
                                .classes("mth-ink-secondary mth-row-hover")
                                .tooltip("More options")
                            ) as self.more_menu_btn:
                                with ui.menu().classes(
                                    "mth-menu-surface p-1.5 min-w-[200px]"
                                ):
                                    ui.menu_item(
                                        "Toggle Light / Dark Theme",
                                        on_click=self.toggle_theme,
                                    ).classes(
                                        "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                    )
                                    ui.menu_item(
                                        "Toggle Coding Tools",
                                        on_click=lambda: self.apply_settings(
                                            coding_tools=not self.state.coding_tools
                                        ),
                                    ).classes(
                                        "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                    )
                                    ui.menu_item(
                                        "Download session log",
                                        on_click=self._handle_export,
                                    ).classes(
                                        "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                    )
                                    if self.on_copy_session_markdown is not None:
                                        ui.menu_item(
                                            "Copy Session as Markdown",
                                            on_click=self._handle_copy_session_markdown,
                                        ).classes(
                                            "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                        )
                                    self._open_in_slot = ui.column().classes(
                                        "w-full gap-0"
                                    )
                                    self._render_open_in_slot()
                                    if self.on_feedback is not None:
                                        ui.menu_item(
                                            "Feedback",
                                            on_click=self._open_feedback_dialog,
                                        ).classes(
                                            "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                        )
                                    if self.on_navigate is not None:
                                        nav_cb = self.on_navigate
                                        ui.separator().classes("my-1 opacity-30")
                                        for ui_plugin in self.ui_plugins.navigation():
                                            ui.menu_item(
                                                ui_plugin.title,
                                                on_click=lambda cb=nav_cb, pid=ui_plugin.id: (
                                                    cb(pid)
                                                ),
                                            ).classes(
                                                "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                            )
                                    ui.separator().classes("my-1 opacity-30")
                                    if self.on_open_shortcuts is not None:
                                        ui.menu_item(
                                            "Keyboard Shortcuts (Ctrl+/)",
                                            on_click=self.on_open_shortcuts,
                                        ).classes(
                                            "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                        )
                                    if self.on_open_settings is not None:
                                        ui.menu_item(
                                            "Settings (Ctrl+,)",
                                            on_click=self.on_open_settings,
                                        ).classes(
                                            "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
                                        )

                            self.inspector_toggle_btn = (
                                ui.button(
                                    icon="vertical_split",
                                    on_click=self.toggle_inspector,
                                )
                                .props("dense flat round size=sm")
                                .classes("mth-ink-secondary mth-row-hover")
                            )
                            with self.inspector_toggle_btn:
                                ui.tooltip("Toggle right sidebar").classes("text-xs")

                    # Row 2: DSH Underline Tabs (Chat | Trajectory) — shown on active coding conversations
                    self.view_tabs_row = ui.row().classes(
                        "w-full items-center gap-4 border-b mth-border-seam px-1"
                    )
                    with self.view_tabs_row:
                        self.chat_tab_btn = (
                            ui.button(
                                "Chat",
                                on_click=lambda: self.set_active_view("chat"),
                            )
                            .props("dense flat no-caps size=sm")
                            .classes("px-2 py-1 text-xs mth-tab-active")
                        )
                        self.trajectory_tab_btn = (
                            ui.button(
                                "Trajectory",
                                on_click=lambda: self.set_active_view("trajectory"),
                            )
                            .props("dense flat no-caps size=sm")
                            .classes("px-2 py-1 text-xs mth-tab-idle")
                        )
                        self.stats_tab_btn = (
                            ui.button(
                                "Stats",
                                on_click=lambda: self.set_active_view("stats"),
                            )
                            .props("dense flat no-caps size=sm")
                            .classes("px-2 py-1 text-xs mth-tab-idle")
                        )

                # 2b. Conversation Body Container
                self.conversation_body = ui.column().classes(
                    "w-full flex-grow overflow-hidden flex flex-col justify-between min-w-0"
                )
                with self.conversation_body:
                    self.timeline = MthTimeline(
                        on_fork_turn=self._handle_fork_turn,
                        on_edit_prompt=self._handle_edit_prompt,
                        on_feedback=self.on_feedback,
                        on_open_deliverable=self._handle_open_deliverable,
                        on_starter_prompt=self._handle_send,
                        on_select_workspace=lambda ws: self._handle_new_session(ws),
                        on_select_preset=self._handle_preset_change,
                        on_retry_turn=self._handle_retry_turn,
                        on_action_card_act=self.on_action_card_act,
                        on_read_aloud=self.on_read_aloud,
                        on_quote_turn=self._handle_quote_turn,
                        tts_available=self.state.capabilities.voice_tts,
                        workspace_name=self.state.workspace_root,
                        agent_preset=self.state.agent_preset,
                        work_details_mode=self.state.work_details_mode,
                    )
                    self.trajectory_view = MthTrajectoryView()
                    self.trajectory_view.set_visibility(False)
                    self.stats_view = MthStatsView(
                        on_refresh=self.on_refresh_stats,
                        on_context_window=self._handle_context_window,
                    )
                    self.stats_view.set_visibility(False)

                    self.composer_wrapper = ui.column().classes(
                        "w-full mx-auto z-10 shrink-0"
                    )
                    with self.composer_wrapper:
                        self.composer = MthComposer(
                            on_send=self._handle_send,
                            on_send_with_attachments=self._handle_send_with_attachments,
                            on_export=self._handle_export,
                            on_voice_audio=self.on_voice_audio,
                            on_draft_change=(
                                self._handle_draft_change
                                if self.on_draft_change is not None
                                else None
                            ),
                            on_command_invoke=self.on_command_invoke,
                            stt_available=self.state.capabilities.voice_stt,
                            on_abort=self._handle_abort,
                            on_model_change=self._handle_model_change,
                            on_permission_change=self._handle_permission_change,
                            on_preset_change=self._handle_preset_change,
                            agent_preset=self.state.agent_preset,
                            agent_presets=[],
                            on_plan_toggle=self._handle_plan_toggle,
                            on_teamwork_toggle=self.on_teamwork_toggle,
                            on_goal_change=self.on_goal_change,
                            metrics=self.state.metrics,
                            current_model=self.state.current_model,
                            available_models=self.state.available_models,
                            permission_preset=self.state.permission_preset,
                            context_occupancy=self.state.context_occupancy,
                        )

                # 2c. Inline Center Slot for Plugins / Automation tasks / Liveshare (keeps sidebar!)
                self.inline_view_container = ui.column().classes(
                    "w-full flex-grow overflow-y-auto px-6 py-5 hidden"
                )

            # 3. Optional Dockable Session Panel
            self.session_panel = MthSessionPanel(
                state=self.state,
                on_close=self.toggle_session_panel,
                on_kill_job=self.on_kill_job,
                on_recommendation_action=self._trigger_recommendation,
            )
            self.session_panel.set_visibility(self.state.session_panel_open)

            # 4. Right Sidebar: Inspector Drawer
            self.inspector_drawer = MthInspectorDrawer(
                workspace_root=self.state.workspace_root,
                active_diff=self.state.active_diff,
                on_close=self.toggle_inspector,
                on_file_select=self._handle_file_select,
                on_run_command=self.on_run_terminal_command,
                on_kill_job=self.on_kill_job,
                on_refresh_jobs=self.on_refresh_jobs,
                on_refresh_changes=self.on_refresh_changes,
                on_terminal_interrupt=self.on_terminal_interrupt,
                capabilities=self.state.capabilities,
                on_list_dir=self.on_list_dir,
                on_read_file=self.on_read_file,
                on_refresh_forge=self.on_refresh_forge,
                on_create_worktree=self.on_create_worktree,
                on_enter_worktree=self.on_enter_worktree,
                on_exit_worktree=self.on_exit_worktree,
                on_remove_worktree=self.on_remove_worktree,
                on_rerun_checks=self.on_rerun_checks,
                on_refresh_timeline=self.on_refresh_timeline,
                on_annotate_timeline=self.on_annotate_timeline,
                on_refresh_inspector=self.on_refresh_inspector,
            )
            self.inspector_drawer.set_visibility(self.state.inspector_open)

            self._sync_header_chrome()

    def _sync_header_chrome(self) -> None:
        """Keep DSH empty-hero centered above composer and anchor composer at bottom on turns."""
        active_sess = self.state.get_active_session()
        has_turns = bool(active_sess and active_sess.turns)
        self.header_left_cluster.set_visibility(has_turns)
        # DSH empty hero carries only the panel toggle top-right; the
        # session-panel and overflow controls join it once a turn exists.
        self.session_panel_btn.set_visibility(has_turns)
        self.more_menu_btn.set_visibility(has_turns)
        self.view_tabs_row.set_visibility(has_turns and self.state.coding_tools)
        # DSH composer hint copy switches hero -> active once turns exist
        # (a host-customized placeholder outside the two DSH strings is kept).
        current_placeholder = self.composer.input._props.get("placeholder")
        if current_placeholder in (DEFAULT_PLACEHOLDER, ACTIVE_PLACEHOLDER):
            self.composer.set_placeholder(
                ACTIVE_PLACEHOLDER if has_turns else DEFAULT_PLACEHOLDER
            )
        centered_hero = (not has_turns) and (self.state.active_view == "chat")
        self.timeline.set_centered_empty_mode(centered_hero)
        self.conversation_body.classes(
            replace=(
                "w-full flex-grow overflow-y-auto flex flex-col justify-center items-center min-w-0 pb-12"
                if centered_hero
                else "w-full flex-grow overflow-hidden flex flex-col justify-between min-w-0"
            )
        )
        # classes(replace=...) wipes the 'hidden' class; keep the body hidden
        # while an inline plugins/automations view owns the center pane.
        if not self.conversation_body.visible:
            self.conversation_body.classes(add="hidden")

    async def reconcile_ui_bundles(
        self, enabled_ids: tuple[str, ...]
    ) -> tuple[str, ...]:
        """Reconcile Animas-mounted UI bundles with a profile enablement set."""
        if self.ui_bundle_service is None:
            return ()
        return await self.ui_bundle_service.reconcile(enabled_ids)

    def set_shell_view(
        self,
        view: str,
        render_fn: Callable[[ui.column], None] | None = None,
    ) -> None:
        """Switch center pane between 'conversation' and inline nav pages ('plugins', 'automations', 'liveshare')."""
        self.shell_view = view
        self.session_drawer.set_active_view(view)
        if view == "conversation" or render_fn is None:
            self.inline_view_container.clear()
            self.inline_view_container.classes(add="hidden")
            self.conversation_header.set_visibility(True)
            self.conversation_body.set_visibility(True)
            self._sync_header_chrome()
            return
        self.conversation_header.set_visibility(False)
        self.conversation_body.set_visibility(False)
        self.inline_view_container.clear()
        self.inline_view_container.classes(remove="hidden")
        with self.inline_view_container:
            render_fn(self.inline_view_container)

    def set_active_view(self, view: str) -> None:
        """Switch center view between 'chat', 'trajectory', and 'stats'."""
        if view in ("trajectory", "stats"):
            self.state.active_view = view
        else:
            self.state.active_view = "chat"
        is_chat = self.state.active_view == "chat"
        is_traj = self.state.active_view == "trajectory"
        is_stats = self.state.active_view == "stats"
        self.timeline.set_visibility(is_chat)
        self.trajectory_view.set_visibility(is_traj)
        self.stats_view.set_visibility(is_stats)
        self.chat_tab_btn.classes(
            replace="px-2 py-1 text-xs mth-tab-active"
            if is_chat
            else "px-2 py-1 text-xs mth-tab-idle"
        )
        self.trajectory_tab_btn.classes(
            replace="px-2 py-1 text-xs mth-tab-active"
            if is_traj
            else "px-2 py-1 text-xs mth-tab-idle"
        )
        self.stats_tab_btn.classes(
            replace="px-2 py-1 text-xs mth-tab-active"
            if is_stats
            else "px-2 py-1 text-xs mth-tab-idle"
        )
        if is_stats and self.on_refresh_stats is not None:
            self.on_refresh_stats()
        self._sync_header_chrome()

    def _handle_context_window(self, window: int) -> None:
        """Publish the host stats context window to the composer's occupancy meter."""
        self.state.context_occupancy.context_window = window
        self.composer.update_context_occupancy(self.state.context_occupancy)

    def apply_capabilities(self, capabilities: MthCapabilities) -> None:
        """Apply live host capability flags to the inspector, session drawer, and voice chrome."""
        self.state.capabilities = capabilities
        self.inspector_drawer.set_capabilities(capabilities)
        self.session_drawer.set_capabilities(capabilities)
        self.composer.set_voice_available(capabilities.voice_stt)
        self.timeline.set_tts_available(capabilities.voice_tts)

    def set_browser_app_origin(self, origin: str) -> None:
        """Give the browser preview the app origin it must refuse."""
        self.inspector_drawer.browser_panel.app_origin = str(origin or "")

    def apply_settings(
        self,
        *,
        theme_mode: str | None = None,
        text_font_size: int | None = None,
        code_font_size: int | None = None,
        terminal_font_size: int | None = None,
        work_details_mode: str | None = None,
        busy_send_mode: str | None = None,
        performance_mode: str | None = None,
        coding_tools: bool | None = None,
    ) -> None:
        """Apply DSH-parity UI/UX settings live to the running shell."""
        if theme_mode is not None:
            self.state.theme_mode = theme_mode
            apply_theme_mode(theme_mode)
        if text_font_size is not None:
            self.state.text_font_size = text_font_size
        if code_font_size is not None:
            self.state.code_font_size = code_font_size
        if terminal_font_size is not None:
            self.state.terminal_font_size = terminal_font_size
        if any(
            v is not None for v in (text_font_size, code_font_size, terminal_font_size)
        ):
            apply_font_sizes(
                self.state.text_font_size,
                self.state.code_font_size,
                self.state.terminal_font_size,
            )
        if work_details_mode is not None:
            self.state.work_details_mode = work_details_mode
            self.mode_chooser.text = work_details_mode.title()
            self.timeline.set_work_details_mode(work_details_mode)
        if busy_send_mode is not None:
            self.state.busy_send_mode = busy_send_mode
            self.composer.set_busy_send_mode(busy_send_mode)
        if performance_mode is not None:
            self.state.performance_mode = performance_mode
        if coding_tools is not None:
            self.state.coding_tools = coding_tools
            self._sync_header_chrome()
            if not coding_tools and self.state.active_view == "trajectory":
                self.set_active_view("chat")

    def apply_ui_event(
        self, kind: str, payload: dict[str, Any], raw: dict[str, Any]
    ) -> None:
        """Ingest one normalized UI event into timeline, trajectory, and docks."""
        seq = int(raw.get("seq", 0))
        entry = MthTrajectoryEntry(
            seq=seq,
            kind=kind,
            title=str(
                payload.get("name") or payload.get("reason") or raw.get("type", kind)
            ),
            payload=dict(raw.get("payload", payload)),
        )
        entry_ts = iso_from_epoch(raw.get("time"))
        if entry_ts:
            entry.timestamp = entry_ts
        sess = self.state.get_active_session()
        if sess is not None:
            sess.trajectory.append(entry)
        self.trajectory_view.add_entry(entry)

        if kind == "user-message":
            self._apply_user_message(payload)
            return

        turn = self.state.get_active_turn()
        if turn is None:
            # Raw/turn-start carry no handler below and must not mint a
            # placeholder bubble. turn-end/usage still create one: error
            # surfacing and token accounting attach to it (shipped behavior).
            if kind in ("raw", "turn-start"):
                return
            turn = self.state.add_turn("(session stream)")
            self.timeline.render_turn(turn)
            self._sync_header_chrome()

        if kind == "text-delta":
            delta = str(payload.get("delta", ""))
            if delta:
                self.timeline.append_assistant_text(turn.turn_id, delta)
        elif kind == "reasoning-delta":
            delta = str(payload.get("delta", ""))
            if delta:
                self.timeline.append_reasoning(turn.turn_id, delta)
        elif kind == "tool-call":
            call_id = str(payload.get("callId", "")) or f"call-{seq}"
            name = str(payload.get("name", "tool"))
            raw_payload = raw.get("payload", {})
            args = (
                raw_payload.get("arguments", {})
                if isinstance(raw_payload, dict)
                else {}
            )
            if not isinstance(args, dict):
                args = {}
            tool = self.state.add_tool_call(turn.turn_id, call_id, name, args)
            self.timeline.add_tool_call(turn.turn_id, tool)
            if name == "todo_write" and isinstance(args.get("todos"), list):
                items = [
                    MthTodoItem(
                        id=str(t.get("id", idx)),
                        content=str(t.get("content", "")),
                        status=str(t.get("status", "pending")),
                    )
                    for idx, t in enumerate(args["todos"])
                    if isinstance(t, dict)
                ]
                self.state.todos = items
                self.composer.set_todos(items)
        elif kind == "tool-result":
            call_id = str(payload.get("callId", ""))
            content = str(payload.get("content", ""))
            raw_payload = raw.get("payload", {})
            raw_msg = (
                raw_payload.get("message", {}) if isinstance(raw_payload, dict) else {}
            )
            is_err = bool(
                (raw_msg.get("isError") if isinstance(raw_msg, dict) else False)
                or payload.get("isError")
            )
            status = (
                ToolExecutionStatus.FAILED if is_err else ToolExecutionStatus.COMPLETED
            )
            self.state.resolve_tool_call(call_id, content, status)
            self.timeline.resolve_tool_call(call_id, content, status)
        elif kind == "approval-request":
            # The durable requestId is both the panel key and the decision key;
            # the display-only callId stays in the raw payload.
            decision_id = (
                str(payload.get("requestId", ""))
                or str(payload.get("callId", ""))
                or f"appr-{seq}"
            )
            tool_name = str(payload.get("name", "tool"))
            reason = str(payload.get("reason", "")) or None
            detail = str(payload.get("command", "")) or None
            digest = str(payload.get("digest", "")) or None
            self.composer.show_approval(
                call_id=decision_id,
                tool_name=tool_name,
                reason=reason,
                command_detail=detail,
                digest=digest,
                on_allow=lambda cid: (
                    self.on_approval_decision(cid, "allow")
                    if self.on_approval_decision
                    else None
                ),
                on_allow_session=lambda cid: (
                    self.on_approval_decision(cid, "allow_session")
                    if self.on_approval_decision
                    else None
                ),
                on_reject=lambda cid: (
                    self.on_approval_decision(cid, "reject")
                    if self.on_approval_decision
                    else None
                ),
            )
        elif kind == "approval-decided":
            # The durable audit pair is authoritative: settle the local card.
            self.composer.clear_approval()
        elif kind == "user-question":
            qid = str(payload.get("questionId", "")) or f"q-{seq}"
            question = str(payload.get("question", ""))
            opts = payload.get("options")
            self.composer.show_user_question(
                question_id=qid,
                question=question,
                options=list(opts) if isinstance(opts, list) else None,
                on_answer=self.on_question_answer,
            )
        elif kind == "plan-review":
            title = str(payload.get("title", "Execution Plan"))
            summary = str(payload.get("summary", ""))
            plan_call_id = str(payload.get("callId", "")) or "plan"
            self.composer.show_plan_review(
                title=title,
                summary=summary,
                on_approve=lambda: (
                    self.on_approval_decision(plan_call_id, "approve")
                    if self.on_approval_decision
                    else None
                ),
                on_request_changes=lambda: (
                    self.on_approval_decision(plan_call_id, "request_changes")
                    if self.on_approval_decision
                    else None
                ),
            )
        elif kind == "file-changed":
            fpath = str(payload.get("path", ""))
            if fpath:
                self.timeline.add_deliverable(
                    turn.turn_id,
                    MthDeliverableItem(
                        file_path=fpath,
                        added_lines=int(payload.get("added", 0)),
                        removed_lines=int(payload.get("removed", 0)),
                        diff_text=str(payload.get("diff", "")),
                    ),
                )
        elif kind == "usage":
            in_tok = int(payload.get("inputTokens", 0))
            out_tok = int(payload.get("outputTokens", 0))
            total_tok = int(payload.get("totalTokens", in_tok + out_tok))
            turn.tokens_used = total_tok
            turn.uncached_input_tokens = in_tok
            turn.output_tokens = out_tok
            self._sync_metrics_from_turns()
            # context_window has one source: the host session.stats payload,
            # applied through _handle_context_window. Usage records carry
            # token counts only, never the window.
            self.state.context_occupancy.used_tokens = total_tok
            self.composer.update_context_occupancy(self.state.context_occupancy)
        elif kind == "error":
            err_msg = str(
                payload.get("message") or payload.get("error") or "Unknown error"
            )
            self.timeline.add_error(turn.turn_id, err_msg)
            self.composer.set_running(False)
            self.timeline.stop_running_tail()
        elif kind == "turn-end":
            reason = payload.get("reason")
            if isinstance(reason, dict):
                # Canonical shapes: error carries {"message", "code"} under
                # "error"; aborted carries a cause under "reason". Legacy
                # failure/message shapes are normalized upstream and never
                # emitted here, so they are not read.
                if reason.get("kind") == "error":
                    error = reason.get("error")
                    message = (
                        str(error.get("message") or "")
                        if isinstance(error, dict)
                        else ""
                    )
                    code = (
                        str(error.get("code") or "") if isinstance(error, dict) else ""
                    )
                    text = message or "Turn ended with error"
                    if code:
                        text = f"{text} ({code})"
                    self.timeline.add_error(turn.turn_id, text)
                elif reason.get("kind") == "aborted":
                    cause = reason.get("reason")
                    cause_text = ""
                    if isinstance(cause, dict):
                        raw_cause = cause.get("reason")
                        cause_text = (
                            str(raw_cause) if isinstance(raw_cause, str) else ""
                        )
                    elif isinstance(cause, str):
                        cause_text = cause
                    if cause_text:
                        self.timeline.add_error(
                            turn.turn_id, f"Turn aborted: {cause_text}"
                        )
                    # Category-only causes (user/parent/disposed) carry no
                    # text: a user-initiated stop is not an error banner,
                    # matching the silent completed/blocked convention.
            turn.is_deliberating = False
            self.composer.set_running(False)
            self.timeline.stop_running_tail()
            self.timeline.set_reasoning_running(turn.turn_id, False)
            self._sync_metrics_from_turns()
            nxt = self.composer.pop_next_queued()
            if nxt is not None:
                self._handle_send(nxt.text)

    def sync_sessions(self) -> None:
        """Synchronize session drawer and header with current state."""
        self.session_drawer.sessions = self.state.sessions
        self.session_drawer.active_session_id = self.state.active_session_id
        self.session_drawer._render_sessions()
        active = self.state.get_active_session()
        self.title_label.set_text(active.title if active else f"{PRODUCT_NAME} Session")
        self._sync_header_chrome()

    def update_jobs(self, jobs: list[MthJobItem]) -> None:
        """Update background jobs in the Session Panel and Right Inspector.

        DSH keeps jobs inside the Session Panel (no header jobs button), so
        refreshes land there and in the inspector's jobs surface only.
        """
        self.state.jobs = list(jobs)
        self.inspector_drawer.update_jobs(self.state.jobs)
        self.session_panel.refresh()

    def update_subagents(self, rows: list[dict[str, Any]]) -> None:
        """Replace the Session Panel's subagent rows with a host-provided snapshot."""
        self.state.subagents = [
            MthSubagentItem(
                session_id=str(row.get("id", "")),
                title=str(row.get("name", "") or row.get("id", "")),
                status=str(row.get("status", "running")),
            )
            for row in rows
            if isinstance(row, dict)
        ]
        self.session_panel.refresh()

    def update_shared_tasks(self, rows: list[dict[str, Any]]) -> None:
        """Replace the Session Panel's shared task rows with a host-provided snapshot."""
        self.state.shared_tasks = [
            MthSharedTaskItem(
                task_id=str(row.get("id", "")),
                title=str(row.get("subject", "") or row.get("title", "")),
                status=str(row.get("status", "pending")),
                owner=str(row.get("owner", "") or ""),
                description=str(row.get("description", "") or ""),
            )
            for row in rows
            if isinstance(row, dict)
        ]
        self.session_panel.refresh()

    def update_recommendations(self, rows: list[dict[str, Any]]) -> None:
        """Replace Session Panel recommendations with a host-derived snapshot."""
        self.state.recommendations = [
            MthRecommendationItem(
                id=str(row.get("id", "")),
                title=str(row.get("title", "") or row.get("id", "")),
                reason=str(row.get("reason", "")),
                action=str(row.get("action", "")),
            )
            for row in rows
            if isinstance(row, dict)
        ]
        self.session_panel.refresh()

    def _handle_navigate(self, view: str) -> None:
        """Route standalone sidebar destinations to live inline work surfaces."""
        plugin = self.ui_plugins.get(view)
        if plugin is None:
            self.set_shell_view("conversation")
            return

        def _render(container: ui.column) -> None:
            with container:
                with ui.row().classes(
                    "w-full max-w-[980px] mx-auto items-center justify-between mb-4"
                ):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon(plugin.icon, size="20px").classes("mth-ink-accent")
                        ui.label(plugin.title).classes(
                            "text-lg font-semibold mth-ink-primary"
                        )
                    ui.button(
                        "Back to Chat",
                        icon="chat",
                        on_click=lambda: self.set_shell_view("conversation"),
                    ).props("dense flat no-caps size=sm").classes(
                        "mth-btn-neutral px-3"
                    )
                plugin.render(self, container)

        self.set_shell_view(plugin.id, _render)

    def _open_settings_dialog(self) -> None:
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "mth-elevated p-5 w-[620px] max-w-[92vw] rounded-2xl gap-4"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Settings").classes("text-base font-semibold mth-ink-primary")
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=sm"
                ).classes("mth-ink-muted")

            ui.radio(
                {"dark": "Dark", "light": "Light", "system": "System"},
                value=self.state.theme_mode,
                on_change=lambda e: self.apply_settings(theme_mode=str(e.value)),
            ).props("inline")

            ui.separator().classes("opacity-30")
            ui.label("Work Details").classes("text-xs font-semibold mth-ink-secondary")
            ui.select(
                options=["compact", "standard", "detailed", "verbose"],
                value=self.state.work_details_mode,
                on_change=lambda e: self.apply_settings(work_details_mode=str(e.value)),
            ).props("dense outlined").classes("w-full")

            ui.separator().classes("opacity-30")
            ui.label("Busy Send Mode").classes(
                "text-xs font-semibold mth-ink-secondary"
            )
            ui.select(
                options={"queue": "Queue", "steer": "Steer"},
                value=self.state.busy_send_mode,
                on_change=lambda e: self.apply_settings(busy_send_mode=str(e.value)),
            ).props("dense outlined").classes("w-full")

            ui.label("Typography").classes("text-xs font-semibold mth-ink-secondary")
            ui.slider(
                min=10,
                max=22,
                value=self.state.text_font_size,
                step=1,
                on_change=lambda e: self.apply_settings(text_font_size=int(e.value)),
            ).props("label-always")

            ui.switch(
                "Coding tools",
                value=self.state.coding_tools,
                on_change=lambda e: self.apply_settings(coding_tools=bool(e.value)),
            )

            with ui.row().classes("w-full justify-end"):
                ui.button("Done", on_click=dialog.close).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-4")

        dialog.open()

    def _open_shortcuts_dialog(self) -> None:
        shortcuts = [
            ("New session", "Ctrl+N"),
            ("Toggle sidebar", "Ctrl+B"),
            ("Search", "Ctrl+F"),
            ("Settings", "Ctrl+,"),
            ("Keyboard shortcuts", "Ctrl+/"),
            ("Send message", "Enter"),
            ("New line", "Shift+Enter"),
        ]
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "mth-elevated p-5 w-[460px] max-w-[92vw] rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Keyboard Shortcuts").classes(
                    "text-base font-semibold mth-ink-primary"
                )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=sm"
                ).classes("mth-ink-muted")
            for label, keys in shortcuts:
                with ui.row().classes(
                    "w-full items-center justify-between py-1.5 border-b mth-border-seam"
                ):
                    ui.label(label).classes("text-xs mth-ink-primary")
                    ui.label(keys).classes(
                        "text-[11px] mth-font-mono mth-recessed px-2 py-1 rounded-lg mth-ink-secondary"
                    )
        dialog.open()

    def toggle_theme(self) -> str:
        """Toggle between light and dark theme modes."""
        next_mode = "light" if self.state.theme_mode == "dark" else "dark"
        if self.on_theme_change is not None:
            self.on_theme_change(next_mode)
        else:
            self.apply_settings(theme_mode=next_mode)
        return next_mode

    def toggle_sidebar(self) -> None:
        """Toggle left sidebar between collapsed rail and expanded drawer."""
        self.session_drawer.toggle()

    def _handle_sidebar_toggle(self, collapsed: bool) -> None:
        self.state.sidebar_collapsed = collapsed

    def toggle_inspector(self) -> None:
        """Toggle right inspector panel visibility."""
        is_open = self.state.toggle_inspector()
        self.inspector_drawer.set_visibility(is_open)

    def toggle_session_panel(self) -> None:
        """Toggle right-gutter session panel visibility."""
        is_open = self.state.toggle_session_panel()
        self.session_panel.refresh()
        self.session_panel.set_visibility(is_open)

    def show_diff(self, diff_item: MthDiffItem) -> None:
        """Open inspector and display a unified diff."""
        self.state.set_active_diff(diff_item)
        self.inspector_drawer.show_diff(diff_item)
        self.inspector_drawer.set_visibility(True)

    def _handle_open_deliverable(self, item: MthDeliverableItem) -> None:
        if self.on_open_deliverable_host is not None:
            self.on_open_deliverable_host(item)
            return
        self.show_diff(
            MthDiffItem(
                file_path=item.file_path,
                diff_text=item.diff_text,
                added_lines=item.added_lines,
                removed_lines=item.removed_lines,
            )
        )

    def _handle_model_change(self, model: str, effort: str) -> None:
        self.state.set_model(model)
        self.state.set_reasoning_effort(effort)
        if self.on_model_change:
            self.on_model_change(model, effort)

    def set_agent_presets(
        self, presets: list[dict[str, Any]], *, current: str | None = None
    ) -> None:
        """Apply the host preset roster to the composer and the hero seat."""
        if current is not None:
            self.state.agent_preset = current
        self.composer.set_agent_presets(presets, current=self.state.agent_preset)
        self.timeline.set_agent_presets(presets, current=self.state.agent_preset)

    def _handle_preset_change(self, preset: str) -> None:
        self.state.agent_preset = preset
        self.timeline.agent_preset = preset
        self.composer.agent_preset = preset
        if self.on_preset_change is not None:
            self.on_preset_change(preset)

    def _handle_permission_change(self, preset: str) -> None:
        self.state.set_permission_preset(preset)
        if self.on_permission_change:
            self.on_permission_change(preset)

    def _handle_plan_toggle(self, plan_mode: bool) -> None:
        self.state.plan_mode = plan_mode
        if self.on_plan_toggle:
            self.on_plan_toggle(plan_mode)

    def _status_label_and_ink(self, sess: MthSession) -> tuple[str, str]:
        return {
            "idle": ("Idle", "mth-ink-muted"),
            "running": ("Active", "mth-ink-accent"),
            "failed": ("Error", "mth-ink-danger"),
        }.get(sess.status, ("Idle", "mth-ink-muted"))

    def _sync_status_badge(self) -> None:
        """Render the DSH-style session status pill next to the session title."""
        base = "text-[10px] mth-font-mono mth-recessed px-1.5 py-0.5 rounded-full whitespace-nowrap shrink-0"
        sess = self.state.get_active_session()
        if not sess:
            self.status_badge.text = ""
            self.status_badge.classes(replace=base + " mth-ink-muted")
            self.status_badge.classes(add="hidden")
            return
        label, ink = self._status_label_and_ink(sess)
        self.status_badge.text = label
        self.status_badge.classes(replace=base + " " + ink)
        self.status_badge.classes(remove="hidden")

    def _open_workspace_chooser(self) -> None:
        """Open the directory browser and persist the chosen workspace."""
        from pathlib import Path

        start_path = Path(self.state.workspace_root or ".")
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
                    ui.label("Choose workspace").classes(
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
                    self.set_workspace_root(raw)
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
                            Path(self.state.workspace_root or ".")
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

    def _open_mode_chooser(self) -> None:
        """Open the work-details mode menu mirroring Settings."""
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "mth-elevated p-4 w-[320px] max-w-[92vw] rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Work details mode").classes(
                    "text-sm font-semibold mth-ink-primary"
                )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            def _choose(chosen_mode: str) -> None:
                self.set_work_details_mode(chosen_mode)
                dialog.close()

            for mode in ("compact", "standard", "detailed", "verbose"):
                active = self.state.work_details_mode == mode
                with (
                    ui.row()
                    .classes(
                        "w-full items-center justify-between gap-3 mth-row-hover rounded-lg px-3 py-1.5 text-xs cursor-pointer"
                    )
                    .on("click", lambda _, m=mode: _choose(m))
                ):
                    ui.label(mode.title()).classes(
                        "font-medium mth-ink-primary" if active else "mth-ink-secondary"
                    )
                    if active:
                        ui.icon("check", size="14px").classes("mth-ink-accent")
            dialog.open()

    def set_workspace_root(self, path: str) -> None:
        """Update the active workspace root, header chooser, and inspector file tree."""
        self.state.workspace_root = path
        self.workspace_chooser.text = workspace_display_name(path)
        self.inspector_drawer.set_workspace_root(path)
        if self.on_workspace_change:
            self.on_workspace_change(path)

    def set_work_details_mode(self, mode: str) -> None:
        """Update the work details mode and surface it in the header chooser."""
        self.state.work_details_mode = mode
        self.mode_chooser.text = mode.title()
        self.timeline.set_work_details_mode(mode)
        if self.on_mode_change:
            self.on_mode_change(mode)

    def _handle_session_select(self, session_id: str) -> None:
        self.set_shell_view("conversation")
        self.state.active_session_id = session_id
        sess = self.state.get_active_session()
        if sess:
            sess.unread = False
            self.title_label.set_text(sess.title)
            self.timeline.render_session(sess)
            self.trajectory_view.set_entries(sess.trajectory)
        self._sync_metrics_from_turns()
        self._sync_header_chrome()
        self._sync_status_badge()
        if self.on_select_session:
            self.on_select_session(session_id)

    def _handle_new_session(self, workspace: str = "default") -> None:
        self.set_shell_view("conversation")
        new_sess = self.state.create_session(workspace=workspace)
        self.session_drawer.sessions = self.state.sessions
        self.session_drawer.active_session_id = new_sess.id
        self.session_drawer.active_workspace = new_sess.workspace
        self.session_drawer._render_sessions()
        self.title_label.set_text(new_sess.title)
        self.timeline.render_session(new_sess)
        self.trajectory_view.set_entries(new_sess.trajectory)
        self._sync_metrics_from_turns()
        self._sync_header_chrome()
        self._sync_status_badge()
        if self.on_new_session:
            self.on_new_session(workspace)

    def _handle_pin_session(self, session_id: str) -> None:
        self.state.pin_session(session_id)
        if self.on_pin_session:
            self.on_pin_session(session_id)

    def _handle_rename_session(self, session_id: str, new_title: str) -> None:
        self.state.rename_session(session_id, new_title)
        if self.state.active_session_id == session_id:
            self.title_label.set_text(new_title)
        if self.on_rename_session:
            self.on_rename_session(session_id, new_title)

    def _handle_fork_session(self, session_id: str) -> None:
        forked = self.state.fork_session(session_id)
        if forked:
            self.set_shell_view("conversation")
            self.session_drawer.sessions = self.state.sessions
            self.session_drawer.active_session_id = forked.id
            self.session_drawer._render_sessions()
            self.title_label.set_text(forked.title)
            self.timeline.render_session(forked)
            self.trajectory_view.set_entries(forked.trajectory)
            self._sync_header_chrome()
            self._sync_status_badge()
        if self.on_fork_session:
            self.on_fork_session(session_id, None)

    def _handle_archive_session(self, session_id: str) -> None:
        self.state.archive_session(session_id)
        if self.on_archive_session:
            self.on_archive_session(session_id)

    def _handle_delete_session(self, session_id: str) -> None:
        self.state.delete_session(session_id)
        self.session_drawer.sessions = self.state.sessions
        self.session_drawer.active_session_id = self.state.active_session_id
        self.session_drawer._render_sessions()
        active = self.state.get_active_session()
        self.title_label.set_text(active.title if active else f"{PRODUCT_NAME} Session")
        self.timeline.render_session(active)
        self.trajectory_view.set_entries(active.trajectory if active else [])
        self._sync_header_chrome()
        self._sync_status_badge()
        if self.on_delete_session:
            self.on_delete_session(session_id)

    def _handle_quote_turn(self, formatted_quote: str) -> None:
        """Insert a quoted turn excerpt into the composer draft."""
        self.composer.insert_quote_draft(formatted_quote)

    def _handle_draft_change(self, text: str) -> None:
        """Forward a composer draft change keyed by the active session.

        A hero ("new") draft whose send creates the session clears under the
        new session id, so the originating key is cleared too.
        """
        if self.on_draft_change is not None:
            key = self.state.active_session_id or "new"
            if text:
                self._draft_key = key
                self.on_draft_change(key, text)
                return
            self.on_draft_change(key, "")
            if self._draft_key is not None and self._draft_key != key:
                self.on_draft_change(self._draft_key, "")
            self._draft_key = None

    def _handle_file_select(self, file_path: str) -> None:
        self.inspector_drawer.show_file(file_path)

    def _apply_user_message(self, payload: dict[str, Any]) -> None:
        """Attach a projected user turn with its real prompt text and time.

        Live sends already rendered an optimistic bubble (same text while
        deliberating) — adopt nothing. A placeholder turn created by an
        earlier content event adopts the real text in place. Anything else
        is a replayed/next turn and gets a fresh bubble.
        """
        text = str(payload.get("text", ""))
        if not text:
            return
        created_at = iso_from_epoch(payload.get("time"))
        turn = self.state.get_active_turn()
        if turn is not None and turn.user_text == text and turn.is_deliberating:
            return
        if (
            turn is not None
            and turn.user_text == "(session stream)"
            and not turn.assistant_text
            and not turn.tool_calls
        ):
            turn.user_text = text
            if created_at:
                turn.created_at = created_at
            self.timeline.update_turn_prompt(turn)
            return
        turn = self.state.add_turn(text, created_at=created_at)
        self.timeline.render_turn(turn)
        self._sync_header_chrome()

    def _sync_metrics_from_turns(self) -> None:
        """Recompute global metrics from the active session's turns.

        Turn usage fields are assigned (not accumulated) per turn, so deriving
        the totals makes replay idempotent and per-session: switching
        sessions shows that session's own sums instead of a process-wide
        accumulator that inflates on every replay.
        """
        session = self.state.get_active_session()
        turns = session.turns if session is not None else []
        metrics = self.state.metrics
        metrics.turns = len(turns)
        metrics.uncached_input_tokens = sum(t.uncached_input_tokens for t in turns)
        metrics.cache_read_tokens = sum(t.cache_read_tokens for t in turns)
        metrics.cache_write_tokens = sum(t.cache_write_tokens for t in turns)
        metrics.output_tokens = sum(t.output_tokens for t in turns)
        self.composer.update_metrics(metrics)

    def _handle_send(self, text: str) -> None:
        if self.on_send_prompt:
            self.on_send_prompt(text)
        turn = self.state.add_turn(text)
        turn.is_deliberating = True
        self.timeline.render_turn(turn)
        self.timeline.start_running_tail("Thinking...")
        self.composer.set_running(True)
        self._sync_header_chrome()

    def _handle_export(self) -> None:
        """Export the active session trace through the host callback."""
        if self.on_export_session is not None:
            self.on_export_session()

    def _handle_copy_session_markdown(self) -> None:
        """Ask the host to copy the active session transcript as Markdown."""
        if self.on_copy_session_markdown is not None:
            self.on_copy_session_markdown()

    def set_open_in_apps(self, apps: list[dict[str, Any]]) -> None:
        """Swap in the host-detected Open-in applications and rebuild the slot."""
        self.open_in_apps = list(apps)
        self._render_open_in_slot()

    def _render_open_in_slot(self) -> None:
        """Render the Open-in submenu (absent entirely without host apps)."""
        slot = getattr(self, "_open_in_slot", None)
        if slot is None:
            return
        slot.clear()
        valid_apps = [app for app in self.open_in_apps if str(app.get("id", ""))]
        if not valid_apps:
            return
        with slot:
            with ui.menu_item(auto_close=False).classes(
                "text-xs mth-row-hover px-3 py-1.5 rounded-lg"
            ):
                with ui.row().classes(
                    "w-full items-center justify-between gap-3 text-xs"
                ):
                    ui.label("Open in").classes("mth-ink-primary")
                    ui.icon("chevron_right", size="15px").classes("mth-ink-muted")
                with ui.menu().classes("mth-menu-surface p-1.5 min-w-[180px]"):
                    for app in valid_apps:
                        app_id = str(app.get("id", ""))
                        if not app_id:
                            continue
                        ui.menu_item(
                            str(app.get("label") or app_id),
                            on_click=lambda _e=None, aid=app_id: (
                                self._handle_open_in_app(aid)
                            ),
                        ).classes("text-xs mth-row-hover px-3 py-1.5 rounded-lg")

    def _handle_open_in_app(self, app_id: str) -> None:
        """Open the session directory in a host application via callback."""
        if self.on_open_in_app is not None:
            self.on_open_in_app(app_id)

    def _open_feedback_dialog(self) -> None:
        """Open the session-level Feedback dialog (DSH More-actions entry).

        Mirrors the per-turn feedback dialog: rating picks the category set;
        submit delivers ``rating:categories:note`` with an empty turn id (the
        host records feedback against the live session).
        """
        if self.on_feedback is None:
            return
        on_feedback = self.on_feedback
        rating_state: dict[str, str] = {"rating": "like"}
        chosen: list[str] = []
        with (
            ui.dialog() as dlg,
            ui.card().classes(
                "w-[360px] max-w-[92vw] mth-elevated p-4 rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Feedback").classes("text-xs font-semibold mth-ink-primary")
                ui.button(icon="close", on_click=dlg.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            def _categories() -> tuple[str, ...]:
                return (
                    ("Helpful", "Accurate", "Clear")
                    if rating_state["rating"] == "like"
                    else ("Inaccurate", "Incomplete", "Off-topic", "Too slow")
                )

            chips_col = ui.column().classes("w-full gap-1.5")

            def _render_chips() -> None:
                chips_col.clear()
                with chips_col:
                    with ui.row().classes("w-full gap-1.5 flex-wrap"):
                        for cat in _categories():

                            def _pick(c: str = cat) -> None:
                                if c in chosen:
                                    chosen.remove(c)
                                else:
                                    chosen.append(c)
                                _render_chips()

                            active = cat in chosen
                            ui.button(cat, on_click=_pick).props(
                                "dense flat no-caps size=xs"
                            ).classes(
                                "mth-btn-neutral px-2.5 py-1 text-[11px]"
                                + (" mth-ink-accent" if active else "")
                            )

            def _set_rating(value: str) -> None:
                rating_state["rating"] = value
                chosen.clear()
                _render_chips()

            with ui.row().classes("w-full gap-1.5"):
                ui.button(
                    "Positive",
                    on_click=lambda: _set_rating("like"),
                ).props("dense flat no-caps size=xs").classes(
                    "mth-btn-neutral px-2.5 py-1 text-[11px]"
                )
                ui.button(
                    "Negative",
                    on_click=lambda: _set_rating("dislike"),
                ).props("dense flat no-caps size=xs").classes(
                    "mth-btn-neutral px-2.5 py-1 text-[11px]"
                )
            _render_chips()
            note_in = (
                ui.input(placeholder="Optional note...")
                .props("dense outlined")
                .classes("w-full text-xs")
            )
            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Skip", on_click=dlg.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")

                def _send() -> None:
                    note_text = str(note_in.value or "").strip()
                    detail = f"{rating_state['rating']}:{','.join(chosen)}:{note_text}"
                    if chosen or note_text:
                        on_feedback("", detail)
                    dlg.close()

                ui.button("Submit", on_click=_send).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-3")
        dlg.open()

    def _trigger_recommendation(self, rec: MthRecommendationItem) -> None:
        if not rec.action:
            return
        if self.on_recommendation_action is not None:
            self.on_recommendation_action(rec)
        elif rec.action == "settings":
            self.on_open_settings()
        else:
            self.on_navigate(rec.action)

    def _handle_send_with_attachments(
        self, text: str, attachments: list[MthAttachment]
    ) -> None:
        """Send a prompt with uploaded image or workspace file attachments to the host."""
        payload_attachments: list[dict[str, Any]] = []
        for att in attachments:
            if att.data_b64:
                payload_attachments.append(
                    {
                        "data": att.data_b64,
                        "mediaType": att.media_type,
                        "name": att.name,
                    }
                )
            elif att.name:
                payload_attachments.append(
                    {
                        "path": att.name,
                        "mediaType": att.media_type,
                        "name": att.name,
                    }
                )
        if self.on_send_with_attachments is not None:
            self.on_send_with_attachments(text, payload_attachments)
        elif self.on_send_prompt is not None:
            self.on_send_prompt(text)
        turn = self.state.add_turn(text)
        turn.is_deliberating = True
        self.timeline.render_turn(turn)
        self.timeline.start_running_tail("Thinking...")
        self.composer.set_running(True)
        self._sync_header_chrome()

    def _handle_abort(self) -> None:
        self.composer.set_running(False)
        self.timeline.stop_running_tail()
        active_turn = self.state.get_active_turn()
        if active_turn:
            self.timeline.set_reasoning_running(active_turn.turn_id, False)
        if self.on_abort_turn:
            self.on_abort_turn()

    def _handle_fork_turn(self, turn_id: str) -> None:
        """Fork at a historical turn through the host; never make a ghost copy."""
        sess = self.state.get_active_session()
        if sess is None:
            return
        if self.on_fork_session is not None:
            self.on_fork_session(sess.id, turn_id)
            return
        ui.notify("Turn fork requires a connected host", type="warning")

    def _handle_edit_prompt(self, text: str) -> None:
        """Set user text back into composer for editing and retrying."""
        self.composer.set_text(text)

    def _handle_retry_turn(self, turn_id: str) -> None:
        """Re-submit a turn's prompt to regenerate the assistant response."""
        sess = self.state.get_active_session()
        if sess is None:
            return
        for turn in sess.turns:
            if turn.turn_id == turn_id:
                if self.on_retry_turn:
                    self.on_retry_turn(turn_id)
                else:
                    self._handle_send(turn.user_text)
                return
