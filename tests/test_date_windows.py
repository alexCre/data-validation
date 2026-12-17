"""Rule 2 (Monitoring Photo Date Window) and Rule 3 (Planting Date Window):
window boundaries, which photos count, and missing-data handling."""

from datetime import date, datetime

import pytest

import validation.operators  # noqa: F401
from validation.dsl.loader import RULES_DIR, load_rule_file
from validation.engine import evaluate_rule_for_context
from validation.result_models import ResultStatus

C2 = load_rule_file(RULES_DIR / "C2.yaml")
C3 = load_rule_file(RULES_DIR / "C3.yaml")
P, F, R = ResultStatus.PASS, ResultStatus.FAIL, ResultStatus.REVIEW
PLANT = date(2025, 12, 1)
SEASON = {"season_id": "5", "start_date": date(2025, 11, 1), "end_date": date(2026, 4, 30)}


def _ctx(planting=None, photos=(), season=SEASON, diary=True):
    return {
        "lots": {"lot_id": "L1"},
        "diaries": {"planting_date": planting} if diary else None,
        "photos": [{"category": c, "capture_date": d} for c, d in photos],
        "fertilizer_applications": [],
        "season": season,
    }


def _run(rule, **kw):
    return evaluate_rule_for_context(rule, "L1", "5", _ctx(**kw), "t", datetime(2026, 1, 1))


# ---- Rule 2: monitoring photos within [planting, planting + 120 days]
@pytest.mark.parametrize(
    "photo_date, expected",
    [
        (date(2025, 12, 1), P),   # on the planting date
        (date(2026, 3, 31), P),   # planting + 120 days (inclusive)
        (date(2026, 4, 1), F),    # planting + 121 days
        (date(2025, 11, 30), F),  # day before planting
    ],
)
def test_c2_window_boundaries(photo_date, expected):
    assert _run(C2, planting=PLANT, photos=[("Flooding", photo_date)]).result == expected


@pytest.mark.parametrize("category", ["Drainage", "Flooding", "Saturated", "Dry"])
def test_c2_every_monitoring_category_is_checked(category):
    assert _run(C2, planting=PLANT, photos=[(category, date(2024, 1, 1))]).result == F


@pytest.mark.parametrize("category", ["Installation", "Non-rice"])
def test_c2_installation_and_non_rice_photos_are_not_monitoring_photos(category):
    assert _run(C2, planting=PLANT, photos=[(category, date(2024, 1, 1))]).result == P


def test_c2_one_bad_photo_among_good_ones_fails():
    photos = [("Flooding", date(2025, 12, 10)), ("Dry", date(2026, 6, 1))]
    result = _run(C2, planting=PLANT, photos=photos)
    assert result.result == F and result.observations["case"] == "monitoring_photo_outside_window"


def test_c2_missing_data():
    assert _run(C2, planting=PLANT, photos=[]).result == P                              # nothing to evaluate
    assert _run(C2, planting=None, photos=[("Dry", date(2025, 12, 5))]).result == R      # photos, no planting date
    assert _run(C2, diary=False, photos=[("Dry", date(2025, 12, 5))]).result == R        # no diary at all
    assert _run(C2, planting=None, photos=[("Dry", None)]).result == P                   # undated photo ignored
    assert _run(C2, planting=PLANT, photos=[("Dry", None), ("Dry", date(2027, 1, 1))]).result == F


# ---- Rule 3: planting within [season start - 1 month, season end - 3 months]
@pytest.mark.parametrize(
    "planting, expected",
    [
        (date(2025, 10, 1), P),   # start - 1 month (inclusive)
        (date(2025, 9, 30), F),   # one day earlier
        (date(2026, 1, 30), P),   # end - 3 months (inclusive)
        (date(2026, 1, 31), F),   # one day later
        (date(2025, 12, 15), P),
    ],
)
def test_c3_window_boundaries(planting, expected):
    assert _run(C3, planting=planting).result == expected


def test_c3_missing_data():
    assert _run(C3, planting=None).result == R
    assert _run(C3, diary=False).result == R
    result = _run(C3, planting=PLANT, season=None)
    assert result.result == R and result.observations["case"] == "no_season_dates"


def test_actions_are_saved_on_the_rules_for_later():
    c2 = {c.id: c.action for c in C2.cases}
    assert c2["monitoring_photo_outside_window"].startswith("1. Check cultivation timeline")
    assert "enter correct datestamp" in c2["monitoring_photo_outside_window"]
    c3 = {c.id: c.action for c in C3.cases}
    assert 'contact HQ for possible moving of "Season Dates"' in c3["planting_outside_window"]
    assert "collect new field diary" in c3["planting_outside_window"]
