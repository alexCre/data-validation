"""Shared look-and-feel for the Streamlit app: one global stylesheet plus a
few small presentation helpers (page header, KPI cards, status pills,
section titles, empty states). Presentation only - no validation logic.

Design tokens are CSS variables on .stApp so every page/component pulls from
one place. Each token is light-dark(<light>, <dark>): Streamlit sets
color-scheme on .stApp from the live theme (menu > System / Light / Dark), so
the whole stylesheet follows a theme switch instantly, without a rerun."""

from __future__ import annotations

import html
import re

import streamlit as st

_card_counter = {"n": 0}

BRAND = "#2a78d6"
GOOD = "#0ca30c"
WARN = "#fab219"
BAD = "#d03b3b"

# Design tokens. Streamlit sets `color-scheme: light|dark` on .stApp from the
# LIVE theme (Settings > System/Light/Dark, incl. a mid-session switch), so
# light-dark(<light>, <dark>) re-resolves instantly with no Python rerun.
_TOKENS = """
  --bg: light-dark(#f5f7fa, #0d1117);  --card: light-dark(#ffffff, #161b22);
  --sidebar: light-dark(#ffffff, #10151c);  --input: light-dark(#ffffff, #0d1117);
  --border: light-dark(#e4e8ee, #2a3240);  --border-strong: light-dark(#cbd5e1, #3a4558);
  --hover: light-dark(#f1f5f9, #1c232d);  --chip-bg: light-dark(#eef1f5, #1c232d);
  --ink: light-dark(#0f172a, #e6edf3);  --ink-2: light-dark(#334155, #c9d1d9);  --muted: light-dark(#64748b, #8b98a9);
  --brand: light-dark(#2a78d6, #4493f0);  --brand-soft: light-dark(#eaf2fc, #16273d);  --brand-border: light-dark(#cfe1f7, #23406b);
  --good: light-dark(#0ca30c, #3fb950);  --good-soft: light-dark(#e7f6e7, #12261a);
  --good-ink: light-dark(#0a7a0a, #56d364);  --good-border: light-dark(#cdebcd, #1f4a2c);
  --warn: light-dark(#b97a00, #e3a82b);  --warn-soft: light-dark(#fff4d6, #2d2410);  --warn-border: light-dark(#f5e0a3, #5a4616);
  --bad: light-dark(#d03b3b, #f06a6a);   --bad-soft: light-dark(#fbeaea, #2d1517);   --bad-border: light-dark(#f2c9c9, #5c2528);
  --shadow-a: light-dark(rgba(15,23,42,.04), rgba(0,0,0,.4));  --shadow-b: light-dark(rgba(15,23,42,.05), rgba(0,0,0,.35));
  --shadow: 0 1px 2px var(--shadow-a), 0 4px 14px var(--shadow-b);
"""

_GLOBAL_CSS = """
<style>
.stApp {
  /*TOKENS*/
  --radius: 14px;
}

/* ---- Icon font safety (Streamlit chrome icons) ---- */
[data-testid="stIconMaterial"], [data-testid$="Icon"], [data-testid*="Icon"],
.material-symbols-rounded, .material-icons {
  font-family: 'Material Symbols Rounded' !important;
}

/* ---- Canvas ---- */
.stApp { background: var(--bg); }
[data-testid="stHeader"] { background: transparent; }
/* the main menu stays: it holds Settings > Theme (system / light / dark) */
[data-testid="stDeployButton"], [data-testid="stAppDeployButton"], .stAppDeployButton, footer { display: none !important; }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1280px; }
[data-testid="stVerticalBlock"] { gap: 0.9rem; }
hr { margin: 1rem 0; border-color: var(--border); }

/* ---- Typography ---- */
.kpi .k-value, [data-testid="stMetricValue"], [data-testid="stDataFrame"] {
  font-variant-numeric: tabular-nums;
}
.pg-title, .sec-title, .login-title { text-wrap: balance; }
code, [data-testid="stCaptionContainer"] code, .stMarkdown code {
  font-size: .82em; padding: .1em .4em; border-radius: 6px; font-weight: 500;
}
h1, h2, h3, h4 { color: var(--ink); letter-spacing: -0.01em; }
h2, h3 { margin-top: .4rem; }
[data-testid="stCaptionContainer"], .stCaption { color: var(--muted); }

/* ---- Sidebar ---- */
[data-testid="stSidebar"] {
  background: var(--sidebar);
  border-right: 1px solid var(--border);
}
[data-testid="stSidebarNav"] a, [data-testid="stSidebarNavLink"] {
  border-radius: 10px; margin: 2px 6px; padding: .45rem .7rem; font-weight: 500;
}
[data-testid="stSidebarNavLink"][aria-current="page"] {
  background: var(--brand-soft); color: var(--brand); font-weight: 600;
}
[data-testid="stSidebarNavLink"]:hover { background: var(--hover); }
[data-testid="stSidebarNav"] span[data-testid="stHeaderGroupTitle"],
[data-testid="stSidebarNavSeparator"] { color: var(--muted); }

/* ---- Cards: bordered containers ---- */
/* st.container(border=True) is tagged via border rule below; the helper
   card() in ui.py gives a keyed container so we can target it safely. */
[class*="st-key-card"] {
  background: var(--card); border: 1px solid var(--border) !important;
  border-radius: var(--radius) !important; box-shadow: var(--shadow); padding: 1.15rem 1.5rem;
}

/* metrics nested inside a card go flat (no double borders) */
[class*="st-key-card"] [data-testid="stMetric"] { border: 0; box-shadow: none; padding: .2rem 0; background: transparent; }
/* no frame-in-frame: expanders inside a card become a plain divider row */
[class*="st-key-card"] [data-testid="stExpander"] {
  background: transparent; border: 0 !important; border-top: 1px solid var(--border) !important;
  border-radius: 0; margin-top: .3rem;
}
[class*="st-key-card"] [data-testid="stExpander"] details { border: 0 !important; background: transparent; box-shadow: none; }

/* ---- Native metrics -> card look ---- */
[data-testid="stMetric"] {
  background: var(--card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: .9rem 1.1rem; box-shadow: var(--shadow);
}
[data-testid="stMetricLabel"] p { color: var(--muted); font-weight: 500; font-size: .8rem; }
[data-testid="stMetricValue"] { color: var(--ink); }

/* ---- Buttons ---- */
.stButton > button, .stDownloadButton > button {
  border-radius: 10px; font-weight: 600; border: 1px solid var(--border);
  padding: .5rem 1rem; transition: box-shadow .15s, transform .05s, background .15s;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--brand); color: var(--brand); box-shadow: 0 2px 8px rgba(42,120,214,.15);
}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background: linear-gradient(180deg, #3585e6, #2a78d6); color: #fff; border: 0;
  box-shadow: 0 2px 6px rgba(42,120,214,.35);
}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
  color: #fff; box-shadow: 0 4px 12px rgba(42,120,214,.45);
}

/* ---- Inputs ---- */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {
  border-radius: 10px !important; background: var(--input);
}

/* ---- Tables ---- */
[data-testid="stDataFrame"] {
  border: 1px solid var(--border); border-radius: var(--radius);
  overflow: hidden; box-shadow: var(--shadow);
}

/* ---- Expanders ---- */
[data-testid="stExpander"] {
  background: var(--card); border: 1px solid var(--border) !important;
  border-radius: 12px; box-shadow: none;
}
[data-testid="stExpander"] summary { font-weight: 600; }

/* ---- Alerts ---- */
[data-testid="stAlert"] { border-radius: 12px; border: 1px solid var(--border); }

/* ---- Charts sit on a card ---- */
[data-testid="stArrowVegaLiteChart"], [data-testid="stVegaLiteChart"] {
  background: transparent;
}

/* ================= Custom components ================= */
.pg-head { margin: 0 0 1.1rem 0; }
.pg-eyebrow {
  font-size: .72rem; font-weight: 700; letter-spacing: .09em; text-transform: uppercase;
  color: var(--brand); margin-bottom: .25rem;
}
.pg-title { font-size: 1.85rem; font-weight: 700; color: var(--ink); line-height: 1.15; margin: 0; }
.pg-sub { color: var(--muted); font-size: .95rem; margin-top: .35rem; max-width: 95ch; text-wrap: pretty; }
.pg-chips { margin-top: .6rem; display: flex; gap: .4rem; flex-wrap: wrap; }

.sec-title { font-size: 1.05rem; font-weight: 650; color: var(--ink); margin: .6rem 0 0 0; }
.sec-cap { color: var(--muted); font-size: .85rem; margin: .1rem 0 .4rem 0; }

.chip {
  display: inline-flex; align-items: center; gap: .35rem; font-size: .75rem; font-weight: 600;
  padding: .2rem .6rem; border-radius: 999px; background: var(--chip-bg); color: var(--ink-2);
  border: 1px solid var(--border);
}
.chip.good { background: var(--good-soft); color: var(--good-ink); border-color: var(--good-border); }
.chip.warn { background: var(--warn-soft); color: var(--warn); border-color: var(--warn-border); }
.chip.bad  { background: var(--bad-soft);  color: var(--bad);  border-color: var(--bad-border); }
.chip.brand{ background: var(--brand-soft); color: var(--brand); border-color: var(--brand-border); }
.chip .dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; }

.kpi-grid { margin-bottom: .9rem; display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: .9rem; }
@media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, minmax(0,1fr)); } }
.kpi {
  background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
  padding: 1.1rem 1.4rem; box-shadow: var(--shadow);
}
.kpi .k-label::before {
  content: ""; display: inline-block; width: 8px; height: 8px; border-radius: 50%;
  background: var(--accent, var(--brand)); margin-right: .55rem; vertical-align: 1px;
}
.kpi .k-label { color: var(--muted); font-size: .78rem; font-weight: 600; letter-spacing: .02em; text-transform: uppercase; }
.kpi .k-value { color: var(--ink); font-size: 1.9rem; font-weight: 700; line-height: 1.2; margin-top: .2rem; }
.kpi .k-sub { margin-top: .15rem; font-size: .82rem; font-weight: 600; color: var(--accent, var(--muted)); }

.src { display: flex; flex-direction: column; margin: .1rem 0 .55rem 0; min-width: 0; }
.src-l { font-size: .78rem; font-weight: 600; color: var(--muted); }
.src-f { font-size: .68rem; line-height: 1.35; color: var(--ink-2); white-space: normal; overflow-wrap: anywhere;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }

.empty {
  background: var(--card); border: 1px dashed var(--border-strong); border-radius: var(--radius);
  padding: 2.2rem 1.5rem; text-align: center;
}
.empty .e-title { font-weight: 650; color: var(--ink); font-size: 1.05rem; }
.empty .e-body { color: var(--muted); margin-top: .3rem; }


/* ---- Sidebar: section label + theme switch ---- */
.side-label { font-size: .7rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); margin: .2rem 0 .4rem 0; }
.theme-switch { display: flex; gap: 2px; padding: 3px; background: var(--chip-bg); border: 1px solid var(--border); border-radius: 10px; }
.theme-switch button {
  flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: .3rem;
  border: 0; background: transparent; color: var(--muted); cursor: pointer;
  font: 600 .76rem/1 Inter, -apple-system, Helvetica Neue, Arial, sans-serif; padding: .42rem .3rem; border-radius: 7px;
  transition: background .15s, color .15s;
}
.theme-switch button:hover { color: var(--ink); }
.theme-switch .material-symbols-rounded { font-size: 15px; line-height: 1; }
.theme-switch.compact { max-width: 260px; margin: .2rem auto 0 auto; }
.theme-switch button[aria-checked="true"] { background: var(--card); color: var(--ink); box-shadow: 0 1px 2px var(--shadow-a), 0 1px 3px var(--shadow-b); }
.theme-switch button:focus-visible { outline: 2px solid var(--brand); outline-offset: 1px; }


/* ---- Field Review: Data Validation card ---- */
.dv-head { display: flex; align-items: center; justify-content: space-between; gap: .8rem 1.2rem; flex-wrap: wrap; margin-bottom: .2rem; }
.dv-title { display: flex; align-items: center; gap: .55rem; font-size: 1.15rem; font-weight: 650; color: var(--ink); }
.dv-title .material-symbols-rounded { font-size: 24px; color: var(--ink-2); }
.dv-sat { display: flex; align-items: center; gap: .35rem; color: var(--muted); font-size: .85rem; font-weight: 500; flex-wrap: wrap; }
.dv-sat .material-symbols-rounded { font-size: 16px; cursor: help; margin-right: .2rem; }
.rule-chip {
  display: inline-flex; align-items: center; justify-content: center; min-width: 1.9rem; height: 1.75rem;
  padding: 0 .35rem; border-radius: 7px; font-size: .82rem; font-weight: 650; font-variant-numeric: tabular-nums;
  border: 1px solid var(--border); background: var(--chip-bg); color: var(--ink-2); cursor: default;
}
.rule-chip.good { background: var(--good-soft); color: var(--good-ink); border-color: var(--good-border); }
.rule-chip.bad  { background: var(--bad-soft);  color: var(--bad);      border-color: var(--bad-border); }
.rule-chip.warn { background: var(--warn-soft); color: var(--warn);     border-color: var(--warn-border); }
.issue { display: flex; gap: .65rem; align-items: flex-start; padding: .15rem 0; }
.issue .material-symbols-rounded { font-size: 20px; line-height: 1.3; }
.issue .it { font-weight: 650; font-size: .95rem; }
.issue .is { color: var(--muted); font-size: .9rem; margin-top: .1rem; line-height: 1.4; }
.issue.fail .material-symbols-rounded, .issue.fail .it { color: var(--bad); }
.issue.review .material-symbols-rounded, .issue.review .it { color: var(--warn); }
.issue.pass .material-symbols-rounded, .issue.pass .it { color: var(--good-ink); }
.dv-ok { display: flex; gap: .5rem; align-items: center; color: var(--good-ink); font-weight: 600; padding: .3rem 0; }
.dv-ok .material-symbols-rounded { font-size: 20px; }
[class*="st-key-dvdetail"] { border-left: 3px solid var(--border); padding-left: 1rem; margin: 0 0 .4rem 1.9rem; }


/* ---- Field Review: consolidated action plan ---- */
.dv-bar { display: flex; align-items: center; gap: .5rem; color: var(--muted); font-size: .88rem; }
.ap { border: 1px solid var(--brand-border); background: var(--brand-soft); border-radius: 12px; padding: .9rem 1.1rem; margin: .2rem 0 .6rem 0; }
.ap-head { font-weight: 650; color: var(--ink); display: flex; align-items: center; gap: .45rem; }
.ap-head .material-symbols-rounded { font-size: 20px; color: var(--brand); }
.ap-sub { color: var(--muted); font-size: .85rem; margin: .1rem 0 .5rem 0; }
.ap-phase { display: flex; gap: .7rem; margin-top: .7rem; }
.ap-num { flex: 0 0 1.6rem; height: 1.6rem; border-radius: 50%; background: var(--brand); color: #fff; font-weight: 700;
  font-size: .82rem; display: flex; align-items: center; justify-content: center; }
.ap-pt { font-weight: 650; color: var(--ink); }
.ap-pd { color: var(--muted); font-size: .82rem; }
.ap ul { margin: .3rem 0 0 0; padding-left: 1.1rem; }
.ap li { margin: .25rem 0; color: var(--ink-2); font-size: .9rem; line-height: 1.45; }
.ap .rule-chip { height: 1.3rem; min-width: 1.5rem; font-size: .72rem; margin-left: .25rem; vertical-align: 1px; }
.ap .sug { font-size: .72rem; color: var(--muted); font-style: italic; margin-left: .35rem; }


/* ---- Data & Setup: data freshness ---- */
.fresh { display: flex; align-items: center; gap: .4rem; color: var(--ink-2); font-size: .9rem; margin: -.1rem 0 .5rem 0; flex-wrap: wrap; }
.fresh .material-symbols-rounded { font-size: 18px; color: var(--brand); }
.fresh-n { color: var(--muted); font-size: .8rem; }

/* ---- Login ---- */
.login-wrap { text-align: center; margin-bottom: .6rem; }
.login-logo {
  width: 54px; height: 54px; margin: 0 auto .8rem auto; border-radius: 16px;
  background: linear-gradient(135deg, #3b8ae8, #1f5fb0); color: #fff; display: flex;
  align-items: center; justify-content: center; font-size: 1.6rem;
  box-shadow: 0 8px 20px rgba(42,120,214,.35);
}
.login-title { font-size: 1.5rem; font-weight: 700; color: var(--ink); }
.login-sub { color: var(--muted); margin-top: .25rem; font-size: .92rem; }
</style>
"""


def hide_sidebar() -> None:
    """For the pre-login screen: no nav, no sidebar toggle."""
    st.markdown(
        "<style>[data-testid='stSidebar'],[data-testid='stSidebarCollapsedControl'],"
        "[data-testid='stSidebarNav']{display:none !important}</style>",
        unsafe_allow_html=True,
    )


def inject_global_css() -> None:
    _card_counter["n"] = 0  # entry script runs first on every rerun -> stable card keys
    st.markdown(_GLOBAL_CSS.replace("/*TOKENS*/", _TOKENS), unsafe_allow_html=True)


def _e(text: object) -> str:
    return html.escape(str(text))


def chip(text: str, tone: str = "", dot: bool = False) -> str:
    """Return HTML for a small pill. tone: good | warn | bad | brand | ''."""
    dot_html = '<span class="dot"></span>' if dot else ""
    return f'<span class="chip {tone}">{dot_html}{_e(text)}</span>'


def readiness_chip(status: str) -> str:
    tone = {"READY": "good", "NEEDS_REVIEW": "warn", "FAILED": "bad"}.get(status, "")
    return chip(status.replace("_", " ").title() if status != "READY" else "Ready", tone, dot=True)


def page_header(title: str, subtitle: str = "", eyebrow: str = "", chips: list[str] | None = None) -> None:
    """Title block used at the top of every page. `chips` are pre-rendered
    HTML from chip()."""
    parts = ['<div class="pg-head">']
    if eyebrow:
        parts.append(f'<div class="pg-eyebrow">{_e(eyebrow)}</div>')
    parts.append(f'<div class="pg-title">{_e(title)}</div>')
    if subtitle:
        parts.append(f'<div class="pg-sub">{subtitle}</div>')
    if chips:
        parts.append('<div class="pg-chips">' + "".join(chips) + "</div>")
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def section(title: str, caption: str = "", hint: str = "") -> None:
    """Section heading + one-line caption. `hint` is longer fine print shown
    as a hover tooltip on the caption (keeps the caption to one line)."""
    st.markdown(f'<div class="sec-title">{_e(title)}</div>', unsafe_allow_html=True)
    if caption:
        tip = f' title="{_e(hint)}"' if hint else ""
        st.markdown(f'<div class="sec-cap"{tip}>{_e(caption)}</div>', unsafe_allow_html=True)


def kpi_row(items: list[dict]) -> None:
    """items: [{label, value, sub?, accent?}] - accent is a hex color."""
    cards = []
    for it in items:
        accent = it.get("accent", BRAND)
        sub = f'<div class="k-sub">{_e(it["sub"])}</div>' if it.get("sub") else ""
        cards.append(
            f'<div class="kpi" style="--accent:{accent}">'
            f'<div class="k-label">{_e(it["label"])}</div>'
            f'<div class="k-value">{_e(it["value"])}</div>{sub}</div>'
        )
    st.markdown('<div class="kpi-grid">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def empty_state(title: str, body: str) -> None:
    st.markdown(
        f'<div class="empty"><div class="e-title">{_e(title)}</div><div class="e-body">{body}</div></div>',
        unsafe_allow_html=True,
    )



def card(key: str | None = None):
    """A white elevated card container: `with card(): ...`. Uses a keyed
    st.container so the global CSS ([class*='st-key-card']) can style it."""
    if key is None:
        _card_counter["n"] += 1
        key = f"auto{_card_counter['n']}"
    return st.container(key=f"card_{key}")


# ---------------------------------------------------------------- theme switch
# A System / Light / Dark control for the sidebar. Streamlit has no Python API
# to set the theme: the choice lives in the browser (localStorage) and is changed
# from the app menu (top-right). This control reads that stored choice to show
# the active option, and on click drives Streamlit's own menu control (hidden
# while it does so), so native widgets, this app's CSS and the charts all switch
# together - exactly as if the menu had been used.
# Material Symbols (the icon font Streamlit already loads). st.html's sanitizer
# allows plain HTML only - inline SVG would be stripped.
_THEME_ICONS = {"System": "contrast", "Light": "light_mode", "Dark": "dark_mode"}

_THEME_JS = r"""
<script>
(function () {
  const MAP = {"Use system setting": "System", "Custom Theme Auto": "System",
               "Light": "Light", "Custom Theme Light": "Light",
               "Dark": "Dark", "Custom Theme Dark": "Dark"};
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // Streamlit stores the choice under stActiveTheme-(first loaded path)-v(version).
  function current() {
    try {
      const keys = Object.keys(localStorage).filter((k) => /^stActiveTheme-.*-v\d+$/.test(k));
      const key = keys.find((k) => k === `stActiveTheme-${location.pathname}-v2`)
               || keys.find((k) => k === "stActiveTheme-/-v2") || keys[0];
      if (key) {
        const v = JSON.parse(localStorage.getItem(key));  // "Dark" (or {name: "Dark"})
        const name = typeof v === "string" ? v : (v && v.name);
        if (MAP[name]) return MAP[name];
      }
    } catch (e) {}
    return "System";
  }

  function sync() {
    const active = current();
    document.querySelectorAll(".theme-switch button[data-theme]").forEach((b) => {
      b.setAttribute("aria-checked", String(b.dataset.theme === active));
    });
  }

  async function setTheme(name) {
    const menuBtn = document.querySelector('[data-testid="stMainMenu"] button');
    if (!menuBtn) return;
    const POP = '[data-testid="stMainMenuPopover"]';
    const hide = document.createElement("style");
    hide.textContent = POP + "{opacity:0!important;pointer-events:none!important}";
    document.head.appendChild(hide);
    try {
      menuBtn.click();
      let item = null;
      for (let i = 0; i < 40 && !item; i++) {
        await sleep(25);
        item = document.querySelector('[data-testid="stMainMenuItem-theme-' + name + '"]');
      }
      if (item) item.click();
      await sleep(60);
      if (document.querySelector(POP)) {
        document.dispatchEvent(new KeyboardEvent("keydown", {key: "Escape", bubbles: true}));
        await sleep(40);
      }
      if (document.querySelector(POP)) menuBtn.click();  // still open: toggle it shut
    } finally {
      setTimeout(() => hide.remove(), 250);
      setTimeout(sync, 80);
    }
  }

  if (!window.__dvThemeBound) {
    window.__dvThemeBound = true;
    document.addEventListener("click", (ev) => {
      const b = ev.target.closest && ev.target.closest(".theme-switch button[data-theme]");
      if (b) { ev.preventDefault(); setTheme(b.dataset.theme); }
    });
    // keep in sync if the theme is changed from the app menu instead
    setInterval(sync, 800);
  }
  sync();
})();
</script>
"""


# st.html's sanitizer (DOMPurify, SAFE_FOR_XML) silently drops a <script> whose
# text contains "<" followed by a letter or "/" - keep the JS free of that.
assert not re.search(r"<[/\w]", _THEME_JS.strip()[len("<script>"):-len("</script>")]), "theme JS would be stripped"


def theme_switcher(label: bool = True, compact: bool = False) -> None:
    """System / Light / Dark control (see the comment above). `label=False,
    compact=True` gives the small centered version used on the login screen."""
    buttons = "".join(
        f'<button type="button" role="radio" data-theme="{name}" aria-checked="false" title="{name} theme">'
        f'<span class="material-symbols-rounded" aria-hidden="true">{icon}</span><span>{name}</span></button>'
        for name, icon in _THEME_ICONS.items()
    )
    head = '<div class="side-label">Theme</div>' if label else ""
    cls = "theme-switch compact" if compact else "theme-switch"
    st.html(
        f'{head}<div class="{cls}" role="radiogroup" aria-label="Theme">{buttons}</div>' + _THEME_JS,
        unsafe_allow_javascript=True,
    )
