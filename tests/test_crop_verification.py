"""Rule 1 - Crop Verification: every cell of the decision diagram
(diary says rice / non-rice / no diary  x  photos show rice / non-rice / none),
plus the edge cases the diagram leaves open."""

from datetime import datetime

import pytest

import validation.operators  # noqa: F401
from validation.dsl.loader import RULES_DIR, load_rule_file
from validation.engine import evaluate_rule_for_context
from validation.result_models import ResultStatus

RULE = load_rule_file(RULES_DIR / "C1.yaml")
P, F, R = ResultStatus.PASS, ResultStatus.FAIL, ResultStatus.REVIEW


def _ctx(crop, categories):
    return {
        "lots": {"lot_id": "L1"},
        "diaries": None if crop is None else {"crop": crop},
        "photos": [{"category": c, "capture_date": None} for c in categories],
        "fertilizer_applications": [],
        "season": None,
    }


def _run(crop, categories):
    return evaluate_rule_for_context(RULE, "L1", "4", _ctx(crop, categories), "t", datetime(2026, 1, 1))


@pytest.mark.parametrize(
    "crop, photos, expected, case",
    [
        # diary says rice
        ("rice", ["Flooding"], P, "default"),
        ("rice", ["Non-rice"], F, "diary_rice__photo_non_rice"),
        ("rice", [], P, "default"),
        # diary says non-rice
        ("others", ["Installation"], F, "diary_non_rice__photo_rice"),
        ("others", ["Non-rice"], P, "default"),
        ("others", [], P, "default"),
        # no field diary
        (None, ["Dry"], R, "no_diary__photo_rice"),
        (None, ["Non-rice"], P, "default"),
        (None, [], P, "default"),
    ],
)
def test_diagram_cells(crop, photos, expected, case):
    result = _run(crop, photos)
    assert result.result == expected
    assert result.observations["case"] == case


@pytest.mark.parametrize("category", ["Installation", "Drainage", "Flooding", "Saturated", "Dry"])
def test_every_rice_stage_category_counts_as_a_rice_photo(category):
    assert _run("others", [category]).result == F
    assert _run(None, [category]).result == R


def test_mixed_photos_are_judged_on_the_contradicting_ones():
    assert _run("rice", ["Flooding", "Non-rice"]).result == F
    assert _run("others", ["Non-rice", "Saturated"]).result == F
    assert _run(None, ["Non-rice", "Dry"]).result == R


def test_any_non_rice_crop_value_is_non_rice_and_blank_is_no_diary():
    assert _run("corn", ["Flooding"]).result == F
    assert _run("", ["Flooding"]).result == R  # blank crop = no diary


def test_photo_with_unknown_category_does_not_block_a_conclusion():
    assert _run("rice", [None, "Non-rice"]).result == F
    assert _run("rice", [None]).result == P


def test_review_reports_the_missing_diary():
    assert _run(None, ["Dry"]).missing_inputs == ["diaries.crop"]


def test_actions_are_saved_on_the_rule_for_later():
    actions = {c.id: c.action for c in RULE.cases}
    assert actions["diary_rice__photo_non_rice"].startswith("Confirm actual crop with farmer. If rice, unlink photos.")
    assert 'change Field Diary to "Non-rice"' in actions["diary_rice__photo_non_rice"]
    assert "collect new Field Diary" in actions["diary_non_rice__photo_rice"]
    assert "collect Field Diary" in actions["no_diary__photo_rice"]
