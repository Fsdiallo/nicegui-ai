"""DSH-parity Anchored Composer dock with inline $ / & @ popovers and Model/Effort menu."""

from __future__ import annotations

import asyncio
import base64
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from nicegui import ui

from .command_picker import DEFAULT_COMMANDS
from .context_meter import MthContextMeter
from .live_search import bind_live_search
from .state import (
    MthAttachment,
    MthContextOccupancy,
    MthGoalState,
    MthModelOption,
    MthQueuedMessage,
    MthSessionStats,
    MthTodoItem,
    format_tokens,
)
from .stats_pills import MthStatsPills
from .tool_card import MthApprovalPanel

#: Efforts offered while the host catalog does not name the selected model
#: (legacy pass-through for string-only model tracking).
_LEGACY_EFFORTS: tuple[str, ...] = ("low", "medium", "high")


def _option_for_model(
    models: list[MthModelOption], model_id: str
) -> MthModelOption | None:
    """Catalog entry for ``model_id``, or None when the catalog does not name it."""
    for opt in models:
        if opt.id == model_id:
            return opt
    return None


def _offered_efforts(opt: MthModelOption | None) -> tuple[str, ...]:
    """Efforts to offer for a model: exactly its declared set (legacy if unnamed)."""
    return _LEGACY_EFFORTS if opt is None else opt.reasoning_efforts


def _effective_effort(models: list[MthModelOption], model_id: str, effort: str) -> str:
    """Sanitize ``effort`` for ``model_id`` against its catalog declaration.

    An unnamed model passes the effort through untouched; a named model
    keeps only efforts it declares (models declaring none yield ``""``).
    """
    opt = _option_for_model(models, model_id)
    return effort if opt is None else opt.effective_effort(effort)


def _badge_texts(opt: MthModelOption) -> list[str]:
    """Badge labels for a model row: the host badge plus Free when flagged.

    A host badge already reading "Free" (legacy catalogs) is not duplicated.
    """
    texts = [opt.badge] if opt.badge else []
    if opt.free and opt.badge.strip().lower() != "free":
        texts.append("Free")
    return texts


def _is_subsequence(needle: str, haystack: str) -> bool:
    """True when every needle character appears in order in haystack."""
    it = iter(haystack)
    return all(ch in it for ch in needle)


def _rank_fuzzy[T](
    items: list[T],
    needle: str,
    *,
    key: Callable[[T], list[str]],
) -> list[T]:
    """Filter+rank items dsh-style: prefix, substring, subsequence tiers.

    Keys are pre-lowered candidate strings (name first, then title);
    an item's tier is the best across its keys. Empty needle keeps order.
    """
    if not needle:
        return list(items)
    ranked: list[tuple[int, int, T]] = []
    for index, item in enumerate(items):
        tier: int | None = None
        for candidate in key(item):
            if candidate.startswith(needle):
                tier = 0
                break
            if needle in candidate:
                tier = min(tier, 1) if tier is not None else 1
            elif _is_subsequence(needle, candidate):
                tier = min(tier, 2) if tier is not None else 2
        if tier is not None:
            ranked.append((tier, index, item))
    ranked.sort(key=lambda entry: (entry[0], entry[1]))
    return [item for _, _, item in ranked]


class MthModelSelectDialog(ui.dialog):
    """Searchable dialog for selecting LLM model and reasoning effort."""

    def __init__(
        self,
        current_model: str,
        available_models: list[MthModelOption] | None = None,
        reasoning_effort: str = "medium",
        on_select: Callable[[str, str], Any] | None = None,
    ) -> None:
        super().__init__()
        self.selected_model = current_model
        self.available_models: list[MthModelOption] = list(available_models or [])
        self.reasoning_effort = _effective_effort(
            self.available_models, current_model, reasoning_effort
        )
        self.effort_btn_group: Any = None
        self.effort_row: Any = None
        self.on_select = on_select
        self.search_query = ""
        self._build_ui()

    def _build_ui(self) -> None:
        with (
            self,
            ui.card().classes(
                "w-[420px] mth-elevated p-4 rounded-2xl flex flex-col gap-3"
            ),
        ):
            with ui.row().classes(
                "w-full items-center justify-between pb-1 border-b mth-border-seam"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("tune", size="18px").classes("mth-ink-accent")
                    ui.label("Model & Effort").classes(
                        "text-sm font-semibold mth-ink-primary"
                    )
                ui.button(icon="close", on_click=self.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted hover:mth-ink-primary")

            with ui.row().classes(
                "w-full items-center gap-2 mth-recessed px-2.5 py-1.5 rounded-xl"
            ):
                ui.icon("search", size="16px").classes("mth-ink-muted")
                self.search_input = (
                    ui.input(placeholder="Search models...")
                    .props("dense borderless autofocus")
                    .classes("flex-grow text-xs mth-ink-primary")
                )
                bind_live_search(self.search_input, self._on_search)

            self.effort_row = ui.row().classes(
                "w-full items-center justify-between py-1 px-1"
            )
            self._render_effort_controls()

            self.model_list_container = ui.column().classes(
                "w-full gap-1 max-h-[220px] overflow-y-auto pr-1"
            )
            self._render_model_list()

            with ui.row().classes("w-full justify-end pt-2 border-t mth-border-seam"):
                ui.button("Apply", on_click=self._confirm).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-4")

    def _on_search(self, e: Any) -> None:
        self.search_query = (self.search_input.value or "").strip().lower()
        self._render_model_list()

    def _selected_option(self) -> MthModelOption | None:
        return _option_for_model(self.available_models, self.selected_model)

    def _render_effort_controls(self) -> None:
        """Render effort choices for the selected model (hidden when it declares none)."""
        self.effort_row.clear()
        self.effort_btn_group = None
        opt = self._selected_option()
        if opt is not None and not opt.reasoning_efforts:
            return
        with self.effort_row:
            with ui.row().classes("items-center gap-1.5"):
                ui.icon("psychology", size="16px").classes("mth-ink-accent")
                ui.label("Reasoning effort").classes(
                    "text-xs mth-ink-secondary font-medium"
                )
            self.effort_btn_group = ui.row().classes(
                "items-center gap-1 mth-recessed p-0.5 rounded-xl"
            )
            choices = [("", "Default")] + [
                (eff, eff.capitalize()) for eff in _offered_efforts(opt)
            ]
            with self.effort_btn_group:
                for eff, label in choices:
                    is_active = eff == self.reasoning_effort
                    active_cls = (
                        "mth-btn-accent"
                        if is_active
                        else "mth-ink-secondary hover:mth-ink-primary"
                    )
                    ui.button(
                        label,
                        on_click=lambda _, e=eff: self._set_effort(e),
                    ).props("dense flat no-caps size=xs").classes(
                        f"px-2.5 py-0.5 rounded-lg text-[11px] font-medium {active_cls}"
                    )

    def _set_effort(self, effort: str) -> None:
        if effort and effort not in _offered_efforts(self._selected_option()):
            return
        self.reasoning_effort = effort
        self.clear()
        self._build_ui()

    def _render_model_list(self) -> None:
        """Render provider-grouped model options (dsh selector parity)."""
        self.model_list_container.clear()
        query = self.search_query
        options = [
            opt
            for opt in self.available_models
            if not query
            or query in opt.label().lower()
            or query in opt.id.lower()
            or query in opt.provider.lower()
        ]
        with self.model_list_container:
            if not options:
                ui.label(
                    "No model providers configured"
                    if not self.available_models
                    else "No models match your search"
                ).classes("px-3 py-2 text-xs mth-ink-muted")
                return
            groups: dict[str, list[MthModelOption]] = {}
            for opt in options:
                groups.setdefault(opt.provider, []).append(opt)
            for provider, group_options in groups.items():
                ui.label(provider.upper()).classes(
                    "px-1 pt-1.5 pb-0.5 text-[10px] uppercase tracking-wide "
                    "mth-ink-muted"
                )
                for opt in group_options:
                    self._render_model_row(opt)

    def _render_model_row(self, opt: MthModelOption) -> None:
        is_selected = opt.id == self.selected_model
        with (
            ui.row()
            .classes(
                "w-full items-center justify-between px-3 py-2 rounded-xl cursor-pointer "
                + ("mth-row-selected border" if is_selected else "mth-row-hover")
            )
            .on("click", lambda _, model_id=opt.id: self._select_model(model_id))
        ):
            with ui.column().classes("gap-0 min-w-0"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("memory", size="16px").classes(
                        "mth-ink-accent" if is_selected else "mth-ink-muted"
                    )
                    ui.label(opt.label()).classes(
                        "mth-font-mono text-xs "
                        + (
                            "mth-ink-primary font-semibold"
                            if is_selected
                            else "mth-ink-secondary"
                        )
                    )
                    for badge_text in _badge_texts(opt):
                        ui.label(badge_text).classes(
                            "text-[9px] px-1.5 py-0.5 rounded-full "
                            "mth-recessed mth-ink-accent"
                        )
                if opt.description:
                    ui.label(opt.description).classes(
                        "text-[10px] mth-ink-muted truncate max-w-[300px]"
                    )
            if is_selected:
                ui.icon("check", size="16px").classes("mth-ink-accent")

    def _select_model(self, model_name: str) -> None:
        self.selected_model = model_name
        self.reasoning_effort = _effective_effort(
            self.available_models, model_name, self.reasoning_effort
        )
        self._render_model_list()
        self._render_effort_controls()

    def _confirm(self) -> None:
        self.close()
        self.reasoning_effort = _effective_effort(
            self.available_models, self.selected_model, self.reasoning_effort
        )
        if self.on_select:
            self.on_select(self.selected_model, self.reasoning_effort)


DEFAULT_PERMISSION_OPTIONS: list[dict[str, Any]] = [
    {"value": "auto", "name": "Auto review"},
    {"value": "workspace-write", "name": "Workspace Write"},
    {"value": "read-only", "name": "Read Only"},
    {"value": "danger-full-access", "name": "Full access"},
]

#: Presets whose enablement confirms first, keyed by host catalog vocabulary.
#: (title, description, acknowledge label, enable label) — dsh accessEn copy.
ELEVATED_PERMISSION_TITLES: dict[str, tuple[str, str, str, str]] = {
    "danger-full-access": (
        "Enable Full access?",
        "Full access reduces confirmation steps and lets the agent perform more actions directly, including sensitive operations, file changes, or external commands. Only use it when you trust the current task.",
        "I understand the risks and want to continue",
        "Enable Full access",
    ),
    "auto": (
        "Enable Auto review (experimental)?",
        "Auto review runs without a sandbox. Before every native tool call and PTC inner call, the same model as the current agent reviews whether to allow it; you approve or reject each call it denies. This feature is experimental, can falsely allow or deny actions, and uses additional tokens.",
        "I understand these risks and want to continue",
        "Enable Auto review",
    ),
}


#: DSH composer placeholder copy (ui-conversation parity).
DEFAULT_PLACEHOLDER = (
    "Describe what you want to build, $ skills, / commands, @ files or sessions"
)

#: DSH active-conversation composer placeholder (switched in once turns exist).
ACTIVE_PLACEHOLDER = "Message or run a task, $ skills, / commands, @ files or sessions"

#: Only commands with a local action or a wired host callback are advertised.
DEFAULT_SLASH_COMMANDS = [
    "/model",
    "/plan",
    "/goal",
    "/compact",
    "/permission",
    "/export",
    "/help",
]
#: Commands executed by the harness host (never intercepted locally); submission
#: passes them through ``on_send`` to the host command registry.
HOST_SLASH_COMMANDS = ["/compact"]
SLASH_COMMAND_HELP = {
    "/model": "choose a model and reasoning effort",
    "/plan": "toggle outline-before-tools mode",
    "/goal": "set an autonomous goal",
    "/compact": "compact session history and prune oversized tool results",
    "/permission": "change the permission preset",
    "/export": "export the current session",
    "/help": "list the available slash commands",
}


def _synthesized_descriptors(tokens: list[str]) -> list[dict[str, Any]]:
    """Descriptor rows for embedder-supplied tokens (no host list fetched)."""
    return [
        {
            "name": token.lstrip("/"),
            "description": SLASH_COMMAND_HELP.get(token, "Run command"),
            "presentation": (
                "headless" if token in HOST_SLASH_COMMANDS else "interactive"
            ),
        }
        for token in tokens
    ]


class MthComposer(ui.column):
    """Streamlined DSH-parity Composer dock with single-row controls and inline popovers."""

    def __init__(
        self,
        on_send: Callable[[str], Any] | None = None,
        on_abort: Callable[[], Any] | None = None,
        on_model_change: Callable[[str, str], Any] | None = None,
        on_permission_change: Callable[[str], Any] | None = None,
        on_preset_change: Callable[[str], Any] | None = None,
        on_plan_toggle: Callable[[bool], Any] | None = None,
        on_teamwork_toggle: Callable[[bool], Any] | None = None,
        on_attachment_add: Callable[[MthAttachment], Any] | None = None,
        on_attachment_remove: Callable[[str], Any] | None = None,
        on_goal_change: Callable[[MthGoalState], Any] | None = None,
        on_queue_message: Callable[[MthQueuedMessage], Any] | None = None,
        on_send_with_attachments: Callable[[str, list[MthAttachment]], Any]
        | None = None,
        on_export: Callable[[], Any] | None = None,
        on_command_invoke: Callable[[str, str], Any] | None = None,
        on_voice_audio: Callable[[str], Any] | None = None,
        on_draft_change: Callable[[str], Any] | None = None,
        stt_available: bool = False,
        slash_commands: list[str] | None = None,
        placeholder: str = DEFAULT_PLACEHOLDER,
        metrics: MthSessionStats | None = None,
        current_model: str = "",
        available_models: list[MthModelOption] | None = None,
        permission_preset: str = "workspace-write",
        agent_preset: str = "",
        agent_presets: list[dict[str, Any]] | None = None,
        context_occupancy: MthContextOccupancy | None = None,
    ) -> None:
        super().__init__()
        self.on_send = on_send
        self.on_abort = on_abort
        self.on_model_change = on_model_change
        self.on_permission_change = on_permission_change
        self.on_preset_change = on_preset_change
        self.agent_preset = agent_preset
        self.agent_presets: list[dict[str, Any]] = list(agent_presets or [])
        # DSH seats the preset above the box (hero/new-session screen), so the
        # composer row renders no preset chip; the roster still drives state.
        self.preset_btn: Any = None
        self.on_plan_toggle = on_plan_toggle
        self.on_teamwork_toggle = on_teamwork_toggle
        self.on_attachment_add = on_attachment_add
        self.on_attachment_remove = on_attachment_remove
        self.on_goal_change = on_goal_change
        self.on_queue_message = on_queue_message
        self.on_send_with_attachments = on_send_with_attachments
        self.on_export = on_export
        self.on_command_invoke = on_command_invoke
        self.on_voice_audio = on_voice_audio
        self.on_draft_change = on_draft_change
        self.stt_available = stt_available
        self.is_recording = False
        self.last_submitted_attachments: list[MthAttachment] = []
        self.pending_submission: tuple[str, list[MthAttachment]] | None = None

        self.slash_commands = slash_commands or list(DEFAULT_SLASH_COMMANDS)
        self.command_descriptors: list[dict[str, Any]] = _synthesized_descriptors(
            self.slash_commands
        )
        self.skill_catalog: list[dict[str, Any]] = []
        self.help_dialog: Any = None
        self.is_running = False
        self.current_model = current_model
        self.available_models: list[MthModelOption] = list(available_models or [])
        self.reasoning_effort = _effective_effort(
            self.available_models, current_model, "medium"
        )
        self.permission_preset = permission_preset
        self.plan_mode = False
        self.teamwork_enabled = False
        self.busy_send_mode = "queue"
        self.attachments: list[MthAttachment] = []
        self.todos: list[MthTodoItem] = []
        self.goal = MthGoalState()
        self.queued_messages: list[MthQueuedMessage] = []
        self.context_occupancy = context_occupancy or MthContextOccupancy()
        self.available_files: list[str] = []
        self.available_sessions: list[str] = []
        self._file_lister: Callable[[str], Awaitable[list[dict[str, Any]]]] | None = (
            None
        )
        self._ref_cache: dict[str, list[dict[str, Any]]] = {}
        self._ref_fetching: set[str] = set()
        self._ref_generation = 0
        self._ref_drilled = False
        self._ref_query = ""
        self._file_searcher: Callable[[str], Awaitable[list[dict[str, Any]]]] | None = (
            None
        )
        self._ref_search_cache: dict[str, list[dict[str, Any]]] = {}
        self._ref_search_fetching: set[str] = set()
        self._ref_rows: list[dict[str, Any]] = []
        self._ref_selected: int = 0
        self._slash_rows: list[dict[str, Any]] = []
        self._slash_selected: int = 0
        self._slash_query: str = ""
        self._skill_rows: list[dict[str, Any]] = []
        self._skill_selected: int = 0
        self._skill_query: str = ""

        self.classes(
            "w-full max-w-[840px] mx-auto flex flex-col items-center gap-1.5 px-4 pb-2 relative"
        )
        self._build_ui(placeholder, metrics)

    def _build_ui(self, placeholder: str, metrics: MthSessionStats | None) -> None:
        with self:
            # 0. Docks & Inline Autocomplete Popovers anchored above the composer
            self.todo_dock = ui.column().classes("w-full gap-1 empty:hidden")
            self.goal_bar = ui.column().classes("w-full gap-1 empty:hidden")
            self.queue_dock = ui.column().classes("w-full gap-1 empty:hidden")
            self.takeover_slot = ui.column().classes("w-full gap-1 empty:hidden")

            # Floating `/` popover (Commands only; skills use `$`)
            self.slash_popover = ui.card().classes(
                "w-full max-w-[460px] self-start mth-elevated rounded-2xl p-2 hidden z-30"
            )
            self._render_slash_popover()

            # Floating `$` skill popover (host skill catalog)
            self.skill_popover = ui.card().classes(
                "w-full max-w-[460px] self-start mth-elevated rounded-2xl p-2 hidden z-30"
            )
            self._render_skill_popover()

            # Floating `@` reference popover (Workspace files / Sessions)
            self.ref_popover = ui.card().classes(
                "w-full max-w-[420px] self-start mth-elevated rounded-2xl p-2 hidden z-30"
            )
            self._render_ref_popover()

            # 1. Main Composer Capsule Card
            self.card = ui.card().classes(
                "w-full mth-composer-box p-3.5 flex flex-col gap-2 relative"
            )
            with self.card:
                self.attachment_rail = ui.row().classes(
                    "w-full items-center gap-2 empty:hidden pb-1 flex-wrap"
                )
                self._render_attachments()

                with ui.column().classes("w-full gap-1"):
                    self.input = (
                        ui.textarea(placeholder=placeholder)
                        .props("autogrow borderless dense")
                        .classes(
                            "w-full text-sm mth-ink-primary min-h-[44px] max-h-[280px] leading-relaxed resize-none"
                        )
                        .on("input", self._handle_input_change)
                        .on("update:model-value", self._handle_input_change)
                        .on("keydown.enter", self._handle_keydown)
                        .on("keydown.down", lambda e: self._move_popover_selection(1))
                        .on("keydown.up", lambda e: self._move_popover_selection(-1))
                        .on("keydown.tab.prevent", self._ref_tab)
                    )
                    self.hint_label = ui.label("").classes(
                        "text-[11px] mth-font-mono mth-ink-muted italic hidden px-1"
                    )

                # Legacy chip container kept in DOM for filtered command feedback
                self.slash_container = ui.row().classes(
                    "w-full items-center gap-1.5 hidden pb-1 flex-wrap"
                )
                self._render_slash_container()

                # Single-row Flex-Nowrap Control Row (DSH parity: 2 left, 2 right)
                with ui.row().classes(
                    "w-full items-center justify-between pt-1 flex-nowrap gap-2 min-w-0"
                ):
                    # Left cluster: (+) grouped menu + Permission selector (+ Plan badge when active)
                    with ui.row().classes("items-center gap-1.5 flex-nowrap min-w-0"):
                        with (
                            ui.button(icon="add")
                            .props("dense flat round size=sm")
                            .classes("w-8 h-8 rounded-full mth-btn-neutral shrink-0")
                            .tooltip("Add files, plan mode, or commands")
                        ) as self.add_btn:
                            with ui.menu().classes(
                                "mth-menu-surface p-1.5 min-w-[230px]"
                            ):
                                ui.label("Add").classes(
                                    "text-[11px] font-semibold mth-ink-muted px-2.5 py-1"
                                )
                                ui.menu_item(
                                    "Files & context",
                                    on_click=self._handle_attach_click,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )
                                ui.menu_item(
                                    "Reference file or session (@)",
                                    on_click=self._open_reference_picker,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )
                                ui.menu_item(
                                    "Plan mode",
                                    on_click=self._toggle_plan_mode,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )
                                ui.menu_item(
                                    "Autonomous goal",
                                    on_click=self._open_goal_dialog,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )
                                ui.separator().classes("my-1 opacity-30")
                                ui.label("Commands").classes(
                                    "text-[11px] font-semibold mth-ink-muted px-2.5 py-1"
                                )
                                ui.menu_item(
                                    "Skills ($)",
                                    on_click=self._toggle_skill_popover,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )
                                ui.menu_item(
                                    "Slash commands (/)",
                                    on_click=self._toggle_slash_commands,
                                ).classes(
                                    "text-xs mth-row-hover px-2.5 py-1.5 rounded-lg"
                                )

                        self._build_permission_dropdown()

                        # Active Plan chip: hidden when inactive, shown cleanly as removable pill when ON
                        self.plan_btn = (
                            ui.button(
                                "Plan",
                                icon="close",
                                on_click=self._toggle_plan_mode,
                            )
                            .props("dense flat no-caps size=xs")
                            .classes(
                                "px-2.5 py-1 rounded-xl text-xs font-medium mth-recessed border whitespace-nowrap shrink-0 "
                                + ("mth-ink-accent" if self.plan_mode else "hidden")
                            )
                            .tooltip("Disable Plan Mode")
                        )

                    # Right cluster: Context meter + Mic + Model & Effort + Stop + Ember Send
                    with ui.row().classes("items-center gap-1.5 flex-nowrap shrink-0"):
                        self.context_meter = MthContextMeter(
                            occupancy=self.context_occupancy
                        )
                        self.mic_btn = (
                            ui.button(
                                icon="mic",
                                on_click=self._handle_mic_click,
                            )
                            .props("dense flat round size=sm")
                            .classes("w-8 h-8 rounded-full mth-ink-secondary shrink-0")
                            .tooltip(
                                "Dictate via offline voice_io STT"
                                if self.stt_available
                                else "Voice STT unavailable (install voice_io)"
                            )
                        )
                        if not self.stt_available:
                            self.mic_btn.set_visibility(False)
                        self.on(
                            "mth-voice-audio",
                            self._handle_voice_audio_event,
                        )
                        self._build_model_popover_button()

                        self.stop_btn = (
                            ui.button(
                                icon="stop",
                                on_click=self.abort,
                            )
                            .props("dense round unelevated size=sm")
                            .style(
                                "background: var(--mg-status-danger-fg); color: var(--mg-surface-canvas);"
                            )
                            .classes("w-8 h-8 hidden shrink-0")
                            .tooltip("Stop generation (Esc)")
                        )

                        self.action_btn = (
                            ui.button(
                                icon="arrow_upward",
                                on_click=self._handle_action_click,
                            )
                            .props("dense round unelevated")
                            .classes(
                                "w-[34px] h-[34px] rounded-full mth-btn-accent flex items-center justify-center shrink-0"
                            )
                            .tooltip("Send (Enter)")
                        )

            # 2. Subtle Dock Strip (Telemetry pills hidden on zero turns)
            with ui.row().classes("w-full items-center justify-start px-1 flex-nowrap"):
                self.stats_pills = MthStatsPills(metrics=metrics)

    def set_agent_presets(
        self, presets: list[dict[str, Any]], *, current: str | None = None
    ) -> None:
        """Store the host preset roster and current selection (state only).

        DSH renders no preset chip in the composer row — the preset seat
        lives above the box on the new-session screen — so this updates the
        roster that prompt submission reads, without building chrome.
        """
        if presets:
            self.agent_presets = list(presets)
        if current is not None:
            self.agent_preset = current

    def _select_preset(self, preset_id: str) -> None:
        self.agent_preset = preset_id
        if self.on_preset_change is not None:
            self.on_preset_change(preset_id)

    def _build_permission_dropdown(self) -> None:
        self._permission_options: list[dict[str, Any]] = list(
            DEFAULT_PERMISSION_OPTIONS
        )
        current_label = self._permission_label(self.permission_preset)

        with (
            ui.button(current_label, icon="shield")
            .props("dense flat no-caps size=xs")
            .classes(
                "px-2.5 py-1 rounded-xl text-xs font-medium mth-ink-secondary mth-row-hover border mth-border-seam whitespace-nowrap shrink-0"
            ) as self.perm_btn
        ):
            ui.icon("keyboard_arrow_down", size="14px").classes("ml-0.5 mth-ink-muted")
            with ui.menu().classes(
                "mth-menu-surface p-1.5 min-w-[200px]"
            ) as self._permission_menu:
                self._render_permission_menu_items()

    def set_permission_presets(
        self, options: list[dict[str, Any]], *, current: str | None = None
    ) -> None:
        """Render the host permission catalog; `current` selects the row."""
        if options:
            self._permission_options = list(options)
        if current is not None:
            self.permission_preset = current
        self._render_permission_menu()

    def _permission_label(self, value: str) -> str:
        # dsh overrides the auto label from locale copy regardless of host name.
        if value == "auto":
            return "Auto review"
        for option in self._permission_options:
            if str(option.get("value", "")) == value:
                name = option.get("name") or option.get("label") or option.get("title")
                # A host name equal to the wire value is not a display name
                # (magimoire catalogs send name="workspace-write").
                if name and str(name) != value:
                    return str(name)
                break
        for option in DEFAULT_PERMISSION_OPTIONS:
            if str(option.get("value", "")) == value:
                return str(option.get("name") or value)
        return value.replace("-", " ").title()

    def _render_permission_menu(self) -> None:
        """Rebuild the dropdown label and menu rows from the current options."""
        self.perm_btn.set_text(self._permission_label(self.permission_preset))
        self._permission_menu.clear()
        with self._permission_menu:
            self._render_permission_menu_items()

    def _render_permission_menu_items(self) -> None:
        for option in self._permission_options:
            value = str(option.get("value", ""))
            label = self._permission_label(value)
            with ui.menu_item(
                on_click=lambda _, v=value: self._request_permission_change(v)
            ).classes("text-xs mth-row-hover px-3 py-1.5 rounded-lg"):
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    with ui.row().classes("items-center gap-1.5"):
                        ui.label(label).classes(
                            "mth-ink-primary font-medium"
                            if self.permission_preset == value
                            else "mth-ink-secondary"
                        )
                        if value == "auto":
                            ui.label("EXP").classes(
                                "text-[9px] font-bold mth-ink-warn border mth-border-seam rounded px-1 py-px"
                            )
                    if self.permission_preset == value:
                        ui.icon("check", size="14px").classes("mth-ink-accent")

    def _build_model_popover_button(self) -> None:
        self.model_btn = (
            ui.button()
            .props("dense flat no-caps size=xs")
            .classes(
                "px-2.5 py-1 rounded-xl text-xs font-medium mth-ink-secondary mth-row-hover border mth-border-seam flex items-center gap-1 whitespace-nowrap shrink-0"
            )
        )
        self._update_model_btn_label()

    def _selected_model_option(self) -> MthModelOption | None:
        """Return the catalog entry matching ``current_model``, or None."""
        return _option_for_model(self.available_models, self.current_model)

    def _update_model_btn_label(self) -> None:
        self.model_btn.clear()
        selected_opt = self._selected_model_option()
        offered_efforts = _offered_efforts(selected_opt)
        display_label = selected_opt.label() if selected_opt else "Select model"
        with self.model_btn:
            with ui.row().classes("items-center gap-1.5 flex-nowrap max-w-[260px]"):
                if selected_opt:
                    for badge_text in _badge_texts(selected_opt):
                        ui.label(badge_text).classes(
                            "text-[9px] px-1.5 py-0.5 rounded-full mth-recessed mth-ink-accent shrink-0"
                        )
                ui.label(display_label).classes(
                    "text-xs mth-ink-primary truncate"
                    if selected_opt
                    else "text-xs mth-ink-secondary"
                )
                if self.reasoning_effort and self.reasoning_effort in offered_efforts:
                    ui.label(self.reasoning_effort.capitalize()).classes(
                        "text-[11px] mth-ink-muted shrink-0"
                    )
                ui.icon("keyboard_arrow_down", size="14px").classes(
                    "mth-ink-muted shrink-0"
                )

            # DSH 3-row anchored Model & Effort menu
            with ui.menu().classes("mth-menu-surface p-1.5 min-w-[260px]"):
                # Row 1: Model selector submenu / dialog
                with ui.menu_item(auto_close=False).classes(
                    "mth-row-hover rounded-lg px-2.5 py-2 text-xs"
                ):
                    with ui.row().classes("w-full items-center justify-between gap-3"):
                        ui.label("Model").classes("mth-ink-secondary")
                        with ui.row().classes(
                            "items-center gap-1 max-w-[180px] flex-nowrap"
                        ):
                            ui.label(display_label).classes(
                                "mth-ink-primary truncate"
                                if selected_opt
                                else "mth-ink-muted"
                            )
                            ui.icon("chevron_right", size="15px").classes(
                                "mth-ink-muted shrink-0"
                            )
                    with (
                        ui.menu()
                        .props("anchor='top end' self='top start'")
                        .classes("mth-menu-surface p-1.5 min-w-[240px] max-w-[320px]")
                    ):
                        self._render_model_menu_pane()
                        ui.separator().classes("my-1 opacity-30")
                        ui.menu_item(
                            "Browse models...",
                            on_click=self._open_model_dialog,
                        ).classes("mth-row-hover rounded-lg px-2.5 py-1.5 text-xs")

                # Row 2: Effort submenu (hidden when the model declares no efforts)
                if offered_efforts:
                    with ui.menu_item(auto_close=False).classes(
                        "mth-row-hover rounded-lg px-2.5 py-2 text-xs"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-3"
                        ):
                            ui.label("Effort").classes("mth-ink-secondary")
                            with ui.row().classes("items-center gap-1"):
                                ui.label(
                                    (self.reasoning_effort or "Default").capitalize()
                                ).classes("mth-ink-primary font-medium")
                                ui.icon("chevron_right", size="15px").classes(
                                    "mth-ink-muted"
                                )
                        with (
                            ui.menu()
                            .props("anchor='top end' self='top start'")
                            .classes("mth-menu-surface p-1.5 min-w-[160px]")
                        ):
                            with ui.menu_item(
                                on_click=lambda _: self._handle_model_selected(
                                    self.current_model, ""
                                )
                            ).classes("mth-row-hover rounded-lg px-2.5 py-1.5 text-xs"):
                                with ui.row().classes(
                                    "w-full items-center justify-between gap-2"
                                ):
                                    ui.label("Default").classes("mth-ink-primary")
                                    if not self.reasoning_effort:
                                        ui.icon("check", size="14px").classes(
                                            "mth-ink-accent"
                                        )
                            for eff in offered_efforts:
                                with ui.menu_item(
                                    on_click=lambda _, e=eff: (
                                        self._handle_model_selected(
                                            self.current_model, e
                                        )
                                    )
                                ).classes(
                                    "mth-row-hover rounded-lg px-2.5 py-1.5 text-xs"
                                ):
                                    with ui.row().classes(
                                        "w-full items-center justify-between gap-2"
                                    ):
                                        ui.label(eff.capitalize()).classes(
                                            "mth-ink-primary"
                                        )
                                        if eff == self.reasoning_effort:
                                            ui.icon("check", size="14px").classes(
                                                "mth-ink-accent"
                                            )

                ui.separator().classes("my-1 opacity-30")

                # Row 3: Enable agent teamwork toggle
                with ui.row().classes(
                    "w-full items-center justify-between px-2.5 py-1.5 text-xs"
                ):
                    ui.label("Enable agent teamwork").classes("mth-ink-primary")
                    sw = ui.switch(
                        value=self.teamwork_enabled,
                        on_change=lambda e: self._set_teamwork(bool(e.value)),
                    ).props("dense color=deep-orange")
                    sw.tooltip("Allow spawning coordinated subagents")

    def _set_teamwork(self, enabled: bool) -> None:
        self.teamwork_enabled = enabled
        if self.on_teamwork_toggle:
            self.on_teamwork_toggle(enabled)

    def _render_slash_popover(self, query: str = "") -> None:
        self.slash_popover.clear()
        if query != self._slash_query:
            self._slash_selected = 0
        self._slash_query = query
        # The input handler passes the typed token verbatim ("/adr"); match
        # slash-insensitively. Ranking mirrors dsh TextSearchIndex: name
        # prefix, then name substring, then ordered-subsequence fuzzy;
        # equal tiers keep catalog order.
        needle = query.strip().lstrip("/").lower()
        cmd_map = {c.token: c for c in DEFAULT_COMMANDS}
        # dsh fuzzy-matches command names/titles, not descriptions: "/adr"
        # surfaces no commands there, so key commands by name alone.
        matching_commands = _rank_fuzzy(
            self.slash_commands,
            needle,
            key=lambda token: [token.lower().lstrip("/")],
        )
        rows: list[dict[str, Any]] = [
            {
                "kind": "command",
                "token": token,
                "description": (
                    (self._descriptor_for(token) or {}).get("description")
                    or (
                        cmd_map[token].description
                        if token in cmd_map
                        else "Run command"
                    )
                ),
                "presentation": (self._descriptor_for(token) or {}).get(
                    "presentation", "headless"
                ),
            }
            for token in matching_commands
        ]
        self._slash_rows = rows
        if self._slash_selected >= len(rows):
            self._slash_selected = max(0, len(rows) - 1)

        def _row_classes(index: int) -> str:
            selected = " mth-row-selected" if index == self._slash_selected else ""
            return (
                "w-full items-center justify-between px-2.5 py-1.5 rounded-xl "
                "mth-row-hover cursor-pointer text-xs" + selected
            )

        with self.slash_popover:
            if matching_commands:
                ui.label("Commands").classes(
                    "text-[11px] font-semibold mth-ink-muted px-2 py-1"
                )
                for offset, token in enumerate(matching_commands):
                    desc = str(rows[offset]["description"])
                    with (
                        ui.row()
                        .classes(_row_classes(offset))
                        .on(
                            "click",
                            lambda _, t=token: self._select_slash_command(t),
                        )
                        .on(
                            "mouseenter",
                            lambda _, i=offset: self._slash_select(i),
                        )
                    ):
                        ui.label(token).classes(
                            "mth-font-mono font-semibold mth-ink-accent"
                        )
                        ui.label(desc).classes("mth-ink-secondary text-[11px] truncate")
            if not rows:
                ui.label("No matching commands").classes(
                    "px-2.5 py-1.5 text-xs mth-ink-muted"
                )

    def _slash_popover_open(self) -> bool:
        return "hidden" not in self.slash_popover.classes

    def _slash_select(self, index: int) -> None:
        if index == self._slash_selected or not self._slash_rows:
            return
        self._slash_selected = index
        self._render_slash_popover(self._slash_query)

    def _slash_move_selection(self, delta: int) -> None:
        if not self._slash_popover_open() or not self._slash_rows:
            return
        self._slash_select(
            min(len(self._slash_rows) - 1, max(0, self._slash_selected + delta))
        )

    def _move_popover_selection(self, delta: int) -> None:
        if self._ref_popover_open():
            self._ref_move_selection(delta)
        elif self._skill_popover_open():
            self._skill_move_selection(delta)
        elif self._slash_popover_open():
            self._slash_move_selection(delta)

    def _activate_slash_selection(self) -> bool:
        if not self._slash_rows:
            return False
        row = self._slash_rows[self._slash_selected]
        self._select_slash_command(str(row["token"]))
        return True

    def _render_skill_popover(self, query: str = "") -> None:
        self.skill_popover.clear()
        if query != self._skill_query:
            self._skill_selected = 0
        self._skill_query = query
        needle = query.strip().lstrip("$").lower()
        named_skills = [
            skill
            for skill in _rank_fuzzy(
                self.skill_catalog,
                needle,
                key=lambda skill: [str(skill.get("name", "")).lower()],
            )
            # Only skills a $tag can actually activate: user-invocable with a
            # name in the tag charset. Other rows would insert dead tags.
            if skill.get("userInvocable", True)
            and self._active_skill_span("$" + str(skill.get("name", ""))) == 0
        ]
        self._skill_rows = [
            {"kind": "skill", "name": str(skill.get("name", ""))}
            for skill in named_skills
        ]
        if self._skill_selected >= len(self._skill_rows):
            self._skill_selected = max(0, len(self._skill_rows) - 1)

        def _row_classes(index: int) -> str:
            selected = " mth-row-selected" if index == self._skill_selected else ""
            return (
                "w-full items-center justify-between px-2.5 py-1.5 rounded-xl "
                "mth-row-hover cursor-pointer text-xs" + selected
            )

        with self.skill_popover:
            if named_skills:
                ui.label("Skills").classes(
                    "text-[11px] font-semibold mth-ink-muted px-2 py-1"
                )
                for offset, skill in enumerate(named_skills):
                    name = str(skill.get("name", ""))
                    desc = str(skill.get("description", "") or "")
                    if not skill.get("modelInvocable", True):
                        desc = f"user-only \u00b7 {desc}" if desc else "user-only"
                    with (
                        ui.row()
                        .classes(_row_classes(offset))
                        .on(
                            "click",
                            lambda _, n=name: self._insert_skill(n),
                        )
                        .on(
                            "mouseenter",
                            lambda _, i=offset: self._skill_select(i),
                        )
                    ):
                        ui.label(f"${name}").classes(
                            "mth-font-mono font-semibold mth-ink-accent"
                        )
                        ui.label(desc).classes("mth-ink-secondary text-[11px] truncate")
            if not self._skill_rows:
                ui.label("No matching skills").classes(
                    "px-2.5 py-1.5 text-xs mth-ink-muted"
                )

    def _skill_popover_open(self) -> bool:
        return "hidden" not in self.skill_popover.classes

    def _skill_select(self, index: int) -> None:
        if index == self._skill_selected or not self._skill_rows:
            return
        self._skill_selected = index
        self._render_skill_popover(self._skill_query)

    def _skill_move_selection(self, delta: int) -> None:
        if not self._skill_popover_open() or not self._skill_rows:
            return
        self._skill_select(
            min(len(self._skill_rows) - 1, max(0, self._skill_selected + delta))
        )

    def _activate_skill_selection(self) -> bool:
        if not self._skill_rows:
            return False
        row = self._skill_rows[self._skill_selected]
        self._insert_skill(str(row["name"]))
        return True

    @staticmethod
    def _active_skill_span(val: str) -> int | None:
        """Index of the active ``$`` skill token at the end of val, or None.

        The ``$`` must start a token (beginning or after whitespace) and the
        tail must be a partial skill name (``[a-z][a-z0-9_-]*``), which keeps
        prices (``$5``), shell variables (``$HOME``), and templates
        (``${...}``) from opening the popover.
        """
        idx = val.rfind("$")
        if idx == -1 or not (idx == 0 or val[idx - 1].isspace()):
            return None
        tail = val[idx + 1 :]
        if not tail:
            return idx
        if not (tail[0].isascii() and tail[0].islower()):
            return None
        if not all(
            c.isascii() and (c.islower() or c.isdigit() or c in "-_") for c in tail[1:]
        ):
            return None
        return idx

    def _render_ref_popover(self, query: str = "") -> None:
        self.ref_popover.clear()
        if query != self._ref_query:
            self._ref_selected = 0
        self._ref_query = query
        quoted, dir_rel, needle = self._parse_ref_query(query)
        body = query[1:] if quoted else query
        if quoted and '"' in body:
            body = body.split('"', 1)[0]
        # Bare typed queries fuzzy-search the whole workspace (dsh
        # fileReferences/list); drilled/path queries list one directory.
        use_search = (
            self._file_searcher is not None
            and not self._ref_drilled
            and body != ""
            and "/" not in body
        )
        if use_search:
            entries, loading = self._ref_search_entries(body)
        else:
            entries, loading = self._ref_file_entries(dir_rel, needle, query)
        sessions = self._ref_session_matches(query, quoted)
        rows: list[dict[str, Any]] = [
            {"kind": "entry", "entry": entry, "dir_rel": dir_rel} for entry in entries
        ] + [{"kind": "session", "session": s} for s in sessions]
        self._ref_rows = rows
        if self._ref_selected >= len(rows):
            self._ref_selected = max(0, len(rows) - 1)
        with self.ref_popover:
            ui.label("Workspace files").classes(
                "text-[11px] font-semibold mth-ink-muted px-2 py-1"
            )
            if self._ref_drilled and dir_rel:
                self._render_ref_crumbs(dir_rel)
            if loading:
                ui.label("Loading…").classes("px-2.5 py-1.5 text-xs mth-ink-muted")
            elif not rows:
                ui.label("No matching files or sessions").classes(
                    "px-2.5 py-1.5 text-xs mth-ink-muted"
                )
            sessions_header_shown = False
            for index, row in enumerate(rows):
                if row["kind"] == "session":
                    if not sessions_header_shown:
                        ui.label("Sessions").classes(
                            "text-[11px] font-semibold mth-ink-muted px-2 py-1 mt-1"
                        )
                        sessions_header_shown = True
                    self._render_ref_session_row(str(row["session"]), index)
                else:
                    self._render_ref_entry(row["entry"], str(row["dir_rel"]), index)

    def _render_ref_session_row(self, sess: str, index: int) -> None:
        selected = " mth-row-selected" if index == self._ref_selected else ""
        with (
            ui.row()
            .classes(
                "w-full items-center gap-2 px-2.5 py-1.5 rounded-xl mth-row-hover cursor-pointer text-xs"
                + selected
            )
            .on("click", lambda _, s=sess: self._insert_reference(s))
            .on("mouseenter", lambda _, i=index: self._ref_select(i))
        ):
            ui.icon("chat_bubble_outline", size="14px").classes("mth-ink-muted")
            ui.label(f"@{sess}").classes("mth-ink-secondary truncate")

    def _ref_file_entries(
        self, dir_rel: str, needle: str, query: str
    ) -> tuple[list[dict[str, Any]], bool]:
        """(entries, loading) for the directory the query points at."""
        if self._file_lister is None:
            body = query[1:] if query.startswith('"') else query
            static = [
                {
                    "name": p,
                    "type": "file",
                    "path": p,
                    "rel": p,
                    "parent": p.rsplit("/", 1)[0] if "/" in p else "",
                }
                for p in self.available_files
                if not body or body.lower() in p.lower()
            ]
            return static[:20], False
        cached = self._ref_cache.get(dir_rel)
        if cached is None:
            self._ensure_ref_listing(dir_rel)
            return [], True
        matched = [
            entry
            for entry in cached
            if not needle or needle.lower() in str(entry.get("name", "")).lower()
        ]
        return matched[:20], False

    def _ref_search_entries(self, query: str) -> tuple[list[dict[str, Any]], bool]:
        """(entries, loading) for a bare fuzzy workspace search."""
        cached = self._ref_search_cache.get(query)
        if cached is None:
            self._ensure_ref_search(query)
            return [], True
        return cached[:20], False

    def _ref_session_matches(self, query: str, quoted: bool) -> list[str]:
        """Sessions stay available at the root only (dsh: quoted/drilled hide them)."""
        if quoted or self._ref_drilled:
            return []
        body = query.lower()
        return [s for s in self.available_sessions if not body or body in s.lower()][:4]

    def _render_ref_entry(
        self, entry: dict[str, Any], dir_rel: str, index: int
    ) -> None:
        raw_name = str(entry.get("name", ""))
        if not raw_name:
            return
        is_dir = str(entry.get("type", "file")) == "directory"
        base_name = raw_name.rsplit("/", 1)[-1]
        label = base_name + ("/" if is_dir else "")
        rel = str(entry.get("rel", "") or raw_name)
        selected = " mth-row-selected" if index == self._ref_selected else ""
        with (
            ui.row()
            .classes(
                "w-full items-center gap-2 px-2.5 py-1.5 rounded-xl mth-row-hover text-xs"
                + selected
            )
            .on("mouseenter", lambda _, i=index: self._ref_select(i))
        ):
            ui.icon("folder" if is_dir else "description", size="14px").classes(
                "mth-ink-muted"
            )
            (
                ui.label(label)
                .classes("mth-font-mono mth-ink-primary cursor-pointer flex-grow")
                .on(
                    "click",
                    lambda _, e=entry, d=dir_rel: self._settle_ref_entry(e, d),
                )
            )
            if not self._ref_drilled:
                parent = str(entry.get("parent", ""))
                if parent:
                    ui.label(parent).classes("mth-ink-secondary text-[11px] truncate")
            if is_dir and self._file_lister is not None:
                ui.button(
                    icon="chevron_right",
                    on_click=lambda _, rel=rel: self._drill_ref_to(rel),
                ).props("dense flat round size=xs").classes(
                    "mth-ink-muted shrink-0"
                ).mark("ref-drill")

    def _render_ref_crumbs(self, dir_rel: str) -> None:
        segments = [s for s in dir_rel.split("/") if s]
        with ui.row().classes("w-full items-center gap-1 px-2.5 py-1 text-[11px]"):
            ui.button("Workspace", on_click=lambda: self._drill_ref_to("")).props(
                "dense flat no-caps size=sm"
            ).classes("mth-ink-secondary").mark("ref-crumb-root")
            for index, segment in enumerate(segments):
                ui.label("/").classes("mth-ink-muted")
                if index == len(segments) - 1:
                    ui.label(segment).classes("font-semibold mth-ink-primary")
                else:
                    target = "/".join(segments[: index + 1])
                    ui.button(
                        segment,
                        on_click=lambda _, d=target: self._drill_ref_to(d),
                    ).props("dense flat no-caps size=sm").classes("mth-ink-secondary")

    @staticmethod
    def _parse_ref_query(query: str) -> tuple[bool, str, str]:
        """Split an @ token body into (quoted, directory, filter-text)."""
        quoted = query.startswith('"')
        body = query[1:] if quoted else query
        if quoted and '"' in body:
            body = body.split('"', 1)[0]
        if "/" in body:
            dir_rel, needle = body.rsplit("/", 1)
            return quoted, dir_rel, needle
        return quoted, "", body

    def _active_ref_span(self, val: str) -> tuple[int, bool] | None:
        """(start, quoted) of the active @ token at the end of val, or None."""
        at_idx = val.rfind("@")
        if at_idx == -1 or not (at_idx == 0 or val[at_idx - 1].isspace()):
            return None
        tail = val[at_idx + 1 :]
        if not tail.startswith('"'):
            return None if " " in tail else (at_idx, False)
        closing = tail.find('"', 1)
        if closing != -1 and tail[closing + 1 :].strip():
            return None
        return at_idx, True

    def _replace_ref_token(self, replacement: str) -> bool:
        """Swap the active @ token for replacement text; False when none."""
        val = self.input.value or ""
        span = self._active_ref_span(val)
        if span is None:
            return False
        prefix = val[: span[0]].rstrip()
        self.input.set_value(f"{prefix} {replacement}".lstrip())
        return True

    def _drill_ref_to(self, dir_rel: str) -> None:
        """Descend into dir_rel ("" = workspace root), keeping the menu open."""
        span = self._active_ref_span(self.input.value or "")
        quoted = span[1] if span is not None else False
        mention = f"@{'"' if quoted else ''}{dir_rel}/" if dir_rel else "@"
        if quoted and not dir_rel:
            mention = '@"'
        if not self._replace_ref_token(mention):
            return
        self._ref_drilled = bool(dir_rel)
        if dir_rel:
            render_query = f'"{dir_rel}/' if quoted else f"{dir_rel}/"
        else:
            render_query = '"' if quoted else ""
        self._render_ref_popover(render_query)
        self.ref_popover.classes(remove="hidden")

    def _settle_ref_entry(self, entry: dict[str, Any], dir_rel: str) -> None:
        """Insert the settled @mention for one listing entry (dsh pick)."""
        name = str(entry.get("name", ""))
        if not name:
            return
        path = str(entry.get("path", "") or name)
        if str(entry.get("type", "file")) == "directory":
            path = f"{path.rstrip('/')}/"
        span = self._active_ref_span(self.input.value or "")
        was_quoted = span[1] if span is not None else False
        mention = f'@"{path}"' if was_quoted or " " in path else f"@{path}"
        if self._replace_ref_token(f"{mention} "):
            self._reset_ref_state()
            self.ref_popover.classes(add="hidden")

    def _reset_ref_state(self) -> None:
        self._ref_cache.clear()
        self._ref_fetching.clear()
        self._ref_search_cache.clear()
        self._ref_search_fetching.clear()
        self._ref_rows = []
        self._ref_selected = 0
        self._ref_drilled = False
        self._ref_generation += 1

    def _ref_popover_open(self) -> bool:
        return "hidden" not in self.ref_popover.classes

    def _ref_select(self, index: int) -> None:
        if index == self._ref_selected or not self._ref_rows:
            return
        self._ref_selected = index
        self._render_ref_popover(self._ref_query)

    def _ref_move_selection(self, delta: int) -> None:
        if not self._ref_popover_open() or not self._ref_rows:
            return
        self._ref_select(
            min(len(self._ref_rows) - 1, max(0, self._ref_selected + delta))
        )

    def _activate_ref_selection(self) -> bool:
        if not self._ref_rows:
            return False
        row = self._ref_rows[self._ref_selected]
        if row["kind"] == "session":
            self._insert_reference(str(row["session"]))
        else:
            self._settle_ref_entry(row["entry"], str(row["dir_rel"]))
        return True

    def _ref_tab(self, e: Any) -> None:
        """Tab drills a selected folder (dsh verb); on files it settles."""
        del e
        if not self._ref_popover_open() or not self._ref_rows:
            if self._skill_popover_open() and self._skill_rows:
                self._activate_skill_selection()
            elif self._slash_popover_open() and self._slash_rows:
                self._activate_slash_selection()
            return
        row = self._ref_rows[self._ref_selected]
        if (
            row["kind"] == "entry"
            and str(row["entry"].get("type", "file")) == "directory"
        ):
            self._drill_ref_to(str(row["entry"].get("rel", "")))
        else:
            self._activate_ref_selection()

    def _ensure_ref_listing(self, dir_rel: str) -> None:
        """Fetch one directory listing in the background (generation-gated)."""
        if dir_rel in self._ref_cache or dir_rel in self._ref_fetching:
            return
        lister = self._file_lister
        if lister is None:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        self._ref_fetching.add(dir_rel)
        generation = self._ref_generation

        async def _fetch() -> None:
            try:
                entries = await lister(dir_rel)
            except Exception:
                entries = []
            self._ref_fetching.discard(dir_rel)
            self._ref_cache[dir_rel] = self._normalize_ref_entries(entries, dir_rel)
            if generation == self._ref_generation:
                self._render_ref_popover(self._ref_query)

        asyncio.ensure_future(_fetch())

    @staticmethod
    def _normalize_ref_entries(
        entries: list[dict[str, Any]], dir_rel: str
    ) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for entry in entries:
            name = str(entry.get("name", ""))
            target = entry.get("target")
            display = (
                str(target.get("displayPath", "")) if isinstance(target, dict) else ""
            )
            path = display or (f"{dir_rel}/{name}" if dir_rel else name)
            normalized.append(
                {
                    "name": name,
                    "type": str(entry.get("type", "file")),
                    "path": path,
                    "rel": f"{dir_rel}/{name}" if dir_rel else name,
                    "parent": dir_rel,
                }
            )
        return normalized

    @staticmethod
    def _normalize_search_entries(
        entries: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for entry in entries:
            rel = str(entry.get("path", ""))
            if not rel:
                continue
            normalized.append(
                {
                    "name": rel.rsplit("/", 1)[-1],
                    "type": str(entry.get("type", "file")),
                    "path": str(entry.get("displayPath", "") or rel),
                    "rel": rel,
                    "parent": rel.rsplit("/", 1)[0] if "/" in rel else "",
                }
            )
        return normalized

    def _ensure_ref_search(self, query: str) -> None:
        """Fetch one bare-query workspace search in the background."""
        if query in self._ref_search_cache or query in self._ref_search_fetching:
            return
        searcher = self._file_searcher
        if searcher is None:
            return
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return
        self._ref_search_fetching.add(query)
        generation = self._ref_generation

        async def _fetch() -> None:
            try:
                entries = await searcher(query)
            except Exception:
                entries = []
            self._ref_search_fetching.discard(query)
            self._ref_search_cache[query] = self._normalize_search_entries(entries)
            if generation == self._ref_generation:
                self._render_ref_popover(self._ref_query)

        asyncio.ensure_future(_fetch())

    def set_file_searcher(
        self, searcher: Callable[[str], Awaitable[list[dict[str, Any]]]] | None
    ) -> None:
        """Enable recursive fuzzy @ search for bare typed queries (dsh parity)."""
        self._file_searcher = searcher
        self._reset_ref_state()
        self._render_ref_popover(self._ref_query)

    def set_file_lister(
        self, lister: Callable[[str], Awaitable[list[dict[str, Any]]]] | None
    ) -> None:
        """Enable lazy per-directory @ listings from the host (overrides static)."""
        self._file_lister = lister
        self._reset_ref_state()
        self._render_ref_popover(self._ref_query)

    def _insert_skill(self, name: str) -> None:
        """Insert a ``$skill `` tag, replacing the typed dollar token."""
        cleaned = name.strip().lstrip("$")
        if not cleaned:
            return
        existing = self.input.value or ""
        span = self._active_skill_span(existing)
        if span is not None:
            existing = existing[:span]
        self.input.set_value(f"{existing.rstrip()} ${cleaned} ".lstrip())
        self.skill_popover.classes(add="hidden")
        self._notify_draft_change()

    def _insert_reference(self, token: str) -> None:
        cleaned = token.strip()
        if not cleaned:
            return
        if not cleaned.startswith("@"):
            cleaned = f"@{cleaned}"
        existing = self.input.value or ""
        at_idx = existing.rfind("@")
        if at_idx != -1 and " " not in existing[at_idx:]:
            existing = existing[:at_idx]
        self.input.set_value(f"{existing.rstrip()} {cleaned} ".lstrip())
        self.ref_popover.classes(add="hidden")

    def set_autocomplete_sources(
        self, files: list[str] | None = None, sessions: list[str] | None = None
    ) -> None:
        """Update `$`, `/` and `@` popover suggestions dynamically."""
        if files is not None:
            self.available_files = list(files)
        if sessions is not None:
            self.available_sessions = list(sessions)
        self._render_ref_popover()

    def set_skill_catalog(self, skills: list[dict[str, Any]]) -> None:
        """Update the `$` skill popover catalog (host skills/list rows)."""
        self.skill_catalog = list(skills or [])

    def set_command_descriptors(self, descriptors: list[dict[str, Any]]) -> None:
        """Adopt host command descriptors (commands/list rows).

        Each row carries name/description/presentation. The `/` popover,
        chip row, and help dialog render from this list; dispatch follows
        presentation (headless passes through, interactive presents or
        invokes via ``on_command_invoke``).
        """
        rows: list[dict[str, Any]] = []
        for row in descriptors or []:
            name = str(row.get("name", "")).strip().lstrip("/")
            if not name:
                continue
            rows.append(
                {
                    "name": name,
                    "description": str(row.get("description", "") or "Run command"),
                    "presentation": str(row.get("presentation", "") or "headless"),
                }
            )
        # /model and /help are client-owned presentation (the model picker
        # rides typed RPCs; help renders the descriptor list itself), so the
        # host list omits them — guarantee their presence after adopting rows.
        present = {row["name"] for row in rows}
        for client_name in ("model", "help"):
            if client_name not in present:
                rows.append(
                    {
                        "name": client_name,
                        "description": SLASH_COMMAND_HELP.get(
                            f"/{client_name}", "Run command"
                        ),
                        "presentation": "interactive",
                    }
                )
        if rows:
            self.command_descriptors = rows
            self.slash_commands = [f"/{row['name']}" for row in rows]
            self._render_slash_container()

    def _render_slash_container(self) -> None:
        self.slash_container.clear()
        with self.slash_container:
            for cmd in self.slash_commands:
                ui.button(
                    cmd,
                    on_click=lambda _, c=cmd: self._select_slash_command(c),
                ).props("dense flat no-caps size=xs").classes(
                    "mth-font-mono text-[11px] mth-ink-accent mth-recessed rounded-lg px-2"
                )

    def _descriptor_for(self, token: str) -> dict[str, Any] | None:
        name = token.lstrip("/").lower()
        for row in self.command_descriptors:
            if str(row.get("name", "")).lower() == name:
                return row
        return None

    def _invoke_command(self, name: str, text: str) -> bool:
        """Complete an interactive command through the host, when wired."""
        if self.on_command_invoke is None:
            return False
        self.on_command_invoke(name, text)
        return True

    def set_placeholder(self, text: str) -> None:
        """Update textarea placeholder text dynamically."""
        self.input.props(f"placeholder={text!r}")

    def set_voice_available(self, stt_available: bool) -> None:
        """Show or hide the offline STT mic button based on host capability."""
        self.stt_available = stt_available
        self.mic_btn.set_visibility(stt_available)

    def _notify_draft_change(self) -> None:
        """Report the current TEXT draft to the host for persistence.

        Attachments are never persisted. Programmatic `set_text` (host
        restore) deliberately does not notify, so restore cannot loop.
        """
        if self.on_draft_change is not None:
            self.on_draft_change(str(self.input.value or ""))

    def insert_draft(self, text: str) -> None:
        """Insert transcribed speech text cleanly into the composer draft."""
        snippet = text.strip()
        if not snippet:
            return
        existing = self.input.value or ""
        if not existing:
            self.input.set_value(snippet)
        elif existing.endswith((" ", "\n")):
            self.input.set_value(f"{existing}{snippet}")
        else:
            self.input.set_value(f"{existing} {snippet}")
        self._notify_draft_change()

    def insert_quote_draft(self, quote_text: str) -> None:
        """Insert a formatted Markdown quote, blank-line separated from the draft."""
        existing = self.input.value or ""
        if not existing:
            self.input.set_value(f"{quote_text}\n\n")
        elif existing.endswith("\n\n"):
            self.input.set_value(f"{existing}{quote_text}\n\n")
        elif existing.endswith("\n"):
            self.input.set_value(f"{existing}\n{quote_text}\n\n")
        else:
            self.input.set_value(f"{existing}\n\n{quote_text}\n\n")
        self._notify_draft_change()

    def set_recording(self, recording: bool) -> None:
        """Update mic button recording visual state."""
        self.is_recording = recording
        self.mic_btn.props(f"icon={'stop_circle' if recording else 'mic'}")
        self.mic_btn.classes(
            replace="w-8 h-8 rounded-full shrink-0 "
            + ("mth-ink-danger animate-pulse" if recording else "mth-ink-secondary")
        )
        # classes(replace=...) wipes the 'hidden' class behind visibility;
        # restore it while STT is unavailable so the mic stays hidden.
        if not self.mic_btn.visible:
            self.mic_btn.classes(add="hidden")

    def _handle_mic_click(self) -> None:
        if not self.stt_available:
            return
        next_state = not self.is_recording
        self.set_recording(next_state)
        try:
            if next_state:
                ui.run_javascript(
                    f"""
                    (async () => {{
                        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return;
                        const map = (window.__mthVoiceRecMap = window.__mthVoiceRecMap || {{}});
                        const stream = await navigator.mediaDevices.getUserMedia({{audio: true}});
                        const mime = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg'].find(
                            (t) => typeof MediaRecorder !== 'undefined' && typeof MediaRecorder.isTypeSupported === 'function' && MediaRecorder.isTypeSupported(t)
                        ) || '';
                        const rec = mime ? new MediaRecorder(stream, {{mimeType: mime}}) : new MediaRecorder(stream);
                        const chunks = [];
                        rec.ondataavailable = (e) => {{ if (e.data.size > 0) chunks.push(e.data); }};
                        rec.onstop = async () => {{
                            stream.getTracks().forEach(t => t.stop());
                            const blob = new Blob(chunks, {{type: rec.mimeType || mime || 'audio/webm'}});
                            const buf = await blob.arrayBuffer();
                            const bytes = new Uint8Array(buf);
                            let bin = '';
                            for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
                            emitEvent('mth-voice-audio', {{audioBase64: btoa(bin)}}, {self.id});
                        }};
                        map[String({self.id})] = rec;
                        rec.start();
                    }})();
                    """
                )
            else:
                ui.run_javascript(
                    f"(() => {{ const rec = (window.__mthVoiceRecMap || {{}})[String({self.id})]; if (rec && rec.state !== 'inactive') rec.stop(); }})();"
                )
        except Exception:
            pass

    def _handle_voice_audio_event(self, e: Any) -> None:
        self.set_recording(False)
        args = getattr(e, "args", None)
        audio_b64 = args.get("audioBase64") if isinstance(args, dict) else None
        if isinstance(audio_b64, str) and audio_b64 and self.on_voice_audio is not None:
            self.on_voice_audio(audio_b64)

    def _open_model_dialog(self) -> None:
        dialog = MthModelSelectDialog(
            current_model=self.current_model,
            available_models=self.available_models,
            reasoning_effort=self.reasoning_effort,
            on_select=self._handle_model_selected,
        )
        dialog.open()

    def set_available_models(
        self,
        options: list[MthModelOption],
        current: str | None = None,
    ) -> None:
        """Swap in the host-discovered catalog and refresh the trigger label.

        A current selection no longer served by any mounted provider falls
        back to the first discovered entry; an empty catalog keeps the last
        selection (nothing to choose from yet).
        """
        self.available_models = list(options)
        if current is not None:
            self.current_model = current
        elif self.available_models:
            served = {opt.id for opt in self.available_models}
            if self.current_model not in served:
                self.current_model = self.available_models[0].id
        self.reasoning_effort = _effective_effort(
            self.available_models, self.current_model, self.reasoning_effort
        )
        self._update_model_btn_label()

    def _model_options_by_provider(self) -> list[tuple[str, list[MthModelOption]]]:
        """Group catalog options by provider route, preserving discovery order."""
        groups: dict[str, list[MthModelOption]] = {}
        for opt in self.available_models:
            groups.setdefault(opt.provider, []).append(opt)
        return list(groups.items())

    def _render_model_menu_pane(self) -> None:
        """Render the model submenu pane, showing inline search when > 4 models (dsh parity)."""
        if len(self.available_models) > 4:
            search_in = (
                ui.input(placeholder="Search models...")
                .props("dense borderless clearable")
                .classes(
                    "w-full px-2 py-1 text-xs mth-ink-primary border-b mth-border-seam mb-1"
                )
            )
            items_box = ui.column().classes(
                "w-full gap-0.5 max-h-[260px] overflow-y-auto"
            )

            def _refresh(_e: Any = None) -> None:
                items_box.clear()
                with items_box:
                    self._render_model_menu_items(str(search_in.value or ""))

            bind_live_search(search_in, _refresh)
            _refresh()
        else:
            self._render_model_menu_items()

    def _render_model_menu_items(self, query: str = "") -> None:
        """Render provider-grouped model entries (dsh selector parity)."""
        if not self.available_models:
            ui.label("No models available.").classes("px-3 py-2 text-xs mth-ink-muted")
            return
        needle = query.strip().lower()
        any_rendered = False
        for provider, options in self._model_options_by_provider():
            filtered = [
                opt
                for opt in options
                if not needle
                or needle in opt.label().lower()
                or needle in opt.id.lower()
                or needle in provider.lower()
            ]
            if not filtered:
                continue
            any_rendered = True
            ui.label(provider.upper()).classes(
                "px-2.5 pt-1.5 pb-0.5 text-[10px] uppercase tracking-wide mth-ink-muted"
            )
            for opt in filtered:
                is_selected = opt.id == self.current_model
                with ui.menu_item(
                    on_click=lambda _, mdl=opt.id: self._handle_model_selected(
                        mdl, self.reasoning_effort
                    )
                ).classes("mth-row-hover rounded-lg px-2.5 py-1.5 text-xs"):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 flex-nowrap"
                    ):
                        ui.label(opt.label()).classes(
                            "mth-ink-primary truncate"
                            if is_selected
                            else "mth-ink-secondary truncate"
                        )
                        with ui.row().classes("items-center gap-1 shrink-0"):
                            for badge_text in _badge_texts(opt):
                                ui.label(badge_text).classes(
                                    "text-[9px] px-1.5 py-0.5 rounded-full "
                                    "mth-recessed mth-ink-accent"
                                )
                            if is_selected:
                                ui.icon("check", size="14px").classes("mth-ink-accent")
        if not any_rendered:
            ui.label("No models match your search").classes(
                "px-3 py-2 text-xs mth-ink-muted"
            )

    def _handle_model_selected(self, model: str, effort: str) -> None:
        effective = _effective_effort(self.available_models, model, effort)
        self.current_model = model
        self.reasoning_effort = effective
        self._update_model_btn_label()
        if self.on_model_change:
            self.on_model_change(model, effective)

    def _request_permission_change(self, preset: str) -> None:
        """Confirm elevated permission presets (danger-full-access / auto) before enabling (dsh parity).

        Mirrors dsh RiskConfirmation: the enable action stays unavailable
        until the explicit acknowledgement checkbox is checked; cancel
        (button, backdrop, or Escape) applies nothing.
        """
        if preset not in ("danger-full-access", "auto") or (
            preset == self.permission_preset
        ):
            self._set_permission(preset)
            return
        title, desc, acknowledge, enable = ELEVATED_PERMISSION_TITLES[preset]
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "w-[400px] max-w-[92vw] mth-elevated p-4 rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("items-center gap-2"):
                ui.icon("warning", size="18px").classes("mth-ink-warn")
                ui.label(title).classes("text-sm font-semibold mth-ink-primary")
            ui.label(desc).classes("text-xs mth-ink-secondary leading-relaxed")

            def _confirm() -> None:
                self._set_permission(preset)
                dialog.close()

            def _acknowledged(e: Any) -> None:
                if e.value:
                    confirm_btn.enable()
                else:
                    confirm_btn.disable()

            ui.checkbox(acknowledge, on_change=_acknowledged).classes(
                "text-xs mth-ink-secondary"
            )
            with ui.row().classes("w-full justify-end gap-2 pt-1"):
                ui.button("Cancel", on_click=dialog.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")
                confirm_btn = (
                    ui.button(enable, on_click=_confirm)
                    .props("dense unelevated no-caps size=sm")
                    .classes("mth-btn-accent px-4")
                )
            confirm_btn.disable()
        dialog.open()

    def _set_permission(self, preset: str) -> None:
        self.permission_preset = preset
        preset_labels = {
            "auto": "Auto review",
            "workspace-write": "Workspace Write",
            "read-only": "Read Only",
            "danger-full-access": "Full access",
        }
        self.perm_btn.text = preset_labels.get(preset, preset)
        if self._invoke_command("permission", preset):
            return
        if self.on_permission_change:
            self.on_permission_change(preset)

    def _toggle_plan_mode(self) -> None:
        if self._invoke_command("plan", ""):
            return
        self.plan_mode = not self.plan_mode
        if self.plan_mode:
            self.plan_btn.classes(add="mth-ink-accent", remove="hidden")
        else:
            self.plan_btn.classes(add="hidden", remove="mth-ink-accent")
        if self.on_plan_toggle:
            self.on_plan_toggle(self.plan_mode)

    def _render_attachments(self) -> None:
        self.attachment_rail.clear()
        if not self.attachments:
            return
        with self.attachment_rail:
            for att in self.attachments:
                with ui.row().classes(
                    "items-center gap-1.5 mth-recessed px-2.5 py-1 rounded-xl text-xs"
                ):
                    ui.icon(
                        "image" if att.is_image else "description", size="14px"
                    ).classes("mth-ink-accent" if att.is_image else "mth-ink-muted")
                    ui.label(att.name).classes("mth-ink-primary truncate max-w-[140px]")
                    if att.size_bytes > 0:
                        ui.label(f"({format_tokens(att.size_bytes)}B)").classes(
                            "text-[10px] mth-ink-muted mth-font-mono"
                        )
                    ui.button(
                        icon="close",
                        on_click=lambda _, aid=att.id: self._remove_attachment(aid),
                    ).props("dense flat round size=xs").classes(
                        "mth-ink-muted hover:mth-ink-danger ml-1"
                    )

    def add_attachment(
        self,
        name: str,
        size_bytes: int = 0,
        is_image: bool = False,
        *,
        data_b64: str = "",
        media_type: str = "text/plain",
    ) -> MthAttachment:
        """Add an attachment chip to the composer."""
        att = MthAttachment(
            id=str(uuid.uuid4())[:8],
            name=name,
            size_bytes=size_bytes,
            media_type=media_type,
            is_image=is_image,
            data_b64=data_b64,
        )
        self.attachments.append(att)
        self._render_attachments()
        if self.on_attachment_add:
            self.on_attachment_add(att)
        return att

    def _remove_attachment(self, attachment_id: str) -> None:
        for att in list(self.attachments):
            if att.id == attachment_id:
                self.attachments.remove(att)
                break
        self._render_attachments()
        if self.on_attachment_remove:
            self.on_attachment_remove(attachment_id)

    def _handle_attach_click(self) -> None:
        """Open file upload & workspace file attachment dialog (dsh parity)."""
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "w-[420px] max-w-[92vw] mth-elevated p-4 rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes(
                "w-full items-center justify-between pb-1 border-b mth-border-seam"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("attach_file", size="18px").classes("mth-ink-accent")
                    ui.label("Attach files & context").classes(
                        "text-sm font-semibold mth-ink-primary"
                    )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            async def _on_upload(e: Any) -> None:
                uploaded = e.file
                data = await uploaded.read()
                name = str(getattr(uploaded, "name", "") or "uploaded-file")
                mime = (
                    str(getattr(uploaded, "content_type", "") or "")
                    or "application/octet-stream"
                )
                is_img = mime.startswith("image/") or name.lower().endswith(
                    (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
                )
                self.add_attachment(
                    name=name,
                    size_bytes=len(data),
                    is_image=is_img,
                    data_b64=base64.b64encode(data).decode("ascii"),
                    media_type=mime,
                )
                dialog.close()

            ui.upload(
                label="Upload from device",
                auto_upload=True,
                on_upload=_on_upload,
            ).props("flat bordered").classes("w-full mth-recessed rounded-xl text-xs")

            if self.available_files:
                ui.label("Or attach from workspace").classes(
                    "text-[11px] font-semibold mth-ink-muted pt-1"
                )
                with ui.column().classes("w-full max-h-[160px] overflow-y-auto gap-1"):
                    for fname in self.available_files[:8]:

                        def _attach_ws(_e: Any = None, f: str = fname) -> None:
                            is_img = f.lower().endswith(
                                (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")
                            )
                            self.add_attachment(name=f, size_bytes=0, is_image=is_img)
                            dialog.close()

                        with (
                            ui.row()
                            .classes(
                                "w-full items-center gap-2 px-2.5 py-1.5 rounded-xl mth-row-hover cursor-pointer text-xs"
                            )
                            .on("click", _attach_ws)
                        ):
                            ui.icon("description", size="14px").classes("mth-ink-muted")
                            ui.label(fname).classes(
                                "mth-font-mono mth-ink-primary truncate"
                            )
        dialog.open()

    def _toggle_slash_commands(self) -> None:
        is_hidden = "hidden" in self.slash_popover.classes
        if is_hidden:
            self._render_slash_popover()
            self.slash_popover.classes(remove="hidden")
            self.skill_popover.classes(add="hidden")
            self.ref_popover.classes(add="hidden")
        else:
            self.slash_popover.classes(add="hidden")

    def _toggle_skill_popover(self) -> None:
        is_hidden = "hidden" in self.skill_popover.classes
        if is_hidden:
            self._render_skill_popover()
            self.skill_popover.classes(remove="hidden")
            self.slash_popover.classes(add="hidden")
            self.ref_popover.classes(add="hidden")
        else:
            self.skill_popover.classes(add="hidden")

    def _handle_input_change(self, e: Any) -> None:
        args = getattr(e, "args", None)
        val = args if isinstance(args, str) else (self.input.value or "")
        if val.startswith("/"):
            cmd_prefix = val.split()[0]
            self._render_slash_popover(cmd_prefix)
            self.slash_popover.classes(remove="hidden")
            self.slash_container.classes(add="hidden")
            self.skill_popover.classes(add="hidden")
            self.ref_popover.classes(add="hidden")
            self._reset_ref_state()
            if val.startswith("/plan"):
                self.hint_label.text = "[outline steps before tool execution]"
                self.hint_label.classes(remove="hidden")
            elif val.startswith("/goal"):
                self.hint_label.text = "[autonomous objective]"
                self.hint_label.classes(remove="hidden")
            else:
                self.hint_label.classes(add="hidden")
        else:
            skill_idx = self._active_skill_span(val)
            span = self._active_ref_span(val)
            if skill_idx is not None:
                self._render_skill_popover(val[skill_idx + 1 :])
                self.skill_popover.classes(remove="hidden")
                self.slash_popover.classes(add="hidden")
                self.slash_container.classes(add="hidden")
                self.ref_popover.classes(add="hidden")
                self.hint_label.classes(add="hidden")
            elif span is not None:
                self._render_ref_popover(val[span[0] + 1 :])
                self.ref_popover.classes(remove="hidden")
                self.skill_popover.classes(add="hidden")
                self.slash_popover.classes(add="hidden")
                self.slash_container.classes(add="hidden")
                self.hint_label.classes(add="hidden")
            else:
                self._reset_ref_state()
                self.slash_popover.classes(add="hidden")
                self.skill_popover.classes(add="hidden")
                self.ref_popover.classes(add="hidden")
                self.slash_container.classes(add="hidden")
                self.hint_label.classes(add="hidden")
        self._notify_draft_change()

    def _open_help_dialog(self) -> None:
        """Show every advertised slash command with its real local action."""
        with (
            ui.dialog() as dialog,
            ui.card().classes(
                "w-[420px] max-w-[92vw] mth-elevated p-4 rounded-2xl gap-3"
            ),
        ):
            ui.label("Slash commands").classes("text-sm font-semibold mth-ink-primary")
            with ui.column().classes("w-full gap-1"):
                for row in self.command_descriptors:
                    ui.label(
                        f"/{row['name']} — {row.get('description') or SLASH_COMMAND_HELP.get('/' + str(row['name']), 'host command')}"
                    ).classes("text-xs mth-ink-secondary")
            ui.button("Close", on_click=dialog.close).props(
                "dense flat no-caps size=sm"
            )
        self.help_dialog = dialog
        dialog.open()

    def _present_slash_command(self, cmd: str) -> bool:
        """Render presentation for an interactive command; True when consumed.

        Dialogs/menus are presentation only: completing one invokes the host
        handler via ``on_command_invoke`` when wired (see _toggle_plan_mode,
        goal dialog, _set_permission), else falls back to the legacy typed
        callbacks for embedders without a host.
        """
        descriptor = self._descriptor_for(cmd)
        if descriptor is None or descriptor.get("presentation") != "interactive":
            return False
        self.input.set_value("")
        self._notify_draft_change()
        if cmd == "/model":
            self._open_model_dialog()
        elif cmd == "/plan":
            self._toggle_plan_mode()
        elif cmd == "/goal":
            self._open_goal_dialog()
        elif cmd == "/permission":
            self._permission_menu.open()
        elif cmd == "/export":
            if self.on_export is not None:
                self.on_export()
        elif cmd == "/help":
            self._open_help_dialog()
        else:
            return False
        return True

    def _dispatch_slash_command(self, text: str) -> bool:
        """Route a leading-``/`` submission by host descriptor presentation.

        Headless commands pass through to ``on_send`` (host prompt dispatch).
        Interactive commands with arguments complete through the host handler
        (``on_command_invoke``) when wired; without arguments they present
        their dialog/menu. Unknown tokens keep the unhandled rule.
        """
        stripped = text.strip()
        if not stripped.startswith("/"):
            return False
        first = stripped.split()[0]
        descriptor = self._descriptor_for(first)
        if descriptor is None:
            return self._consume_unhandled_slash_command(text)
        if descriptor.get("presentation") != "interactive":
            return False
        args = stripped[len(first) :].strip()
        if args and self._invoke_command(str(descriptor["name"]), args):
            self.input.set_value("")
            self._notify_draft_change()
            return True
        return self._present_slash_command(first)

    def _consume_unhandled_slash_command(self, text: str) -> bool:
        """Intercept slash commands with no local or host action instead of sending them.

        Host commands (``HOST_SLASH_COMMANDS``) pass through to ``on_send``
        for the harness command registry. Everything else unhandled — bare
        unknown tokens, advertised local commands given arguments, and
        custom advertised commands — is intercepted with the draft preserved
        for editing. Ordinary sentences merely starting with a slash word
        are still sent as prompts.
        """
        stripped = text.strip()
        if not stripped.startswith("/"):
            return False
        parts = stripped.split()
        first = parts[0]
        descriptor = self._descriptor_for(first)
        if descriptor is not None and descriptor.get("presentation") != "interactive":
            return False
        if first not in self.slash_commands and len(parts) != 1:
            return False
        ui.notify(f"Unhandled slash command: {first}", type="warning")
        return True

    def _select_slash_command(self, cmd: str) -> None:
        self.slash_popover.classes(add="hidden")
        self.skill_popover.classes(add="hidden")
        self.slash_container.classes(add="hidden")
        if self._present_slash_command(cmd):
            return
        descriptor = self._descriptor_for(cmd)
        if descriptor is not None and descriptor.get("presentation") != "interactive":
            self.input.set_value(cmd)
            self.submit()
            return
        self.input.set_value(f"{cmd} ")

    def _handle_keydown(self, e: Any) -> None:
        if self._ref_popover_open() and self._ref_rows:
            self._activate_ref_selection()
            return
        if self._skill_popover_open() and self._skill_rows:
            self._activate_skill_selection()
            return
        if self._slash_popover_open() and self._slash_rows:
            self._activate_slash_selection()
            return
        args = getattr(e, "args", {}) or {}
        ctrl_key = args.get("ctrlKey", False)
        shift_key = args.get("shiftKey", False)
        if not shift_key or ctrl_key:
            self.submit()

    def _handle_action_click(self) -> None:
        if self.is_running:
            self.abort()
        else:
            self.submit()

    def set_text(self, text: str) -> None:
        """Set the input value."""
        self.input.set_value(text)

    def get_text(self) -> str:
        """Return the current input value stripped of trailing whitespace."""
        val = self.input.value or ""
        return val.strip()

    def pop_next_queued(self) -> MthQueuedMessage | None:
        """Remove and return the next queued message, refreshing the Queue Dock."""
        if not self.queued_messages:
            return None
        nxt = self.queued_messages.pop(0)
        self.set_queued_messages(self.queued_messages, on_remove=self._remove_queued)
        return nxt

    def _remove_queued(self, msg_id: str) -> None:
        remaining = [m for m in self.queued_messages if m.id != msg_id]
        self.set_queued_messages(remaining, on_remove=self._remove_queued)

    def _accept_pending_submission(self) -> None:
        """Clear a dispatched draft once the host accepted it (submission echo)."""
        if self.pending_submission is None:
            return
        _text, submitted_attachments = self.pending_submission
        self.pending_submission = None
        self.last_submitted_attachments = submitted_attachments
        self.attachments.clear()
        self._render_attachments()
        self.input.set_value("")
        self.input.enable()
        self._notify_draft_change()

    def restore_pending_submission(self) -> None:
        """Keep the pending draft editable when the host rejects the prompt."""
        if self.pending_submission is None:
            return
        self.pending_submission = None
        self.input.enable()

    def submit(self) -> None:
        """Submit the current prompt to the turn loop (or queue while busy)."""
        if self.pending_submission is not None:
            return
        text = self.get_text()
        if not text and not self.attachments:
            return
        self.slash_popover.classes(add="hidden")
        self.skill_popover.classes(add="hidden")
        self.ref_popover.classes(add="hidden")
        self.slash_container.classes(add="hidden")
        self.hint_label.classes(add="hidden")
        if self._dispatch_slash_command(text):
            return
        submitted_attachments = list(self.attachments)
        self.pending_submission = (text, submitted_attachments)
        self.input.disable()
        try:
            if self.is_running and self.busy_send_mode == "queue":
                queued = MthQueuedMessage(id=str(uuid.uuid4())[:8], text=text)
                self.queued_messages.append(queued)
                self.set_queued_messages(
                    self.queued_messages, on_remove=self._remove_queued
                )
                if self.on_queue_message:
                    self.on_queue_message(queued)
            elif self.on_send_with_attachments:
                self.on_send_with_attachments(text, submitted_attachments)
            elif self.on_send:
                self.on_send(text)
        except Exception:
            self.restore_pending_submission()
            raise
        self._accept_pending_submission()

    def abort(self) -> None:
        """Trigger cooperative cancellation."""
        if self.on_abort:
            self.on_abort()

    def set_running(self, running: bool) -> None:
        """Toggle between single Stop button (running) and Ember Send button (idle)."""
        self.is_running = running
        if running:
            self.action_btn.classes(add="hidden")
            self.stop_btn.classes(remove="hidden")
        else:
            # Tooltip is created once at build; recreating it here minted a
            # fresh element per turn-end and raised RuntimeError when the
            # current slot's parent was already deleted (replay delivery).
            self.action_btn.props("icon=arrow_upward")
            self.action_btn.classes(remove="hidden")
            self.stop_btn.classes(add="hidden")

    def update_metrics(self, metrics: MthSessionStats) -> None:
        """Forward metric updates to stats pills."""
        self.stats_pills.update_metrics(metrics)

    def update_context_occupancy(self, occupancy: MthContextOccupancy) -> None:
        """Forward context usage updates to the context meter."""
        self.context_occupancy = occupancy
        self.context_meter.set_occupancy(occupancy)

    def matches_slash_command(self, prefix: str) -> list[str]:
        """Filter known slash commands matching input prefix."""
        if not prefix.startswith("/"):
            return []
        prefix_lower = prefix.lower()
        return [
            cmd for cmd in self.slash_commands if cmd.lower().startswith(prefix_lower)
        ]

    def set_busy_send_mode(self, mode: str) -> None:
        """Set busy-Enter send mode ('queue' or 'steer')."""
        self.busy_send_mode = "steer" if mode == "steer" else "queue"

    def set_todos(self, todos: list[MthTodoItem]) -> None:
        """Render the collapsible Todo Dock stacked above the composer."""
        self.todos = list(todos)
        self.todo_dock.clear()
        if not self.todos:
            return
        completed = sum(1 for item in self.todos if item.status == "completed")
        with self.todo_dock:
            with ui.expansion(
                f"Tasks ({completed}/{len(self.todos)})", icon="checklist"
            ).classes("w-full mth-elevated rounded-2xl text-xs"):
                with ui.column().classes("w-full gap-1 px-2 pb-2"):
                    for item in self.todos:
                        dot_color = (
                            "var(--mg-status-pass-fg)"
                            if item.status == "completed"
                            else (
                                "var(--mg-accent-primary)"
                                if item.status == "in_progress"
                                else "var(--mg-border-interactive)"
                            )
                        )
                        text_cls = (
                            "line-through mth-ink-muted"
                            if item.status == "completed"
                            else "mth-ink-primary"
                        )
                        with ui.row().classes("w-full items-center gap-2 py-0.5"):
                            ui.element("div").classes(
                                "w-2 h-2 rounded-full shrink-0"
                            ).style(f"background: {dot_color};")
                            ui.label(item.content).classes(f"text-xs {text_cls}")

    def set_goal(
        self,
        goal: MthGoalState,
        on_toggle_pause: Callable[[], Any] | None = None,
        on_clear: Callable[[], Any] | None = None,
    ) -> None:
        """Render the Goal Bar stacked above the composer when a goal is active."""
        self.goal = goal
        self.goal_bar.clear()
        if not goal.active or not goal.objective:
            return
        with self.goal_bar:
            with (
                ui.row()
                .classes(
                    "w-full items-center justify-between mth-elevated rounded-2xl px-3 py-2 text-xs"
                )
                .style("border-color: var(--mg-accent-primary);")
            ):
                with ui.row().classes("items-center gap-2 overflow-hidden flex-grow"):
                    ui.icon("flag", size="16px").classes("mth-ink-accent shrink-0")
                    ui.label(goal.objective).classes(
                        "mth-ink-primary font-medium truncate"
                    )
                    if goal.round_count > 0:
                        ui.label(f"Round {goal.round_count}").classes(
                            "mth-font-mono text-[10px] mth-recessed px-1.5 py-0.5 rounded mth-ink-accent"
                        )
                with ui.row().classes("items-center gap-1 shrink-0"):
                    if on_toggle_pause:
                        ui.button(
                            "Resume" if goal.paused else "Pause",
                            on_click=on_toggle_pause,
                        ).props("dense flat no-caps size=xs").classes("mth-ink-accent")
                    if on_clear:
                        ui.button(icon="close", on_click=on_clear).props(
                            "dense flat round size=xs"
                        ).classes("mth-ink-muted hover:mth-ink-primary")

    def set_queued_messages(
        self,
        messages: list[MthQueuedMessage],
        on_remove: Callable[[str], Any] | None = None,
    ) -> None:
        """Render the Queue Dock above the composer when messages are queued."""
        self.queued_messages = list(messages)
        self.queue_dock.clear()
        if not self.queued_messages:
            return
        with self.queue_dock:
            with ui.column().classes("w-full mth-elevated rounded-2xl p-2.5 gap-1"):
                ui.label(f"Queued ({len(self.queued_messages)})").classes(
                    "text-[11px] font-semibold mth-ink-muted px-1"
                )
                for msg in self.queued_messages:
                    with ui.row().classes(
                        "w-full items-center justify-between px-2.5 py-1 rounded-xl mth-recessed text-xs"
                    ):
                        ui.label(msg.text).classes("mth-ink-primary truncate flex-grow")
                        if on_remove:
                            ui.button(
                                icon="close",
                                on_click=lambda _, mid=msg.id: on_remove(mid),
                            ).props("dense flat round size=xs").classes(
                                "mth-ink-muted hover:mth-ink-danger"
                            )

    def show_approval(
        self,
        call_id: str,
        tool_name: str,
        reason: str | None = None,
        command_detail: str | None = None,
        on_allow: Callable[[str], Any] | None = None,
        on_reject: Callable[[str], Any] | None = None,
        on_allow_session: Callable[[str], Any] | None = None,
        digest: str | None = None,
    ) -> MthApprovalPanel:
        """Display an approval takeover card above the composer."""
        self.takeover_slot.clear()
        with self.takeover_slot:
            panel = MthApprovalPanel(
                call_id=call_id,
                tool_name=tool_name,
                reason=reason,
                command_detail=command_detail,
                on_allow=on_allow,
                on_reject=on_reject,
                on_allow_session=on_allow_session,
                digest=digest,
            )
        return panel

    def clear_approval(self) -> None:
        """Dismiss any active composer takeover card."""
        self.takeover_slot.clear()

    def show_user_question(
        self,
        question_id: str,
        question: str,
        options: list[str] | None = None,
        *,
        on_answer: Callable[[dict[str, Any]], Any] | None = None,
        on_skip: Callable[[str], Any] | None = None,
    ) -> None:
        """Display DSH-parity composer-attached User Question takeover card."""
        self.takeover_slot.clear()
        selected: list[str] = []
        with self.takeover_slot:
            with (
                ui.card()
                .classes("w-full mth-elevated rounded-2xl p-3.5 gap-2")
                .style("border-color: var(--mg-status-warn-fg);")
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("help_outline", size="16px").classes("mth-ink-warn")
                        ui.label("Question from agent").classes(
                            "text-xs font-semibold mth-ink-warn"
                        )
                    ui.button(
                        "Skip",
                        on_click=lambda: self._settle_question(
                            question_id, None, on_answer=on_answer, on_skip=on_skip
                        ),
                    ).props("dense flat no-caps size=xs").classes("mth-ink-muted")
                ui.label(question).classes("text-sm font-medium mth-ink-primary")
                for opt in options or []:

                    def _toggle(val: bool, o: str = opt) -> None:
                        if val and o not in selected:
                            selected.append(o)
                        elif not val and o in selected:
                            selected.remove(o)

                    ui.checkbox(
                        opt, on_change=lambda e, f=_toggle: f(bool(e.value))
                    ).props("dense size=sm").classes("text-xs mth-ink-primary")
                custom_in = (
                    ui.input(placeholder="Or type a custom response...")
                    .props("dense outlined")
                    .classes("w-full text-xs")
                )
                with ui.row().classes("w-full justify-end gap-2 pt-1"):
                    ui.button(
                        "Submit Answer",
                        on_click=lambda: self._settle_question(
                            question_id,
                            {
                                "questionId": question_id,
                                "selected": list(selected),
                                "custom": str(custom_in.value or "").strip(),
                            },
                            on_answer=on_answer,
                            on_skip=on_skip,
                        ),
                    ).props("dense unelevated no-caps size=sm").classes(
                        "mth-btn-accent px-4"
                    )

    def _settle_question(
        self,
        question_id: str,
        payload: dict[str, Any] | None,
        *,
        on_answer: Callable[[dict[str, Any]], Any] | None = None,
        on_skip: Callable[[str], Any] | None = None,
    ) -> None:
        self.takeover_slot.clear()
        if payload is None:
            if on_skip:
                on_skip(question_id)
            elif on_answer:
                on_answer({"questionId": question_id, "skipped": True})
        elif on_answer:
            on_answer(payload)

    def show_plan_review(
        self,
        title: str,
        summary: str,
        *,
        on_view_full: Callable[[], Any] | None = None,
        on_approve: Callable[[], Any] | None = None,
        on_request_changes: Callable[[], Any] | None = None,
    ) -> None:
        """Display DSH-parity Plan Review composer takeover card."""
        self.takeover_slot.clear()
        with self.takeover_slot:
            with (
                ui.card()
                .classes("w-full mth-elevated rounded-2xl p-3.5 gap-2")
                .style("border-color: var(--mg-accent-primary);")
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    with ui.row().classes("items-center gap-2"):
                        ui.element("div").classes(
                            "w-2 h-2 rounded-full animate-pulse"
                        ).style("background: var(--mg-accent-primary);")
                        ui.label("Plan review").classes(
                            "text-xs font-semibold mth-ink-accent"
                        )
                    if on_view_full is not None:
                        ui.button("View full plan", on_click=on_view_full).props(
                            "dense flat no-caps size=xs"
                        ).classes("text-xs mth-ink-accent")
                ui.label(title).classes("text-sm font-semibold mth-ink-primary")
                ui.label(summary).classes("text-xs mth-ink-secondary line-clamp-2")
                with ui.row().classes("w-full justify-end gap-2 pt-1"):
                    ui.button(
                        "Request changes",
                        on_click=lambda: self._settle_plan(on_request_changes),
                    ).props("dense flat no-caps size=sm").classes(
                        "mth-btn-neutral px-3"
                    )
                    ui.button(
                        "Approve",
                        on_click=lambda: self._settle_plan(on_approve),
                    ).props("dense unelevated no-caps size=sm").classes(
                        "mth-btn-accent px-4"
                    )

    def _settle_plan(self, callback: Callable[[], Any] | None) -> None:
        self.takeover_slot.clear()
        if callback is not None:
            callback()

    def _open_reference_picker(self) -> None:
        """Open searchable @-reference dialog to insert a file or session reference."""
        refs = [f"@{p}" for p in self.available_files[:6]]
        with (
            ui.dialog() as dialog,
            ui.card().classes("w-[380px] mth-elevated p-4 rounded-2xl gap-3"),
        ):
            with ui.row().classes(
                "w-full items-center justify-between pb-1 border-b mth-border-seam"
            ):
                ui.label("Insert @ Reference").classes(
                    "text-sm font-semibold mth-ink-primary"
                )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            ref_input = (
                ui.input(placeholder="Type path or choose below...")
                .props("dense outlined autofocus")
                .classes("w-full text-xs mth-font-mono")
            )

            def _insert(token: str) -> None:
                self._insert_reference(token)
                dialog.close()

            with ui.column().classes("w-full gap-1"):
                for ref in refs:
                    with (
                        ui.row()
                        .classes(
                            "w-full items-center gap-2 px-2.5 py-1.5 rounded-xl mth-row-hover cursor-pointer text-xs mth-font-mono mth-ink-accent"
                        )
                        .on("click", lambda _, r=ref: _insert(r))
                    ):
                        ui.icon("alternate_email", size="14px")
                        ui.label(ref)

            with ui.row().classes("w-full justify-end gap-2 pt-1"):
                ui.button("Cancel", on_click=dialog.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")
                ui.button(
                    "Insert",
                    on_click=lambda: _insert(str(ref_input.value or "")),
                ).props("dense unelevated no-caps size=sm").classes(
                    "mth-btn-accent px-4"
                )
        dialog.open()

    def _open_goal_dialog(self) -> None:
        """Open inline Goal editor dialog to set or update the autonomous goal."""
        with (
            ui.dialog() as dialog,
            ui.card().classes("w-[420px] mth-elevated p-4 rounded-2xl gap-3"),
        ):
            with ui.row().classes(
                "w-full items-center justify-between pb-1 border-b mth-border-seam"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("flag", size="18px").classes("mth-ink-accent")
                    ui.label("Set Autonomous Goal").classes(
                        "text-sm font-semibold mth-ink-primary"
                    )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")

            goal_input = (
                ui.input(
                    placeholder="Describe the objective to pursue until complete...",
                    value=self.goal.objective,
                )
                .props("dense outlined autofocus")
                .classes("w-full text-xs")
            )

            def _save() -> None:
                obj = str(goal_input.value or "").strip()
                if obj and not self._invoke_command("goal", obj):
                    new_goal = MthGoalState(objective=obj, active=True, round_count=1)
                    self.set_goal(
                        new_goal,
                        on_toggle_pause=self._toggle_goal_pause,
                        on_clear=self._clear_goal,
                    )
                    if self.on_goal_change:
                        self.on_goal_change(new_goal)
                dialog.close()

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button("Cancel", on_click=dialog.close).props(
                    "dense flat no-caps size=sm"
                ).classes("mth-ink-secondary")
                ui.button("Set Goal", on_click=_save).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-4")
        dialog.open()

    def _clear_goal(self) -> None:
        if self._invoke_command("goal", "clear"):
            return
        cleared = MthGoalState()
        self.set_goal(cleared)
        if self.on_goal_change:
            self.on_goal_change(cleared)

    def _toggle_goal_pause(self) -> None:
        verb = "resume" if self.goal.paused else "pause"
        if self._invoke_command("goal", verb):
            return
        updated = MthGoalState(
            objective=self.goal.objective,
            active=self.goal.active,
            paused=not self.goal.paused,
            round_count=self.goal.round_count,
        )
        self.set_goal(
            updated,
            on_toggle_pause=self._toggle_goal_pause,
            on_clear=self._clear_goal,
        )
        if self.on_goal_change:
            self.on_goal_change(updated)
