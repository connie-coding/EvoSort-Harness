"""Automated Regression Gate: evaluates Standard Suite + Fault Suite to decide MERGE vs ROLLBACK."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict

from evosort.schema import RegressionReport


class RegressionGate:
    """Enforces non-regression on nominal tasks and meaningful gain on failure recovery tasks."""

    def __init__(
        self,
        max_allowed_standard_drop: float = 0.02,
        min_required_fault_gain: float = 0.05,
    ) -> None:
        self.max_allowed_standard_drop = max_allowed_standard_drop
        self.min_required_fault_gain = min_required_fault_gain

    def evaluate(
        self,
        baseline_name: str,
        candidate_name: str,
        standard_baseline_sr: float,
        standard_candidate_sr: float,
        fault_baseline_sr: float,
        fault_candidate_sr: float,
    ) -> RegressionReport:
        std_delta = round(standard_candidate_sr - standard_baseline_sr, 4)
        fault_delta = round(fault_candidate_sr - fault_baseline_sr, 4)

        std_ok = std_delta >= -self.max_allowed_standard_drop
        fault_ok = fault_delta >= self.min_required_fault_gain

        if std_ok and fault_ok:
            decision = "MERGE"
            reason = (
                f"PASSED: Fault suite improved by +{fault_delta*100:.1f}% "
                f"(>= +{self.min_required_fault_gain*100:.1f}%) with standard suite delta {std_delta*100:+.1f}% "
                f"(within -{self.max_allowed_standard_drop*100:.1f}% tolerance)."
            )
        elif not std_ok:
            decision = "ROLLBACK"
            reason = (
                f"FAILED (REGRESSION): Standard nominal suite regressed by {std_delta*100:+.1f}% "
                f"(exceeds max allowed drop -{self.max_allowed_standard_drop*100:.1f}%). Rollback triggered."
            )
        else:
            decision = "ROLLBACK"
            reason = (
                f"FAILED (INSUFFICIENT GAIN): Fault suite gain {fault_delta*100:+.1f}% is below "
                f"minimum threshold +{self.min_required_fault_gain*100:.1f}%. Rollback triggered."
            )

        return RegressionReport(
            candidate_name=candidate_name,
            baseline_name=baseline_name,
            standard_baseline_sr=round(standard_baseline_sr, 4),
            standard_candidate_sr=round(standard_candidate_sr, 4),
            standard_delta=std_delta,
            fault_baseline_sr=round(fault_baseline_sr, 4),
            fault_candidate_sr=round(fault_candidate_sr, 4),
            fault_delta=fault_delta,
            max_allowed_standard_drop=self.max_allowed_standard_drop,
            min_required_fault_gain=self.min_required_fault_gain,
            decision=decision,
            reason=reason,
            timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    @staticmethod
    def write_markdown_report(
        report: RegressionReport,
        out_path: str | Path,
        extra_tables: Dict[str, Dict] | None = None,
    ) -> None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        badge = "✅ MERGE APPROVED" if report.decision == "MERGE" else "⛔ ROLLBACK TRIGGERED"

        lines = [
            f"# EvoSort Regression Gate Report — {badge}",
            "",
            f"- **Timestamp**: {report.timestamp}",
            f"- **Baseline**: `{report.baseline_name}`",
            f"- **Candidate**: `{report.candidate_name}`",
            f"- **Decision**: **{report.decision}**",
            f"- **Rationale**: {report.reason}",
            "",
            "## Summary Comparison",
            "",
            "| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |",
            "| :--- | :---: | :---: | :---: | :---: | :---: |",
            f"| **Standard Nominal Suite** | {report.standard_baseline_sr*100:.1f}% | {report.standard_candidate_sr*100:.1f}% | {report.standard_delta*100:+.1f}% | ≥ -{report.max_allowed_standard_drop*100:.1f}% | {'✅ PASS' if report.standard_delta >= -report.max_allowed_standard_drop else '❌ FAIL'} |",
            f"| **Logistics Fault Suite** | {report.fault_baseline_sr*100:.1f}% | {report.fault_candidate_sr*100:.1f}% | {report.fault_delta*100:+.1f}% | ≥ +{report.min_required_fault_gain*100:.1f}% | {'✅ PASS' if report.fault_delta >= report.min_required_fault_gain else '❌ FAIL'} |",
            "",
        ]

        if extra_tables:
            lines.append("## Breakdown by Suite")
            lines.append("")
            lines.append("```json")
            lines.append(json.dumps(extra_tables, indent=2, ensure_ascii=False))
            lines.append("```")

        out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
