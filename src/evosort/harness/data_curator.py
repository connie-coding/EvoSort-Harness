"""Trajectory Data Curator for Model-Layer Post-Training (LeRobot / RECAP-style).

Filters execution trajectories, assigns advantage tags (positive for clean/recovered successes,
negative for unresolved failures — inspired by π*0.6 RECAP), and exports a structured
training manifest ready for H100 LoRA post-training.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Sequence

import numpy as np

from evosort.schema import EpisodeResult, StepTelemetry


class TrajectoryDataCurator:
    """Collects, filters, and exports self-evolution trajectories."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)
        self.traj_dir = self.output_dir / "curated_trajectories"
        self.traj_dir.mkdir(parents=True, exist_ok=True)
        self.manifest_path = self.traj_dir / "manifest.jsonl"

    def evaluate_and_save(
        self,
        result: EpisodeResult,
        frames: Sequence[np.ndarray],
        telemetry: Sequence[StepTelemetry],
    ) -> EpisodeResult:
        """Assign RECAP-style advantage tag and persist valuable trajectories."""
        # Tagging rule:
        # - Recovered after failure -> high-value POSITIVE recovery trajectory (curate for LoRA!)
        # - Clean success -> POSITIVE baseline anchor trajectory
        # - Unresolved failure -> NEGATIVE hard-example trajectory (for advantage-conditioned / critic training)
        if result.success and result.recovered_from_failure:
            result.advantage_tag = "positive_recovery"
            result.curated_for_finetune = True
        elif result.success:
            result.advantage_tag = "positive"
            result.curated_for_finetune = True
        else:
            result.advantage_tag = "negative"
            result.curated_for_finetune = False

        # Persist compact trajectory bundle (states + actions + advantage tag)
        npz_path = self.traj_dir / f"{result.episode_id}.npz"
        actions = np.array([t.action for t in telemetry], dtype=np.float32) if telemetry else np.zeros((0, 7), dtype=np.float32)
        eef_pos = np.array([t.eef_pos for t in telemetry], dtype=np.float32) if telemetry else np.zeros((0, 3), dtype=np.float32)
        gripper = np.array([t.gripper_qpos for t in telemetry], dtype=np.float32) if telemetry else np.zeros((0, 2), dtype=np.float32)

        # Save downsampled frames (every 5th step) to keep disk footprint tidy
        sampled_frames = np.array(frames[::5], dtype=np.uint8) if frames else np.zeros((0, 1, 1, 3), dtype=np.uint8)
        np.savez_compressed(
            npz_path,
            actions=actions,
            eef_pos=eef_pos,
            gripper_qpos=gripper,
            sampled_frames=sampled_frames,
        )

        record = {
            "episode_id": result.episode_id,
            "suite": result.suite,
            "task_id": result.task_id,
            "task_name": result.task_name,
            "instruction": result.instruction,
            "fault_name": result.fault_name,
            "mode": result.mode,
            "success": result.success,
            "recovered_from_failure": result.recovered_from_failure,
            "advantage_tag": result.advantage_tag,
            "curated_for_finetune": result.curated_for_finetune,
            "num_steps": result.total_steps,
            "npz_path": str(npz_path),
            "failure_type": result.diagnosis.failure_type.value if result.diagnosis else "NONE",
            "recommended_fix_layer": result.diagnosis.recommended_fix_layer.value if result.diagnosis else "NONE",
        }
        with self.manifest_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        return result
