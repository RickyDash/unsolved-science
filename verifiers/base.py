#!/usr/bin/env python3
"""Universal Verifier Plugin Interface for unsolvedscience.org (all 6 scientific domains).

Every domain verifier inherits from `DomainVerifier` and implements:
  verify(problem_id: str, submission_dir: pathlib.Path) -> VerificationResult

Golden Rule enforced by VerificationResult:
  - Intermediate lemmas or modified statements earn 0 points and NEVER mark a problem Solved.
  - A problem transitions to "solved" ONLY when:
      verdict == "PASS"
      AND strictly_beats_record is True
      AND not is_intermediate_or_modified
"""
from __future__ import annotations

import abc
import pathlib
from dataclasses import dataclass, field
from typing import Any, Literal

VerdictStatus = Literal["PASS", "FAIL"]


@dataclass
class VerificationResult:
    problem_id: str
    domain_plugin: str
    verdict: VerdictStatus
    metric_name: str
    metric_value: float | None = None
    record_threshold: float | None = None
    higher_is_better: bool = True
    delta_vs_record: float | None = None
    strictly_beats_record: bool = False
    is_intermediate_or_modified: bool = False
    logs: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.verdict not in ("PASS", "FAIL"):
            raise ValueError(f"verdict must be 'PASS' or 'FAIL', got {self.verdict!r}")
        if self.metric_value is not None and self.record_threshold is not None:
            raw_delta = float(self.metric_value) - float(self.record_threshold)
            self.delta_vs_record = round(raw_delta, 8)
            if self.higher_is_better:
                self.strictly_beats_record = float(self.metric_value) > float(self.record_threshold)
            else:
                self.strictly_beats_record = float(self.metric_value) < float(self.record_threshold)
        # Golden Rule: intermediate lemmas or modified statements ALWAYS fail full-solution gate
        if self.is_intermediate_or_modified:
            self.strictly_beats_record = False
            self.verdict = "FAIL"

    @property
    def can_mark_solved(self) -> bool:
        return (
            self.verdict == "PASS"
            and self.strictly_beats_record
            and not self.is_intermediate_or_modified
        )

    @property
    def points_eligible(self) -> bool:
        return self.can_mark_solved

    def to_dict(self) -> dict[str, Any]:
        return {
            "problem_id": self.problem_id,
            "domain_plugin": self.domain_plugin,
            "verdict": self.verdict,
            "can_mark_solved": self.can_mark_solved,
            "points_eligible": self.points_eligible,
            "metric_name": self.metric_name,
            "metric_value": self.metric_value,
            "record_threshold": self.record_threshold,
            "higher_is_better": self.higher_is_better,
            "delta_vs_record": self.delta_vs_record,
            "strictly_beats_record": self.strictly_beats_record,
            "is_intermediate_or_modified": self.is_intermediate_or_modified,
            "logs": self.logs,
            "details": self.details,
        }


class DomainVerifier(abc.ABC):
    """Abstract base class implemented by all 6 scientific domain verifiers."""

    name: str = "base"
    domains: tuple[str, ...] = ()

    @abc.abstractmethod
    def verify(self, problem_id: str, submission_dir: pathlib.Path) -> VerificationResult:
        """Deterministically verify a submission directory against the target problem."""
        raise NotImplementedError
