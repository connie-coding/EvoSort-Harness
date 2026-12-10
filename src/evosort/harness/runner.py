"""Closed-loop EvoSort Agent Harness Runner.

Executes a VLA policy inside an EmbodiedEnv under nominal or fault-injected conditions:
  Execute -> Online Monitor -> (Optional) Harness Recovery -> End-of-Episode Auto-Eval
  -> VLM Failure Diagnosis -> Trajectory Curation & Reporting.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

from evosort.envs.base import EmbodiedEnv
from evosort.harness.data_curator import TrajectoryDataCurator
from evosort.harness.diagnostician import FailureDiagnostician, build_keyframe_strip
from evosort.harness.evaluator import ExecutionMonitor
from evosort.harness.recovery_router import RecoveryRouter
from evosort.policies.base import VLAPolicy
from evosort.schema import (
    EpisodeResult,
    FailureType,
    RecoveryAction,
    StepTelemetry,
    SuiteMetrics,
)


def _save_mp4(frames: Sequence[np.ndarray], out_path: Path, fps: int = 20) -> str:
    import imageio.v2 as imageio

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with imageio.get_writer(str(out_path), fps=fps, codec="libx264", quality=7) as writer:
        for fr in frames:
            writer.append_data(np.asarray(fr, dtype=np.uint8))
    return str(out_path)


class EvoSortHarnessRunner:
    """Runs baseline or harness-assisted evaluation episodes with full observability."""

    def __init__(
        self,
        policy: VLAPolicy,
        output_dir: str | Path = "results",
        monitor: Optional[ExecutionMonitor] = None,
        router: Optional[RecoveryRouter] = None,
        diagnostician: Optional[FailureDiagnostician] = None,
        curator: Optional[TrajectoryDataCurator] = None,
        max_recoveries_per_episode: int = 2,
        save_videos: bool = True,
        save_keyframe_strips: bool = True,
    ) -> None:
        self.policy = policy
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.monitor = monitor or ExecutionMonitor()
        self.router = router or RecoveryRouter()
        self.diagnostician = diagnostician or FailureDiagnostician(backend="telemetry_hybrid")
        self.curator = curator or TrajectoryDataCurator(self.output_dir)
        self.max_recoveries = max_recoveries_per_episode
        self.save_videos = save_videos
        self.save_keyframe_strips = save_keyframe_strips

    def run_episode(
        self,
        env: EmbodiedEnv,
        suite: str,
        task_id: int,
        init_state_idx: int,
        fault_name: str,
        mode: str = "harness",
        max_steps: int = 280,
        run_vlm_diagnosis_inline: bool = True,
    ) -> tuple[EpisodeResult, List[np.ndarray], List[StepTelemetry]]:
        """Execute one full episode in either `baseline` or `harness` mode."""
        t0 = time.time()
        obs = env.reset(init_state_idx=init_state_idx)
        home_eef_pos = obs.eef_pos.copy()
        self.policy.reset()
        self.monitor.reset()

        instruction = env.instruction
        active_instruction = instruction
        frames: List[np.ndarray] = [obs.agentview_rgb.copy()]
        telemetry: List[StepTelemetry] = []
        recovery_history: List[RecoveryAction] = []
        success = False

        step = 0
        while step < max_steps:
            action = self.policy.select_action(obs, active_instruction)
            obs, reward, done, info = env.step(action)
            frames.append(obs.agentview_rgb.copy())

            is_grasping = self.monitor.estimate_grasping(obs.gripper_qpos, float(action[6]))
            telemetry.append(
                StepTelemetry(
                    step=step,
                    gripper_qpos=obs.gripper_qpos.tolist(),
                    eef_pos=obs.eef_pos.tolist(),
                    action=action.tolist(),
                    action_norm=float(np.linalg.norm(action[:6])),
                    is_grasping_heuristic=is_grasping,
                    reward=reward,
                    info=info,
                )
            )
            step += 1

            if env.check_success():
                success = True
                break
            if done:
                break

            # Online Agent Harness monitoring & intervention
            if mode == "harness" and len(recovery_history) < self.max_recoveries:
                should_intervene, anomaly_type, reason = self.monitor.check_online_anomaly(telemetry)
                if should_intervene:
                    plan = self.router.plan_online_recovery(
                        failure_type=anomaly_type,
                        trigger_step=step,
                        original_instruction=instruction,
                        recovery_count=len(recovery_history),
                    )
                    plan.reason = f"{reason} -> {plan.reason}"
                    recovery_history.append(plan)

                    # Execute closed-loop in-distribution Home-Pose Reset primitive (v2)
                    max_reset_steps = max(24, plan.reset_steps)
                    for r_idx in range(max_reset_steps):
                        if step >= max_steps:
                            break
                        r_act, reached_home = self.router.compute_home_reset_action(
                            obs.eef_pos, home_eef_pos, phase_step=r_idx
                        )
                        obs, r_rew, r_done, r_info = env.step(r_act, apply_fault=False)
                        r_info["harness_recovery"] = f"{plan.strategy}_home_pctrl"
                        frames.append(obs.agentview_rgb.copy())
                        telemetry.append(
                            StepTelemetry(
                                step=step,
                                gripper_qpos=obs.gripper_qpos.tolist(),
                                eef_pos=obs.eef_pos.tolist(),
                                action=r_act.tolist(),
                                action_norm=float(np.linalg.norm(r_act[:6])),
                                is_grasping_heuristic=False,
                                reward=r_rew,
                                info=r_info,
                            )
                        )
                        step += 1
                        if env.check_success():
                            success = True
                            break
                        if reached_home:
                            break
                    if success:
                        break

                    # Flush VLA action chunk buffer & update active instruction
                    self.policy.reset()
                    if plan.new_instruction:
                        active_instruction = plan.new_instruction

        elapsed = time.time() - t0
        ep_id = f"{mode}_{fault_name}_{suite}_t{task_id}_s{init_state_idx}"

        video_path = None
        if self.save_videos:
            video_path = _save_mp4(frames, self.output_dir / "videos" / f"{ep_id}.mp4")

        strip_path = None
        if self.save_keyframe_strips and (not success or len(recovery_history) > 0):
            strip_path = str(self.output_dir / "keyframes" / f"{ep_id}_strip.png")
            build_keyframe_strip(frames, num_keyframes=4, save_path=strip_path)

        diagnosis = None
        if not success and run_vlm_diagnosis_inline:
            diagnosis = self.diagnostician.diagnose(
                frames=frames,
                telemetry=telemetry,
                instruction=instruction,
                save_strip_path=strip_path,
            )

        result = EpisodeResult(
            episode_id=ep_id,
            suite=suite,
            task_id=task_id,
            task_name=env.task_name,
            instruction=instruction,
            fault_name=fault_name,
            mode=mode,
            success=success,
            total_steps=step,
            elapsed_sec=round(elapsed, 2),
            num_recoveries_triggered=len(recovery_history),
            recovered_from_failure=bool(success and len(recovery_history) > 0),
            diagnosis=diagnosis,
            recovery_history=recovery_history,
            video_path=video_path,
            keyframe_strip_path=strip_path,
        )
        result = self.curator.evaluate_and_save(result, frames, telemetry)
        return result, frames, telemetry

    @staticmethod
    def aggregate_metrics(suite_label: str, results: Sequence[EpisodeResult]) -> SuiteMetrics:
        n = len(results)
        succ = [r for r in results if r.success]
        sr = len(succ) / n if n > 0 else 0.0
        avg_steps = float(np.mean([r.total_steps for r in succ])) if succ else 0.0
        rec_triggers = sum(r.num_recoveries_triggered for r in results)
        rec_count = sum(1 for r in results if r.recovered_from_failure)

        fail_counter: Counter[str] = Counter()
        layer_counter: Counter[str] = Counter()
        for r in results:
            if not r.success and r.diagnosis is not None:
                fail_counter[r.diagnosis.failure_type.value] += 1
                layer_counter[r.diagnosis.recommended_fix_layer.value] += 1
            elif not r.success:
                fail_counter[FailureType.UNKNOWN.value] += 1

        return SuiteMetrics(
            suite_label=suite_label,
            num_episodes=n,
            success_count=len(succ),
            success_rate=round(sr, 4),
            avg_steps_success=round(avg_steps, 1),
            recovery_triggers=rec_triggers,
            recovered_count=rec_count,
            failure_breakdown=dict(fail_counter),
            fix_layer_breakdown=dict(layer_counter),
        )

    @staticmethod
    def save_run_report(
        out_path: str | Path,
        metrics: SuiteMetrics,
        results: Sequence[EpisodeResult],
        metadata: Optional[Dict] = None,
    ) -> None:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "metadata": metadata or {},
            "metrics": metrics.__dict__,
            "episodes": [r.to_dict() for r in results],
        }
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
