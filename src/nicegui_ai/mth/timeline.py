"""DSH-parity conversation timeline, WorkDetails accordion, Trajectory swimlane, and Magitech Hero."""

from __future__ import annotations

import contextlib
import json
import re
import time
from collections.abc import Callable
from typing import Any

from nicegui import core, ui

from ..markdown import autolink_bare_urls
from .action_card import MthActionCard, strip_action_card_blocks
from .brand import spark_mark_html
from .live_search import bind_live_search
from .state import (
    MthDeliverableItem,
    MthSession,
    MthToolCallItem,
    MthTrajectoryEntry,
    MthTurnItem,
    ToolExecutionStatus,
    format_clock_time,
    workspace_display_name,
)
from .tool_card import MthToolCard, create_tool_card

_SECRET_PATTERN = re.compile(
    r"\b(?:sk-[A-Za-z0-9_\-]{12,}|gh[pousr]_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_\-]{20,}|xox[baprs]-[A-Za-z0-9\-]{10,}|AKIA[0-9A-Z]{16})\b"
)


def mask_secrets(text: str) -> tuple[str, bool]:
    """Mask pasted API keys/tokens (first 8 chars + bullets) for display (dsh ui-secret-mask parity)."""
    found = False

    def _replace(match: re.Match[str]) -> str:
        nonlocal found
        found = True
        token = match.group(0)
        return f"{token[:8]}{'•' * min(12, max(4, len(token) - 8))}"

    return _SECRET_PATTERN.sub(_replace, text), found


def format_quote_text(text: str) -> str:
    """Format text as a Markdown blockquote (DSH ui-primitives formatQuoteText)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(f"> {line}" for line in normalized.split("\n"))


def split_quote_prefix(text: str) -> tuple[str, str]:
    """Split leading blockquote lines from the remaining user text."""
    lines = text.split("\n")
    idx = 0
    while idx < len(lines) and lines[idx].startswith(">"):
        idx += 1
    if idx == 0:
        return "", text
    quote = "\n".join(
        line[2:] if line.startswith("> ") else line[1:] for line in lines[:idx]
    )
    rest = "\n".join(lines[idx:]).lstrip("\n")
    return quote, rest


# Returns the selected text only when the selection lies inside the bubble
# the listener is attached to; the server side shows the floating trigger.
SELECTION_QUOTE_JS_HANDLER = """(e) => {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed) return '';
    const text = selection.toString();
    if (!text.trim()) return '';
    const range = selection.getRangeAt(0);
    if (!e.currentTarget.contains(range.commonAncestorContainer)) return '';
    return text;
}"""


def selected_text_from_event(event: Any) -> str:
    """Extract the trimmed selection span from a pointerup quote event."""
    args = getattr(event, "args", None)
    if not isinstance(args, str):
        return ""
    return args.strip()


def clean_first_line(text: str) -> str:
    """Extract and sanitize first line of reasoning for collapsed summary preview."""
    if not text:
        return ""
    line = text.splitlines()[0] if text.splitlines() else ""
    return line.replace("**", "").strip()


class MthTurnUsageDialog:
    """Dialog displaying granular per-turn token accounting."""

    @staticmethod
    def show(turn: MthTurnItem) -> None:
        with (
            ui.dialog() as dialog,
            ui.card().classes("mth-elevated p-4 min-w-[320px] rounded-2xl gap-2"),
        ):
            with ui.row().classes(
                "w-full items-center justify-between border-b mth-border-seam pb-2 mb-1"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("storage", size="16px").classes("mth-ink-pass")
                    ui.label("Turn Token Accounting").classes(
                        "font-semibold text-sm mth-ink-primary"
                    )
                ui.button(icon="close", on_click=dialog.close).props(
                    "dense flat round size=sm"
                ).classes("mth-ink-muted")

            MthTurnUsageDialog.render_rows(turn)
        dialog.open()

    @staticmethod
    def render_rows(turn: MthTurnItem) -> None:
        total_prompt = (
            turn.uncached_input_tokens
            + turn.cache_read_tokens
            + turn.cache_write_tokens
        )
        cache_hit = (
            round((turn.cache_read_tokens / total_prompt) * 100.0, 1)
            if total_prompt > 0
            else None
        )
        cache_hit_str = f"{cache_hit}%" if cache_hit is not None else "N/A"
        with ui.column().classes("w-full gap-1.5 text-xs mth-font-mono"):
            if turn.model_name:
                MthTurnUsageDialog._render_row(
                    "Model", turn.model_name, "mth-ink-accent"
                )
            MthTurnUsageDialog._render_row(
                "Total Tokens", f"{turn.tokens_used:,}", "mth-ink-pass"
            )
            MthTurnUsageDialog._render_row(
                "Cache Hit Ratio", cache_hit_str, "mth-ink-pass"
            )
            MthTurnUsageDialog._render_row(
                "Uncached Input", f"{turn.uncached_input_tokens:,}"
            )
            MthTurnUsageDialog._render_row("Cache Read", f"{turn.cache_read_tokens:,}")
            MthTurnUsageDialog._render_row(
                "Cache Write", f"{turn.cache_write_tokens:,}"
            )
            MthTurnUsageDialog._render_row("Output Tokens", f"{turn.output_tokens:,}")

    @staticmethod
    def _render_row(label: str, value: str, value_cls: str = "mth-ink-primary") -> None:
        with ui.row().classes(
            "w-full justify-between items-center py-0.5 border-b mth-border-seam"
        ):
            ui.label(label).classes("mth-ink-secondary font-sans")
            ui.label(value).classes(f"font-semibold {value_cls}")


class MthUserBubble(ui.column):
    """Right-aligned user prompt bubble with hover copy/fork/edit actions."""

    selection_quote_btn: Any

    def __init__(
        self,
        turn: MthTurnItem,
        on_copy: Callable[[str], Any] | None = None,
        on_fork: Callable[[str], Any] | None = None,
        on_edit: Callable[[str], Any] | None = None,
        on_quote: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__()
        self.turn = turn
        self.on_copy = on_copy
        self.on_fork = on_fork
        self.on_edit = on_edit
        self.on_quote = on_quote
        self._masked_text, self._has_secrets = mask_secrets(turn.user_text)
        self._revealed = False
        self._selected_quote_text = ""
        display_source = self._masked_text if self._has_secrets else turn.user_text
        self.quote_text, self._rest_text = split_quote_prefix(display_source)
        self._unmasked_rest = split_quote_prefix(turn.user_text)[1]
        self.classes("w-full items-end gap-1 group relative")
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            if self.on_quote:
                self.selection_quote_btn = (
                    ui.button(
                        icon="format_quote",
                        on_click=self._handle_selection_quote,
                    )
                    .props("dense round unelevated size=sm")
                    .classes("absolute top-2 right-2 z-20 mth-btn-accent shadow")
                    .tooltip("Quote text")
                )
                self.selection_quote_btn.set_visibility(False)
                self.on(
                    "pointerup",
                    js_handler=SELECTION_QUOTE_JS_HANDLER,
                    handler=self._handle_selection_change,
                )
            with ui.card().classes(
                "mth-bubble-user px-4 py-2.5 rounded-2xl rounded-tr-sm max-w-[85%] text-sm shadow-none"
            ):
                if self.quote_text:
                    quote_lines = self.quote_text.split("\n")
                    preview = (
                        self.quote_text
                        if len(quote_lines) <= 3
                        else "\n".join(quote_lines[:3]) + "…"
                    )
                    with ui.column().classes(
                        "border-l-2 mth-border-seam pl-2 mb-1 gap-0"
                    ):
                        self.quote_label = ui.label(preview).classes(
                            "leading-relaxed whitespace-pre-wrap mth-ink-secondary"
                        )
                        if preview != self.quote_text:
                            self.quote_label.tooltip(self.quote_text)
                self._text_label = ui.label(self._rest_text).classes(
                    "leading-relaxed whitespace-pre-wrap mth-ink-primary"
                )
                if not self._rest_text and self.quote_text:
                    self._text_label.classes("hidden")
                if self._has_secrets:
                    with ui.row().classes("items-center gap-1 pt-1"):
                        ui.icon("visibility_off", size="13px").classes("mth-ink-warn")
                        self._reveal_btn = (
                            ui.button(
                                "Reveal secret",
                                on_click=self._toggle_reveal,
                            )
                            .props("dense flat no-caps size=xs")
                            .classes("text-[11px] mth-ink-warn px-1")
                        )

            with ui.row().classes(
                "items-center gap-1 text-[11px] mth-font-mono mth-ink-muted opacity-70 group-hover:opacity-100 transition-opacity pr-1"
            ):
                clock_text = format_clock_time(self.turn.created_at)
                if clock_text:
                    self._clock_label = ui.label(clock_text).classes("mr-1 text-[10px]")

                ui.button(icon="content_copy", on_click=self._handle_copy).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted hover:mth-ink-primary").tooltip("Copy prompt")

                if self.on_quote:
                    ui.button(icon="format_quote", on_click=self._handle_quote).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Quote prompt"
                    )

                if self.on_fork:
                    ui.button(icon="fork_right", on_click=self._handle_fork).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Fork session at this turn"
                    )

                if self.on_edit:
                    ui.button(icon="edit", on_click=self._handle_edit).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Edit prompt in composer"
                    )

    def set_prompt(self, turn: MthTurnItem) -> None:
        """Adopt a real prompt into a placeholder bubble (replay ordering)."""
        self.turn = turn
        self._masked_text, self._has_secrets = mask_secrets(turn.user_text)
        self._revealed = False
        display_source = self._masked_text if self._has_secrets else turn.user_text
        self.quote_text, self._rest_text = split_quote_prefix(display_source)
        self._unmasked_rest = split_quote_prefix(turn.user_text)[1]
        quote_label = getattr(self, "quote_label", None)
        if quote_label is not None:
            quote_label.set_text(self.quote_text)
            self._text_label.set_text(self._rest_text)
        else:
            self._text_label.set_text(display_source)
        clock_label = getattr(self, "_clock_label", None)
        if clock_label is not None:
            clock_label.set_text(format_clock_time(turn.created_at))

    def _toggle_reveal(self) -> None:
        self._revealed = not self._revealed
        self._text_label.set_text(
            self._unmasked_rest if self._revealed else self._rest_text
        )
        self._reveal_btn.set_text("Hide secret" if self._revealed else "Reveal secret")

    def _handle_quote(self) -> None:
        if self.on_quote:
            self.on_quote(format_quote_text(self.turn.user_text))

    def _handle_selection_change(self, event: Any) -> None:
        self._selected_quote_text = selected_text_from_event(event)
        self.selection_quote_btn.set_visibility(bool(self._selected_quote_text))

    def _handle_selection_quote(self) -> None:
        if self.on_quote and self._selected_quote_text:
            self.on_quote(format_quote_text(self._selected_quote_text))
        self._selected_quote_text = ""
        self.selection_quote_btn.set_visibility(False)

    def _handle_copy(self) -> None:
        try:
            if getattr(core, "loop", None) is not None:
                ui.run_javascript(
                    f"navigator.clipboard.writeText({repr(self.turn.user_text)})"
                )
                ui.notify(
                    "Prompt copied to clipboard",
                    type="positive",
                    position="top",
                    timeout=1200,
                )
        except Exception:
            pass
        if self.on_copy:
            self.on_copy(self.turn.user_text)

    def _handle_fork(self) -> None:
        if self.on_fork:
            self.on_fork(self.turn.turn_id)

    def _handle_edit(self) -> None:
        if self.on_edit:
            self.on_edit(self.turn.user_text)


class MthReasoningRow(ui.expansion):
    """Assistant deliberation fold with live preview and duration tracking."""

    def __init__(self, initial_thought: str = "", is_running: bool = False) -> None:
        super().__init__("Thinking", icon="psychology")
        self.start_time = time.time() if is_running else None
        self.is_running = is_running
        self.thoughts: list[str] = [initial_thought] if initial_thought else []

        self.classes("w-full text-xs mth-ink-warn mth-elevated rounded-xl shadow-none")
        self._build_header_and_body()

    def _build_header_and_body(self) -> None:
        with self:
            with ui.row().classes(
                "w-full items-center justify-between pb-1 mth-ink-secondary"
            ):
                with ui.row().classes("items-center gap-1.5 overflow-hidden flex-grow"):
                    self.status_dot = (
                        ui.element("div")
                        .classes(
                            f"w-2 h-2 rounded-full {'animate-pulse' if self.is_running else ''} shrink-0"
                        )
                        .style("background: var(--mg-status-warn-fg);")
                    )
                    self.preview_label = ui.label("").classes(
                        "text-[11px] mth-ink-secondary italic truncate max-w-[70%]"
                    )
                with ui.row().classes("items-center gap-1 shrink-0"):
                    self.duration_badge = ui.label("0.0s").classes(
                        "mth-font-mono text-[10px] mth-recessed mth-ink-warn px-1.5 py-0.5 rounded"
                    )
                    ui.button(icon="content_copy", on_click=self._handle_copy).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Copy deliberation"
                    )

            self.body_label = ui.label("").classes(
                "mth-font-mono text-xs mth-ink-primary p-2 whitespace-pre-wrap leading-relaxed mth-recessed rounded-lg"
            )
        self._refresh()

    def append_thought(self, text: str) -> None:
        """Append thought delta to deliberation."""
        self.thoughts.append(text)
        self._refresh()

    def set_running(self, running: bool) -> None:
        """Update active thinking state and finalize duration."""
        self.is_running = running
        if not running and self.start_time is not None:
            elapsed = time.time() - self.start_time
            self.duration_badge.set_text(f"{elapsed:.1f}s")
            self.status_dot.classes(replace="w-2 h-2 rounded-full shrink-0")
        elif running:
            self.start_time = time.time()
            self.status_dot.classes(
                replace="w-2 h-2 rounded-full animate-pulse shrink-0"
            )
        self._refresh()

    def _refresh(self) -> None:
        full_text = "\n".join(self.thoughts)
        self.body_label.set_text(full_text)
        first_line = clean_first_line(full_text)
        self.preview_label.set_text(first_line)
        if self.is_running and self.start_time is not None:
            elapsed = time.time() - self.start_time
            self.duration_badge.set_text(f"{elapsed:.1f}s")

    def _handle_copy(self) -> None:
        full_text = "\n".join(self.thoughts)
        try:
            if getattr(core, "loop", None) is not None:
                ui.run_javascript(f"navigator.clipboard.writeText({repr(full_text)})")
                ui.notify(
                    "Reasoning copied to clipboard",
                    type="positive",
                    position="top",
                    timeout=1200,
                )
        except Exception:
            pass


class MthDeliverablesCard(ui.card):
    """Changed-files / deliverables summary card matching DSH ui-deliverables."""

    def __init__(
        self,
        deliverables: list[MthDeliverableItem],
        on_open_deliverable: Callable[[MthDeliverableItem], Any] | None = None,
    ) -> None:
        super().__init__()
        self.deliverables = deliverables
        self.on_open_deliverable = on_open_deliverable
        self.classes("w-full mth-elevated rounded-2xl p-3 gap-1.5 my-1 shadow-none")
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            with ui.row().classes("w-full items-center justify-between pb-1"):
                with ui.row().classes("items-center gap-1.5"):
                    ui.icon("difference", size="14px").classes("mth-ink-accent")
                    ui.label(f"Changed files ({len(self.deliverables)})").classes(
                        "text-xs font-semibold mth-ink-primary"
                    )
            for item in self.deliverables:
                with (
                    ui.row()
                    .classes(
                        "w-full items-center justify-between px-2 py-1.5 rounded-xl mth-row-hover cursor-pointer"
                    )
                    .on("click", lambda _, d=item: self._open(d))
                ):
                    with ui.row().classes("items-center gap-2 overflow-hidden"):
                        ui.icon("description", size="14px").classes(
                            "mth-ink-muted shrink-0"
                        )
                        ui.label(item.file_path).classes(
                            "mth-font-mono text-xs mth-ink-primary truncate"
                        )
                    with ui.row().classes(
                        "items-center gap-1 shrink-0 mth-font-mono text-[10px]"
                    ):
                        if item.added_lines > 0:
                            ui.label(f"+{item.added_lines}").classes("mth-ink-pass")
                        if item.removed_lines > 0:
                            ui.label(f"-{item.removed_lines}").classes("mth-ink-danger")

    def _open(self, item: MthDeliverableItem) -> None:
        if self.on_open_deliverable:
            self.on_open_deliverable(item)


class MthAssistantBubble(ui.column):
    """Assistant output container with GFM Markdown and DSH completed-turn footer."""

    selection_quote_btn: Any

    def __init__(
        self,
        turn: MthTurnItem,
        on_copy: Callable[[str], Any] | None = None,
        on_fork: Callable[[str], Any] | None = None,
        on_feedback: Callable[[str, str], Any] | None = None,
        on_retry: Callable[[str], Any] | None = None,
        on_read_aloud: Callable[[str], Any] | None = None,
        on_quote: Callable[[str], Any] | None = None,
        tts_available: bool = False,
    ) -> None:
        super().__init__()
        self.turn = turn
        self.on_copy = on_copy
        self.on_fork = on_fork
        self.on_feedback = on_feedback
        self.on_retry = on_retry
        self.on_read_aloud = on_read_aloud
        self.on_quote = on_quote
        self._selected_quote_text = ""
        self.tts_available = tts_available
        self.classes("w-full gap-1 group relative")
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            if self.on_quote:
                self.selection_quote_btn = (
                    ui.button(
                        icon="format_quote",
                        on_click=self._handle_selection_quote,
                    )
                    .props("dense round unelevated size=sm")
                    .classes("absolute top-2 right-2 z-20 mth-btn-accent shadow")
                    .tooltip("Quote text")
                )
                self.selection_quote_btn.set_visibility(False)
                self.on(
                    "pointerup",
                    js_handler=SELECTION_QUOTE_JS_HANDLER,
                    handler=self._handle_selection_change,
                )
            self.markdown = ui.markdown(
                autolink_bare_urls(strip_action_card_blocks(self.turn.assistant_text)),
                extras=["fenced-code-blocks", "tables"],
            ).classes("mth-markdown w-full text-sm leading-relaxed")

            with ui.row().classes(
                "items-center gap-1.5 text-[11px] mth-font-mono mth-ink-muted opacity-75 group-hover:opacity-100 transition-opacity pt-1 pl-0.5"
            ):
                clock_text = format_clock_time(self.turn.created_at)
                if clock_text:
                    ui.label(clock_text).classes("text-[10px]")

                ui.button(icon="content_copy", on_click=self._handle_copy).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                    "Copy response"
                )

                if self.on_quote:
                    ui.button(icon="format_quote", on_click=self._handle_quote).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Quote response"
                    )

                if self.on_fork:
                    ui.button(icon="fork_right", on_click=self._handle_fork).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Fork session at this turn"
                    )

                if self.on_retry:
                    ui.button(icon="refresh", on_click=self._handle_retry).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-primary").tooltip(
                        "Retry / regenerate response"
                    )

                self.read_aloud_btn = (
                    ui.button(icon="volume_up", on_click=self._handle_read_aloud)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-muted hover:mth-ink-accent")
                    .tooltip("Read aloud (voice_io TTS)")
                )
                self.read_aloud_btn.set_visibility(self.tts_available)

                self.like_btn = (
                    ui.button(
                        icon="thumb_up",
                        on_click=lambda: self._handle_feedback("like"),
                    )
                    .props("dense flat round size=xs")
                    .classes(
                        "mth-ink-pass"
                        if self.turn.feedback == "like"
                        else "mth-ink-muted hover:mth-ink-pass"
                    )
                )
                with self.like_btn:
                    ui.tooltip("Good response").classes("text-xs")

                self.dislike_btn = (
                    ui.button(
                        icon="thumb_down",
                        on_click=lambda: self._handle_feedback("dislike"),
                    )
                    .props("dense flat round size=xs")
                    .classes(
                        "mth-ink-danger"
                        if self.turn.feedback == "dislike"
                        else "mth-ink-muted hover:mth-ink-danger"
                    )
                )
                with self.dislike_btn:
                    ui.tooltip("Needs improvement").classes("text-xs")

                if self.turn.tokens_used > 0:
                    with (
                        ui.button()
                        .props("dense flat no-caps size=xs")
                        .classes(
                            "text-[10px] mth-font-mono mth-ink-pass mth-recessed px-2 py-0.5 rounded-lg"
                        )
                    ):
                        ui.icon("storage", size="12px").classes("mr-1")
                        ui.label(f"{self.turn.tokens_used:,} tok")
                        with ui.menu().classes("mth-menu-surface p-3 min-w-[270px]"):
                            ui.label("Turn Token Accounting").classes(
                                "text-xs font-semibold mth-ink-primary pb-1.5 mb-1 border-b mth-border-seam w-full"
                            )
                            MthTurnUsageDialog.render_rows(self.turn)

    def set_content(self, text: str) -> None:
        """Update markdown content (stripping raw action-card fences)."""
        self.turn.assistant_text = text
        self.markdown.set_content(autolink_bare_urls(strip_action_card_blocks(text)))

    def _handle_quote(self) -> None:
        if self.on_quote:
            self.on_quote(
                format_quote_text(strip_action_card_blocks(self.turn.assistant_text))
            )

    def _handle_selection_change(self, event: Any) -> None:
        self._selected_quote_text = selected_text_from_event(event)
        self.selection_quote_btn.set_visibility(bool(self._selected_quote_text))

    def _handle_selection_quote(self) -> None:
        if self.on_quote and self._selected_quote_text:
            self.on_quote(format_quote_text(self._selected_quote_text))
        self._selected_quote_text = ""
        self.selection_quote_btn.set_visibility(False)

    def set_tts_available(self, available: bool) -> None:
        """Show or hide the Read-Aloud TTS toggle button."""
        self.tts_available = available
        self.read_aloud_btn.set_visibility(available)

    def _handle_read_aloud(self) -> None:
        cleaned = strip_action_card_blocks(self.turn.assistant_text).strip()
        if cleaned and self.on_read_aloud is not None:
            self.on_read_aloud(cleaned)

    def _handle_fork(self) -> None:
        if self.on_fork:
            self.on_fork(self.turn.turn_id)

    def _handle_retry(self) -> None:
        if self.on_retry:
            self.on_retry(self.turn.turn_id)

    def _handle_feedback(self, rating: str) -> None:
        self.turn.feedback = None if self.turn.feedback == rating else rating
        self.like_btn.classes(
            replace="mth-ink-pass"
            if self.turn.feedback == "like"
            else "mth-ink-muted hover:mth-ink-pass"
        )
        self.dislike_btn.classes(
            replace="mth-ink-danger"
            if self.turn.feedback == "dislike"
            else "mth-ink-muted hover:mth-ink-danger"
        )
        if self.turn.feedback is not None:
            if self.on_feedback:
                self.on_feedback(self.turn.turn_id, self.turn.feedback)
            self._open_feedback_dialog(self.turn.feedback)

    def _open_feedback_dialog(self, rating: str) -> None:
        """Open compact DSH-style feedback note dialog for detailed categorization."""
        categories = (
            ("Helpful", "Accurate", "Clear")
            if rating == "like"
            else ("Inaccurate", "Incomplete", "Off-topic", "Too slow")
        )
        chosen: list[str] = []
        with (
            ui.dialog() as dlg,
            ui.card().classes(
                "w-[360px] max-w-[92vw] mth-elevated p-4 rounded-2xl gap-3"
            ),
        ):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(
                    "Share positive feedback"
                    if rating == "like"
                    else "What could be improved?"
                ).classes("text-xs font-semibold mth-ink-primary")
                ui.button(icon="close", on_click=dlg.close).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-muted")
            with ui.row().classes("w-full gap-1.5 flex-wrap"):
                for cat in categories:

                    def _pick(c: str = cat) -> None:
                        if c in chosen:
                            chosen.remove(c)
                        else:
                            chosen.append(c)

                    ui.button(cat, on_click=_pick).props(
                        "dense flat no-caps size=xs"
                    ).classes("mth-btn-neutral px-2.5 py-1 text-[11px]")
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
                    detail = f"{rating}:{','.join(chosen)}:{str(note_in.value or '').strip()}"
                    if self.on_feedback and (chosen or note_in.value):
                        self.on_feedback(self.turn.turn_id, detail)
                    dlg.close()

                ui.button("Submit", on_click=_send).props(
                    "dense unelevated no-caps size=sm"
                ).classes("mth-btn-accent px-3")
        dlg.open()

    def _handle_copy(self) -> None:
        try:
            if getattr(core, "loop", None) is not None:
                ui.run_javascript(
                    f"navigator.clipboard.writeText({repr(self.turn.assistant_text)})"
                )
                ui.notify(
                    "Response copied to clipboard",
                    type="positive",
                    position="top",
                    timeout=1200,
                )
        except Exception:
            pass
        if self.on_copy:
            self.on_copy(self.turn.assistant_text)


class MthCompactionItem(ui.row):
    """Expandable fold marking historical turns folded into a summary checkpoint."""

    def __init__(
        self, summary: str, folded_count: int = 0, tokens_saved: int = 0
    ) -> None:
        super().__init__()
        self.summary = summary
        self.folded_count = folded_count
        self.tokens_saved = tokens_saved
        self.classes("w-full items-center justify-center my-3")
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            with ui.expansion("Context Compaction", icon="compress").classes(
                "w-full max-w-2xl text-xs mth-ink-accent mth-elevated rounded-xl shadow-none"
            ):
                with ui.row().classes(
                    "w-full items-center justify-between pb-1 mth-ink-secondary text-[11px] mth-font-mono"
                ):
                    if self.folded_count > 0:
                        ui.label(
                            f"Folded {self.folded_count} turns into durable checkpoint"
                        )
                    if self.tokens_saved > 0:
                        ui.label(f"Saved {self.tokens_saved:,} tokens").classes(
                            "text-[10px] mth-recessed mth-ink-accent px-2 py-0.5 rounded"
                        )

                ui.markdown(self.summary).classes(
                    "mth-markdown mth-font-mono text-xs p-2 whitespace-pre-wrap"
                )


class MthRunningTail(ui.row):
    """Live streaming status tail with elapsed stopwatch timer."""

    def __init__(self, status_label: str = "Thinking...") -> None:
        super().__init__()
        self.status_label = status_label
        self.start_time = time.time()
        self.classes("w-full items-center gap-2 py-3 select-none")
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            ui.element("div").classes("flex-grow border-b mth-border-seam")
            with ui.row().classes(
                "items-center gap-2 mth-elevated rounded-full px-3 py-1"
            ):
                ui.element("div").classes("w-2 h-2 rounded-full animate-pulse").style(
                    "background: var(--mg-accent-primary);"
                )
                self.label = ui.label(self.status_label).classes(
                    "mth-font-mono text-xs mth-ink-accent font-medium"
                )
                self.timer_label = ui.label("0.0s").classes(
                    "mth-font-mono text-[10px] mth-ink-muted"
                )
            ui.element("div").classes("flex-grow border-b mth-border-seam")

    def update_label(self, label: str) -> None:
        """Update current status text."""
        self.status_label = label
        self.label.set_text(label)

    def tick(self) -> None:
        """Update elapsed timer reading."""
        elapsed = time.time() - self.start_time
        self.timer_label.set_text(f"{elapsed:.1f}s")


class MthTurnNavigator(ui.column):
    """Vertical mini-rail allowing direct jumping to discrete conversation turns."""

    def __init__(self, on_jump_to_turn: Callable[[str], Any] | None = None) -> None:
        super().__init__()
        self.on_jump_to_turn = on_jump_to_turn
        self.classes(
            "absolute left-2 top-8 z-20 flex flex-col gap-1.5 p-1 mth-elevated rounded-full"
        )
        self.turn_marks: list[tuple[str, str]] = []

    def reset(self) -> None:
        """Clear all turn marks."""
        self.turn_marks.clear()
        self.clear()

    def add_turn_mark(self, turn_id: str, summary: str, on_click_callback: Any) -> None:
        """Add a clickable turn mark pill into the rail."""
        self.turn_marks.append((turn_id, summary))
        with self:
            btn = (
                ui.button(on_click=on_click_callback)
                .props("dense round flat size=xs")
                .classes(
                    "w-6 h-6 text-[10px] mth-font-mono mth-ink-secondary mth-row-hover rounded-full"
                )
            )
            with btn:
                ui.label(str(len(self.turn_marks)))
                ui.tooltip(f"Turn {len(self.turn_marks)}: {summary[:40]}").classes(
                    "text-xs"
                )


class MthTrajectoryView(ui.column):
    """DSH-parity Trajectory Explorer with Filter Chips & 3-Lane Swimlane (Input / Model / Tools)."""

    def __init__(self, entries: list[MthTrajectoryEntry] | None = None) -> None:
        super().__init__()
        self.entries: list[MthTrajectoryEntry] = list(entries or [])
        self.search_query: str = ""
        self.kind_filter: str = "all"  # "all" | "turns" | "calls" | "subcalls"
        self.classes("w-full flex-grow overflow-hidden flex flex-col px-6 py-4 gap-3")
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            with ui.row().classes(
                "w-full max-w-4xl mx-auto items-center justify-between gap-3 pb-2 border-b mth-border-seam flex-wrap"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("timeline", size="18px").classes("mth-ink-accent")
                    ui.label("Trajectory").classes(
                        "text-sm font-semibold mth-ink-primary"
                    )
                    self.count_badge = ui.label(str(len(self.entries))).classes(
                        "mth-font-mono text-[10px] mth-recessed mth-ink-accent px-2 py-0.5 rounded-full"
                    )

                with ui.row().classes("items-center gap-1"):
                    self.filter_buttons: dict[str, ui.button] = {}
                    for fkey, flabel in (
                        ("all", "All"),
                        ("turns", "Turns"),
                        ("calls", "Calls"),
                        ("subcalls", "Subcalls"),
                    ):
                        btn = (
                            ui.button(
                                flabel,
                                on_click=lambda _, k=fkey: self._set_filter(k),
                            )
                            .props("dense flat no-caps size=xs")
                            .classes(
                                "px-2.5 py-1 rounded-xl text-xs "
                                + (
                                    "mth-row-selected border mth-ink-primary font-semibold"
                                    if self.kind_filter == fkey
                                    else "mth-ink-secondary mth-row-hover"
                                )
                            )
                        )
                        self.filter_buttons[fkey] = btn

                with ui.row().classes(
                    "items-center gap-1.5 mth-recessed rounded-xl px-2.5 py-0.5 w-60"
                ):
                    ui.icon("search", size="14px").classes("mth-ink-muted")
                    self.search_input = (
                        ui.input(placeholder="Search trajectory...")
                        .props("dense borderless")
                        .classes("flex-grow text-xs mth-font-mono")
                    )
                    bind_live_search(self.search_input, self._on_search)

            self.scroll_area = ui.scroll_area().classes("w-full flex-grow")
            with self.scroll_area:
                self.list_container = ui.column().classes(
                    "w-full max-w-4xl mx-auto gap-2 pb-12"
                )
            self._render_entries()

    def _set_filter(self, kind: str) -> None:
        self.kind_filter = kind
        for fkey, btn in self.filter_buttons.items():
            btn.classes(
                replace="px-2.5 py-1 rounded-xl text-xs "
                + (
                    "mth-row-selected border mth-ink-primary font-semibold"
                    if fkey == self.kind_filter
                    else "mth-ink-secondary mth-row-hover"
                )
            )
        self._render_entries()

    def _on_search(self, _e: Any) -> None:
        self.search_query = (self.search_input.value or "").strip().lower()
        self._render_entries()

    def add_entry(self, entry: MthTrajectoryEntry) -> None:
        """Append one trajectory event and re-render."""
        self.entries.append(entry)
        self.count_badge.set_text(str(len(self.entries)))
        self._render_entries()

    def set_entries(self, entries: list[MthTrajectoryEntry]) -> None:
        """Replace all trajectory entries and re-render."""
        self.entries = list(entries)
        self.count_badge.set_text(str(len(self.entries)))
        self._render_entries()

    def _classify_lane(self, entry: MthTrajectoryEntry) -> str:
        k = entry.kind.lower()
        if "tool" in k:
            return "Tools"
        if "turn" in k or "user" in k or "input" in k:
            return "Input"
        return "Model"

    def _render_entries(self) -> None:
        self.list_container.clear()
        q = self.search_query
        filtered = []
        for e in self.entries:
            if (
                self.kind_filter == "turns"
                and "turn" not in e.kind
                and "text" not in e.kind
            ):
                continue
            if self.kind_filter == "calls" and "tool" not in e.kind:
                continue
            if (
                self.kind_filter == "subcalls"
                and "sub" not in e.kind
                and "agent" not in e.title.lower()
            ):
                continue
            if (
                q
                and q not in e.kind.lower()
                and q not in e.title.lower()
                and q not in json.dumps(e.payload, default=str).lower()
            ):
                continue
            filtered.append(e)

        with self.list_container:
            if not filtered:
                with ui.column().classes(
                    "w-full items-center justify-center py-12 mth-ink-muted gap-1.5"
                ):
                    ui.icon("timeline", size="32px")
                    ui.label("No trajectory events recorded yet.").classes("text-xs")
                return

            # Visual 3-Lane Swimlane Timeline (Input / Model / Tools)
            lane_colors = {
                "Input": "var(--mg-accent-solar-text)",
                "Model": "var(--mg-accent-primary)",
                "Tools": "var(--mg-status-pass-fg)",
            }
            with ui.card().classes(
                "w-full mth-elevated rounded-2xl p-3 gap-2 shadow-none"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label("Execution Swimlane").classes(
                        "text-xs font-semibold mth-ink-primary"
                    )
                    ui.label(f"{len(filtered)} spans").classes(
                        "text-[11px] mth-font-mono mth-ink-muted"
                    )
                for lane in ("Input", "Model", "Tools"):
                    lane_events = [
                        e for e in filtered if self._classify_lane(e) == lane
                    ]
                    with ui.row().classes("w-full items-center gap-2 flex-nowrap"):
                        ui.label(lane).classes(
                            "w-12 text-[11px] mth-ink-secondary shrink-0 font-medium"
                        )
                        with ui.row().classes(
                            "flex-grow h-4 mth-recessed rounded-md px-1 items-center gap-1 overflow-hidden"
                        ):
                            for ev in lane_events[:36]:
                                bar = (
                                    ui.element("div")
                                    .classes(
                                        "h-2.5 flex-grow rounded-sm min-w-[6px] max-w-[36px]"
                                    )
                                    .style(f"background: {lane_colors[lane]};")
                                )
                                with bar:
                                    ui.tooltip(f"#{ev.seq} {ev.kind}: {ev.title}")
                        ui.label(str(len(lane_events))).classes(
                            "w-7 text-right mth-font-mono text-[10px] mth-ink-muted shrink-0"
                        )

            for entry in filtered:
                lane = self._classify_lane(entry)
                with ui.expansion(
                    f"#{entry.seq}  {entry.kind}  —  {entry.title}",
                    icon="data_object",
                ).classes(
                    "w-full mth-elevated rounded-xl text-xs mth-font-mono mth-ink-primary shadow-none"
                ):
                    with ui.row().classes("items-center gap-2 pb-1"):
                        ui.label(lane).classes(
                            "text-[10px] mth-recessed px-2 py-0.5 rounded font-semibold"
                        ).style(f"color: {lane_colors[lane]};")
                        ui.label(entry.kind).classes("text-[10px] mth-ink-secondary")
                        ui.label(format_clock_time(entry.timestamp)).classes(
                            "text-[10px] mth-ink-muted"
                        )
                    ui.label(
                        json.dumps(entry.payload, indent=2, sort_keys=True, default=str)
                    ).classes(
                        "w-full mth-recessed text-xs mth-font-mono mth-ink-secondary p-2 rounded-lg whitespace-pre-wrap overflow-x-auto"
                    )


class MthTimeline(ui.element):
    """Center chronological conversation stream matching DSH layout & Magitech Hero."""

    def __init__(
        self,
        on_fork_turn: Callable[[str], Any] | None = None,
        on_edit_prompt: Callable[[str], Any] | None = None,
        on_feedback: Callable[[str, str], Any] | None = None,
        on_open_deliverable: Callable[[MthDeliverableItem], Any] | None = None,
        on_starter_prompt: Callable[[str], Any] | None = None,
        on_select_workspace: Callable[[str], Any] | None = None,
        on_select_preset: Callable[[str], Any] | None = None,
        on_retry_turn: Callable[[str], Any] | None = None,
        on_action_card_act: Callable[[str, str], Any] | None = None,
        on_read_aloud: Callable[[str], Any] | None = None,
        on_quote_turn: Callable[[str], Any] | None = None,
        tts_available: bool = False,
        workspace_name: str = "default",
        agent_preset: str = "",
        agent_presets: list[dict[str, Any]] | None = None,
        available_workspaces: list[str] | None = None,
        work_details_mode: str = "standard",
    ) -> None:
        super().__init__("div")
        self.on_fork_turn = on_fork_turn
        self.on_edit_prompt = on_edit_prompt
        self.on_feedback = on_feedback
        self.on_open_deliverable = on_open_deliverable
        self.on_starter_prompt = on_starter_prompt
        self.on_select_workspace = on_select_workspace
        self.on_select_preset = on_select_preset
        self.on_retry_turn = on_retry_turn
        self.on_action_card_act = on_action_card_act
        self.on_read_aloud = on_read_aloud
        self.on_quote_turn = on_quote_turn
        self.tts_available = tts_available
        self.workspace_name = workspace_name
        self.agent_preset = agent_preset
        self.agent_presets: list[dict[str, Any]] = list(agent_presets or [])
        self.available_workspaces = list(available_workspaces or [workspace_name])
        self.work_details_mode = work_details_mode
        self.classes("w-full flex-grow relative overflow-hidden flex flex-col")

        self.rendered_turns: dict[str, MthTurnItem] = {}
        self._turn_containers: dict[str, ui.column] = {}
        self._user_bubbles: dict[str, MthUserBubble] = {}
        self._work_accordions: dict[str, ui.expansion] = {}
        self._tool_containers: dict[str, ui.column] = {}
        self._tool_cards: dict[str, MthToolCard] = {}
        self._reasoning_rows: dict[str, MthReasoningRow] = {}
        self._assistant_bubbles: dict[str, MthAssistantBubble] = {}
        self._error_containers: dict[str, ui.column] = {}
        self._deliverables_containers: dict[str, ui.column] = {}
        self._action_card_containers: dict[str, ui.column] = {}
        self._action_cards: dict[str, MthActionCard] = {}
        self.running_tail: MthRunningTail | None = None
        self._running_timer: Any = None
        self._hero_container: ui.column | None = None
        self._is_centered_empty: bool = True

        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            self.navigator = MthTurnNavigator()
            self.navigator.set_visibility(False)

            self.hero_stage = ui.column().classes(
                "w-full max-w-[840px] mx-auto px-4 pb-2 gap-3"
            )

            self.scroll_area = ui.scroll_area().classes("w-full h-full px-8 py-6")
            with self.scroll_area:
                self.content_column = ui.column().classes(
                    "w-full max-w-3xl mx-auto gap-6 pb-20"
                )
            self._render_empty_hero()
            self.set_centered_empty_mode(True)

            self.to_bottom_btn = (
                ui.button(icon="keyboard_arrow_down", on_click=self.scroll_to_bottom)
                .props("dense round unelevated")
                .classes(
                    "mth-btn-neutral absolute right-6 bottom-4 z-20 w-8 h-8 shadow-md"
                )
            )
            self.to_bottom_btn.set_visibility(False)

    def set_centered_empty_mode(self, centered: bool) -> None:
        """Toggle compact centered hero stage (empty session) vs full-height chat stream."""
        self._is_centered_empty = centered
        self.hero_stage.set_visibility(centered)
        self.scroll_area.set_visibility(not centered)
        self.classes(
            replace=(
                "w-full flex-none flex flex-col items-center"
                if centered
                else "w-full flex-grow relative overflow-hidden flex flex-col"
            )
        )
        # classes(replace=...) wipes the 'hidden' class NiceGUI visibility
        # relies on; restore it while this root is meant to stay hidden
        # (Trajectory/Stats views), or the chat stream renders behind them.
        if not self.visible:
            self.classes(add="hidden")

    def _render_empty_hero(self) -> None:
        """Render DSH-parity Hero + bare Spark mark + left-aligned selector pills above composer."""
        self.hero_stage.clear()
        with self.hero_stage:
            self._hero_container = ui.column().classes("w-full gap-4")
            with self._hero_container:
                with ui.row().classes("w-full items-center justify-center gap-2.5"):
                    ui.html(spark_mark_html(size=34))
                    ui.label("Into the Unknown").classes(
                        "text-2xl font-semibold mth-ink-primary tracking-tight"
                    )
                    ui.label("Preview").classes(
                        "text-[11px] font-medium px-2 py-0.5 rounded-full mth-recessed mth-ink-accent"
                    )

                # 2 Selector Pills aligned with the composer left edge — NO starter chips
                with ui.row().classes(
                    "w-full items-center justify-start gap-2 flex-wrap"
                ):
                    with (
                        ui.button()
                        .props("dense flat no-caps size=sm")
                        .classes(
                            "mth-btn-neutral px-3 py-1.5 rounded-xl flex items-center gap-1.5 text-xs"
                        )
                    ):
                        ui.icon("folder_open", size="15px").style(
                            "color: var(--mg-accent-solar-text);"
                        )
                        ui.label(workspace_display_name(self.workspace_name)).classes(
                            "mth-ink-primary font-medium"
                        )
                        ui.icon("keyboard_arrow_down", size="15px").classes(
                            "mth-ink-muted"
                        )
                        with ui.menu().classes("mth-menu-surface p-1.5 min-w-[200px]"):
                            for ws in dict.fromkeys(
                                [*self.available_workspaces, self.workspace_name]
                            ):
                                with ui.menu_item(
                                    on_click=lambda _, w=ws: self._select_workspace(w)
                                ).classes(
                                    "mth-row-hover rounded-lg px-3 py-1.5 text-xs"
                                ):
                                    with ui.row().classes(
                                        "w-full items-center justify-between gap-2"
                                    ):
                                        ui.label(ws).classes("mth-ink-primary")
                                        if ws == self.workspace_name:
                                            ui.icon("check", size="14px").classes(
                                                "mth-ink-accent"
                                            )

                    # Agent-preset seat (DSH new-session screen): host roster
                    # only, staged for the next session; absent when the host
                    # composes no presets. Hero-only by construction.
                    if self.agent_presets:
                        with (
                            ui.button()
                            .props("dense flat no-caps size=sm")
                            .classes(
                                "mth-btn-neutral px-3 py-1.5 rounded-xl flex items-center gap-1.5 text-xs"
                            )
                        ):
                            ui.icon("tune", size="15px").classes("mth-ink-accent")
                            ui.label(self._preset_display_name()).classes(
                                "mth-ink-primary font-medium"
                            )
                            ui.icon("keyboard_arrow_down", size="15px").classes(
                                "mth-ink-muted"
                            )
                            with ui.menu().classes(
                                "mth-menu-surface p-2 min-w-[260px]"
                            ):
                                for preset in self.agent_presets:
                                    preset_id = str(preset.get("id", ""))
                                    if not preset_id:
                                        continue
                                    is_curr = self._effective_preset_id() == preset_id
                                    with ui.menu_item(
                                        on_click=lambda _, pid=preset_id: (
                                            self._select_preset(pid)
                                        )
                                    ).classes(
                                        "mth-row-hover rounded-xl px-3 py-2 text-xs"
                                    ):
                                        with ui.column().classes("w-full gap-0.5"):
                                            with ui.row().classes(
                                                "w-full items-center justify-between"
                                            ):
                                                ui.label(
                                                    str(preset.get("name") or preset_id)
                                                ).classes(
                                                    "font-semibold mth-ink-primary"
                                                )
                                                if is_curr:
                                                    ui.icon(
                                                        "check", size="14px"
                                                    ).classes("mth-ink-accent")
                                            description = str(
                                                preset.get("description") or ""
                                            )
                                            if description:
                                                ui.label(description).classes(
                                                    "text-[11px] mth-ink-secondary"
                                                )

    def _select_workspace(self, workspace: str) -> None:
        self.workspace_name = workspace
        if self.on_select_workspace:
            self.on_select_workspace(workspace)

    def _effective_preset_id(self) -> str:
        """Staged preset id, falling back to the first roster entry when unset."""
        roster_ids = [str(p.get("id", "")) for p in self.agent_presets if p.get("id")]
        if self.agent_preset in roster_ids:
            return self.agent_preset
        if not self.agent_preset and roster_ids:
            return roster_ids[0]
        return self.agent_preset

    def _preset_display_name(self) -> str:
        """Display name of the effective preset (host name, else id)."""
        effective = self._effective_preset_id()
        for preset in self.agent_presets:
            if str(preset.get("id", "")) == effective:
                return str(preset.get("name") or effective)
        return effective

    def set_agent_presets(
        self, presets: list[dict[str, Any]], *, current: str | None = None
    ) -> None:
        """Swap in the host preset roster and re-render the hero seat."""
        self.agent_presets = list(presets)
        if current is not None:
            self.agent_preset = current
        if self._hero_container is not None:
            self._render_empty_hero()

    def _select_preset(self, preset_id: str) -> None:
        """Stage a preset for the next session via the host callback."""
        self.agent_preset = preset_id
        if self.on_select_preset:
            self.on_select_preset(preset_id)
        if self._hero_container is not None:
            self._render_empty_hero()

    def _hide_hero(self) -> None:
        self.hero_stage.clear()
        self._hero_container = None
        if self._is_centered_empty:
            self.set_centered_empty_mode(False)

    def scroll_to_bottom(self) -> None:
        """Smoothly scroll to the bottom of the timeline."""
        self.scroll_area.scroll_to(percent=1.0)

    def scroll_to_turn(self, turn_id: str) -> None:
        """Scroll to a specific turn container."""
        if turn_id in self._turn_containers:
            container = self._turn_containers[turn_id]
            container.run_method("scrollIntoView", {"behavior": "smooth"})

    def set_work_details_mode(self, mode: str) -> None:
        """Update DSH work-details collapse preference (compact/standard/detailed/verbose + legacy)."""
        self.work_details_mode = mode
        should_expand = mode in ("expanded", "detailed", "verbose")
        for turn_id, acc in self._work_accordions.items():
            if mode == "hide":
                acc.set_visibility(False)
            else:
                turn = self.rendered_turns.get(turn_id)
                has_work = bool(
                    turn and (turn.reasoning or turn.tool_calls or turn.is_deliberating)
                )
                acc.set_visibility(has_work)
                acc.value = should_expand

    def render_session(self, session: MthSession | None) -> None:
        """Clear and render all turns of the given session (or empty hero)."""
        self.content_column.clear()
        self.hero_stage.clear()
        self.navigator.reset()
        self.rendered_turns.clear()
        self._turn_containers.clear()
        self._work_accordions.clear()
        self._tool_containers.clear()
        self._tool_cards.clear()
        self._reasoning_rows.clear()
        self._assistant_bubbles.clear()
        self._error_containers.clear()
        self._deliverables_containers.clear()
        self._action_card_containers.clear()
        self._action_cards.clear()
        self.running_tail = None
        self._hero_container = None
        if session is not None:
            self.workspace_name = session.workspace
        if session is None or not session.turns:
            self.navigator.set_visibility(False)
            self.to_bottom_btn.set_visibility(False)
            self._render_empty_hero()
            self.set_centered_empty_mode(True)
            return
        self.set_centered_empty_mode(False)
        for turn in session.turns:
            self.render_turn(turn)

    def update_turn_prompt(self, turn: MthTurnItem) -> None:
        """Refresh a rendered bubble after its placeholder turn adopts real text."""
        bubble = self._user_bubbles.get(turn.turn_id)
        if bubble is not None:
            bubble.set_prompt(turn)

    def render_turn(self, turn: MthTurnItem) -> None:
        """Render a turn card with DSH WorkDetails grouping (hidden when empty)."""
        self._hide_hero()
        self.navigator.set_visibility(True)
        self.to_bottom_btn.set_visibility(True)
        self.rendered_turns[turn.turn_id] = turn

        with self.content_column:
            if turn.is_compacted and turn.compaction_summary:
                MthCompactionItem(
                    summary=turn.compaction_summary,
                    folded_count=turn.compaction_folded_count,
                    tokens_saved=turn.tokens_used,
                )

            turn_box = ui.column().classes("w-full gap-2.5")
            self._turn_containers[turn.turn_id] = turn_box

            with turn_box:
                self._user_bubbles[turn.turn_id] = MthUserBubble(
                    turn=turn,
                    on_fork=self.on_fork_turn,
                    on_edit=self.on_edit_prompt,
                    on_quote=self.on_quote_turn,
                )

                reasoning_text = "\n".join(turn.reasoning) if turn.reasoning else ""
                has_work = bool(
                    reasoning_text or turn.tool_calls or turn.is_deliberating
                )
                work_label = (
                    "Working..."
                    if turn.is_deliberating
                    else f"Work details ({len(turn.tool_calls)} tool{'s' if len(turn.tool_calls) != 1 else ''})"
                )
                work_acc = ui.expansion(
                    work_label,
                    icon="tune",
                    value=(
                        self.work_details_mode in ("expanded", "detailed", "verbose")
                        or turn.is_deliberating
                    ),
                ).classes("w-full mth-elevated rounded-xl text-xs shadow-none")
                work_acc.set_visibility(has_work and self.work_details_mode != "hide")
                self._work_accordions[turn.turn_id] = work_acc

                with work_acc:
                    with ui.column().classes("w-full gap-2"):
                        reasoning_row = MthReasoningRow(
                            initial_thought=reasoning_text,
                            is_running=turn.is_deliberating,
                        )
                        reasoning_row.set_visibility(bool(reasoning_text))
                        self._reasoning_rows[turn.turn_id] = reasoning_row

                        tools_box = ui.column().classes("w-full gap-2 empty:hidden")
                        self._tool_containers[turn.turn_id] = tools_box
                        for tool in turn.tool_calls:
                            with tools_box:
                                card = create_tool_card(tool)
                                self._tool_cards[tool.call_id] = card

                error_box = ui.column().classes("w-full gap-1 empty:hidden")
                self._error_containers[turn.turn_id] = error_box

                assistant_bubble = MthAssistantBubble(
                    turn=turn,
                    on_fork=self.on_fork_turn,
                    on_feedback=self.on_feedback,
                    on_retry=self.on_retry_turn,
                    on_read_aloud=self.on_read_aloud,
                    on_quote=self.on_quote_turn,
                    tts_available=self.tts_available,
                )
                self._assistant_bubbles[turn.turn_id] = assistant_bubble

                ac_box = ui.column().classes("w-full gap-1 empty:hidden")
                self._action_card_containers[turn.turn_id] = ac_box
                for card_spec in turn.action_cards:
                    self._render_action_card_in_box(ac_box, card_spec)

                deliv_box = ui.column().classes("w-full gap-1 empty:hidden")
                self._deliverables_containers[turn.turn_id] = deliv_box
                if turn.deliverables:
                    with deliv_box:
                        MthDeliverablesCard(
                            turn.deliverables,
                            on_open_deliverable=self.on_open_deliverable,
                        )

        self.navigator.add_turn_mark(
            turn.turn_id,
            turn.user_text,
            lambda _, tid=turn.turn_id: self.scroll_to_turn(tid),
        )
        self.scroll_to_bottom()

    def add_error(self, turn_id: str, message: str) -> None:
        """Render a clear inline error banner inside *turn_id*."""
        err_box = self._error_containers.get(turn_id)
        if err_box is None or not message:
            return
        with err_box:
            with (
                ui.row()
                .classes(
                    "w-full items-start gap-2 mth-recessed rounded-xl px-3 py-2 text-xs mth-ink-danger"
                )
                .style("border-color: var(--mg-status-danger-fg);")
            ):
                ui.icon("error_outline", size="16px").classes("shrink-0 mt-0.5")
                ui.label(message).classes("mth-font-mono whitespace-pre-wrap flex-grow")
        self.scroll_to_bottom()

    def add_tool_call(
        self,
        turn_id: str,
        tool: MthToolCallItem,
        on_approve: Callable[[str], Any] | None = None,
        on_veto: Callable[[str], Any] | None = None,
    ) -> MthToolCard | None:
        """Render a live tool call card into an active turn."""
        tools_box = self._tool_containers.get(turn_id)
        if tools_box is None:
            return None
        work_acc = self._work_accordions.get(turn_id)
        if work_acc is not None and self.work_details_mode != "hide":
            work_acc.set_visibility(True)
            turn = self.rendered_turns.get(turn_id)
            count = len(turn.tool_calls) if turn else 1
            work_acc.text = f"Work details ({count} tool{'s' if count != 1 else ''})"
        with tools_box:
            card = create_tool_card(tool, on_approve=on_approve, on_veto=on_veto)
            self._tool_cards[tool.call_id] = card
        self.scroll_to_bottom()
        return card

    def resolve_tool_call(
        self,
        call_id: str,
        result: str,
        status: ToolExecutionStatus = ToolExecutionStatus.COMPLETED,
    ) -> None:
        """Update an existing rendered tool card with its result or error."""
        card = self._tool_cards.get(call_id)
        if card is None:
            return
        if status == ToolExecutionStatus.FAILED:
            card.fail(result)
        else:
            card.complete(result)

    def add_deliverable(self, turn_id: str, item: MthDeliverableItem) -> None:
        """Append a deliverable/changed-file card to an active or completed turn."""
        turn = self.rendered_turns.get(turn_id)
        box = self._deliverables_containers.get(turn_id)
        if turn is None or box is None:
            return
        turn.deliverables.append(item)
        box.clear()
        with box:
            MthDeliverablesCard(
                turn.deliverables,
                on_open_deliverable=self.on_open_deliverable,
            )

    def start_running_tail(self, status_label: str = "Thinking...") -> None:
        """Show active running status tail with a live 1s elapsed stopwatch."""
        self.stop_running_tail()
        with self.content_column:
            self.running_tail = MthRunningTail(status_label=status_label)
        try:
            if getattr(core, "loop", None) is not None:
                self._running_timer = ui.timer(
                    1.0,
                    lambda: self.running_tail.tick() if self.running_tail else None,
                )
        except Exception:
            self._running_timer = None
        self.scroll_to_bottom()

    def stop_running_tail(self) -> None:
        """Dismiss active running status tail and cancel its stopwatch timer."""
        if self._running_timer is not None:
            with contextlib.suppress(Exception):
                self._running_timer.cancel()
            self._running_timer = None
        if self.running_tail:
            self.running_tail.delete()
            self.running_tail = None

    def append_reasoning(self, turn_id: str, thought: str) -> None:
        """Append a thought fragment to a turn's deliberation fold."""
        if turn_id in self.rendered_turns:
            self.rendered_turns[turn_id].reasoning.append(thought)
            work_acc = self._work_accordions.get(turn_id)
            if work_acc is not None and self.work_details_mode != "hide":
                work_acc.set_visibility(True)
            if turn_id in self._reasoning_rows:
                self._reasoning_rows[turn_id].set_visibility(True)
                self._reasoning_rows[turn_id].append_thought(thought)
                self.scroll_to_bottom()

    def set_reasoning_running(self, turn_id: str, running: bool) -> None:
        """Toggle running status on a turn's deliberation fold."""
        if turn_id in self._reasoning_rows:
            self._reasoning_rows[turn_id].set_running(running)
        work_acc = self._work_accordions.get(turn_id)
        if work_acc is not None and not running:
            turn = self.rendered_turns.get(turn_id)
            count = len(turn.tool_calls) if turn else 0
            work_acc.text = (
                f"Work details ({count} tool{'s' if count != 1 else ''})"
                if count > 0
                else "Thought summary"
            )
            if turn and not turn.reasoning and not turn.tool_calls:
                work_acc.set_visibility(False)

    def _render_action_card_in_box(
        self, box: ui.column, card_spec: dict[str, Any]
    ) -> MthActionCard:
        card_id = str(card_spec.get("cardId", ""))
        with box:
            widget = MthActionCard(
                card_id=card_id,
                action=str(card_spec.get("action", "")),
                title=str(card_spec.get("title", "")),
                brief=str(card_spec.get("brief", "")),
                details=card_spec.get("details"),
                phase=str(card_spec.get("phase", "pending")),
                reason=str(card_spec.get("reason", "")),
                on_act=self.on_action_card_act,
            )
        self._action_cards[card_id] = widget
        return widget

    def set_action_card(
        self, turn_id: str, card_spec: dict[str, Any]
    ) -> MthActionCard | None:
        """Attach or update an Action Card widget inside *turn_id*."""
        card_id = str(card_spec.get("cardId", ""))
        existing = self._action_cards.get(card_id)
        if existing is not None:
            existing.set_decision(
                str(card_spec.get("phase", "pending")),
                reason=str(card_spec.get("reason", "")),
                details=card_spec.get("details"),
            )
            return existing
        turn = self.rendered_turns.get(turn_id)
        box = self._action_card_containers.get(turn_id)
        if turn is None or box is None:
            return None
        turn.action_cards.append(dict(card_spec))
        return self._render_action_card_in_box(box, card_spec)

    def update_action_card(
        self,
        card_id: str,
        phase: str,
        *,
        reason: str = "",
        details: dict[str, Any] | None = None,
    ) -> None:
        """Update an already rendered Action Card by *card_id*."""
        widget = self._action_cards.get(card_id)
        if widget is not None:
            widget.set_decision(phase, reason=reason, details=details)

    def set_tts_available(self, available: bool) -> None:
        """Update Read-Aloud TTS visibility on all rendered assistant bubbles."""
        self.tts_available = available
        for bubble in self._assistant_bubbles.values():
            bubble.set_tts_available(available)

    def append_assistant_text(self, turn_id: str, text: str) -> None:
        """Append streaming token text to the assistant message."""
        if turn_id in self.rendered_turns:
            self.rendered_turns[turn_id].assistant_text += text
            if turn_id in self._assistant_bubbles:
                self._assistant_bubbles[turn_id].set_content(
                    self.rendered_turns[turn_id].assistant_text
                )
                self.scroll_to_bottom()
