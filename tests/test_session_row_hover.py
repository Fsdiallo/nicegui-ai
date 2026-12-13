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

from nicegui import ui

from nicegui_ai.mth.session_drawer import MthSessionRow
from nicegui_ai.mth.state import MthSession
from nicegui_ai.mth.theme import MTH_THEME_CSS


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
    assert "display: flex" in touch_block
