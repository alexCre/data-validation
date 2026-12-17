import html
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd
import streamlit as st

from catalog.loader import season_labels
from app.components.charts import readiness_status_bar, rule_sort_key
from app.components.action_plan import PHASES, build_plan
from app.components.issue_summaries import summarize
from app.components.copilot_ui import render_copilot_launcher
from app.components.ui import card, chip, empty_state, page_header, readiness_chip, section
from app.components.exports import detailed_export_df, field_summary_export_df
from app.components.state import (
    current_region,
    field_season_readiness_df,
    field_source_records,
    get_rules,
    lots_attributes_df,
    results_df,
    SOURCE_RECORD_TABLES,
)
from validation.engine import load_season_bounds

page_header(
    "Field Review",
    "Rules are deterministically set by the Project Developer.",
    eyebrow="Step 3 · Review",
)
render_copilot_launcher()

SEASON_LABELS = season_labels()
LABEL_TO_SEASON_ID = {label: season_id for season_id, label in SEASON_LABELS.items()}

# Session-scoped, not the persisted store's latest run - see Dashboard for why.
run_id = st.session_state.get("validation_run_id")
if run_id is None:
    empty_state(
        "No validation run yet",
        "Go to <b>Data &amp; Setup</b>, select a season and click <b>Run Data Validation</b>.",
    )
    st.stop()

detail_df = results_df(run_id)
readiness_df = field_season_readiness_df(run_id).merge(
    lots_attributes_df(current_region()), on=["lot_id", "season_id"], how="left"
)
rules = {r.rule_id: r for r in get_rules(validate=False)}

# ---------------------------------------------------------------- filters
# All filters combine with AND; values inside one multiselect combine with OR.
# Rule + Readiness are read together: with a rule picked, Readiness means that
# rule's own outcome (Ready = PASS, Needs review = REVIEW, Failed = FAIL), so
# "C4 + Failed" = field-seasons where C4 failed. A rule on its own shows the
# field-seasons it flagged (FAIL or REVIEW). Readiness on its own is the
# field-season's overall readiness. Every list only offers values that still
# have matches under the other filters, so choices narrow each other.
READINESS_ORDER = ["READY", "NEEDS_REVIEW", "FAILED"]
READINESS_LABEL = {"READY": "Ready", "NEEDS_REVIEW": "Needs review", "FAILED": "Failed"}
READINESS_TO_RESULT = {"READY": "PASS", "NEEDS_REVIEW": "REVIEW", "FAILED": "FAIL"}
RESULT_TO_READINESS = {v: k for k, v in READINESS_TO_RESULT.items()}
FLAGGED = {"FAIL", "REVIEW"}

KEYS = {
    "rule": "field_review_rule_filter",  # fixed: the Copilot pre-sets it
    "readiness": "fr_readiness",
    "season": "fr_season",
    "tsag": "fr_tsag",
    "ia": "fr_ia",
    "ris": "fr_ris",
    "min_fail": "fr_min_fail",
    "min_review": "fr_min_review",
}


def _k(df: pd.DataFrame) -> pd.Series:
    return df["lot_id"] + "\x1f" + df["season_id"]


base = readiness_df.assign(_k=_k(readiness_df))
detail_k = detail_df.assign(_k=_k(detail_df))
base["season"] = base["season_id"].map(lambda s: SEASON_LABELS.get(s, s))

# The filter widgets are only on screen in "From the filtered list" mode, and
# Streamlit forgets a widget's value on any run where it isn't drawn. Keep a
# copy so filters (and the filtered export) survive switching modes.
_saved = st.session_state.setdefault("fr_saved_filters", {})
for _name_, _key in KEYS.items():
    if _key not in st.session_state and _name_ in _saved:
        st.session_state[_key] = _saved[_name_]

sel = {
    name: st.session_state.get(key, 0 if name.startswith("min_") else [])
    for name, key in KEYS.items()
}
st.session_state["fr_saved_filters"] = dict(sel)
n_active = sum(1 for v in sel.values() if v)


def _mask(skip: set[str] = frozenset()) -> pd.Series:
    """Boolean mask over `base` for every active filter except those in `skip`."""
    m = pd.Series(True, index=base.index)
    if sel["season"] and "season" not in skip:
        m &= base["season"].isin(sel["season"])
    for col in ("tsag", "ia", "ris"):
        if sel[col] and col not in skip:
            m &= base[col].isin(sel[col])
    if sel["min_fail"] and "min_fail" not in skip:
        m &= base["fail_count"] >= sel["min_fail"]
    if sel["min_review"] and "min_review" not in skip:
        m &= base["review_count"] >= sel["min_review"]
    rule_on = bool(sel["rule"]) and "rule" not in skip
    ready_on = bool(sel["readiness"]) and "readiness" not in skip
    if rule_on:
        wanted = {READINESS_TO_RESULT[r] for r in sel["readiness"]} if ready_on else FLAGGED
        hit = detail_k[detail_k["rule_id"].isin(sel["rule"]) & detail_k["result"].isin(wanted)]["_k"]
        m &= base["_k"].isin(set(hit))
    elif ready_on:
        m &= base["readiness"].isin(sel["readiness"])
    return m


def _keep_selected(options: list, counts: dict, chosen: list) -> list:
    """Options that still have matches, plus anything already chosen (shown as 0)."""
    for c in chosen:
        counts.setdefault(c, 0)
    return [o for o in options if counts.get(o, 0) > 0 or o in chosen]


# Rule options: rules with the chosen outcome (or any flag) among the field-seasons
# left by every other filter.
rows = detail_k[detail_k["_k"].isin(set(base.loc[_mask({"rule"}), "_k"]))]
wanted = {READINESS_TO_RESULT[r] for r in sel["readiness"]} if sel["readiness"] else FLAGGED
rule_counts = rows[rows["result"].isin(wanted)].groupby("rule_id")["_k"].nunique().to_dict()
rule_opts = _keep_selected(sorted(detail_df["rule_id"].unique(), key=rule_sort_key), rule_counts, sel["rule"])

# Readiness options: with a rule picked, that rule's outcomes; otherwise overall readiness.
if sel["rule"]:
    rows = detail_k[detail_k["_k"].isin(set(base.loc[_mask({"readiness", "rule"}), "_k"])) & detail_k["rule_id"].isin(sel["rule"])]
    rows = rows[rows["result"].isin(RESULT_TO_READINESS)]
    ready_counts = rows.assign(r=rows["result"].map(RESULT_TO_READINESS)).groupby("r")["_k"].nunique().to_dict()
else:
    ready_counts = base.loc[_mask({"readiness"}), "readiness"].value_counts().to_dict()
ready_opts = _keep_selected(READINESS_ORDER, ready_counts, sel["readiness"])


def _value_opts(col: str) -> tuple[list, dict]:
    counts = base.loc[_mask({col}), col].dropna().value_counts().to_dict()
    universe = base[col].dropna().unique().tolist()
    if col == "season":
        universe = sorted(universe, key=lambda lbl: int(LABEL_TO_SEASON_ID.get(lbl, 0)))
    else:
        universe = sorted(universe)
    return _keep_selected(universe, counts, sel[col]), counts


def _fmt(labels: dict | None = None):
    # Labels must stay identical across reruns: Streamlit matches a multiselect's
    # selection by its displayed text, so live counts here would drop selections.
    return lambda o: (labels or {}).get(o, o)


readiness_filtered = base[_mask()].copy()
active_keys = set(readiness_filtered["_k"])
# Detail rows behind the filtered field-seasons (only the picked rules, if any).
filtered = detail_k[detail_k["_k"].isin(active_keys)]
if sel["rule"]:
    filtered = filtered[filtered["rule_id"].isin(sel["rule"])]
filtered = filtered.drop(columns="_k")


def render_filters() -> None:
    st.caption("Filters combine (AND). Each list only offers values that still have matches under the other filters.")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.multiselect("Rule", rule_opts, key=KEYS["rule"], 
                       help="On its own: field-seasons this rule flagged (FAIL or REVIEW). With Readiness: that rule's outcome.")
    with c2:
        st.multiselect("Readiness", ready_opts, key=KEYS["readiness"], format_func=_fmt(READINESS_LABEL),
                       help="Overall readiness - or, when a rule is picked, that rule's outcome.")
    with c3:
        season_opts, season_counts = _value_opts("season")
        st.multiselect("Season", season_opts, key=KEYS["season"])

    d2, d3, d4 = st.columns(3)
    for col, label, box in (("tsag", "TSAG", d2), ("ia", "IA", d3), ("ris", "RIS", d4)):
        with box:
            opts, counts = _value_opts(col)
            st.multiselect(label, opts, key=KEYS[col])

    e1, e2, e3 = st.columns([2, 2, 1])
    max_fail_count = int(readiness_df["fail_count"].max()) if not readiness_df.empty else 0
    max_review_count = int(readiness_df["review_count"].max()) if not readiness_df.empty else 0
    with e1:
        st.number_input("Min failed rules", min_value=0, max_value=max(max_fail_count, 0), step=1, key=KEYS["min_fail"])
    with e2:
        st.number_input("Min rules needing review", min_value=0, max_value=max(max_review_count, 0), step=1, key=KEYS["min_review"])
    with e3:
        st.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)

        def _clear() -> None:
            for name, key in KEYS.items():
                st.session_state[key] = 0 if name.startswith("min_") else []

        st.button("Clear filters", on_click=_clear, use_container_width=True)


# ---------------------------------------------------------------- detail
# Independent of the filters above: searches every field-season in this run.
def _name(field_name, lot_id) -> str:
    return field_name if isinstance(field_name, str) and field_name.strip() else str(lot_id)


RESULT_STYLE = {
    # result -> (css tone, icon, word); FAIL first, then REVIEW, then the rest
    "FAIL": ("fail", "warning", "Failed"),
    "REVIEW": ("review", "help", "Needs review"),
    "PASS": ("pass", "check_circle", "Passed"),
}
CHIP_TONE = {"PASS": "good", "FAIL": "bad", "REVIEW": "warn"}
RESULT_ORDER = {"FAIL": 0, "REVIEW": 1, "PASS": 2}


def _rule_label(rule_id: str) -> str:
    m = re.fullmatch(r"C(\d+)", str(rule_id))
    return f"Rule {m.group(1)}" if m else str(rule_id)


def _rule_evidence(rule, row, lot_id: str, season_id: str) -> None:
    """The records behind one rule result (opened with its Review button)."""
    missing_inputs = json.loads(row["missing_inputs"]) if row["missing_inputs"] else []
    if missing_inputs:
        st.warning("**Missing data driving this result:** " + ", ".join(missing_inputs))
    if rule:
        st.caption(f"**Rule:** {rule.description}")
        input_tables = {inp.split(".", 1)[0] for inp in rule.required_inputs}
        for table in sorted(input_tables & SOURCE_RECORD_TABLES.keys()):
            records = field_source_records(lot_id, season_id, table)
            st.markdown(f"**{table}** ({len(records)} record{'s' if len(records) != 1 else ''})")
            if records:
                frame = pd.DataFrame(records).drop(columns=["lot_id", "season_id"], errors="ignore")
                st.dataframe(frame, use_container_width=True, hide_index=True)
            else:
                st.caption("No records for this field-season.")
        if "season" in input_tables:
            bounds = load_season_bounds().get(season_id)
            if bounds:
                st.caption(f"Season window: {bounds['start_date'].isoformat()} to {bounds['end_date'].isoformat()}")


def _render_action_plan(issues, lot_id, season_id, diaries, photos, fertilizer, season) -> None:
    """Action button + consolidated plan for this field-season's issues (see
    app/components/action_plan.py). The rules' own saved actions are listed
    underneath, verbatim, for traceability."""
    issue_list = [
        {"rule_id": r["rule_id"], "case": json.loads(r["observations"]).get("case") if r["observations"] else None}
        for r in issues.to_dict("records")
    ]
    result_of = dict(zip(issues["rule_id"], issues["result"]))
    plan = build_plan(
        issue_list, diary=diaries[0] if diaries else None, photos=photos, fertilizer=fertilizer,
        season=season, season_label=SEASON_LABELS.get(season_id, season_id),
    )
    n_fail = sum(1 for r in result_of.values() if r == "FAIL")
    n_rev = len(result_of) - n_fail
    counts = " · ".join(x for x in (f"{n_fail} failed" if n_fail else "", f"{n_rev} need review" if n_rev else "") if x)
    open_key = f"fr_plan_{lot_id}_{season_id}"
    left, right = st.columns([12, 2.4], vertical_alignment="center")
    with left:
        st.markdown(f'<div class="dv-bar">{len(issue_list)} issue{"s" if len(issue_list) != 1 else ""} · {counts}</div>',
                    unsafe_allow_html=True)
    with right:
        is_open = st.session_state.get(open_key, False)
        if st.button("Hide plan" if is_open else "Action plan", key=f"btn_{open_key}", type="primary",
                     icon=":material/checklist:", use_container_width=True):
            st.session_state[open_key] = not is_open
            st.rerun()
    if not st.session_state.get(open_key, False):
        return

    def chips(rule_ids) -> str:
        return "".join(
            f'<span class="rule-chip {CHIP_TONE.get(result_of.get(r), "")}" title="{html.escape(_rule_label(r))}">'
            f'{html.escape(_rule_label(r).replace("Rule ", ""))}</span>'
            for r in sorted(rule_ids, key=rule_sort_key)
        )

    n_actions = len(plan.steps)
    parts = [
        '<div class="ap"><div class="ap-head"><span class="material-symbols-rounded">checklist</span>'
        f"Action plan: {len(issue_list)} issue{'s' if len(issue_list) != 1 else ''} → "
        f"{len(plan.by_phase())} stage{'s' if len(plan.by_phase()) != 1 else ''}, {n_actions} action{'s' if n_actions != 1 else ''}</div>"
        '<div class="ap-sub">Work top to bottom - an earlier stage can resolve an issue before you reach the later ones. '
        "Numbers show which rules each action addresses.</div>"
    ]
    for i, (phase, steps) in enumerate(plan.by_phase(), start=1):
        title, desc = PHASES[phase]
        items = "".join(
            f"<li>{html.escape(st_.text)}{chips(st_.rules)}"
            + ('<span class="sug">suggested - no saved action for this case</span>' if st_.suggested else "")
            + "</li>"
            for st_ in steps
        )
        parts.append(
            f'<div class="ap-phase"><div class="ap-num">{i}</div><div><div class="ap-pt">{html.escape(title)}</div>'
            f'<div class="ap-pd">{html.escape(desc)}</div><ul>{items}</ul></div></div>'
        )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)

    with st.expander("Saved actions per rule (source of this plan)"):
        for issue in issue_list:
            rule = rules.get(issue["rule_id"])
            case = next((c for c in (rule.cases or []) if c.id == issue["case"]), None) if rule else None
            st.markdown(f"**{_rule_label(issue['rule_id'])}: {rule.name if rule else ''}**")
            if case and case.action:
                st.code(case.action, language=None, wrap_lines=True)
            else:
                st.caption("No saved action for this case.")
            if case and case.note:
                st.caption(case.note)


def render_field_season(lot_id: str, season_id: str) -> None:
    """Data Validation card for one field-season: a chip per rule in the
    header, then only the FAILED and NEEDS REVIEW rules (failed first), each
    with a one-line summary and a Review button that opens its evidence.
    Passed rules are listed under "See all validated rules"."""
    detail_rows = detail_df[(detail_df["lot_id"] == lot_id) & (detail_df["season_id"] == season_id)].copy()
    readiness_row = readiness_df[(readiness_df["lot_id"] == lot_id) & (readiness_df["season_id"] == season_id)]
    detail_rows["_rank"] = detail_rows["result"].map(RESULT_ORDER).fillna(3)
    detail_rows["_num"] = detail_rows["rule_id"].map(lambda r: rule_sort_key(r))
    by_rule = detail_rows.sort_values("_num")
    issues = detail_rows[detail_rows["result"].isin(["FAIL", "REVIEW"])].sort_values(["_rank", "_num"])

    # records shared by every summary line
    diaries = field_source_records(lot_id, season_id, "diaries")
    photos = field_source_records(lot_id, season_id, "photos")
    fertilizer = field_source_records(lot_id, season_id, "fertilizer_applications")
    season = load_season_bounds().get(season_id)

    chips = "".join(
        f'<span class="rule-chip {CHIP_TONE.get(r.result, "")}" '
        f'title="{html.escape(_rule_label(r.rule_id))} · {html.escape(rules[r.rule_id].name if r.rule_id in rules else "")}: '
        f'{RESULT_STYLE.get(r.result, ("", "", r.result))[2]}">{html.escape(_rule_label(r.rule_id).replace("Rule ", ""))}</span>'
        for r in by_rule.itertuples()
    )
    n_pass = int((detail_rows["result"] == "PASS").sum())
    with card(f"dv_{lot_id}_{season_id}"):
        st.markdown(
            '<div class="dv-head">'
            '<div class="dv-title"><span class="material-symbols-rounded">fact_check</span>Data Validation '
            f'{readiness_chip(readiness_row["readiness"].iloc[0])}</div>'
            f'<div class="dv-sat">Rules satisfied {n_pass}/{len(detail_rows)}'
            '<span class="material-symbols-rounded" title="Each box is a rule. Green = passed, '
            'red = failed, amber = needs review. Hover a box for the rule name.">info</span>'
            f"{chips}</div></div>",
            unsafe_allow_html=True,
        )
        if issues.empty:
            st.markdown(
                '<div class="dv-ok"><span class="material-symbols-rounded">check_circle</span>'
                "All rules passed for this field-season.</div>",
                unsafe_allow_html=True,
            )
        else:
            _render_action_plan(issues, lot_id, season_id, diaries, photos, fertilizer, season)
        for row in issues.to_dict("records"):
            rule = rules.get(row["rule_id"])
            case = json.loads(row["observations"]).get("case") if row["observations"] else None
            summary = summarize(
                row["rule_id"], case, diary=diaries[0] if diaries else None, photos=photos,
                fertilizer=fertilizer, season=season,
                season_label=SEASON_LABELS.get(season_id, season_id), fallback=row["reason"],
            )
            tone, icon, _word = RESULT_STYLE[row["result"]]
            open_key = f"fr_open_{lot_id}_{season_id}_{row['rule_id']}"
            left, right = st.columns([12, 1.6], vertical_alignment="center")
            with left:
                st.markdown(
                    f'<div class="issue {tone}"><span class="material-symbols-rounded">{icon}</span><div>'
                    f'<div class="it">{html.escape(_rule_label(row["rule_id"]))}: '
                    f'{html.escape(rule.name if rule else "")}</div>'
                    f'<div class="is">{html.escape(summary)}</div></div></div>',
                    unsafe_allow_html=True,
                )
            with right:
                is_open = st.session_state.get(open_key, False)
                if st.button("Hide" if is_open else "Review", key=f"btn_{open_key}", use_container_width=True):
                    st.session_state[open_key] = not is_open
                    st.rerun()
            if st.session_state.get(open_key, False):
                with st.container(key=f"dvdetail_{lot_id}_{season_id}_{row['rule_id']}"):
                    _rule_evidence(rule, row, lot_id, season_id)

        with st.expander("See all validated rules"):
            for row in by_rule.to_dict("records"):
                rule = rules.get(row["rule_id"])
                tone, icon, word = RESULT_STYLE.get(row["result"], ("", "remove", row["result"]))
                st.markdown(
                    f'<div class="issue {tone}"><span class="material-symbols-rounded">{icon}</span><div>'
                    f'<div class="it">{html.escape(_rule_label(row["rule_id"]))}: {html.escape(rule.name if rule else "")} · {word}</div>'
                    f'<div class="is">{html.escape(row["reason"])}</div></div></div>',
                    unsafe_allow_html=True,
                )


def show_field(rows: pd.DataFrame, name: str) -> None:
    """One field = all its field-seasons in `rows` (a tab per season)."""
    rows = rows.assign(_s=rows["season_id"].astype(int)).sort_values(["_s", "lot_id"])
    ids = ", ".join(html.escape(str(i)) for i in rows["lot_id"].unique())
    st.markdown(
        f'<div class="sec-title">{html.escape(name)} '
        f'<span class="sec-cap">· field ID{"s" if rows["lot_id"].nunique() > 1 else ""} {ids}</span></div>',
        unsafe_allow_html=True,
    )
    pairs = list(zip(rows["lot_id"], rows["season_id"]))
    if len(pairs) == 1:
        render_field_season(*pairs[0])
        return
    dup = rows["season_id"].duplicated(keep=False).tolist()
    labels = [SEASON_LABELS.get(sid, sid) + (f" · ID {lid}" if d else "") for (lid, sid), d in zip(pairs, dup)]
    for tab, (lot_id, season_id) in zip(st.tabs(labels), pairs):
        with tab:
            render_field_season(lot_id, season_id)


def _with_names(df: pd.DataFrame) -> pd.DataFrame:
    # A field keeps its name across seasons but gets a new field ID each season,
    # so fields are grouped by name: one field = all its field-seasons.
    return df.assign(_name=[_name(n, i) for n, i in zip(df["field_name"], df["lot_id"])])


section("Field-season detail", "Pick a field from the filtered list, or search any field, to see each rule's reason, observations and source records.")
mode = st.radio(
    "Find a field",
    ["From the filtered list", "Search by name or ID"],
    horizontal=True,
    key="fr_detail_mode",
    label_visibility="collapsed",
)

if mode == "From the filtered list":
    with st.expander(f"Filters · {n_active} active" if n_active else "Filters", expanded=n_active > 0, icon=":material/filter_list:"):
        render_filters()
    named = _with_names(readiness_filtered)
    field_names = sorted(named["_name"].unique(), key=str.casefold)
    st.markdown(
        f'<div class="sec-cap">{len(readiness_filtered):,} field-season{"s" if len(readiness_filtered) != 1 else ""} '
        f'{"match the filters" if n_active else "in this run (no filters)"}</div>',
        unsafe_allow_html=True,
    )
    if not readiness_filtered.empty:
        st.altair_chart(readiness_status_bar(readiness_filtered), use_container_width=True)
    if not field_names:
        st.caption("No field matches all the filters. Remove one, or use Clear filters.")
    else:
        picked = st.selectbox(
            f"Field ({len(field_names):,} field{'s' if len(field_names) != 1 else ''} {'matching the filters' if n_active else 'in this run'})",
            field_names,
            index=None,
            placeholder="Choose a field (type to narrow the list)",
            key="fr_detail_pick",
        )
        if picked:
            show_field(named[named["_name"] == picked], picked)
else:
    # Independent of the filters: searches every field-season in this run.
    with st.form("fr_search_form", border=False):
        s1, s2 = st.columns([5, 1])
        with s1:
            typed = st.text_input(
                "Search field", placeholder="Field name or ID, e.g. 1213-a (not case-sensitive)", label_visibility="collapsed"
            )
        with s2:
            if st.form_submit_button("Search", type="primary", use_container_width=True):
                st.session_state["fr_detail_query"] = typed.strip()
    query = st.session_state.get("fr_detail_query", "")
    st.caption("Searches every field in this run, regardless of the filters above.")
    if query:
        q = query.casefold()
        names = readiness_df["field_name"].fillna("").str.casefold()
        ids = readiness_df["lot_id"].astype(str).str.casefold()
        hits = readiness_df[(names == q) | (ids == q)]  # exact match wins
        if hits.empty:
            hits = readiness_df[names.str.contains(q, regex=False) | ids.str.contains(q, regex=False)]
        hits = _with_names(hits)
        found = sorted(hits["_name"].unique(), key=str.casefold)
        if hits.empty:
            st.caption(f"No field matches “{query}”.")
        elif len({n.casefold() for n in found}) > 1:
            listed = "".join(chip(n) for n in found[:15])
            more = f" (showing 15 of {len(found):,})" if len(found) > 15 else ""
            st.markdown(
                f'<div class="sec-cap">{len(found):,} fields match “{html.escape(query)}”{more} - search the full name or ID to open one.</div>'
                f'<div class="pg-chips">{listed}</div>',
                unsafe_allow_html=True,
            )
        else:
            show_field(hits, found[0])

section("CSV export", "Filtered results follow the filters in “From the filtered list”, even while they're hidden. Choose Full Run to ignore them.")


def _filter_summary() -> str:
    parts = []
    if sel["rule"]:
        parts.append("Rule " + ", ".join(sel["rule"]))
    if sel["readiness"]:
        parts.append("Readiness " + ", ".join(READINESS_LABEL.get(r, r) for r in sel["readiness"]))
    for name, label in (("season", "Season"), ("tsag", "TSAG"), ("ia", "IA"), ("ris", "RIS")):
        if sel[name]:
            parts.append(f"{label} " + ", ".join(map(str, sel[name])))
    if sel["min_fail"]:
        parts.append(f"≥{sel['min_fail']} failed rules")
    if sel["min_review"]:
        parts.append(f"≥{sel['min_review']} rules needing review")
    return " · ".join(parts)


_summary = _filter_summary()
st.markdown(
    f'<div class="sec-cap"><b>Active filters:</b> {html.escape(_summary)} '
    f'({len(readiness_filtered):,} field-seasons)</div>'
    if _summary else '<div class="sec-cap">No filters active - “Filtered results” is the full run.</div>',
    unsafe_allow_html=True,
)

export_scope = st.radio("Scope", ["Filtered results", "Full current validation run"], horizontal=True)
export_df = detail_df if export_scope == "Full current validation run" else filtered
export_readiness = readiness_df if export_scope == "Full current validation run" else readiness_filtered.drop(columns=["_k"])

col1, col2 = st.columns(2)
with col1:
    st.download_button(
        "Download Field Summary Export (CSV)",
        field_summary_export_df(export_readiness, SEASON_LABELS).to_csv(index=False).encode("utf-8"),
        file_name=f"field_summary_{run_id}.csv",
        mime="text/csv",
        type="primary",
    )
with col2:
    st.download_button(
        "Download Detailed Validation Export (CSV)",
        detailed_export_df(export_df, lots_attributes_df(current_region()), SEASON_LABELS).to_csv(index=False).encode("utf-8"),
        file_name=f"detailed_validation_{run_id}.csv",
        mime="text/csv",
        type="primary",
    )
