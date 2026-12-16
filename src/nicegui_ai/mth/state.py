"""Reactive application state models for Magitech Harness (MTH)."""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any


class ToolExecutionStatus(StrEnum):
    """Lifecycle states of an agent tool call."""

    PENDING = "pending"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class MthSessionStats:
    """Session-level activity and token metrics matching the reference stats model."""

    turns: int = 0
    steps: int = 0
    llm_ms: float = 0.0
    tool_ms: float = 0.0
    ttft_ms: float = 0.0
    ttft_steps: int = 0
    decode_ms: float = 0.0
    decode_tokens: int = 0
    uncached_input_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0

    def tokens_per_second(self) -> float:
        """Calculate token decoding speed in tokens/second."""
        if self.decode_ms <= 0:
            return 0.0
        return self.decode_tokens / (self.decode_ms / 1000.0)

    def billed_input_tokens(self) -> int:
        """Sum total billed input tokens across uncached and cached buckets."""
        return (
            self.uncached_input_tokens
            + self.cache_read_tokens
            + self.cache_write_tokens
        )

    def total_tokens(self) -> int:
        """Sum all input and output tokens across the session."""
        return self.billed_input_tokens() + self.output_tokens

    def cache_hit_percent(self) -> float | None:
        """Calculate cache-hit ratio percentage over billed input tokens."""
        denom = self.billed_input_tokens()
        if denom <= 0:
            return None
        return round((self.cache_read_tokens / denom) * 100.0, 1)


@dataclass
class MthDiffItem:
    """Document and unified diff inspection item."""

    file_path: str
    old_content: str | None = None
    new_content: str | None = None
    diff_text: str = ""
    added_lines: int = 0
    removed_lines: int = 0


@dataclass
class MthToolCallItem:
    """Structured representation of an invoked tool call."""

    call_id: str
    name: str
    args: dict[str, Any] = field(default_factory=dict)
    status: ToolExecutionStatus = ToolExecutionStatus.PENDING
    result: str | None = None
    error: str | None = None
    approval_required: bool = False
    approved: bool | None = None


@dataclass
class MthDeliverableItem:
    """Changed file or explicit deliverable card attached to a turn."""

    file_path: str
    description: str = ""
    added_lines: int = 0
    removed_lines: int = 0
    diff_text: str = ""
    # Coordinates of the durable deliverables/presented event; the host uses
    # sessionId + seq + index to resolve and open the declared file.
    session_id: str = ""
    seq: int = 0
    index: int = 0


@dataclass
class MthTodoItem:
    """Task item displayed in the composer Todo Dock."""

    id: str
    content: str
    status: str = "pending"  # pending, in_progress, completed
    priority: str = "medium"


@dataclass
class MthGoalState:
    """Active autonomous goal displayed in the composer Goal Bar."""

    objective: str = ""
    active: bool = False
    paused: bool = False
    round_count: int = 0


@dataclass
class MthQueuedMessage:
    """Message queued or steered while the agent is busy."""

    id: str
    text: str
    mode: str = "queue"  # queue, steer


@dataclass
class MthJobItem:
    """Background job row displayed in the Session Panel and Inspector."""

    job_id: str
    command: str
    status: str = "running"  # running, completed, failed, killed
    elapsed_s: float = 0.0
    output: str = ""


@dataclass
class MthSubagentItem:
    """Child subagent entry displayed in the Session Panel."""

    session_id: str
    title: str
    status: str = "running"  # running, completed, failed
    tokens: int = 0
    duration_s: float = 0.0


@dataclass
class MthSharedTaskItem:
    """Shared agent-team task entry displayed in the Session Panel."""

    task_id: str
    title: str
    status: str = "pending"  # in_progress, pending, completed
    owner: str = ""
    description: str = ""
    blocked: bool = False


@dataclass
class MthRecommendationItem:
    """Host-derived UI suggestion shown in the Session Panel."""

    id: str
    title: str
    reason: str
    action: str


@dataclass
class MthTrajectoryEntry:
    """Single event entry in the Trajectory ledger view."""

    seq: int
    kind: str
    title: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass
class MthTurnItem:
    """Discrete conversation turn consisting of user directive and agent execution."""

    turn_id: str
    user_text: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    status: str = "idle"  # idle, executing, completed, aborted, failed
    reasoning: list[str] = field(default_factory=list)
    reasoning_duration_ms: float = 0.0
    is_deliberating: bool = False
    assistant_text: str = ""
    tool_calls: list[MthToolCallItem] = field(default_factory=list)
    deliverables: list[MthDeliverableItem] = field(default_factory=list)
    tokens_used: int = 0
    uncached_input_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    output_tokens: int = 0
    model_name: str = ""
    is_compacted: bool = False
    compaction_summary: str | None = None
    compaction_folded_count: int = 0
    feedback: str | None = None  # "like", "dislike", None
    action_cards: list[dict[str, Any]] = field(default_factory=list)


def iso_from_epoch(value: Any) -> str | None:
    """ISO-8601 UTC string for an epoch-seconds timestamp, else None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(float(value), UTC).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def format_clock_time(iso_str: str) -> str:
    """Format an ISO timestamp into a user-friendly clock time (e.g. '10:45 PM')."""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone().strftime("%-I:%M %p")
    except Exception:
        return ""


def format_tokens(value: int) -> str:
    """Format token counts using compact notation (e.g. 500, 1.2K, 45K, 1.5M)."""
    if value < 1000:
        return str(value)
    if value < 1_000_000:
        k = value / 1000.0
        return f"{k:.0f}K" if k >= 100 else f"{k:.1f}K"
    m = value / 1_000_000.0
    return f"{m:.0f}M" if m >= 100 else f"{m:.1f}M"


@dataclass
class MthAttachment:
    """Attachment file or image item for the prompt composer."""

    id: str
    name: str
    size_bytes: int = 0
    media_type: str = "text/plain"
    is_image: bool = False
    data_url: str | None = None
    data_b64: str = ""
    upload_status: str = "ready"  # ready, uploading, error


@dataclass
class MthCommandItem:
    """Command specification for the composer fastpicker and slash command registry."""

    token: str
    name: str
    description: str
    category: str = "General"
    badge: str | None = None


@dataclass
class MthContextOccupancy:
    """Token pressure and breakdown of the current model context window."""

    used_tokens: int = 0
    context_window: int = 0
    system_tokens: int = 0
    tools_tokens: int = 0
    message_tokens: int = 0

    def percent(self) -> float:
        """Calculate occupancy percentage bounded between 0 and 100."""
        if self.context_window <= 0:
            return 0.0
        return min(100.0, round((self.used_tokens / self.context_window) * 100.0, 1))


def workspace_display_name(root: str) -> str:
    """Short display name for a workspace root (DSH hero pill parity).

    Path-like roots show their final component; ``.``/empty resolve to the
    current directory name; plain labels (``default``) pass through.
    """
    raw = (root or "").strip()
    if raw in ("", ".", "./"):
        return Path(raw or ".").resolve().name or raw or "."
    if "/" in raw or "\\" in raw:
        return Path(raw).name or raw
    return raw


def format_relative_time(iso_str: str) -> str:
    """Format an ISO timestamp into compact relative time ('just now', '5m', '2h', '1d', etc.)."""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        diff = (datetime.now(UTC) - dt).total_seconds()
        if diff < 60:
            return "just now"
        if diff < 3600:
            return f"{int(diff // 60)}m"
        if diff < 86400:
            return f"{int(diff // 3600)}h"
        if diff < 604800:
            return f"{int(diff // 86400)}d"
        return dt.strftime("%b %d")
    except Exception:
        return "recently"


@dataclass
class MthSession:
    """Append-only persistent record of interaction events."""

    id: str
    title: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    tokens_used: int = 0
    workspace: str = "default"
    pinned: bool = False
    archived: bool = False
    unread: bool = False
    pending_interaction: str | None = None  # "Approval", "Plan review", "Answer"
    status: str = "idle"  # idle, running, failed
    draft: bool = (
        False  # blank/new session never prompted (DSH blank row: no timestamp)
    )
    turns: list[MthTurnItem] = field(default_factory=list)
    trajectory: list[MthTrajectoryEntry] = field(default_factory=list)


@dataclass
class MthModelOption:
    """One adapter-discovered model entry (dsh ``LlmModelInfo`` parity).

    Mirrors the host's model catalog shape: routing keys on the provider
    route, ``id`` is the wire model slug, ``name`` is the selector label and
    ``badge`` is optional display-only emphasis (dsh ``LlmModelBadge``).
    ``reasoning_efforts`` holds the wire effort ids the model declares
    (empty = declares none, e.g. router models — send no effort) and
    ``free`` marks no-cost tier models for the Free badge.
    """

    provider: str
    id: str
    name: str = ""
    description: str = ""
    badge: str = ""
    provider_name: str = ""
    reasoning_efforts: tuple[str, ...] = ()
    free: bool = False

    def label(self) -> str:
        """Selector label: display name when known, wire id otherwise."""
        return self.name or self.id

    def effective_effort(self, effort: str) -> str:
        """Effort to send for this model: the declared effort, else ``""``.

        ``""`` means no explicit effort (the host applies its own default);
        every effort this model does not declare — including any effort for
        a model that declares none — collapses to it.
        """
        return effort if effort in self.reasoning_efforts else ""


@dataclass
class MthCapabilities:
    """Live host capability flags gating optional UI chrome (DSH parity)."""

    liveshare: bool = False
    automations: bool = False
    browser: bool = False
    subagents: bool = False
    agent_team: bool = False
    trajectory: bool = False
    jobs: bool = False
    terminal: bool = False
    plugins: bool = False
    action_cards: bool = False
    worktrees: bool = False
    github_forge: bool = False
    voice_stt: bool = False
    voice_tts: bool = False
    timeline: bool = False
    inspector: bool = False


class MthAppState:
    """Centralized reactive state manager for the MTH application shell."""

    def __init__(
        self,
        sessions: list[MthSession] | None = None,
        workspace_root: str = ".",
        current_model: str = "",
        available_models: list[MthModelOption] | None = None,
        permission_preset: str = "workspace-write",
    ) -> None:
        self.sessions: list[MthSession] = sessions or []
        self.active_session_id: str | None = (
            self.sessions[0].id if self.sessions else None
        )
        self.is_running: bool = False
        self.metrics = MthSessionStats()
        self.sidebar_collapsed: bool = False
        self.inspector_open: bool = False
        self.inspector_active_tab: str = "diff"
        self.session_panel_open: bool = False
        self.active_diff: MthDiffItem | None = None
        self.workspace_root = workspace_root
        self.capabilities = MthCapabilities()

        # DSH-parity appearance, typography, and UX preferences
        self.theme_mode: str = "dark"  # dark, light, system
        self.text_font_size: int = 14
        self.code_font_size: int = 12
        self.terminal_font_size: int = 13
        self.work_details_mode: str = "standard"  # compact, standard, detailed, verbose
        self.busy_send_mode: str = "queue"  # queue, steer
        self.performance_mode: str = "detailed"  # detailed, compact
        self.coding_tools: bool = True
        self.active_view: str = "chat"  # chat, trajectory

        # Composer & execution mode states
        self.current_model = current_model
        self.available_models: list[MthModelOption] = list(available_models or [])
        self.reasoning_effort: str = "medium"
        selected = self._catalog_option(self.current_model)
        if selected is not None:
            self.reasoning_effort = selected.effective_effort(self.reasoning_effort)
        self.permission_preset: str = permission_preset
        self.agent_preset: str = ""
        self.plan_mode: bool = False
        self.attachments: list[MthAttachment] = []
        self.context_occupancy = MthContextOccupancy()

        # Composer docks & Session Panel data
        self.todos: list[MthTodoItem] = []
        self.goal = MthGoalState()
        self.queued_messages: list[MthQueuedMessage] = []
        self.jobs: list[MthJobItem] = []
        self.subagents: list[MthSubagentItem] = []
        self.shared_tasks: list[MthSharedTaskItem] = []
        self.recommendations: list[MthRecommendationItem] = []
        self.automation_tasks: list[dict[str, Any]] = []
        self.live_shares: list[dict[str, Any]] = []

    def _catalog_option(self, model_id: str) -> MthModelOption | None:
        """Catalog entry for ``model_id``, or None when the host has not named it."""
        for opt in self.available_models:
            if opt.id == model_id:
                return opt
        return None

    def set_model(self, model: str) -> None:
        """Set the active model, dropping any effort it does not declare."""
        self.current_model = model
        selected = self._catalog_option(model)
        if selected is not None:
            self.reasoning_effort = selected.effective_effort(self.reasoning_effort)

    def set_reasoning_effort(self, effort: str) -> None:
        """Set reasoning effort, clamped to what the active model declares.

        A model absent from the catalog imposes no clamp (legacy hosts that
        track the model by string alone).
        """
        selected = self._catalog_option(self.current_model)
        self.reasoning_effort = (
            selected.effective_effort(effort) if selected is not None else effort
        )

    def set_permission_preset(self, preset: str) -> None:
        """Set execution authorization preset."""
        self.permission_preset = preset

    def toggle_plan_mode(self) -> bool:
        """Toggle planning mode active status."""
        self.plan_mode = not self.plan_mode
        return self.plan_mode

    def add_attachment(self, attachment: MthAttachment) -> None:
        """Add an attachment item."""
        self.attachments.append(attachment)

    def remove_attachment(self, attachment_id: str) -> bool:
        """Remove an attachment item by id."""
        for att in self.attachments:
            if att.id == attachment_id:
                self.attachments.remove(att)
                return True
        return False

    def clear_attachments(self) -> None:
        """Clear all active composer attachments."""
        self.attachments.clear()

    def toggle_sidebar(self) -> bool:
        """Toggle left sidebar between collapsed rail and expanded drawer."""
        self.sidebar_collapsed = not self.sidebar_collapsed
        return self.sidebar_collapsed

    def toggle_inspector(self) -> bool:
        """Toggle right inspector panel open/close."""
        self.inspector_open = not self.inspector_open
        return self.inspector_open

    def toggle_session_panel(self) -> bool:
        """Toggle right-gutter session panel open/close."""
        self.session_panel_open = not self.session_panel_open
        return self.session_panel_open

    def set_active_diff(self, diff: MthDiffItem) -> None:
        """Set the active diff item and open inspector on the diff tab."""
        self.active_diff = diff
        self.inspector_active_tab = "diff"
        self.inspector_open = True

    def create_session(
        self,
        title: str = "New Session",
        workspace: str = "default",
        session_id: str | None = None,
    ) -> MthSession:
        """Create and activate a new session."""
        session = MthSession(
            id=session_id or str(uuid.uuid4())[:8],
            title=title,
            workspace=workspace,
            draft=True,
        )
        self.sessions.insert(0, session)
        self.active_session_id = session.id
        return session

    def get_session(self, session_id: str) -> MthSession | None:
        """Retrieve a session by its id."""
        for s in self.sessions:
            if s.id == session_id:
                return s
        return None

    def pin_session(self, session_id: str) -> bool:
        """Toggle the pinned state of a session."""
        sess = self.get_session(session_id)
        if sess:
            sess.pinned = not sess.pinned
            sess.updated_at = datetime.now(UTC).isoformat()
            return sess.pinned
        return False

    def rename_session(self, session_id: str, new_title: str) -> None:
        """Rename a session."""
        sess = self.get_session(session_id)
        if sess and new_title.strip():
            sess.title = new_title.strip()
            sess.updated_at = datetime.now(UTC).isoformat()

    def toggle_unread(self, session_id: str) -> bool:
        """Toggle the unread state of a session."""
        sess = self.get_session(session_id)
        if sess:
            sess.unread = not sess.unread
            return sess.unread
        return False

    def fork_session(self, session_id: str) -> MthSession | None:
        """Fork a session by duplicating its historical turns into a new active branch."""
        parent = self.get_session(session_id)
        if not parent:
            return None
        forked = MthSession(
            id=str(uuid.uuid4())[:8],
            title=f"Fork of {parent.title}",
            workspace=parent.workspace,
            tokens_used=parent.tokens_used,
            turns=list(parent.turns),
            trajectory=list(parent.trajectory),
        )
        self.sessions.insert(0, forked)
        self.active_session_id = forked.id
        return forked

    def archive_session(self, session_id: str) -> bool:
        """Toggle the archived status of a session."""
        sess = self.get_session(session_id)
        if sess:
            sess.archived = not sess.archived
            sess.updated_at = datetime.now(UTC).isoformat()
            return sess.archived
        return False

    def delete_session(self, session_id: str) -> bool:
        """Remove a session from history and select an adjacent active session."""
        target = self.get_session(session_id)
        if not target:
            return False
        self.sessions.remove(target)
        if self.active_session_id == session_id:
            self.active_session_id = self.sessions[0].id if self.sessions else None
        return True

    def get_workspaces(self) -> list[str]:
        """Return list of distinct workspace names."""
        seen: set[str] = set()
        workspaces: list[str] = []
        for s in self.sessions:
            if s.workspace not in seen:
                seen.add(s.workspace)
                workspaces.append(s.workspace)
        return workspaces or ["default"]

    def get_active_session(self) -> MthSession | None:
        """Retrieve the currently active session object."""
        if not self.active_session_id:
            return None
        for s in self.sessions:
            if s.id == self.active_session_id:
                return s
        return None

    def add_turn(self, user_text: str, created_at: str | None = None) -> MthTurnItem:
        """Add a new turn to the active session."""
        session = self.get_active_session()
        if not session:
            session = self.create_session()

        turn = MthTurnItem(
            turn_id=str(uuid.uuid4())[:8],
            user_text=user_text,
        )
        if created_at:
            turn.created_at = created_at
        session.turns.append(turn)
        session.draft = False
        session.updated_at = datetime.now(UTC).isoformat()
        return turn

    def get_active_turn(self) -> MthTurnItem | None:
        """Retrieve the latest turn in the active session."""
        session = self.get_active_session()
        if not session or not session.turns:
            return None
        return session.turns[-1]

    def add_tool_call(
        self,
        turn_id: str,
        call_id: str,
        name: str,
        args: dict[str, Any],
        approval_required: bool = False,
    ) -> MthToolCallItem:
        """Attach a tool call to a specific turn."""
        tool = MthToolCallItem(
            call_id=call_id,
            name=name,
            args=args,
            status=(
                ToolExecutionStatus.AWAITING_APPROVAL
                if approval_required
                else ToolExecutionStatus.PENDING
            ),
            approval_required=approval_required,
        )
        session = self.get_active_session()
        if session:
            for turn in session.turns:
                if turn.turn_id == turn_id:
                    turn.tool_calls.append(tool)
                    break
        return tool

    def resolve_tool_call(
        self,
        call_id: str,
        result: str,
        status: ToolExecutionStatus = ToolExecutionStatus.COMPLETED,
    ) -> None:
        """Resolve a tool call with its execution output."""
        session = self.get_active_session()
        if not session:
            return
        for turn in session.turns:
            for tool in turn.tool_calls:
                if tool.call_id == call_id:
                    tool.status = status
                    if status == ToolExecutionStatus.COMPLETED:
                        tool.result = result
                    else:
                        tool.error = result
                    return
