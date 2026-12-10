"""Harness-vs-Model Recovery Router.

Translates detected anomalies / failure diagnoses into concrete online Harness actions
(safe lift reset + policy queue flush + subgoal rewrite) and tags whether the episode
should also be routed to Model-layer post-training.
"""

from __future__ import annotations

from typing import List

import numpy as np

from evosort.schema import FailureType, RecoveryAction


class RecoveryRouter:
    """Selects online recovery primitives and Harness-vs-Model routing policies."""

    def __init__(self, reset_lift_steps: int = 18) -> None:
        self.reset_lift_steps = reset_lift_steps

    def plan_online_recovery(
        self,
        failure_type: FailureType,
        trigger_step: int,
        original_instruction: str,
        recovery_count: int,
    ) -> RecoveryAction:
        """Choose an online recovery strategy given the failure mode."""
        if failure_type == FailureType.GRASP_SLIP:
            return RecoveryAction(
                strategy="reset_and_retry",
                trigger_step=trigger_step,
                new_instruction=original_instruction,
                reset_steps=self.reset_lift_steps,
                reason="Grasp slip detected: lift arm safely, open gripper, flush VLA chunk queue, and re-grasp.",
            )

        if failure_type == FailureType.OBSTACLE_COLLISION:
            return RecoveryAction(
                strategy="lift_and_realign",
                trigger_step=trigger_step,
                new_instruction=original_instruction,
                reset_steps=self.reset_lift_steps + 6,
                reason="Collision/jam detected: retract upward with lateral clearance and re-plan approach.",
            )

        # TIMEOUT / PLACEMENT_OFFSET
        return RecoveryAction(
            strategy="reset_and_retry",
            trigger_step=trigger_step,
            new_instruction=original_instruction,
            reset_steps=self.reset_lift_steps,
            reason=f"{failure_type.value} detected (attempt #{recovery_count + 1}): reset wrist pose and retry.",
        )

    @staticmethod
    def compute_home_reset_action(
        current_eef_pos: np.ndarray,
        home_eef_pos: np.ndarray,
        phase_step: int,
    ) -> tuple[np.ndarray, bool]:
        """Closed-loop proportional control returning the arm to its in-distribution home pose.

        Prevents pushing the wrist into OOD high altitudes where the VLA policy was never trained.
        Returns (7-DoF action, reached_home).
        """
        # Phase 1 (first 4 steps): open gripper & slight upward clearance so dropped object settles
        if phase_step < 4:
            return np.array([0.0, 0.0, 0.30, 0.0, 0.0, 0.0, -1.0], dtype=np.float32), False

        err = np.asarray(home_eef_pos, dtype=np.float32) - np.asarray(current_eef_pos, dtype=np.float32)
        dist = float(np.linalg.norm(err))
        if dist < 0.025:
            return np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0], dtype=np.float32), True

        delta = np.clip(err * 6.0, -0.65, 0.65)
        action = np.array([delta[0], delta[1], delta[2], 0.0, 0.0, 0.0, -1.0], dtype=np.float32)
        return action, False

    @staticmethod
    def generate_reset_primitive(strategy: str, reset_steps: int) -> List[np.ndarray]:
        """Generate a safe 7-DoF recovery motion sequence (lift up + open gripper + stabilize)."""
        actions: List[np.ndarray] = []
        open_steps = max(4, reset_steps // 3)
        lift_steps = max(6, reset_steps - open_steps)

        # Phase 1: open gripper cleanly so any jammed/misaligned contact releases
        for _ in range(open_steps):
            actions.append(np.array([0.0, 0.0, 0.25, 0.0, 0.0, 0.0, -1.0], dtype=np.float32))

        # Phase 2: lift vertically (plus slight retreat if collision) to clear objects and regain clean visual view
        retract_x = -0.25 if strategy == "lift_and_realign" else -0.10
        for _ in range(lift_steps):
            actions.append(np.array([retract_x, 0.0, 0.45, 0.0, 0.0, 0.0, -1.0], dtype=np.float32))

        return actions
