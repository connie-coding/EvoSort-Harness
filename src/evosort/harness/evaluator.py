"""Online Execution Monitor and Auto-Evaluator.

Combines physical simulation telemetry (EEF displacement, gripper width transitions,
stagnation detection) with task completion checks to trigger timely Harness interventions.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from evosort.schema import FailureType, StepTelemetry


class ExecutionMonitor:
    """Tracks step-by-step robot telemetry to detect runtime anomalies online."""

    def __init__(
        self,
        stagnation_window: int = 40,
        stagnation_eef_thresh: float = 0.015,
        min_step_before_trigger: int = 155,
        min_grasp_confirm_steps: int = 6,
    ) -> None:
        self.stagnation_window = stagnation_window
        self.stagnation_eef_thresh = stagnation_eef_thresh
        self.min_step_before_trigger = min_step_before_trigger
        self.min_grasp_confirm_steps = min_grasp_confirm_steps
        self._was_holding_object: bool = False
        self._grasp_confirm_count: int = 0
        self._peak_eef_z_while_holding: float = 0.0
        self._last_trigger_step: int = -999

    def reset(self) -> None:
        self._was_holding_object = False
        self._grasp_confirm_count = 0
        self._peak_eef_z_while_holding = 0.0
        self._last_trigger_step = -999

    @staticmethod
    def estimate_grasping(gripper_qpos: np.ndarray, action_gripper: float) -> bool:
        """Heuristic grasp detector from Franka Panda finger joint positions.

        In robosuite/LIBERO, Panda gripper_qpos has 2 fingers (~0.04 open, ~0.00 fully closed).
        An object held between fingers typically yields an intermediate width (0.005..0.036)
        while the gripper command is closing (action_gripper > 0.2).
        """
        width = float(np.abs(gripper_qpos[0]) + np.abs(gripper_qpos[1])) / 2.0
        return (action_gripper > 0.2) and (0.005 < width < 0.036)

    def check_online_anomaly(
        self,
        telemetry: List[StepTelemetry],
        cooldown_steps: int = 65,
    ) -> Tuple[bool, FailureType, str]:
        """Inspect recent telemetry and decide whether to trigger an online Harness intervention."""
        if len(telemetry) < self.min_step_before_trigger:
            if telemetry and telemetry[-1].is_grasping_heuristic:
                self._grasp_confirm_count += 1
                if self._grasp_confirm_count >= self.min_grasp_confirm_steps:
                    self._was_holding_object = True
            return False, FailureType.NONE, ""

        cur = telemetry[-1]
        if cur.step - self._last_trigger_step < cooldown_steps:
            return False, FailureType.NONE, ""

        if cur.is_grasping_heuristic:
            self._grasp_confirm_count += 1
            if self._grasp_confirm_count >= self.min_grasp_confirm_steps:
                self._was_holding_object = True
                self._peak_eef_z_while_holding = max(self._peak_eef_z_while_holding, cur.eef_pos[2])
        elif not self._was_holding_object and len(telemetry) > 12:
            # Also detect prior confirmed grasp from trajectory history if called intermittently
            prior_grasp_steps = sum(1 for t in telemetry[:-8] if t.is_grasping_heuristic)
            if prior_grasp_steps >= self.min_grasp_confirm_steps:
                self._was_holding_object = True

        # 1. Detect mid-transfer grasp slip purely from real-robot-observable proprioception
        #    (no simulator/injector oracle signals): previously confirmed holding an object,
        #    then gripper fingers snap completely shut (empty) while still commanding close.
        if self._was_holding_object and len(telemetry) >= 12:
            recent = telemetry[-8:]
            still_holding = any(t.is_grasping_heuristic for t in recent)
            cur_width = float(abs(cur.gripper_qpos[0]) + abs(cur.gripper_qpos[1])) / 2.0
            if not still_holding and cur_width < 0.0045 and cur.action[6] > 0.2:
                self._was_holding_object = False
                self._grasp_confirm_count = 0
                self._last_trigger_step = cur.step
                return (
                    True,
                    FailureType.GRASP_SLIP,
                    f"Detected grasp slip/drop around step {cur.step} (empty closed gripper width={cur_width:.4f}m after lift).",
                )

        # 2. Detect stagnation / collision jam: EEF barely moved over stagnation_window
        if len(telemetry) >= self.stagnation_window:
            window = telemetry[-self.stagnation_window :]
            positions = np.array([t.eef_pos for t in window], dtype=np.float32)
            max_disp = float(np.linalg.norm(positions.max(axis=0) - positions.min(axis=0)))
            avg_action_norm = float(np.mean([t.action_norm for t in window]))
            if max_disp < self.stagnation_eef_thresh:
                self._last_trigger_step = cur.step
                # High commanded action but near-zero actual motion -> physical collision/jam
                if avg_action_norm > 0.25:
                    return (
                        True,
                        FailureType.OBSTACLE_COLLISION,
                        f"EEF jammed at step {cur.step}: disp={max_disp:.4f}m despite avg |a|={avg_action_norm:.2f}.",
                    )
                return (
                    True,
                    FailureType.TIMEOUT,
                    f"Policy stagnated at step {cur.step}: EEF displacement={max_disp:.4f}m over {self.stagnation_window} steps.",
                )

        # 3. Overtime empty-handed check: well past nominal ~135-step completion with no active grasp
        if cur.step >= max(165, self.min_step_before_trigger + 10) and len(telemetry) >= 60:
            if not any(t.is_grasping_heuristic for t in telemetry[-60:]):
                self._last_trigger_step = cur.step
                return (
                    True,
                    FailureType.TIMEOUT,
                    f"Overtime empty-handed drift at step {cur.step} (no grasp in last 60 steps).",
                )

        return False, FailureType.NONE, ""
