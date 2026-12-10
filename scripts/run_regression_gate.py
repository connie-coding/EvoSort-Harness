#!/usr/bin/env python3
"""Run the EvoSort Automated Regression Gate (MERGE vs ROLLBACK) from evaluation JSON reports."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from evosort.regression.gate import RegressionGate


def _load_metrics(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))["metrics"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run EvoSort Regression Gate.")
    parser.add_argument("--standard-baseline", required=True)
    parser.add_argument("--standard-candidate", required=True)
    parser.add_argument("--fault-baseline", required=True)
    parser.add_argument("--fault-candidate", required=True)
    parser.add_argument("--baseline-name", default="vanilla_pi05_libero")
    parser.add_argument("--candidate-name", default="evosort_harness_v1")
    parser.add_argument("--max-std-drop", type=float, default=0.02)
    parser.add_argument("--min-fault-gain", type=float, default=0.05)
    parser.add_argument("--out-md", default="results/regression_report.md")
    parser.add_argument("--out-json", default="results/regression_report.json")
    args = parser.parse_args()

    std_base = _load_metrics(args.standard_baseline)
    std_cand = _load_metrics(args.standard_candidate)
    flt_base = _load_metrics(args.fault_baseline)
    flt_cand = _load_metrics(args.fault_candidate)

    gate = RegressionGate(
        max_allowed_standard_drop=args.max_std_drop,
        min_required_fault_gain=args.min_fault_gain,
    )
    report = gate.evaluate(
        baseline_name=args.baseline_name,
        candidate_name=args.candidate_name,
        standard_baseline_sr=std_base["success_rate"],
        standard_candidate_sr=std_cand["success_rate"],
        fault_baseline_sr=flt_base["success_rate"],
        fault_candidate_sr=flt_cand["success_rate"],
    )

    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    gate.write_markdown_report(
        report,
        args.out_md,
        extra_tables={
            "standard_baseline": std_base,
            "standard_candidate": std_cand,
            "fault_baseline": flt_base,
            "fault_candidate": flt_cand,
        },
    )

    print(f"\n[RegressionGate] Decision: {report.decision}")
    print(f"[RegressionGate] {report.reason}")
    print(f"[RegressionGate] Wrote {args.out_md} and {args.out_json}")


if __name__ == "__main__":
    main()
