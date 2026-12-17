"""Rule 4 (Straw Management Date) and Rule 5 (Fertilizer Application Date):
strict date ordering, same-date fertilizer rows as one application, and
missing-data handling."""

from datetime import date, datetime

import pytest

import validation.operators  # noqa: F401
from validation.dsl.loader import RULES_DIR, load_rule_file
from validation.engine import evaluate_rule_for_context
from validation.result_models import ResultStatus

C4 = load_rule_file(RULES_DIR / "C4.yaml")
C5 = load_rule_file(RULES_DIR / "C5.yaml")
P, F, R = ResultStatus.PASS, ResultStatus.FAIL, ResultStatus.REVIEW
PLANT = date(2025, 12, 1)


def _ctx(planting=PLANT, straw=None, apps=(), diary=True):
    return {
        "lots": {"lot_id": "L1"},
        "diaries": {"planting_date": planting, "straw_management_date": straw} if diary else None,
        "photos": [],
        "fertilizer_applications": [{"application_id": i, "applied_date": d} for i, d in apps],
        "season": None,
    }


def _run(rule, **kw):
    return evaluate_rule_for_context(rule, "L1", "5", _ctx(**kw), "t", datetime(2026, 1, 1))


# ---- Rule 4: straw management strictly before planting
@pytest.mark.parametrize(
    "straw, expected",
    [(date(2025, 11, 30), P), (date(2025, 12, 1), F), (date(2025, 12, 2), F)],
)
def test_c4_straw_strictly_before_planting(straw, expected):
    assert _run(C4, straw=straw).result == expected


def test_c4_missing_data():
    assert _run(C4, straw=None).result == P                       # nothing to evaluate
    assert _run(C4, planting=None, straw=date(2025, 11, 1)).result == R
    assert _run(C4, diary=False).result == P


# ---- Rule 5: after planting (strict) and in sequence
@pytest.mark.parametrize(
    "applied, expected",
    [(date(2025, 12, 2), P), (date(2025, 12, 1), F), (date(2025, 11, 20), F)],
)
def test_c5_applications_strictly_after_planting(applied, expected):
    assert _run(C5, apps=[(1, applied)]).result == expected


def test_c5_same_date_rows_are_one_application():
    # 4 products on one day, then 2 on a later day: two applications, in order.
    apps = [(44, date(2025, 12, 5))] * 1 + [(45, date(2025, 12, 5)), (46, date(2025, 12, 5)),
            (47, date(2025, 12, 5)), (48, date(2025, 12, 29)), (49, date(2025, 12, 29))]
    assert _run(C5, apps=apps).result == P


def test_c5_later_application_dated_before_earlier_one_fails():
    result = _run(C5, apps=[(1, date(2025, 12, 20)), (2, date(2025, 12, 10))])
    assert result.result == F and result.observations["case"] == "applications_out_of_sequence"


def test_c5_before_planting_takes_precedence_over_sequence():
    result = _run(C5, apps=[(1, date(2025, 12, 20)), (2, date(2025, 11, 1))])
    assert result.observations["case"] == "applied_on_or_before_planting"


def test_c5_missing_data():
    assert _run(C5, apps=[]).result == P                                   # nothing to evaluate
    assert _run(C5, apps=[(1, None)]).result == P                          # undated row ignored
    assert _run(C5, planting=None, apps=[(1, date(2025, 12, 5))]).result == R
    assert _run(C5, apps=[(1, None), (2, date(2025, 11, 1))]).result == F  # undated row doesn't block


def test_actions_and_notes_are_saved_for_later():
    for rule in (C4, C5):
        fail_cases = [c for c in rule.cases if c.result.value == "FAIL"]
        assert all(c.action == "Confirm with farmer and collect new Field Diary." for c in fail_cases)
        assert all(c.note == "Field Diary entry: reject input that does not follow the condition." for c in fail_cases)
    c3_fail = next(c for c in load_rule_file(RULES_DIR / "C3.yaml").cases if c.id == "planting_outside_window")
    assert "warning sign during entry but do not reject input" in c3_fail.note
