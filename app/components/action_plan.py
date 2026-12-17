"""Consolidated action plan for one field-season.

The rules' saved actions (rules/C*.yaml, `action` per case) are written per
rule, so a field with several issues would repeat the same work ("confirm
with the farmer", "collect a new Field Diary") once per rule. This module
turns the issues of ONE field-season into a single, de-duplicated plan with
the fewest actions:

  1. At your desk first   - checks that need no farmer contact
  2. Confirm with farmer  - every question in ONE call/visit
  3. Fix the records      - ONE new Field Diary for every wrong value, plus
                            photo fixes, depending on the farmer's answers
  4. Escalate             - only if still unresolved after 1-3

Each step is derived by hand from the saved action text of the case it comes
from (see CASE_STEPS) and records which rules it addresses. Deterministic:
the same issues always give the same plan. Steps for cases with no saved
action (missing planting date) are marked `suggested`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from catalog.loader import load_category_mappings

PHASES = {
    1: ("At your desk first", "No farmer contact needed - these can clear an issue on their own."),
    2: ("Confirm with the farmer", "Ask everything in one call or visit."),
    3: ("Fix the records", "Based on the desk checks and the farmer's answers."),
    4: ("Escalate", "Only if the issue remains after the steps above."),
}

# Fixed display order of step keys inside each phase.
_ORDER = [
    "timeline", "diary_entry", "photo_lot", "photo_datestamp",
    "ask_crop", "ask_planting", "ask_straw", "ask_fertilizer",
    "crop_rice_nonrice_photos", "crop_diary_vs_rice_photos", "no_diary_rice_photos",
    "photos_other_season", "new_diary",
    "hq_season_dates", "hq_no_season_dates",
]


@dataclass
class Step:
    phase: int
    key: str
    text: str
    rules: set[str] = field(default_factory=set)
    suggested: bool = False


@dataclass
class Plan:
    steps: list[Step]
    issue_count: int
    rules: set[str]

    def by_phase(self) -> list[tuple[int, list[Step]]]:
        out = []
        for phase in sorted(PHASES):
            steps = [s for s in self.steps if s.phase == phase]
            if steps:
                out.append((phase, sorted(steps, key=lambda s: _ORDER.index(s.key) if s.key in _ORDER else 99)))
        return out


def _d(value) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def build_plan(issues: list[dict], *, diary: dict | None, photos: list[dict], fertilizer: list[dict],
               season: dict | None, season_label: str) -> Plan:
    """`issues`: [{"rule_id": "C3", "case": "planting_outside_window"}, ...] - the
    FAIL/REVIEW results of one field-season."""
    maps = load_category_mappings()
    rice_cats = set(maps.get("rice_photo_categories", []))
    mon_cats = set(maps.get("monitoring_photo_categories", []))
    diary = diary or {}
    crop = (diary.get("crop") or "").strip()
    planted = _d(diary.get("planting_date"))
    straw = _d(diary.get("straw_management_date"))

    steps: dict[str, Step] = {}
    diary_fields: dict[str, set[str]] = {}  # field -> rules needing it corrected in the new diary
    diary_missing = False                   # no diary at all -> "collect", not "collect new"
    suggested_diary = set()

    def add(phase: int, key: str, text: str, rule: str, suggested: bool = False) -> None:
        step = steps.setdefault(key, Step(phase, key, text, set(), suggested))
        step.rules.add(rule)
        step.suggested = step.suggested and suggested

    def need_diary(field_name: str, rule: str, suggested: bool = False) -> None:
        diary_fields.setdefault(field_name, set()).add(rule)
        if suggested:
            suggested_diary.add(rule)

    planting_q = (
        f"Is the planting date {planted} correct?" if planted else "What is the actual planting date? (missing in the diary)"
    )

    for issue in issues:
        rule, case = issue["rule_id"], issue.get("case")

        # ---- C1 Crop Verification
        if case == "diary_rice__photo_non_rice":
            n = sum(1 for p in photos if p.get("category") == "Non-rice")
            add(2, "ask_crop", f"What crop is actually planted? (diary says rice; {_n(n, 'photo')} {'is' if n == 1 else 'are'} Non-rice)", rule)
            add(3, "crop_rice_nonrice_photos",
                f'If it is rice: unlink the {_n(n, "Non-rice photo")}. If it is not rice: change the Field Diary crop to "Non-rice".', rule)
        elif case == "diary_non_rice__photo_rice":
            n = sum(1 for p in photos if p.get("category") in rice_cats)
            add(2, "ask_crop", f"What crop is actually planted? (diary says {crop or 'non-rice'}; {_n(n, 'photo')} show rice stages)", rule)
            add(3, "crop_diary_vs_rice_photos",
                f"If it is rice: the crop must be corrected in the new Field Diary (below). If it is not rice: unlink the {_n(n, 'rice-stage photo')}.", rule)
            need_diary("crop (if rice)", rule)
        elif case == "no_diary__photo_rice":
            n = sum(1 for p in photos if p.get("category") in rice_cats)
            add(2, "ask_crop", f"What crop is actually planted? (no field diary; {_n(n, 'photo')} show rice stages)", rule)
            add(3, "no_diary_rice_photos",
                f"If it is rice: collect the Field Diary (below). If it is not rice: unlink the {_n(n, 'rice-stage photo')}.", rule)
            need_diary("crop (if rice)", rule)
            diary_missing = True

        # ---- C2 Monitoring Photo Date Window
        elif case == "monitoring_photo_outside_window":
            out = []
            if planted:
                end = planted + timedelta(days=120)
                out = [p for p in photos if p.get("category") in mon_cats and _d(p.get("capture_date"))
                       and not planted <= _d(p["capture_date"]) <= end]
            k = _n(len(out), "flagged monitoring photo") if out else "the flagged monitoring photos"
            add(1, "timeline", f"Check the cultivation timeline: photo dates against the planting date ({planted}).", rule)
            add(1, "photo_lot", f"Check {k} {'is' if len(out) == 1 else 'are'} linked to the correct lot; relink any that are not.", rule)
            add(1, "photo_datestamp",
                f"Check the date on each of {k} against its datestamp in LynxAWD; where they differ, enter the correct datestamp.", rule)
            add(2, "ask_planting", planting_q, rule)
            add(3, "photos_other_season",
                "If the photo dates and the planting date are both right, the photos belong to another season: unlink them "
                "from this season and upload them to the correct season if possible (only if verification has not started).", rule)
            need_diary("planting date (if wrong)", rule)
        elif case == "no_planting_date__has_monitoring_photos":
            add(2, "ask_planting", planting_q, rule, suggested=True)
            need_diary("planting date", rule, suggested=True)

        # ---- C3 Planting Date Window
        elif case == "planting_outside_window":
            add(1, "diary_entry",
                f"Check the physical field diary for a data-entry error in the planting date ({planted}); if it was mis-entered, update it in LynxAWD.", rule)
            add(2, "ask_planting", planting_q, rule)
            need_diary("planting date (if wrong)", rule)
            if season:
                start = _d(season.get("start_date")) + relativedelta(months=-1)
                end = _d(season.get("end_date")) + relativedelta(months=-3)
                window = f" (planting window {start} to {end})"
            else:
                window = ""
            add(4, "hq_season_dates",
                f'If the farmer confirms planting on {planted}: contact HQ about moving the {season_label} "Season Dates"{window}.', rule)
        elif case == "no_planting_date":
            add(2, "ask_planting", planting_q, rule, suggested=True)
            need_diary("planting date", rule, suggested=True)
            if not diary:
                diary_missing = True
        elif case == "no_season_dates":
            add(4, "hq_no_season_dates", f"Season dates are not configured for {season_label}: contact HQ.", rule, suggested=True)

        # ---- C4 Straw Management Date
        elif case == "straw_not_before_planting":
            add(2, "ask_straw", f"When was straw management done? (diary: {straw}; it must be before planting)", rule)
            add(2, "ask_planting", planting_q, rule)
            need_diary("straw management date", rule)
        elif case == "no_planting_date__has_straw_date":
            add(2, "ask_planting", planting_q, rule, suggested=True)
            need_diary("planting date", rule, suggested=True)

        # ---- C5 Fertilizer Application Date
        elif case in ("applied_on_or_before_planting", "applications_out_of_sequence"):
            dates = sorted({d for d in (_d(f.get("applied_date")) for f in fertilizer) if d})
            shown = ", ".join(str(d) for d in dates[:4]) + (" ..." if len(dates) > 4 else "")
            add(2, "ask_fertilizer", f"When was fertilizer applied, in order? (diary: {shown}; each must be after planting and after the previous one)", rule)
            add(2, "ask_planting", planting_q, rule)
            need_diary("fertilizer dates", rule)
        elif case == "no_planting_date__has_fertilizer":
            add(2, "ask_planting", planting_q, rule, suggested=True)
            need_diary("planting date", rule, suggested=True)

    if diary_fields:
        rules = set().union(*diary_fields.values())
        fields = sorted(diary_fields, key=lambda f: ("crop" not in f, "planting" not in f, f))
        what = "a Field Diary" if diary_missing else "ONE new Field Diary"
        cond = "" if diary_missing else "If any answer differs from the diary: "
        if diary_missing:
            sentence = f"Collect a Field Diary recording the {', '.join(fields)} - one diary covers all of these."
        else:
            sentence = f"{cond}collect {what} with the correct {', '.join(fields)} - one diary fixes all of these."
        add(3, "new_diary", sentence[0].upper() + sentence[1:],
            next(iter(rules)), suggested=bool(suggested_diary) and suggested_diary == rules)
        steps["new_diary"].rules |= rules

    return Plan(steps=list(steps.values()), issue_count=len(issues), rules={i["rule_id"] for i in issues})
