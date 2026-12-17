"""Consolidated action plan: every FAIL/REVIEW case maps to steps, and
multiple issues on one field-season share steps instead of repeating them."""

from datetime import date

import pytest

import validation.operators  # noqa: F401  (registers operators before loading rules)

from app.components.action_plan import build_plan
from validation.dsl.loader import load_all_rules

SEASON = {"start_date": date(2025, 6, 2), "end_date": date(2025, 11, 30)}
DIARY = {"crop": "corn", "planting_date": "2025-03-12", "straw_management_date": "2025-11-07"}
PHOTOS = [
    {"category": "Drainage", "capture_date": "2025-08-16"},
    {"category": "Flooding", "capture_date": "2025-08-11"},
    {"category": "Installation", "capture_date": "2025-07-13"},
]
FERT = [{"application_id": 1, "applied_date": "2025-03-01"}, {"application_id": 2, "applied_date": "2025-02-20"}]


def _plan(issues, diary=DIARY):
    return build_plan(issues, diary=diary, photos=PHOTOS, fertilizer=FERT, season=SEASON, season_label="Wet Crop 2025")


ALL_CASES = [
    (r.rule_id, c.id)
    for r in load_all_rules()
    for c in (r.cases or [])
    if c.result.value in ("FAIL", "REVIEW")
]


@pytest.mark.parametrize("rule_id, case", ALL_CASES)
def test_every_fail_or_review_case_produces_steps(rule_id, case):
    plan = _plan([{"rule_id": rule_id, "case": case}])
    assert plan.steps, f"{rule_id}/{case} has no action steps"
    assert all(rule_id in s.rules for s in plan.steps)


def test_multiple_issues_are_consolidated():
    issues = [
        {"rule_id": "C1", "case": "diary_non_rice__photo_rice"},
        {"rule_id": "C2", "case": "monitoring_photo_outside_window"},
        {"rule_id": "C3", "case": "planting_outside_window"},
        {"rule_id": "C4", "case": "straw_not_before_planting"},
        {"rule_id": "C5", "case": "applied_on_or_before_planting"},
    ]
    plan = _plan(issues)
    keys = [s.key for s in plan.steps]
    assert len(keys) == len(set(keys))                      # no step repeated
    ask = next(s for s in plan.steps if s.key == "ask_planting")
    assert ask.rules == {"C2", "C3", "C4", "C5"}            # one planting-date question for four rules
    diary = next(s for s in plan.steps if s.key == "new_diary")
    assert diary.rules == {"C1", "C2", "C3", "C4", "C5"}    # one new Field Diary fixes all diary values
    assert "ONE new Field Diary" in diary.text
    for f in ("crop", "planting date", "straw management date", "fertilizer dates"):
        assert f in diary.text
    assert {p for p, _ in plan.by_phase()} == {1, 2, 3, 4}
    assert len(plan.steps) < sum(len(_plan([i]).steps) for i in issues)  # fewer than per-rule actions combined


def test_no_diary_says_collect_not_collect_new():
    plan = _plan([{"rule_id": "C1", "case": "no_diary__photo_rice"}], diary=None)
    diary = next(s for s in plan.steps if s.key == "new_diary")
    assert diary.text.startswith("Collect a Field Diary recording the crop (if rice)")


def test_missing_planting_date_steps_are_marked_suggested():
    plan = _plan([{"rule_id": "C3", "case": "no_planting_date"}], diary={"crop": "rice"})
    assert all(s.suggested for s in plan.steps)
    plan = _plan([{"rule_id": "C3", "case": "no_planting_date"}, {"rule_id": "C3x", "case": "planting_outside_window"}])
    assert not next(s for s in plan.steps if s.key == "ask_planting").suggested
