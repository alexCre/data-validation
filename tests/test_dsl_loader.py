import validation.operators  # noqa: F401  (registers all operators)
from validation.dsl.loader import delete_rule_file, load_all_rules, load_rule_file, save_rule_file
from validation.models import ExpressionNode, FieldRef, Rule, RuleStatus

_MINIMAL_RULE_YAML = """
rule_id: C1
name: test rule
description: test
required_inputs: [diaries.planting_date, diaries.straw_management_date]
expression:
  operator: date_after
  args:
    - field: diaries.planting_date
    - field: diaries.straw_management_date
"""


def test_delete_rule_file_removes_it(tmp_path):
    (tmp_path / "C1.yaml").write_text(_MINIMAL_RULE_YAML)
    assert len(load_all_rules(rules_dir=tmp_path, validate=False)) == 1

    delete_rule_file("C1", rules_dir=tmp_path)

    assert load_all_rules(rules_dir=tmp_path, validate=False) == []


def test_delete_rule_file_missing_file_is_a_noop(tmp_path):
    delete_rule_file("C999", rules_dir=tmp_path)  # should not raise


def test_save_rule_file_round_trips(tmp_path):
    rule = Rule(
        rule_id="C10",
        name="Promoted rule",
        version=3,
        description="A promoted custom rule.",
        required_inputs=["diaries.planting_date", "diaries.straw_management_date"],
        expression=ExpressionNode(
            operator="date_after",
            args=[FieldRef(field="diaries.planting_date"), FieldRef(field="diaries.straw_management_date")],
        ),
        status=RuleStatus.ACTIVE,
        source_text="Planting date must be after straw management date.",
    )

    path = save_rule_file(rule, rules_dir=tmp_path)

    assert path == tmp_path / "C10.yaml"
    reloaded = load_rule_file(path, validate=True)
    assert reloaded.rule_id == "C10"
    assert reloaded.status == RuleStatus.ACTIVE
    assert reloaded.expression.operator == "date_after"
    assert reloaded.required_inputs == ["diaries.planting_date", "diaries.straw_management_date"]
    # source_text/created_at/activated_at aren't part of the promoted-file
    # shape (only the base pack's own fields are), so they reset on reload.
    assert reloaded.source_text is None


def test_catalog_reloads_when_a_catalog_file_changes(tmp_path, monkeypatch):
    """A hosted app can pull new files without restarting; the catalog must not
    keep serving the old content (Streamlit Cloud KeyError, Dec 2026)."""
    import os

    from catalog import loader as catalog_loader

    monkeypatch.setattr(catalog_loader, "CATALOG_DIR", tmp_path)
    f = tmp_path / "category_mappings.yaml"
    f.write_text("old_list: [a]\n")
    os.utime(f, ns=(1_000_000_000, 1_000_000_000))
    assert catalog_loader.load_category_mappings() == {"old_list": ["a"]}
    f.write_text("old_list: [a]\nnew_list: [b]\n")
    os.utime(f, ns=(2_000_000_000, 2_000_000_000))
    assert catalog_loader.load_category_mappings()["new_list"] == ["b"]


def test_unknown_mapping_reference_has_a_clear_error(tmp_path):
    import pytest

    from validation.dsl.loader import load_rule_file

    bad = tmp_path / "C98.yaml"
    bad.write_text(
        "rule_id: C98\nname: x\ndescription: x\nrequired_inputs: [photos]\n"
        "expression:\n  operator: in_set\n  args: [{field: diaries.crop}]\n"
        "  params: {values: $no_such_list}\n"
    )
    with pytest.raises(KeyError, match="no_such_list.*category_mappings.yaml"):
        load_rule_file(bad)
