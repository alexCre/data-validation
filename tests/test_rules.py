"""Rule tests (C1-C5, the full rule set) against the real loaded dataset. Counts are locked in as a
regression baseline (captured from the original Aug-2026 Pangasinan export,
pinned in tests/baseline_data.py so newer exports don't shift them) rather
than invented synthetic expectations, per the "no fabricated data" decision -
each count was independently derived by re-deriving the underlying SQL and
cross-checked, not just copy-pasted from a first run.
"""

from collections import Counter

import pytest

import validation.operators  # noqa: F401
from tests.baseline_data import baseline_connection
from validation.dsl.loader import load_all_rules
from validation.engine import run_batch
from validation.result_models import ResultStatus


@pytest.fixture(scope="module")
def con():
    return baseline_connection()


@pytest.fixture(scope="module")
def rules():
    return load_all_rules()


@pytest.fixture(scope="module")
def results(con, rules):
    return run_batch(con, rules, validation_run_id="test-run")


def _counts(results, rule_id):
    from collections import Counter

    return Counter(r.result for r in results if r.rule_id == rule_id)


def test_all_rows_covered_by_every_rule(results, con, rules):
    # Rule count isn't hardcoded: rules/*.yaml can grow over time as custom
    # rules get promoted via the Rules page (see app/components/state.py's
    # promote_custom_rule), so this checks against whatever's actually there.
    lot_season_count = con.execute(
        "SELECT COUNT(*) FROM (SELECT DISTINCT lot_id, season_id FROM lots)"
    ).fetchone()[0]
    assert lot_season_count == 32233
    assert len(results) == lot_season_count * len(rules)


def test_c1_crop_verification(results):
    """Rule 1 (decision table). Cross-checked against an independent SQL
    implementation of the same diagram on this baseline. The FAIL cases also
    equal the retired C2 (294) and C3 (1) failures they replace."""
    counts = _counts(results, "C1")
    assert counts[ResultStatus.PASS] == 30005
    assert counts[ResultStatus.FAIL] == 295
    assert counts[ResultStatus.REVIEW] == 1933
    cases = Counter(r.observations["case"] for r in results if r.rule_id == "C1")
    assert cases == {
        "default": 30005,
        "diary_rice__photo_non_rice": 294,
        "diary_non_rice__photo_rice": 1,
        "no_diary__photo_rice": 1933,
    }


def test_c2_monitoring_photo_date_window(results):
    """Rule 2 (decision table). Cross-checked against an independent SQL
    implementation on this baseline (replaces the retired C4)."""
    counts = _counts(results, "C2")
    assert counts[ResultStatus.PASS] == 29496
    assert counts[ResultStatus.FAIL] == 824
    assert counts[ResultStatus.REVIEW] == 1913


def test_c3_planting_date_window(results):
    """Rule 3 (decision table). Cross-checked against an independent SQL
    implementation on this baseline (replaces the retired C7)."""
    counts = _counts(results, "C3")
    assert counts[ResultStatus.PASS] == 22388
    assert counts[ResultStatus.FAIL] == 497
    assert counts[ResultStatus.REVIEW] == 9348


def test_c4_straw_management_date(results):
    """Rule 4 (decision table). Cross-checked against an independent SQL
    implementation on this baseline (replaces the retired C6)."""
    counts = _counts(results, "C4")
    assert counts[ResultStatus.PASS] == 31757
    assert counts[ResultStatus.FAIL] == 475
    assert counts[ResultStatus.REVIEW] == 1


def test_c5_fertilizer_application_date(results):
    """Rule 5 (decision table). Cross-checked against an independent SQL
    implementation on this baseline (replaces the retired C8 and C9)."""
    counts = _counts(results, "C5")
    assert counts[ResultStatus.PASS] == 31184
    assert counts[ResultStatus.FAIL] == 1048
    assert counts[ResultStatus.REVIEW] == 1
