#!/usr/bin/env python3
"""Run EvoSort-Harness evaluation (baseline or harness mode) on LIBERO with optional fault injection
and post-rollout Qwen2.5-VL failure diagnosis.

Example:
  python scripts/run_eval_loop.py \
    --policy-type pi05 --pretrained lerobot/pi05_libero_finetuned \
    --suite libero_object --task-ids 0 1 2 --episodes-per-task 2 \
    --fault grasp_slip --mode harness --vlm-backend qwen25_vl_local
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
from pathlib import Path
from typing import List

import yaml

# Allow running without editable install
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from evosort.envs.libero_env import LiberoEmbodiedEnv
from evosort.harness.data_curator import TrajectoryDataCurator
from evosort.harness.diagnostician import FailureDiagnostician
from evosort.harness.evaluator import ExecutionMonitor
from evosort.harness.recovery_router import RecoveryRouter
from evosort.harness.runner import EvoSortHarnessRunner
from evosort.policies.lerobot_policy import LeRobotVLAPolicy
from evosort.policies.openpi_client import OpenPiWebSocketPolicy
from evosort.schema import EpisodeResult, FaultConfig


def load_fault_config(fault_name: str) -> FaultConfig:
    fault_file = REPO_ROOT / "configs" / "fault_suites.yaml"
    with fault_file.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)["fault_suites"]
    if fault_name not in data:
        raise ValueError(f"Unknown fault '{fault_name}'. Available: {list(data.keys())}")
    return FaultConfig(**data[fault_name])


def main() -> None:
    parser = argparse.ArgumentParser(description="Run EvoSort-Harness VLA evaluation.")
    parser.add_argument("--policy-type", default="pi05", choices=["pi05", "pi0", "smolvla", "openpi_ws"])
    parser.add_argument("--pretrained", default="lerobot/pi05_libero_finetuned")
    parser.add_argument("--openpi-host", default="127.0.0.1")
    parser.add_argument("--openpi-port", type=int, default=8000)
    parser.add_argument("--n-action-steps", type=int, default=10)
    parser.add_argument("--suite", default="libero_object")
    parser.add_argument("--task-ids", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--episodes-per-task", type=int, default=2)
    parser.add_argument("--fault", default="clean")
    parser.add_argument("--mode", default="harness", choices=["baseline", "harness"])
    parser.add_argument("--max-steps", type=int, default=280)
    parser.add_argument("--max-recoveries", type=int, default=2)
    parser.add_argument("--vlm-backend", default="qwen25_vl_local", choices=["qwen25_vl_local", "openai_api", "telemetry_hybrid"])
    parser.add_argument("--vlm-model", default="Qwen/Qwen2.5-VL-7B-Instruct")
    parser.add_argument("--output-dir", default="results/run_default")
    parser.add_argument("--no-videos", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fault_cfg = load_fault_config(args.fault)
    max_steps = fault_cfg.max_steps_override or args.max_steps

    print(f"[EvoSort] Loading policy: {args.policy_type} ({args.pretrained})")
    if args.policy_type == "openpi_ws":
        policy = OpenPiWebSocketPolicy(host=args.openpi_host, port=args.openpi_port)
    else:
        policy = LeRobotVLAPolicy(
            pretrained_path=args.pretrained,
            policy_type=args.policy_type,
            device="cuda",
            n_action_steps=args.n_action_steps,
        )

    # Run telemetry-only inline so VLA and Qwen2.5-VL never compete for GPU VRAM simultaneously
    runner = EvoSortHarnessRunner(
        policy=policy,
        output_dir=out_dir,
        monitor=ExecutionMonitor(),
        router=RecoveryRouter(),
        diagnostician=FailureDiagnostician(backend="telemetry_hybrid"),
        curator=TrajectoryDataCurator(out_dir),
        max_recoveries_per_episode=args.max_recoveries,
        save_videos=not args.no_videos,
        save_keyframe_strips=True,
    )

    results: List[EpisodeResult] = []
    failed_bundles = []

    for task_id in args.task_ids:
        env = LiberoEmbodiedEnv(
            suite_name=args.suite,
            task_id=task_id,
            image_size=256,
            flip_image=True,
            fault_config=fault_cfg,
            seed=args.seed + task_id,
        )
        print(f"\n[EvoSort] Task {task_id}: {env.task_name} | \"{env.instruction}\" | fault={args.fault} | mode={args.mode}")
        for ep_idx in range(args.episodes_per_task):
            res, frames, telemetry = runner.run_episode(
                env=env,
                suite=args.suite,
                task_id=task_id,
                init_state_idx=ep_idx,
                fault_name=args.fault,
                mode=args.mode,
                max_steps=max_steps,
                run_vlm_diagnosis_inline=(args.vlm_backend == "telemetry_hybrid"),
            )
            status = "SUCCESS" if res.success else "FAIL"
            rec_note = f" (recovered after {res.num_recoveries_triggered}x)" if res.recovered_from_failure else ""
            print(f"  - ep={ep_idx}: {status}{rec_note} | steps={res.total_steps} | time={res.elapsed_sec}s")
            results.append(res)
            if not res.success:
                failed_bundles.append((res, frames, telemetry))
        env.close()

    # Deferred batch VLM failure diagnosis (unload VLA first to keep peak VRAM low!)
    if failed_bundles and args.vlm_backend in ("qwen25_vl_local", "openai_api"):
        print(f"\n[EvoSort] Unloading VLA policy and running {args.vlm_backend} diagnosis on {len(failed_bundles)} failed episodes...")
        del policy
        del runner.policy
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

        vlm_diag = FailureDiagnostician(
            backend=args.vlm_backend,
            model_id=args.vlm_model,
            device="cuda",
        )
        for res, frames, telemetry in failed_bundles:
            diag = vlm_diag.diagnose(
                frames=frames,
                telemetry=telemetry,
                instruction=res.instruction,
                save_strip_path=res.keyframe_strip_path,
            )
            res.diagnosis = diag
            print(
                f"  [VLM Diag] {res.episode_id}: type={diag.failure_type.value} | "
                f"layer={diag.recommended_fix_layer.value} | cause={diag.root_cause}"
            )
        vlm_diag.unload()

    suite_label = f"{args.mode}_{args.fault}_{args.suite}"
    metrics = EvoSortHarnessRunner.aggregate_metrics(suite_label, results)
    report_path = out_dir / f"report_{args.mode}_{args.fault}.json"
    EvoSortHarnessRunner.save_run_report(
        out_path=report_path,
        metrics=metrics,
        results=results,
        metadata={
            "policy_type": args.policy_type,
            "pretrained": args.pretrained,
            "suite": args.suite,
            "task_ids": args.task_ids,
            "episodes_per_task": args.episodes_per_task,
            "fault": args.fault,
            "mode": args.mode,
            "vlm_backend": args.vlm_backend,
        },
    )

    print("\n================ SUMMARY ================")
    print(json.dumps(metrics.__dict__, indent=2, ensure_ascii=False))
    print(f"[EvoSort] Saved report -> {report_path}")


if __name__ == "__main__":
    main()
