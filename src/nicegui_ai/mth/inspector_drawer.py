"""DSH-parity Right Sidebar (Start / File & Diff Preview / Files / Terminal / Jobs)."""

from __future__ import annotations

import base64
import difflib
from collections.abc import Callable
from html import escape
from pathlib import Path
from typing import Any

import nicegui
from nicegui import core, ui

from ..markdown import autolink_bare_urls
from .browser_navigation import BrowserNavigation
from .browser_url import BrowserAddressError, parse_browser_address
from .excel_preview import ExcelWorkbook, parse_xlsx, unsupported_notice
from .forge_panel import MthForgePanel
from .live_search import bind_live_search
from .runtime_inspector import MthRuntimeInspectorPanel
from .state import MthCapabilities, MthDiffItem, MthJobItem
from .timeline_tree import MthTimelineTreePanel

XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class MthDiffPreview(ui.column):
    """Start Guide cards + Unified diff / document preview."""

    def __init__(
        self,
        diff_item: MthDiffItem | None = None,
        on_open_tab: Callable[[str], Any] | None = None,
        capabilities: MthCapabilities | None = None,
    ) -> None:
        super().__init__()
        self.diff_item = diff_item
        self.on_open_tab = on_open_tab
        self.capabilities = capabilities or MthCapabilities()
        self.wrap_lines: bool = False
        self.render_markdown: bool = False
        self.plain_source: bool = False
        self.binary_preview: tuple[str, str, str] | None = None
        self.excel_workbook: ExcelWorkbook | None = None
        self.excel_notice: str | None = None
        self.classes("w-full flex-grow p-3 overflow-y-auto")
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            if self.binary_preview is not None:
                self._render_binary_preview()
                return
            if not self.diff_item:
                with ui.column().classes(
                    "w-full h-full items-center justify-center gap-3 my-auto px-2"
                ):
                    ui.icon("space_dashboard", size="30px").classes("mth-ink-accent")
                    ui.label("Workspace Tools").classes(
                        "text-sm font-semibold mth-ink-primary"
                    )
                    ui.label(
                        "Open files, inspect diffs, preview web pages, or run commands."
                    ).classes("text-xs mth-ink-secondary text-center")
                    guide_cards_all = (
                        (
                            "files",
                            "Workspace files",
                            "Browse and preview workspace files",
                            "folder_open",
                            "Ctrl+P",
                            True,
                        ),
                        (
                            "changes",
                            "Workspace changes",
                            "Review modified files and unified diffs",
                            "difference",
                            "Diff",
                            True,
                        ),
                        (
                            "terminal",
                            "New terminal",
                            "Interactive PTY & command runner",
                            "terminal",
                            "Ctrl+`",
                            self.capabilities.terminal,
                        ),
                        (
                            "browser",
                            "Web preview",
                            "Sandboxed localhost & docs preview",
                            "public",
                            "Web",
                            self.capabilities.browser,
                        ),
                        (
                            "jobs",
                            "Background jobs",
                            "Monitor and manage running tasks",
                            "work_outline",
                            "Jobs",
                            self.capabilities.jobs,
                        ),
                    )
                    guide_cards = tuple(
                        (tid, t, s, ic, b)
                        for tid, t, s, ic, b, enabled in guide_cards_all
                        if enabled
                    )
                    with ui.column().classes("w-full gap-2 pt-1"):
                        for tab_id, title, subtitle, icon, badge in guide_cards:
                            with (
                                ui.card()
                                .classes(
                                    "w-full mth-elevated mth-row-hover rounded-2xl p-3 cursor-pointer shadow-none"
                                )
                                .on(
                                    "click",
                                    lambda _, t=tab_id: (
                                        self.on_open_tab(t)
                                        if self.on_open_tab
                                        else None
                                    ),
                                )
                            ):
                                with ui.row().classes(
                                    "w-full items-center justify-between flex-nowrap"
                                ):
                                    with ui.row().classes(
                                        "items-center gap-2.5 min-w-0"
                                    ):
                                        ui.icon(icon, size="18px").classes(
                                            "mth-ink-accent shrink-0"
                                        )
                                        with ui.column().classes("gap-0 min-w-0"):
                                            ui.label(title).classes(
                                                "text-xs font-semibold mth-ink-primary"
                                            )
                                            ui.label(subtitle).classes(
                                                "text-[11px] mth-ink-muted truncate"
                                            )
                                    ui.label(badge).classes(
                                        "mth-font-mono text-[10px] mth-ink-secondary mth-recessed px-2 py-0.5 rounded-lg shrink-0"
                                    )
                return

            is_md = self.diff_item.file_path.lower().endswith(".md")

            with ui.row().classes(
                "w-full items-center justify-between mth-recessed p-2 rounded-xl mb-3 flex-nowrap"
            ):
                with ui.row().classes(
                    "items-center gap-2 overflow-hidden flex-grow min-w-0"
                ):
                    ui.icon("description", size="16px").classes(
                        "mth-ink-accent shrink-0"
                    )
                    ui.label(self.diff_item.file_path).classes(
                        "mth-font-mono text-xs mth-ink-primary truncate"
                    )

                with ui.row().classes("items-center gap-1 shrink-0 flex-nowrap"):
                    if self.diff_item.added_lines > 0:
                        ui.label(f"+{self.diff_item.added_lines}").classes(
                            "mth-font-mono text-[10px] mth-ink-pass px-1"
                        )
                    if self.diff_item.removed_lines > 0:
                        ui.label(f"-{self.diff_item.removed_lines}").classes(
                            "mth-font-mono text-[10px] mth-ink-danger px-1"
                        )
                    has_source = bool(self.diff_item.new_content) and not is_md
                    if has_source:
                        ui.button(
                            "Diff" if self.plain_source else "Source",
                            on_click=self._toggle_plain_source,
                        ).props("dense flat no-caps size=xs").classes(
                            "text-[11px] mth-ink-accent px-1.5 rounded-lg"
                        )
                    if is_md:
                        ui.button(
                            "Preview" if not self.render_markdown else "Source",
                            on_click=self._toggle_markdown,
                        ).props("dense flat no-caps size=xs").classes(
                            "text-[11px] mth-ink-accent px-1.5 rounded-lg"
                        )
                    ui.button(icon="wrap_text", on_click=self._toggle_wrap).props(
                        "dense flat round size=xs"
                    ).classes(
                        "mth-ink-accent" if self.wrap_lines else "mth-ink-secondary"
                    ).tooltip("Toggle line wrap")
                    ui.button(icon="content_copy", on_click=self._copy_diff).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-secondary").tooltip("Copy content")

            if is_md and self.render_markdown:
                ui.markdown(
                    autolink_bare_urls(
                        self.diff_item.new_content or self.diff_item.diff_text
                    ),
                    extras=["fenced-code-blocks", "tables"],
                ).classes("mth-markdown w-full text-sm mth-recessed p-3 rounded-xl")
                return

            if has_source and self.plain_source:
                ui.code(
                    self.diff_item.new_content or "",
                    language="",
                ).classes("w-full mth-font-mono text-xs mth-recessed p-3 rounded-xl")
                return

            lines = self.diff_item.diff_text.splitlines()
            wrap_cls = (
                "whitespace-pre-wrap break-all" if self.wrap_lines else "whitespace-pre"
            )
            with ui.column().classes(
                "w-full mth-font-mono text-xs mth-recessed p-2 rounded-xl overflow-x-auto gap-0.5"
            ):
                for idx, line in enumerate(lines, start=1):
                    line_style = ""
                    text_cls = "mth-ink-primary"
                    if line.startswith("+") and not line.startswith("+++"):
                        line_style = "background: var(--mg-diff-added-bg);"
                        text_cls = "mth-ink-pass"
                    elif line.startswith("-") and not line.startswith("---"):
                        line_style = "background: var(--mg-diff-deleted-bg);"
                        text_cls = "mth-ink-danger"
                    elif line.startswith("@@"):
                        text_cls = "mth-ink-accent font-semibold"
                    with (
                        ui.row()
                        .classes(
                            f"w-full items-start gap-2 px-1.5 py-0.5 {text_cls} flex-nowrap"
                        )
                        .style(line_style)
                    ):
                        ui.label(str(idx)).classes(
                            "text-[10px] mth-ink-muted select-none w-7 text-right shrink-0"
                        )
                        ui.label(line).classes(f"flex-grow {wrap_cls}")

    def _render_binary_preview(self) -> None:
        """Render a bounded host-provided image/PDF preview or an honest fallback."""
        assert self.binary_preview is not None
        name, mime, data_url = self.binary_preview
        with ui.column().classes("w-full gap-2"):
            with ui.row().classes(
                "w-full items-center gap-2 mth-recessed p-2 rounded-xl"
            ):
                ui.icon("description", size="16px").classes("mth-ink-accent")
                ui.label(name).classes("mth-font-mono text-xs mth-ink-primary truncate")
                ui.label(mime).classes(
                    "mth-font-mono text-[10px] mth-ink-muted ml-auto"
                )
            safe_url = escape(data_url, quote=True)
            if mime.startswith("image/"):
                ui.html(
                    f'<img src="{safe_url}" alt="{escape(name, quote=True)}" '
                    'style="max-width:100%;max-height:60vh;object-fit:contain;" />'
                ).classes("w-full")
            elif mime == XLSX_MIME or name.lower().endswith(".xlsx"):
                self._render_excel_preview(data_url)
            elif mime == "application/pdf":
                ui.html(
                    f'<iframe src="{safe_url}" title="{escape(name, quote=True)}" '
                    'style="width:100%;height:70vh;border:0;" '
                    'sandbox="allow-scripts allow-same-origin"></iframe>'
                ).classes("w-full")
            else:
                ui.label("Preview not available for this format").classes(
                    "text-sm font-semibold mth-ink-primary"
                )
                ui.label(
                    "Use the host Open action to view it in a desktop application."
                ).classes("text-xs mth-ink-secondary")

    def _render_excel_preview(self, data_url: str) -> None:
        """Render a bounded read-only XLSX grid, or the honest fallback."""
        self.excel_workbook = None
        self.excel_notice = None
        try:
            payload = data_url.split(",", 1)[1]
            workbook = parse_xlsx(base64.b64decode(payload))
        except Exception:  # noqa: BLE001 - corrupt/hostile bytes fall back honestly
            ui.label("Preview not available for this format").classes(
                "text-sm font-semibold mth-ink-primary"
            )
            ui.label(
                "Use the host Open action to view it in a desktop application."
            ).classes("text-xs mth-ink-secondary")
            return
        self.excel_workbook = workbook
        self.excel_notice = unsupported_notice(workbook)
        if self.excel_notice:
            ui.label(self.excel_notice).classes(
                "text-xs mth-ink-warn mth-recessed p-2 rounded-xl w-full"
            )
        with ui.tabs().classes("w-full") as tabs:
            for sheet in workbook.sheets:
                ui.tab(sheet.name)
        with ui.tab_panels(tabs).classes("w-full"):
            for sheet in workbook.sheets:
                with ui.tab_panel(sheet.name):
                    with ui.column().classes("w-full gap-0.5 overflow-x-auto"):
                        for row in sheet.rows[:100]:
                            with ui.row().classes("w-full gap-2 flex-nowrap"):
                                for value in row[:26]:
                                    ui.label(value or " ").classes(
                                        "text-xs mth-font-mono mth-ink-primary "
                                        "whitespace-pre truncate"
                                    )

    def set_binary_preview(self, name: str, mime: str, data_url: str) -> None:
        """Show a host-provided binary preview and clear the previous text diff."""
        self.binary_preview = (name, mime, data_url)
        self.diff_item = None
        self.excel_workbook = None
        self.excel_notice = None
        self._build_ui()

    def _toggle_wrap(self) -> None:
        self.wrap_lines = not self.wrap_lines
        self._build_ui()

    def _toggle_plain_source(self) -> None:
        self.plain_source = not self.plain_source
        self._build_ui()

    def _toggle_markdown(self) -> None:
        self.render_markdown = not self.render_markdown
        self._build_ui()

    def _copy_diff(self) -> None:
        """Copy diff text to clipboard."""
        if self.diff_item and self.diff_item.diff_text:
            try:
                if getattr(core, "loop", None) is not None:
                    ui.run_javascript(
                        f"navigator.clipboard.writeText({repr(self.diff_item.diff_text)})"
                    )
                    ui.notify(
                        "Copied to clipboard",
                        type="positive",
                        position="top",
                        timeout=1200,
                    )
            except Exception:
                pass

    def update_diff(self, diff_item: MthDiffItem) -> None:
        """Update displayed diff item and refresh view."""
        self.diff_item = diff_item
        self.binary_preview = None
        self.render_markdown = False
        self.plain_source = False
        self._build_ui()


class MthFileTree(ui.column):
    """Workspace filesystem explorer tree with breadcrumb bar, search, and dotfiles toggle."""

    def __init__(
        self,
        workspace_root: str = ".",
        on_file_select: Callable[[str], Any] | None = None,
        *,
        on_list_dir: Callable[[str], Any] | None = None,
        on_read_file: Callable[[str], Any] | None = None,
        on_refresh_forge: Callable[[], Any] | None = None,
        on_create_worktree: Callable[[str, str], Any] | None = None,
        on_enter_worktree: Callable[[str], Any] | None = None,
        on_exit_worktree: Callable[[bool], Any] | None = None,
        on_remove_worktree: Callable[[str], Any] | None = None,
        on_rerun_checks: Callable[[int | None], Any] | None = None,
        on_refresh_timeline: Callable[[], Any] | None = None,
        on_annotate_timeline: Callable[[str, str | None], Any] | None = None,
        on_refresh_inspector: Callable[[], Any] | None = None,
    ) -> None:
        super().__init__()
        self.workspace_root = workspace_root
        self.current_dir = Path(workspace_root)
        self.on_file_select = on_file_select
        self.on_list_dir = on_list_dir
        self.on_read_file = on_read_file
        self.entries: dict[str, list[dict[str, Any]]] = {}
        self.loading_error: str | None = None
        self.show_dotfiles: bool = False
        self.search_query: str = ""
        self.classes("w-full flex-grow p-3 overflow-y-auto")
        self._build_ui()

    @property
    def host_backed(self) -> bool:
        """Whether directory listings come from the host contract."""
        return self.on_list_dir is not None

    def set_entries(self, path: str, entries: list[dict[str, Any]]) -> None:
        """Cache a host directory listing and repaint the tree."""
        self.entries[str(path)] = [
            dict(row) for row in entries if isinstance(row, dict)
        ]
        self.loading_error = None
        if self.host_backed:
            self._render_tree()

    def set_loading_error(self, message: str) -> None:
        """Surface a failed host listing instead of pretending it is empty."""
        self.loading_error = message
        if self.host_backed:
            self._render_tree()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full items-center justify-between pb-2 mb-2 border-b mth-border-seam"
            ):
                with ui.row().classes(
                    "items-center gap-1.5 overflow-hidden flex-nowrap"
                ):
                    ui.icon("folder_open", size="16px").style(
                        "color: var(--mg-accent-solar-text);"
                    )
                    ui.label(self.current_dir.name or str(self.current_dir)).classes(
                        "mth-font-mono text-xs mth-ink-primary font-semibold truncate"
                    )
                with ui.row().classes("items-center gap-0.5 shrink-0"):
                    if str(self.current_dir) != str(Path(self.workspace_root)):
                        ui.button(icon="arrow_upward", on_click=self._go_up).props(
                            "dense flat round size=xs"
                        ).classes("mth-ink-secondary").tooltip("Parent folder")
                    ui.button(
                        icon="visibility" if self.show_dotfiles else "visibility_off",
                        on_click=self._toggle_dotfiles,
                    ).props("dense flat round size=xs").classes(
                        "mth-ink-accent" if self.show_dotfiles else "mth-ink-secondary"
                    ).tooltip("Toggle dotfiles")
                    ui.button(icon="refresh", on_click=self._build_ui).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-secondary").tooltip("Refresh files")

            with ui.row().classes(
                "w-full items-center gap-1.5 mth-recessed rounded-xl px-2.5 py-0.5 mb-2"
            ):
                ui.icon("search", size="14px").classes("mth-ink-muted shrink-0")
                self.search_input = (
                    ui.input(placeholder="Filter files...", value=self.search_query)
                    .props("dense borderless")
                    .classes("flex-grow text-xs mth-font-mono")
                )
                bind_live_search(self.search_input, self._handle_search)

            self.tree_container = ui.column().classes("w-full gap-0.5")
            self._render_tree()

    def set_workspace_root(self, workspace_root: str) -> None:
        """Re-root the workspace file tree and refresh its contents."""
        self.workspace_root = workspace_root
        self.current_dir = Path(workspace_root)
        self._build_ui()

    def _go_up(self) -> None:
        self.current_dir = self.current_dir.parent
        self._build_ui()

    def _toggle_dotfiles(self) -> None:
        self.show_dotfiles = not self.show_dotfiles
        self._build_ui()

    def _handle_search(self, _e: Any) -> None:
        self.search_query = (self.search_input.value or "").strip().lower()
        self._render_tree()

    def _render_tree(self) -> None:
        self.tree_container.clear()
        with self.tree_container:
            root_path = self.current_dir
            if self.host_backed:
                if self.loading_error:
                    ui.label(self.loading_error).classes(
                        "text-xs mth-ink-danger mth-font-mono"
                    )
                    return
                key = str(root_path)
                if key not in self.entries:
                    ui.label("Loading workspace…").classes("text-xs mth-ink-muted")
                    if self.on_list_dir is not None and nicegui.context.slot_stack:
                        self.on_list_dir(key)
                    return
                self._render_directory(root_path, depth=0)
                return
            ui.label("Workspace files require a connected host").classes(
                "text-xs mth-ink-muted"
            )

    def _render_directory(self, dir_path: Path, depth: int) -> None:
        if depth > 4:
            return
        key = str(dir_path)
        rows = self.entries.get(key, [])
        entries = sorted(
            ((str(row.get("name", "")), str(row.get("type", "file"))) for row in rows),
            key=lambda row: (row[1] != "directory", row[0].lower()),
        )

        for name, entry_type in entries:
            if name in {
                "__pycache__",
                "node_modules",
                "dist",
                "build",
                ".venv",
                ".git",
            }:
                continue
            if not self.show_dotfiles and name.startswith("."):
                continue

            indent = f"ml-{depth * 3}" if depth > 0 else ""
            path = str(dir_path / name)
            if entry_type == "directory":
                if self.search_query and self.search_query not in name.lower():
                    self._render_directory(dir_path / name, depth + 1)
                    continue
                with (
                    ui.expansion(name, icon="folder")
                    .classes(f"w-full text-xs mth-ink-primary {indent} py-0")
                    .on(
                        "value-change",
                        lambda e, p=path: (
                            self.on_list_dir(p)
                            if e.value
                            and self.on_list_dir is not None
                            and p not in self.entries
                            else None
                        ),
                    )
                ):
                    if self.host_backed and path not in self.entries:
                        ui.label("Loading…").classes("text-xs mth-ink-muted")
                    else:
                        self._render_directory(dir_path / name, depth + 1)
            else:
                if self.search_query and self.search_query not in name.lower():
                    continue
                with (
                    ui.row()
                    .classes(
                        f"w-full items-center gap-2 py-1 px-2 rounded-lg mth-row-hover cursor-pointer text-xs {indent}"
                    )
                    .on("click", lambda _, p=path: self._handle_click(p))
                ):
                    ui.icon("description", size="14px").classes("mth-ink-muted")
                    ui.label(name).classes(
                        "mth-font-mono mth-ink-primary truncate flex-grow"
                    )

    def _handle_click(self, file_path: str) -> None:
        if self.host_backed and self.on_read_file is not None:
            self.on_read_file(file_path)
            return
        if self.on_file_select:
            self.on_file_select(file_path)


class MthTerminalDock(ui.column):
    """Persistent Terminal panel displaying command history and live interactive output."""

    def __init__(
        self,
        on_run_command: Callable[[str], Any] | None = None,
        on_interrupt: Callable[[], Any] | None = None,
    ) -> None:
        super().__init__()
        self.on_run_command = on_run_command
        self.on_interrupt = on_interrupt
        self.history: list[tuple[str, str, int]] = []
        self.classes(
            "w-full flex-grow p-3 flex flex-col justify-between overflow-hidden"
        )
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full items-center justify-between pb-1.5 mb-1 border-b mth-border-seam"
            ):
                with ui.row().classes("items-center gap-1.5"):
                    ui.icon("terminal", size="15px").classes("mth-ink-accent")
                    ui.label("Workspace Shell").classes(
                        "text-xs font-semibold mth-ink-primary"
                    )
                with ui.row().classes("items-center gap-1"):
                    if self.on_interrupt is not None:
                        ui.button("Ctrl+C", on_click=self.on_interrupt).props(
                            "dense flat no-caps size=xs"
                        ).classes("text-[10px] mth-font-mono mth-ink-warn px-1.5")
                    ui.button(icon="delete_sweep", on_click=self.clear_history).props(
                        "dense flat round size=xs"
                    ).classes("mth-ink-muted hover:mth-ink-danger").tooltip(
                        "Clear terminal"
                    )

            self.log_area = ui.scroll_area().classes(
                "w-full flex-grow mth-terminal-font gap-2 p-2.5 mth-recessed rounded-xl"
            )
            with self.log_area:
                self.log_container = ui.column().classes("w-full gap-2")

            with ui.row().classes(
                "w-full items-center gap-2 pt-2 border-t mth-border-seam"
            ):
                ui.label("$").classes("mth-font-mono text-sm mth-ink-accent font-bold")
                self.cmd_input = (
                    ui.input(placeholder="Run command...")
                    .props("dense borderless")
                    .classes("flex-grow mth-terminal-font mth-ink-primary")
                    .on("keydown.enter", self._handle_run)
                )
                ui.button(icon="send", on_click=self._handle_run).props(
                    "dense flat round size=sm"
                ).classes("mth-ink-accent").tooltip("Run command (Enter)")

            self._refresh_history()

    def _refresh_history(self) -> None:
        self.log_container.clear()
        with self.log_container:
            if not self.history:
                ui.label("Type a command below and press Enter.").classes(
                    "text-xs mth-ink-muted mth-font-mono p-1"
                )
            for cmd, out, code in self.history:
                with ui.column().classes("w-full border-b mth-border-seam pb-1.5"):
                    with ui.row().classes("items-center justify-between w-full"):
                        ui.label(f"$ {cmd}").classes("mth-ink-accent font-semibold")
                        code_cls = "mth-ink-pass" if code == 0 else "mth-ink-danger"
                        ui.label(f"exit {code}").classes(
                            f"text-[10px] mth-font-mono {code_cls}"
                        )
                    if out:
                        ui.label(out).classes(
                            "mth-ink-secondary whitespace-pre-wrap pl-2 text-xs"
                        )
        self.log_area.scroll_to(percent=1.0)

    def append_output(self, cmd: str, output: str, exit_code: int = 0) -> None:
        """Append executed command and its output to terminal history."""
        self.history.append((cmd, output, exit_code))
        self._refresh_history()

    def clear_history(self) -> None:
        """Clear all logged terminal commands and outputs."""
        self.history.clear()
        self._refresh_history()

    def _handle_run(self) -> None:
        cmd = (self.cmd_input.value or "").strip()
        if not cmd:
            return
        self.cmd_input.set_value("")
        if self.on_run_command:
            self.on_run_command(cmd)


class MthJobsPanel(ui.column):
    """Background jobs monitor with two-press Stop/Confirm stop and inline output."""

    def __init__(
        self,
        jobs: list[MthJobItem] | None = None,
        on_kill_job: Callable[[str], Any] | None = None,
        on_refresh: Callable[[], Any] | None = None,
    ) -> None:
        super().__init__()
        self.jobs: list[MthJobItem] = list(jobs or [])
        self.on_kill_job = on_kill_job
        self.on_refresh = on_refresh
        self._confirming_kill: set[str] = set()
        self.classes("w-full flex-grow p-3 overflow-y-auto gap-2")
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full items-center justify-between pb-2 border-b mth-border-seam"
            ):
                ui.label("Background Jobs").classes(
                    "text-xs font-semibold mth-ink-primary"
                )
                ui.button(icon="refresh", on_click=self._handle_refresh).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-secondary").tooltip("Refresh jobs")

            if not self.jobs:
                with ui.column().classes(
                    "w-full items-center justify-center py-8 mth-ink-muted gap-1"
                ):
                    ui.icon("work_outline", size="28px")
                    ui.label("No background jobs").classes("text-xs")
                return

            for job in self.jobs:
                is_running = job.status == "running"
                dot_bg = (
                    "var(--mg-accent-primary)"
                    if is_running
                    else (
                        "var(--mg-status-pass-fg)"
                        if job.status == "completed"
                        else "var(--mg-status-danger-fg)"
                    )
                )
                with ui.card().classes(
                    "w-full mth-elevated rounded-xl p-2.5 gap-1.5 shadow-none"
                ):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.row().classes(
                            "items-center gap-2 overflow-hidden flex-grow"
                        ):
                            ui.element("div").classes(
                                "w-2 h-2 rounded-full shrink-0"
                            ).style(f"background: {dot_bg};")
                            ui.label(job.command or job.job_id).classes(
                                "mth-font-mono text-xs mth-ink-primary truncate"
                            )
                        with ui.row().classes("items-center gap-1.5 shrink-0"):
                            ui.label(f"{job.elapsed_s:.1f}s").classes(
                                "mth-font-mono text-[10px] mth-ink-muted"
                            )
                            if is_running:
                                confirming = job.job_id in self._confirming_kill
                                ui.button(
                                    "Confirm stop" if confirming else "Stop",
                                    on_click=lambda _, jid=job.job_id: (
                                        self._handle_stop_click(jid)
                                    ),
                                ).props("dense flat no-caps size=xs").classes(
                                    "text-[10px] mth-font-mono px-2 rounded-lg "
                                    + (
                                        "mth-ink-danger"
                                        if confirming
                                        else "mth-ink-warn"
                                    )
                                )
                    if job.output:
                        with ui.expansion("Output", icon="terminal").classes(
                            "w-full text-[11px] mth-ink-secondary"
                        ):
                            ui.code(job.output).classes(
                                "w-full mth-recessed text-[11px] mth-font-mono rounded"
                            )

    def _handle_stop_click(self, job_id: str) -> None:
        if job_id not in self._confirming_kill:
            self._confirming_kill.add(job_id)
            self._build_ui()
            return
        self._confirming_kill.discard(job_id)
        if self.on_kill_job:
            self.on_kill_job(job_id)

    def _handle_refresh(self) -> None:
        if self.on_refresh:
            self.on_refresh()

    def set_jobs(self, jobs: list[MthJobItem]) -> None:
        """Replace displayed jobs and refresh UI."""
        self.jobs = list(jobs)
        self._build_ui()


class MthChangesPanel(ui.column):
    """Workspace changed-files panel listing modified files with line counts."""

    def __init__(
        self,
        changes: list[MthDiffItem] | None = None,
        on_select_change: Callable[[MthDiffItem], Any] | None = None,
        on_refresh: Callable[[], Any] | None = None,
    ) -> None:
        super().__init__()
        self.changes: list[MthDiffItem] = list(changes or [])
        self.on_select_change = on_select_change
        self.on_refresh = on_refresh
        self.classes("w-full flex-grow p-3 overflow-y-auto gap-2")
        self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full items-center justify-between pb-2 border-b mth-border-seam"
            ):
                ui.label(f"Changed Files ({len(self.changes)})").classes(
                    "text-xs font-semibold mth-ink-primary"
                )
                ui.button(
                    icon="refresh",
                    on_click=lambda: self.on_refresh() if self.on_refresh else None,
                ).props("dense flat round size=xs").classes(
                    "mth-ink-secondary"
                ).tooltip("Refresh changes")

            if not self.changes:
                with ui.column().classes(
                    "w-full items-center justify-center py-8 mth-ink-muted gap-1"
                ):
                    ui.icon("difference", size="28px")
                    ui.label("Working tree clean").classes("text-xs")
                return

            for item in self.changes:
                with (
                    ui.row()
                    .classes(
                        "w-full items-center justify-between px-2.5 py-2 rounded-xl mth-elevated mth-row-hover cursor-pointer gap-2"
                    )
                    .on(
                        "click",
                        lambda _, d=item: (
                            self.on_select_change(d) if self.on_select_change else None
                        ),
                    )
                ):
                    with ui.row().classes(
                        "items-center gap-2 overflow-hidden flex-grow"
                    ):
                        ui.icon("description", size="14px").classes(
                            "mth-ink-accent shrink-0"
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
                        if item.diff_text:
                            ui.label(item.diff_text).classes("mth-ink-muted")

    def set_changes(self, changes: list[MthDiffItem]) -> None:
        """Replace changed-files list and refresh UI."""
        self.changes = list(changes)
        self._build_ui()


class MthBrowserPanel(ui.column):
    """Sandboxed HTTP(S)/localhost preview pane (DSH ui-sidebar-browser parity).

    Navigation is intentionally client-side, as in the pinned reference: no
    remote method is registered for the browser. The host supplies only the
    capability flag that decides whether the tab exists; URL validation,
    history and iframe policy live here, next to the widget they protect.
    """

    # Mirrors dsh's fixed Web iframe policy: no top-level navigation,
    # downloads, modals or pointer lock; popups escape the sandbox but carry
    # no opener access to the application (no-referrer).
    SANDBOX = "allow-scripts allow-forms allow-same-origin allow-popups allow-popups-to-escape-sandbox"

    def __init__(
        self,
        initial_url: str = "",
        *,
        app_origin: str = "",
        on_navigate: Callable[[str], Any] | None = None,
    ) -> None:
        super().__init__()
        self.app_origin = app_origin
        self.on_navigate = on_navigate
        self.navigation = BrowserNavigation()
        self.current_url: str | None = None
        self.error_message: str | None = None
        self.sandboxed = True
        self.revision = 0
        self.classes("w-full flex-grow p-3 flex flex-col gap-2 overflow-hidden")
        if initial_url:
            self.navigate(initial_url)
        else:
            self._build_ui()

    def _build_ui(self) -> None:
        self.clear()
        with self:
            with ui.row().classes(
                "w-full items-center gap-1 pb-1.5 border-b mth-border-seam flex-nowrap"
            ):
                self.back_btn = (
                    ui.button(icon="arrow_back", on_click=self.back)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-secondary")
                    .tooltip("Back")
                )
                self.forward_btn = (
                    ui.button(icon="arrow_forward", on_click=self.forward)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-secondary")
                    .tooltip("Forward")
                )
                self.reload_btn = (
                    ui.button(icon="refresh", on_click=self.reload)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-secondary")
                    .tooltip("Reload")
                )
                self.url_input = (
                    ui.input(
                        value=self.current_url or "",
                        placeholder="https://example.com or 127.0.0.1:3000",
                    )
                    .props("dense outlined")
                    .classes("flex-grow text-xs mth-font-mono")
                    .on("keydown.enter", self._navigate_from_input)
                )
                ui.button(icon="input", on_click=self._navigate_from_input).props(
                    "dense flat round size=xs"
                ).classes("mth-ink-accent").tooltip("Open URL")
                self.external_btn = (
                    ui.button(icon="open_in_new", on_click=self._open_external)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-secondary")
                    .tooltip("Open in system browser")
                )
                self.sandbox_btn = (
                    ui.button(icon="shield", on_click=self._toggle_sandbox)
                    .props("dense flat round size=xs")
                    .classes("mth-ink-secondary")
                    .tooltip("Toggle sandbox")
                )

            if self.sandboxed:
                ui.label(
                    "Sandbox on: scripts may run, but the page cannot navigate "
                    "this app or open downloads."
                ).classes("text-[11px] mth-ink-warn")
            if self.error_message:
                ui.label(self.error_message).classes("text-[11px] mth-ink-danger")
            if self._unknown:
                ui.label(
                    "URL changed: press Reload to return to the last known page"
                ).classes("text-[11px] mth-ink-warn")

            self.frame_container = ui.column().classes(
                "w-full flex-grow mth-recessed rounded-xl overflow-hidden"
            )
            recent = self.navigation.recent_urls()
            if recent:
                with ui.row().classes("w-full items-center gap-1.5 flex-wrap"):
                    ui.label("Previously opened").classes("text-[10px] mth-ink-muted")
                    for url in recent[:4]:
                        ui.button(
                            url, on_click=lambda _, u=url: self.navigate(u)
                        ).props("dense flat no-caps size=xs").classes(
                            "text-[10px] mth-ink-accent"
                        )
            self._render_frame()
            self._sync_controls()

    @property
    def _unknown(self) -> bool:
        return self.current_url is None and self.revision > 0

    def _sync_controls(self) -> None:
        self.back_btn.set_visibility(bool(self.navigation.can_go_back))
        self.forward_btn.set_visibility(bool(self.navigation.can_go_forward))
        self.reload_btn.set_visibility(self.revision > 0)
        self.external_btn.set_visibility(
            bool(self.current_url is not None and self.sandboxed)
        )
        self.sandbox_btn.props(f"icon={'shield' if self.sandboxed else 'shield_off'}")

    @staticmethod
    def _reason_text(reason: str) -> str:
        messages = {
            "empty": "Enter a URL to open.",
            "invalid": "That URL is invalid or too long.",
            "protocol": "Only http and https URLs can be previewed.",
            "credentials": "URLs with embedded credentials are not allowed.",
            "application-origin": "This application's own origin cannot be previewed.",
        }
        return messages.get(reason, "That URL cannot be previewed.")

    def _navigate_from_input(self) -> None:
        self.navigate(str(self.url_input.value or ""))

    def _open_external(self) -> None:
        if self.current_url is not None and self.sandboxed:
            ui.run_javascript(
                f'window.open({self.current_url!r}, "_blank", "noopener,noreferrer")'
            )

    def _toggle_sandbox(self) -> None:
        self.sandboxed = not self.sandboxed
        if self.current_url is not None:
            self.revision = self.navigation.reload()
        self._build_ui()

    def navigate(self, url: str) -> None:
        """Validate and load *url* inside the sandboxed preview frame."""
        try:
            clean = parse_browser_address(url, app_origin=self.app_origin)
        except BrowserAddressError as exc:
            self.error_message = self._reason_text(exc.reason)
            self._build_ui()
            return
        self.error_message = None
        self.current_url = clean
        self.revision = self.navigation.navigate(clean)
        self._build_ui()
        if self.on_navigate is not None:
            self.on_navigate(clean)

    def back(self) -> None:
        url = self.navigation.back()
        if url is not None:
            self.current_url = url
            self.revision += 1
            self._build_ui()

    def forward(self) -> None:
        url = self.navigation.forward()
        if url is not None:
            self.current_url = url
            self.revision += 1
            self._build_ui()

    def reload(self) -> None:
        """Return to the last known URL after an unknown load."""
        self.revision = self.navigation.reload()
        if self.current_url is None and self.navigation.url is not None:
            self.current_url = self.navigation.url
        self._build_ui()

    def _render_frame(self) -> None:
        self.frame_container.clear()
        with self.frame_container:
            if not self.current_url:
                with ui.column().classes(
                    "w-full h-full items-center justify-center mth-ink-muted gap-1 p-6"
                ):
                    ui.icon("public", size="28px")
                    ui.label("Enter a localhost or HTTPS URL to preview").classes(
                        "text-xs"
                    )
                return
            sandbox = self.SANDBOX if self.sandboxed else ""
            # The URL is validated, then HTML-escaped before interpolation: the
            # iframe element is never built from untrusted raw markup.
            src = escape(self.current_url, quote=True)
            attrs = escape(sandbox, quote=True)
            ui.html(
                f'<iframe src="{src}" sandbox="{attrs}" '
                'referrerpolicy="no-referrer" '
                'style="width:100%;height:100%;min-height:360px;border:0;background:#fff;"></iframe>',
                sanitize=False,
            ).classes("w-full h-full flex-grow")


class MthInspectorDrawer(ui.element):
    """DSH-parity Right Sidebar (Start/Diff Preview, Files, Changes, Terminal, Browser, Jobs)."""

    def __init__(
        self,
        workspace_root: str = ".",
        active_diff: MthDiffItem | None = None,
        on_close: Callable[[], Any] | None = None,
        on_file_select: Callable[[str], Any] | None = None,
        on_run_command: Callable[[str], Any] | None = None,
        on_kill_job: Callable[[str], Any] | None = None,
        on_refresh_jobs: Callable[[], Any] | None = None,
        on_refresh_changes: Callable[[], Any] | None = None,
        on_terminal_interrupt: Callable[[], Any] | None = None,
        capabilities: MthCapabilities | None = None,
        on_list_dir: Callable[[str], Any] | None = None,
        on_read_file: Callable[[str], Any] | None = None,
        on_refresh_forge: Callable[[], Any] | None = None,
        on_create_worktree: Callable[[str, str], Any] | None = None,
        on_enter_worktree: Callable[[str], Any] | None = None,
        on_exit_worktree: Callable[[bool], Any] | None = None,
        on_remove_worktree: Callable[[str], Any] | None = None,
        on_rerun_checks: Callable[[int | None], Any] | None = None,
        on_refresh_timeline: Callable[[], Any] | None = None,
        on_annotate_timeline: Callable[[str, str | None], Any] | None = None,
        on_refresh_inspector: Callable[[], Any] | None = None,
    ) -> None:
        super().__init__("aside")
        self.workspace_root = workspace_root
        self.capabilities = capabilities or MthCapabilities()
        self.active_diff = active_diff
        self.on_close = on_close
        self.on_file_select = on_file_select
        self.on_run_command = on_run_command
        self.on_kill_job = on_kill_job
        self.on_refresh_jobs = on_refresh_jobs
        self.on_refresh_changes = on_refresh_changes
        self.on_terminal_interrupt = on_terminal_interrupt
        self.on_list_dir = on_list_dir
        self.on_read_file = on_read_file
        self.on_refresh_forge = on_refresh_forge
        self.on_create_worktree = on_create_worktree
        self.on_enter_worktree = on_enter_worktree
        self.on_exit_worktree = on_exit_worktree
        self.on_remove_worktree = on_remove_worktree
        self.on_rerun_checks = on_rerun_checks
        self.on_refresh_timeline = on_refresh_timeline
        self.on_annotate_timeline = on_annotate_timeline
        self.on_refresh_inspector = on_refresh_inspector
        self.active_tab = "diff"
        self.is_fullscreen = False

        self.classes(
            "w-[420px] h-full mth-sidebar border-l mth-border-seam flex flex-col justify-between shrink-0 overflow-hidden"
        )
        self._build_ui()

    def _build_ui(self) -> None:
        with self:
            # 1. Clean DSH-parity Tab Strip Header
            with ui.row().classes(
                "w-full h-11 items-center justify-between px-3 border-b mth-border-seam shrink-0 flex-nowrap"
            ):
                with ui.row().classes(
                    "items-center gap-1.5 flex-nowrap overflow-x-auto"
                ):
                    first_label = (
                        Path(self.active_diff.file_path).name
                        if self.active_diff
                        else "Start"
                    )
                    self.diff_btn = (
                        ui.button(
                            first_label,
                            on_click=lambda: self.set_tab("diff"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.files_btn = (
                        ui.button(
                            "Files",
                            on_click=lambda: self.set_tab("files"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.changes_btn = (
                        ui.button(
                            "Changes",
                            on_click=lambda: self.set_tab("changes"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.term_btn = (
                        ui.button(
                            "Terminal",
                            on_click=lambda: self.set_tab("terminal"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.browser_btn = (
                        ui.button(
                            "Browser",
                            on_click=lambda: self.set_tab("browser"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.jobs_btn = (
                        ui.button(
                            "Jobs",
                            on_click=lambda: self.set_tab("jobs"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.forge_btn = (
                        ui.button(
                            "Forge",
                            on_click=lambda: self.set_tab("forge"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.timeline_btn = (
                        ui.button(
                            "Tasks",
                            on_click=lambda: self.set_tab("timeline"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )
                    self.inspector_btn = (
                        ui.button(
                            "Inspector",
                            on_click=lambda: self.set_tab("inspector"),
                        )
                        .props("dense flat no-caps size=sm")
                        .classes("text-xs px-2 py-1 whitespace-nowrap")
                    )

                with ui.row().classes("items-center gap-0.5 shrink-0 flex-nowrap"):
                    self.expand_btn = (
                        ui.button(icon="fullscreen", on_click=self.toggle_fullscreen)
                        .props("dense flat round size=sm")
                        .classes("mth-ink-secondary mth-row-hover")
                    )
                    with self.expand_btn:
                        ui.tooltip("Toggle fullscreen inspector").classes("text-xs")

                    ui.button(icon="close", on_click=self._handle_close).props(
                        "dense flat round size=sm"
                    ).classes("mth-ink-secondary mth-row-hover")

            # 2. Body Container
            self.body_container = ui.column().classes(
                "w-full flex-grow overflow-hidden"
            )
            with self.body_container:
                self.diff_view = MthDiffPreview(
                    diff_item=self.active_diff,
                    on_open_tab=self.set_tab,
                    capabilities=self.capabilities,
                )
                self.file_tree = MthFileTree(
                    workspace_root=self.workspace_root,
                    on_file_select=self._handle_file_select,
                    on_list_dir=self.on_list_dir,
                    on_read_file=self.on_read_file,
                )
                self.changes_panel = MthChangesPanel(
                    on_select_change=self.show_diff,
                    on_refresh=self.on_refresh_changes,
                )
                self.terminal = MthTerminalDock(
                    on_run_command=self.on_run_command,
                    on_interrupt=self.on_terminal_interrupt,
                )
                self.browser_panel = MthBrowserPanel()
                self.jobs_panel = MthJobsPanel(
                    on_kill_job=self.on_kill_job,
                    on_refresh=self.on_refresh_jobs,
                )
                self.forge_panel = MthForgePanel(
                    on_refresh=self.on_refresh_forge,
                    on_create_worktree=self.on_create_worktree,
                    on_enter_worktree=self.on_enter_worktree,
                    on_exit_worktree=self.on_exit_worktree,
                    on_remove_worktree=self.on_remove_worktree,
                    on_rerun_checks=self.on_rerun_checks,
                )
                self.timeline_tree_panel = MthTimelineTreePanel(
                    on_refresh=self.on_refresh_timeline,
                    on_annotate=self.on_annotate_timeline,
                )
                self.runtime_inspector = MthRuntimeInspectorPanel(
                    on_refresh=self.on_refresh_inspector,
                )

            self._update_tab_visibility()

    def set_tab(self, tab: str) -> None:
        """Switch active inspector tab and auto-refresh on-demand P1 panels."""
        self.active_tab = tab
        self._update_tab_visibility()
        self._refresh_tab(tab)

    def _refresh_tab(self, tab: str) -> None:
        refresher_map: dict[str, tuple[bool, Callable[[], Any] | None]] = {
            "forge": (
                self.capabilities.github_forge or self.capabilities.worktrees,
                self.on_refresh_forge,
            ),
            "timeline": (self.capabilities.timeline, self.on_refresh_timeline),
            "inspector": (self.capabilities.inspector, self.on_refresh_inspector),
        }
        entry = refresher_map.get(tab)
        if entry is not None:
            enabled, callback = entry
            if enabled and callback is not None:
                callback()

    def set_capabilities(self, capabilities: MthCapabilities) -> None:
        """Apply live host capability flags and hide unavailable panels."""
        self.capabilities = capabilities
        if not capabilities.browser and self.active_tab == "browser":
            self.active_tab = "diff"
        self.diff_view.capabilities = capabilities
        # Rebuilding the Start guide creates UI elements, so only do it when
        # this call is already inside a client slot (e.g. a page render).
        if nicegui.context.slot_stack:
            self.diff_view._build_ui()
        self._update_tab_visibility()

    def set_workspace_root(self, workspace_root: str) -> None:
        """Update workspace root across the inspector's file tree."""
        self.workspace_root = workspace_root
        self.file_tree.set_workspace_root(workspace_root)

    def update_changes(self, changes: list[MthDiffItem]) -> None:
        """Update the Changes tab with current modified files."""
        self.changes_panel.set_changes(changes)

    def toggle_fullscreen(self) -> bool:
        """Toggle inspector between standard docked width and fullscreen overlay."""
        self.is_fullscreen = not self.is_fullscreen
        if self.is_fullscreen:
            self.classes(remove="w-[420px]", add="w-full absolute inset-0 z-30")
            self.expand_btn.props("icon=fullscreen_exit")
        else:
            self.classes(remove="w-full absolute inset-0 z-30", add="w-[420px]")
            self.expand_btn.props("icon=fullscreen")
        return self.is_fullscreen

    def _update_tab_visibility(self) -> None:
        forge_enabled = self.capabilities.github_forge or self.capabilities.worktrees
        if hasattr(self, "term_btn"):
            self.term_btn.set_visibility(self.capabilities.terminal)
        if hasattr(self, "jobs_btn"):
            self.jobs_btn.set_visibility(self.capabilities.jobs)
        if hasattr(self, "browser_btn"):
            self.browser_btn.set_visibility(self.capabilities.browser)
        self.diff_view.set_visibility(self.active_tab == "diff")
        self.file_tree.set_visibility(self.active_tab == "files")
        self.changes_panel.set_visibility(self.active_tab == "changes")
        self.terminal.set_visibility(
            self.capabilities.terminal and self.active_tab == "terminal"
        )
        self.browser_panel.set_visibility(
            self.capabilities.browser and self.active_tab == "browser"
        )
        self.jobs_panel.set_visibility(
            self.capabilities.jobs and self.active_tab == "jobs"
        )
        self.forge_panel.set_visibility(forge_enabled and self.active_tab == "forge")
        self.timeline_tree_panel.set_visibility(
            self.capabilities.timeline and self.active_tab == "timeline"
        )
        self.runtime_inspector.set_visibility(
            self.capabilities.inspector and self.active_tab == "inspector"
        )

        active_cls = "text-[11px] px-1.5 py-1 whitespace-nowrap mth-tab-active"
        inactive_cls = "text-[11px] px-1.5 py-1 whitespace-nowrap mth-tab-idle"

        self.diff_btn.classes(
            replace=active_cls if self.active_tab == "diff" else inactive_cls
        )
        self.files_btn.classes(
            replace=active_cls if self.active_tab == "files" else inactive_cls
        )
        self.changes_btn.classes(
            replace=active_cls if self.active_tab == "changes" else inactive_cls
        )
        self.term_btn.classes(
            replace=active_cls if self.active_tab == "terminal" else inactive_cls
        )
        self.browser_btn.set_visibility(self.capabilities.browser)
        self.browser_btn.classes(
            replace=active_cls
            if self.active_tab == "browser" and self.capabilities.browser
            else inactive_cls
        )
        self.jobs_btn.classes(
            replace=active_cls if self.active_tab == "jobs" else inactive_cls
        )
        self.forge_btn.set_visibility(forge_enabled)
        self.forge_btn.classes(
            replace=active_cls
            if self.active_tab == "forge" and forge_enabled
            else inactive_cls
        )
        self.timeline_btn.set_visibility(self.capabilities.timeline)
        self.timeline_btn.classes(
            replace=active_cls
            if self.active_tab == "timeline" and self.capabilities.timeline
            else inactive_cls
        )
        self.inspector_btn.set_visibility(self.capabilities.inspector)
        self.inspector_btn.classes(
            replace=active_cls
            if self.active_tab == "inspector" and self.capabilities.inspector
            else inactive_cls
        )
        # classes(replace=...) above wipes the 'hidden' class behind
        # visibility (and no visibility-change event re-adds it when the
        # value is unchanged); restore it on capability-off tab buttons.
        for name in (
            "term_btn",
            "jobs_btn",
            "browser_btn",
            "forge_btn",
            "timeline_btn",
            "inspector_btn",
        ):
            btn = getattr(self, name, None)
            if btn is not None and not btn.visible:
                btn.classes(add="hidden")

    def show_diff(self, diff_item: MthDiffItem) -> None:
        """Display diff and switch to diff tab."""
        self.active_diff = diff_item
        self.diff_btn.set_text(Path(diff_item.file_path).name or "Diff")
        self.diff_view.update_diff(diff_item)
        self.set_tab("diff")

    def show_binary_preview(self, file_path: str, mime: str, data_url: str) -> None:
        """Show a bounded host-provided binary preview in the diff tab."""
        self.diff_view.set_binary_preview(file_path, mime, data_url)
        self.diff_btn.set_text(Path(file_path).name or "Preview")
        self.set_tab("diff")

    def show_file_text(self, file_path: str, text: str, *, eof: bool = True) -> None:
        """Show host-provided text in the preview pane (no local filesystem I/O)."""
        self.show_diff(
            MthDiffItem(
                file_path=file_path,
                new_content=text,
                diff_text=text,
            )
        )
        self.active_diff_eof = eof

    def show_file(self, file_path: str) -> None:
        """Ask the host for a file read; never touch the NiceGUI server filesystem."""
        if self.on_read_file is None:
            self.show_diff(
                MthDiffItem(
                    file_path=file_path,
                    diff_text="File preview requires a connected host",
                )
            )
            return
        self.on_read_file(file_path)

    def update_jobs(self, jobs: list[MthJobItem]) -> None:
        """Update the Jobs tab with current background jobs."""
        self.jobs_panel.set_jobs(jobs)

    def update_forge(self, state: dict[str, Any]) -> None:
        """Update the Forge & Worktrees tab with a host snapshot."""
        self.forge_panel.set_state(state)

    def update_timeline_tree(self, state: dict[str, Any]) -> None:
        """Update the Timeline task tree tab with a host snapshot."""
        self.timeline_tree_panel.set_state(state)

    def update_inspector(
        self,
        *,
        runtime_data: dict[str, Any] | None = None,
        session_data: dict[str, Any] | None = None,
    ) -> None:
        """Update the native Animas + Session Inspector tab."""
        self.runtime_inspector.set_snapshot(
            runtime_data=runtime_data, session_data=session_data
        )

    def _handle_file_select(self, file_path: str) -> None:
        self.show_file(file_path)
        if self.on_file_select:
            self.on_file_select(file_path)

    def _handle_close(self) -> None:
        if self.on_close:
            self.on_close()


def generate_unified_diff(file_path: str, old_text: str, new_text: str) -> MthDiffItem:
    """Helper to generate a unified diff and MthDiffItem from two text states."""
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)
    diff_lines = list(
        difflib.unified_diff(old_lines, new_lines, fromfile=file_path, tofile=file_path)
    )

    added = sum(
        1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")
    )
    removed = sum(
        1 for line in diff_lines if line.startswith("-") and not line.startswith("---")
    )
    diff_text = "".join(diff_lines)

    return MthDiffItem(
        file_path=file_path,
        old_content=old_text,
        new_content=new_text,
        diff_text=diff_text,
        added_lines=added,
        removed_lines=removed,
    )
