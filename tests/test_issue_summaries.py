"""Field Review's one-line issue summaries: every FAIL/REVIEW case of C1-C5
produces a specific sentence from the records (not the generic fallback)."""

from datetime import date

import pytest

from app.components.issue_summaries import summarize

SEASON = {"start_date": date(2025, 6, 2), "end_date": date(2025, 11, 30)}


def _s(rule, case, diary=None, photos=(), fert=(), season=SEASON):
    return summarize(rule, case, diary=diary, photos=list(photos), fertilizer=list(fert),
                     season=season, season_label="Wet Crop 2025", fallback="FALLBACK")


D = {"crop": "rice", "planting_date": "2025-06-19", "straw_management_date": "2025-06-25"}


@pytest.mark.parametrize(
    "rule, case, kwargs, expected",
    [
        ("C1", "diary_rice__photo_non_rice", dict(diary=D, photos=[{"category": "Non-rice"}]),
         "Field diary says rice, but 1 photo is Non-rice."),
        ("C1", "diary_non_rice__photo_rice", dict(diary={"crop": "corn"}, photos=[{"category": "Flooding"}, {"category": "Dry"}]),
         "Field diary says corn, but 2 photos show rice stages (Dry, Flooding)."),
        ("C1", "no_diary__photo_rice", dict(photos=[{"category": "Dry"}]), "No field diary, but 1 photo shows rice stages."),
        ("C2", "monitoring_photo_outside_window",
         dict(diary=D, photos=[{"category": "Dry", "capture_date": "2024-12-05T08:00:00"},
                               {"category": "Flooding", "capture_date": "2025-07-01"}]),
         "1 monitoring photo before planting (2024-12-05). Window: 2025-06-19 to 2025-10-17."),
        ("C2", "no_planting_date__has_monitoring_photos",
         dict(diary={"crop": "rice"}, photos=[{"category": "Dry", "capture_date": "2025-07-01"}]),
         "1 dated monitoring photo, but no planting date in the field diary."),
        ("C3", "planting_outside_window", dict(diary={"planting_date": "2025-09-15"}),
         "Planted 2025-09-15, but the Wet Crop 2025 planting window is 2025-05-02 to 2025-08-30."),
        ("C3", "no_planting_date", dict(diary={}), "No planting date in the field diary."),
        ("C4", "straw_not_before_planting", dict(diary=D),
         "Straw management 2025-06-25 is 6 days after planting (2025-06-19); it must be before."),
        ("C4", "no_planting_date__has_straw_date", dict(diary={"straw_management_date": "2025-06-01"}),
         "Straw management on 2025-06-01, but no planting date in the field diary."),
        ("C5", "applied_on_or_before_planting",
         dict(diary=D, fert=[{"application_id": 1, "applied_date": "2025-06-19"}, {"application_id": 2, "applied_date": "2025-07-10"}]),
         "Fertilizer applied on 2025-06-19, on or before planting (2025-06-19); it must be after."),
        ("C5", "applications_out_of_sequence",
         dict(diary=D, fert=[{"application_id": 1, "applied_date": "2025-07-20"}, {"application_id": 2, "applied_date": "2025-07-10"}]),
         "A later-recorded application is dated 2025-07-10, before the previous one (2025-07-20)."),
        ("C5", "no_planting_date__has_fertilizer",
         dict(diary={}, fert=[{"application_id": 1, "applied_date": "2025-07-20"}, {"application_id": 2, "applied_date": "2025-07-20"}]),
         "1 dated fertilizer application, but no planting date in the field diary."),
    ],
)
def test_every_issue_case_gets_a_specific_sentence(rule, case, kwargs, expected):
    assert _s(rule, case, **kwargs) == expected


def test_unknown_case_falls_back_to_the_rule_reason():
    assert _s("C9", "whatever") == "FALLBACK"
