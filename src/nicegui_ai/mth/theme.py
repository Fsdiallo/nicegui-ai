"""MTH visual styling tokens: Magitech (01 · Spark) palette + DSH rounded layout tokens."""

from __future__ import annotations

from nicegui import core, ui

from .brand import favicon_data_url

MTH_THEME_CSS = """
/* The app root is h-screen; NiceGUI's default .nicegui-content padding
   (14px top/bottom) would stack under it and clip the bottom strip
   (composer telemetry pills) past the viewport. MTH pages own their
   full-height layout, so zero the page padding. */
.nicegui-content {
  padding: 0 !important;
}
/* Quasar's `.flex` utility sets `flex-wrap: wrap`. The shell's center column
   carries both `flex` and `flex-col` and stacks full-height children
   (header, conversation, composer): letting it wrap pushes the composer
   into an off-screen column, leaving the middle pane blank when a popover
   grows the content. Neutralize column wrapping, as the Antigravity theme
   already does; rows that opt into `flex-wrap` are unaffected. */
.column, .flex-col {
  flex-wrap: nowrap !important;
}
:root {
  /* Magitech (01 · Spark) Dark Theme Defaults (Carbon Obsidian) */
  --mg-surface-canvas: #0D0C0F;
  --mg-surface-elevated: #151319;
  --mg-surface-recessed: #1B1821;
  --mg-surface-seam: #2A2633;
  --mg-border-interactive: #75707D;
  --mg-ink-primary: #F5F2EB;
  --mg-ink-secondary: #A19BA8;
  --mg-ink-muted: #8C8694;
  --mg-accent-primary: #E85D35;
  --mg-accent-hover: #F07854;
  --mg-accent-active: #F59275;
  --mg-ink-on-accent: #0D0C0F;
  --mg-accent-solar: #F7C844;
  --mg-accent-solar-text: #F7C844;
  --mg-status-pass-fg: #4AA896;
  --mg-status-warn-fg: #F7C844;
  --mg-status-danger-fg: #F06A6A;
  --mg-spark-ember: #E85D35;
  --mg-spark-solar: #F7C844;
  --mg-spark-eye: #0D0C0F;
  --q-primary: #E85D35 !important;

  /* DSH-equivalent structural aliases mapped to Magitech tokens */




  --mg-diff-added-bg: rgba(74, 168, 150, 0.16);
  --mg-diff-deleted-bg: rgba(240, 106, 106, 0.16);

  /* Unified DSH Radius Scale (retained for rounded DSH chrome parity) */
  --mg-radius-xs: 4px;
  --mg-radius-sm: 8px;
  --mg-radius-md: 12px;
  --mg-radius-lg: 16px;
  --mg-radius-xl: 20px;
  --mg-radius-panel: 28px;

  /* Elevation Shadows */
  --mg-elevation-soft: 0 0 0 1px var(--mg-surface-seam), 0 2px 8px rgba(0, 0, 0, 0.28);
  --mg-elevation-panel: 0 0 0 1px var(--mg-surface-seam), 0 8px 28px rgba(0, 0, 0, 0.42);
  --mg-elevation-prominent: 0 0 0 1px var(--mg-border-interactive), 0 18px 44px rgba(0, 0, 0, 0.56);

  /* Motion & Focus */
  --ds-ease-in-out: cubic-bezier(0.4, 0, 0.2, 1);
  --mg-focus-ring-width: 2px;

  /* Brand Typography */
  --mg-font-sans: "Söhne", "Switzer", "Adwaita Sans", "Nimbus Sans", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
  --mg-font-mono: "Berkeley Mono", "iA Writer Mono S", "Adwaita Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
  --mg-font-size-text: 14px;
  --mg-font-size-code: 12px;
  --mg-font-size-terminal: 13px;

  /* Backward-compatible --mth-* aliases */
}

/* Explicit Light Theme Override (Warm Alabaster Paper) */
/* Keyed off the html/body data attribute set by the first-paint script in
   setup_mth_theme — NOT Quasar's server-rendered default light body class,
   which would paint every page light until post-load JS ran. */
html[data-ds-dark-theme="false"],
body[data-ds-dark-theme="false"],
body[data-theme="light"] {
  --mg-surface-canvas: #F7F4EE;
  --mg-surface-elevated: #EFECE4;
  --mg-surface-recessed: #E7E3D9;
  --mg-surface-seam: #DDD8CC;
  --mg-border-interactive: #807A70;
  --mg-ink-primary: #131215;
  --mg-ink-secondary: #5B5650;
  --mg-ink-muted: #645E57;
  --mg-accent-primary: #B83718;
  --mg-accent-hover: #9C2D12;
  --mg-accent-active: #80230D;
  --mg-ink-on-accent: #F7F4EE;
  --mg-accent-solar: #F0A824;
  --mg-accent-solar-text: #966206;
  --mg-status-pass-fg: #1E6C5F;
  --mg-status-warn-fg: #8C5A08;
  --mg-status-danger-fg: #A62626;
  --mg-spark-ember: #B83718;
  --mg-spark-solar: #F0A824;
  --mg-spark-eye: #131215;
  --q-primary: #B83718 !important;

  --mg-diff-added-bg: rgba(30, 108, 95, 0.12);
  --mg-diff-deleted-bg: rgba(166, 38, 38, 0.12);

  --mg-elevation-soft: 0 0 0 1px var(--mg-surface-seam), 0 2px 8px rgba(19, 18, 21, 0.06);
  --mg-elevation-panel: 0 0 0 1px var(--mg-surface-seam), 0 8px 24px rgba(19, 18, 21, 0.10);
  --mg-elevation-prominent: 0 0 0 1px var(--mg-border-interactive), 0 16px 40px rgba(19, 18, 21, 0.16);
}

html, body {
  --q-primary: var(--mg-accent-primary) !important;
  background-color: var(--mg-surface-canvas) !important;
  color: var(--mg-ink-primary) !important;
  font-family: var(--mg-font-sans) !important;
  font-size: var(--mg-font-size-text);
  overflow: hidden;
  margin: 0;
  padding: 0;
}

.mth-font-mono {
  font-family: var(--mg-font-mono) !important;
  font-size: var(--mg-font-size-code);
  font-variant-numeric: tabular-nums;
}

.mth-terminal-font {
  font-family: var(--mg-font-mono) !important;
  font-size: var(--mg-font-size-terminal);
  font-variant-numeric: tabular-nums;
}

/* Semantic surface classes (work identically in Light & Dark) */
.mth-canvas,
.mth-surface-base {
  background-color: var(--mg-surface-canvas) !important;
  color: var(--mg-ink-primary) !important;
}

.mth-sidebar,
.mth-surface-sidebar {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border-color: var(--mg-surface-seam) !important;
}

.mth-elevated,
.mth-surface-card {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam);
  border-radius: var(--mg-radius-lg);
}

.mth-recessed {
  background-color: var(--mg-surface-recessed) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam);
}

.mth-bubble-user {
  background-color: var(--mg-surface-recessed) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam);
  border-radius: var(--mg-radius-lg);
}

.mth-composer-box,
.mth-surface-composer {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam);
  border-radius: var(--mg-radius-panel);
  box-shadow: var(--mg-elevation-panel);
}

.mth-btn-neutral {
  background-color: var(--mg-surface-recessed) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam) !important;
  border-radius: var(--mg-radius-md);
  transition: background-color 140ms var(--ds-ease-in-out), border-color 140ms var(--ds-ease-in-out);
}
.mth-btn-neutral:hover {
  background-color: var(--mg-surface-seam) !important;
  border-color: var(--mg-border-interactive) !important;
}

.mth-btn-accent,
.q-btn.mth-btn-accent,
.q-btn.bg-primary.mth-btn-accent {
  background-color: var(--mg-accent-primary) !important;
  color: var(--mg-ink-on-accent) !important;
  border: 1px solid transparent !important;
  border-radius: var(--mg-radius-md);
  font-weight: 600;
}
.mth-btn-accent *,
.mth-btn-accent .q-icon,
.mth-btn-accent span,
.q-btn.mth-btn-accent *,
.q-btn.mth-btn-accent .q-icon,
.q-btn.mth-btn-accent span {
  color: var(--mg-ink-on-accent) !important;
}
.mth-btn-accent:hover,
.q-btn.mth-btn-accent:hover {
  background-color: var(--mg-accent-hover) !important;
}

.mth-btn-spread .q-btn__content {
  width: 100% !important;
  justify-content: space-between !important;
}

body .q-btn.mth-btn-neutral,
body .q-btn.text-primary.mth-btn-neutral {
  --q-primary: var(--mg-ink-primary) !important;
  background-color: var(--mg-surface-recessed) !important;
  color: var(--mg-ink-primary) !important;
}

body .q-btn.text-primary.mth-ink-primary,
body .q-btn.mth-ink-primary { --q-primary: var(--mg-ink-primary) !important; color: var(--mg-ink-primary) !important; }
body .q-btn.text-primary.mth-ink-secondary,
body .q-btn.mth-ink-secondary { --q-primary: var(--mg-ink-secondary) !important; color: var(--mg-ink-secondary) !important; }
body .q-btn.text-primary.mth-ink-muted,
body .q-btn.mth-ink-muted { --q-primary: var(--mg-ink-muted) !important; color: var(--mg-ink-muted) !important; }
body .q-btn.text-primary.mth-ink-accent,
body .q-btn.mth-ink-accent { --q-primary: var(--mg-accent-primary) !important; color: var(--mg-accent-primary) !important; }
body .q-btn.text-primary.mth-ink-warn,
body .q-btn.mth-ink-warn { --q-primary: var(--mg-status-warn-fg) !important; color: var(--mg-status-warn-fg) !important; }
body .q-btn.text-primary.mth-ink-danger,
body .q-btn.mth-ink-danger { --q-primary: var(--mg-status-danger-fg) !important; color: var(--mg-status-danger-fg) !important; }
body .q-btn.text-primary.mth-tab-active,
body .q-btn.mth-tab-active { --q-primary: var(--mg-ink-primary) !important; color: var(--mg-ink-primary) !important; }
body .q-btn.text-primary.mth-tab-idle,
body .q-btn.mth-tab-idle { --q-primary: var(--mg-ink-secondary) !important; color: var(--mg-ink-secondary) !important; }

.mth-row-hover {
  transition: background-color 120ms var(--ds-ease-in-out);
}
.mth-row-hover:hover {
  background-color: var(--mg-surface-recessed) !important;
}

.mth-row-selected {
  background-color: var(--mg-surface-recessed) !important;
  border-color: var(--mg-border-interactive) !important;
}

/* Session-row actions (pin / menu): revealed on row hover or focus-within,
   and always visible on hover-less devices. Tailwind v4 wraps hover:
   variants in @media (hover: hover), which strands these actions entirely
   on touch/webview/headless contexts — hence theme-owned rules instead of
   group-hover utilities. The hidden state must be visibility, not
   display: the row menu is teleported to <body> by Quasar, so moving the
   pointer onto the popup drops the row's :hover (and focus lands in the
   teleported menu, outside .group). A display:none actions box then
   collapses the anchor button's rect to 0x0 and Quasar repositions the
   open menu off-viewport — the popup appears to vanish on mouse-move. */
.group .mth-session-actions { visibility: hidden; }
.group:hover .mth-session-actions,
.group:focus-within .mth-session-actions { visibility: visible; }
.group:hover .mth-session-ts,
.group:focus-within .mth-session-ts { display: none; }
@media (hover: none) {
  .group .mth-session-actions { visibility: visible; }
  .group .mth-session-ts { display: none; }
}
/* While a row menu is open, its popup lives outside .group (teleported to
   <body>), so moving the pointer onto the popup drops the row's :hover.
   Hiding the anchor button then breaks the open menu (Quasar repositions
   it off-viewport / makes it non-interactive mid-transfer), so keep the
   actions rendered for as long as any menu is open. */
body:has(.q-menu) .mth-session-actions { visibility: visible; }
body:has(.q-menu) .mth-session-ts { display: none; }

.mth-ink-primary { color: var(--mg-ink-primary) !important; }
.mth-ink-secondary { color: var(--mg-ink-secondary) !important; }
.mth-ink-muted { color: var(--mg-ink-muted) !important; }
.mth-ink-accent { color: var(--mg-accent-primary) !important; }
.mth-ink-solar { color: var(--mg-accent-solar-text) !important; }
.mth-ink-pass { color: var(--mg-status-pass-fg) !important; }
.mth-ink-warn { color: var(--mg-status-warn-fg) !important; }
.mth-ink-danger { color: var(--mg-status-danger-fg) !important; }
.mth-badge-pass { background-color: var(--mg-surface-recessed) !important; color: var(--mg-status-pass-fg) !important; border: 1px solid var(--mg-surface-seam); }
.mth-badge-warn { background-color: var(--mg-surface-recessed) !important; color: var(--mg-status-warn-fg) !important; border: 1px solid var(--mg-surface-seam); }
.mth-badge-danger { background-color: var(--mg-surface-recessed) !important; color: var(--mg-status-danger-fg) !important; border: 1px solid var(--mg-surface-seam); }
.mth-badge-accent { background-color: var(--mg-surface-recessed) !important; color: var(--mg-accent-primary) !important; border: 1px solid var(--mg-surface-seam); }
.mth-badge-neutral { background-color: var(--mg-surface-recessed) !important; color: var(--mg-ink-secondary) !important; border: 1px solid var(--mg-surface-seam); }
.mth-border-seam { border-color: var(--mg-surface-seam) !important; }
.mth-border-interactive { border-color: var(--mg-border-interactive) !important; }

.mth-tab-active {
  color: var(--mg-ink-primary) !important;
  border-bottom: 2px solid var(--mg-accent-primary) !important;
  font-weight: 600;
}
.mth-tab-idle {
  color: var(--mg-ink-secondary) !important;
  border-bottom: 2px solid transparent !important;
}
.mth-tab-idle:hover {
  color: var(--mg-ink-primary) !important;
}

.mth-menu-surface,
.q-menu {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam) !important;
  border-radius: var(--mg-radius-lg) !important;
  box-shadow: var(--mg-elevation-panel) !important;
}

.q-dialog .q-card {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam) !important;
  border-radius: var(--mg-radius-xl);
}
.q-field__native,
.q-field__input,
.q-textarea .q-field__native {
  color: var(--mg-ink-primary) !important;
}
.q-field__native::placeholder {
  color: var(--mg-ink-muted) !important;
  opacity: 1 !important;
}

/* NiceGUI boot/connection popup branded to the shell tokens */
.nicegui-error-popup {
  background-color: var(--mg-surface-elevated) !important;
  color: var(--mg-ink-primary) !important;
  border: 1px solid var(--mg-surface-seam) !important;
  border-radius: var(--mg-radius-lg) !important;
  box-shadow: var(--mg-elevation-panel) !important;
  font-family: var(--mg-font-sans) !important;
}

/* Markdown parity (GFM tables, code blocks, links) */
.mth-markdown {
  color: var(--mg-ink-primary);
  line-height: 1.65;
  overflow-wrap: anywhere;
}
.mth-markdown p { margin: 0 0 0.65em 0; }
.mth-markdown p:last-child { margin-bottom: 0; }
.mth-markdown a { color: var(--mg-accent-primary); text-decoration: underline; }
.mth-markdown code {
  font-family: var(--mg-font-mono);
  background: var(--mg-surface-recessed);
  border: 1px solid var(--mg-surface-seam);
  padding: 1px 5px;
  border-radius: var(--mg-radius-xs);
  font-size: 0.9em;
}
.mth-markdown pre {
  background: var(--mg-surface-recessed);
  border: 1px solid var(--mg-surface-seam);
  border-radius: var(--mg-radius-md);
  padding: 12px 14px;
  overflow-x: auto;
}
.mth-markdown pre code {
  background: transparent;
  border: none;
  padding: 0;
}
.mth-markdown table {
  border-collapse: collapse;
  width: 100%;
  margin: 0.75em 0;
  font-size: 13px;
}
.mth-markdown th,
.mth-markdown td {
  border: 1px solid var(--mg-surface-seam);
  padding: 6px 10px;
  text-align: left;
}
.mth-markdown th {
  background: var(--mg-surface-recessed);
  font-weight: 600;
}

/* Custom 5px Thin Scrollbars */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--mg-surface-seam); border-radius: 999px; }
::-webkit-scrollbar-thumb:hover { background: var(--mg-border-interactive); }

/* Keyboard Focus Ring */
:focus-visible {
  outline: var(--mg-focus-ring-width) solid var(--mg-accent-primary);
  outline-offset: 2px;
}

/* Quasar resets */
.q-btn { text-transform: none !important; letter-spacing: normal !important; }
.q-focus-helper { display: none !important; }

/* Light-mode safety fallback for any legacy dark utility classes */
body[data-ds-dark-theme="false"] .text-white,
body[data-ds-dark-theme="false"] .text-slate-100,
body[data-ds-dark-theme="false"] .text-slate-200 {
  color: var(--mg-ink-primary) !important;
}
body[data-ds-dark-theme="false"] .text-slate-300,
body[data-ds-dark-theme="false"] .text-slate-400 {
  color: var(--mg-ink-secondary) !important;
}
body[data-ds-dark-theme="false"] .text-slate-500 {
  color: var(--mg-ink-muted) !important;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}
"""


def apply_theme_mode(mode: str = "dark") -> None:
    """Apply 'dark', 'light', or 'system' theme mode to the active page."""
    normalized = mode if mode in ("dark", "light", "system") else "dark"
    try:
        if getattr(core, "loop", None) is not None:
            if normalized == "system":
                ui.run_javascript(
                    "const isDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;"
                    "if (window.Quasar && window.Quasar.Dark) window.Quasar.Dark.set(isDark);"
                    "document.documentElement.setAttribute('data-ds-dark-theme', isDark ? 'true' : 'false');"
                    "document.body && document.body.setAttribute('data-ds-dark-theme', isDark ? 'true' : 'false');"
                    "document.body && document.body.classList.toggle('body--dark', isDark);"
                    "document.body && document.body.classList.toggle('body--light', !isDark);"
                )
            else:
                is_dark = "true" if normalized == "dark" else "false"
                ui.run_javascript(
                    f"if (window.Quasar && window.Quasar.Dark) window.Quasar.Dark.set({is_dark});"
                    f"document.documentElement.setAttribute('data-ds-dark-theme', '{is_dark}');"
                    f"document.body && document.body.setAttribute('data-ds-dark-theme', '{is_dark}');"
                    f"document.body && document.body.classList.toggle('body--dark', {is_dark});"
                    f"document.body && document.body.classList.toggle('body--light', !{is_dark});"
                )
    except Exception:
        pass


def apply_font_sizes(
    text_px: int = 14,
    code_px: int = 12,
    terminal_px: int = 13,
) -> None:
    """Update dynamic font size CSS custom properties on the document root."""
    t_px = max(10, min(22, int(text_px)))
    c_px = max(10, min(16, int(code_px)))
    term_px = max(10, min(20, int(terminal_px)))
    try:
        if getattr(core, "loop", None) is not None:
            ui.run_javascript(
                "const r = document.documentElement;"
                f"r.style.setProperty('--mg-font-size-text', '{t_px}px');"
                f"r.style.setProperty('--mg-font-size-code', '{c_px}px');"
                f"r.style.setProperty('--mg-font-size-terminal', '{term_px}px');"
            )
    except Exception:
        pass


def _first_paint_theme_script(mode: str) -> str:
    """Blocking inline <head> script applying the theme mode before first paint.

    ``apply_theme_mode`` delivers JS over the NiceGUI websocket after load;
    until it lands, Quasar's server-rendered ``body--light`` default painted
    pages in the light palette (the heavy root shell stayed light while the
    lighter /plugins page flipped dark). This script runs synchronously in
    <head>: it stamps the mode on <html> (which exists already, so the CSS
    variables are correct for the very first paint) and mirrors it onto
    <body> via DOMContentLoaded. Unknown modes fall back to dark, matching
    ``apply_theme_mode``.
    """
    if mode == "system":
        expr = (
            "window.matchMedia && "
            "window.matchMedia('(prefers-color-scheme: dark)').matches"
        )
    elif mode == "light":
        expr = "false"
    else:
        expr = "true"
    return (
        "<script>"
        f"(function(){{var d={expr};"
        "var h=document.documentElement;"
        "h.setAttribute('data-ds-dark-theme', d?'true':'false');"
        "function applyBody(b){if(!b)return;"
        "b.setAttribute('data-ds-dark-theme', d?'true':'false');"
        "b.classList.toggle('body--dark', d);"
        "b.classList.toggle('body--light', !d);}"
        "applyBody(document.body);"
        "if(!document.body){document.addEventListener('DOMContentLoaded',"
        "function(){applyBody(document.body);});}"
        "})();"
        "</script>"
    )


def setup_mth_theme(mode: str = "dark") -> None:
    """Inject Magitech (01 · Spark) + DSH-parity CSS, favicon, and active theme mode."""
    apply_theme_mode(mode)
    ui.add_head_html(
        f'<link rel="icon" type="image/svg+xml" href="{favicon_data_url()}" />'
        + _first_paint_theme_script(mode)
        + f"<style>{MTH_THEME_CSS}</style>"
    )
