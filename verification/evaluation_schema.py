from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator


class Dimension(StrEnum):
    INTENT_ALIGNMENT = "intent_alignment"
    COMPLETENESS = "implementation_completeness"
    BEHAVIOURAL_CHANGES = "unintended_behavioural_changes"
    GUARANTEES = "business_guarantees"
    ARCHITECTURE = "architectural_consistency"
    REGRESSIONS = "regression_risks"
    MEMORY = "project_memory_consistency"
    CRITERIA = "acceptance_criteria_gaps"
    VERIFICATION = "independent_verification_gaps"


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: Dimension
    assessment: Literal["ALIGNED", "NEEDS_ATTENTION", "MISALIGNED", "INSUFFICIENT_EVIDENCE"]
    severity: Literal["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
    basis: Literal["OBSERVED", "POTENTIAL_RISK", "ASSUMPTION"]
    explanation: str
    supporting_evidence: str
    source_references: list[str]
    reviewer_action: str

    @model_validator(mode="after")
    def bounded_text(self):
        for field in (self.explanation, self.supporting_evidence, self.reviewer_action):
            if not field.strip() or len(field) > 600:
                raise ValueError("finding text must be between 1 and 600 characters")
        if len(self.source_references) > 4 or any(len(ref) > 200 for ref in self.source_references):
            raise ValueError("finding source references exceed the limit")
        return self


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    findings: list[Finding]

    @model_validator(mode="after")
    def complete_dimensions(self):
        if len(self.findings) != len(Dimension) or {f.dimension for f in self.findings} != set(
            Dimension
        ):
            raise ValueError("expected exactly one finding per evaluation dimension")
        return self
