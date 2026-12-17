from __future__ import annotations

from enum import StrEnum
from typing import Any, Union

from pydantic import BaseModel, Field, field_validator, model_validator


class FieldRef(BaseModel):
    """Reference to a canonical field, e.g. "diaries.planting_date"."""

    field: str


class Literal(BaseModel):
    value: Any


class ExpressionNode(BaseModel):
    operator: str
    args: list["Arg"] = Field(default_factory=list)
    params: dict[str, Any] = Field(default_factory=dict)


Arg = Union[ExpressionNode, FieldRef, Literal]
ExpressionNode.model_rebuild()



class RuleStatus(StrEnum):
    DRAFT = "DRAFT"
    TESTED = "TESTED"
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"


class MissingDataPolicy(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    REVIEW = "REVIEW"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class CaseOutcome(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    REVIEW = "REVIEW"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class RuleCase(BaseModel):
    """One row of a decision-table rule: when `when` is True, the rule's result
    is `result`. Cases are checked in order and the first match wins.
    `action` is the follow-up for a reviewer (e.g. "confirm the crop with the
    farmer..."); `note` is extra guidance (e.g. how the Field Diary entry form
    should treat the input). Both are stored with the rule, not yet surfaced."""

    id: str
    when: "Arg"
    result: CaseOutcome
    label: str
    action: str | None = None
    note: str | None = None


class Rule(BaseModel):
    rule_id: str
    name: str
    version: int = 1
    description: str
    scope: str = "field_season"
    required_inputs: list[str] = Field(default_factory=list)
    # A rule is EITHER a single boolean `expression` (True = PASS, False = FAIL,
    # unknown = `missing_data`) OR an ordered decision table of `cases`, for
    # rules with more than two outcomes (see rules/C1.yaml). Unmatched -> default.
    expression: ExpressionNode | None = None
    cases: list[RuleCase] | None = None
    default_result: CaseOutcome = CaseOutcome.PASS
    default_label: str | None = None
    missing_data: MissingDataPolicy = MissingDataPolicy.REVIEW
    parameters: dict[str, Any] = Field(default_factory=dict)
    status: RuleStatus = RuleStatus.DRAFT
    source_text: str | None = None
    created_at: str | None = None
    activated_at: str | None = None

    @model_validator(mode="after")
    def _expression_xor_cases(self) -> "Rule":
        if (self.expression is None) == (not self.cases):
            raise ValueError("a rule needs exactly one of `expression` or a non-empty `cases` list")
        return self

    @field_validator("version")
    @classmethod
    def _version_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("version must be >= 1")
        return v

RuleCase.model_rebuild()
