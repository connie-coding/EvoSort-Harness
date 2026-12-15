"""Physics and execution fault injector for MuJoCo / LIBERO environments.

Simulates real-world warehouse sorting disturbances:
- Low-friction slippery parcels (scales MuJoCo geom_friction on movable objects)
- Mid-transfer grasp slip (briefly overrides gripper command to open mid-episode)
- Calibration / collision execution perturbation (Gaussian noise + initial wrist jitter)
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from evosort.schema import FaultConfig


class FaultInjector:
    """Stateful per-episode disturbance injector."""

    def __init__(self, config: FaultConfig, seed: int = 42) -> None:
        self.config = config
        self.rng = np.random.default_rng(seed)
        self._orig_friction: Optional[np.ndarray] = None
        self._slip_injected: bool = False

    def on_reset(self, mj_model: object | None = None) -> None:
        """Apply physics-level fault parameters after environment reset."""
        self._slip_injected = False
        if mj_model is None:
            return
        if hasattr(mj_model, "geom_friction"):
            if self._orig_friction is None:
                self._orig_friction = np.array(mj_model.geom_friction, copy=True)
            else:
                mj_model.geom_friction[:] = self._orig_friction

            if self.config.friction_scale != 1.0:
                # Scale sliding friction (index 0) on non-robot movable object geoms
                scaled = np.array(self._orig_friction, copy=True)
                for geom_id in range(len(scaled)):
                    name = ""
                    if hasattr(mj_model, "geom_id2name"):
                        try:
                            name = mj_model.geom_id2name(geom_id) or ""
                        except Exception:
                            name = ""
                    lower = name.lower()
                    if any(k in lower for k in ("robot", "gripper", "table", "floor", "wall", "mount")):
                        continue
                    scaled[geom_id, 0] = max(0.05, scaled[geom_id, 0] * self.config.friction_scale)
                mj_model.geom_friction[:] = scaled

    def perturb_action(self, action: np.ndarray, step: int) -> tuple[np.ndarray, dict]:
        """Apply execution-level perturbations to a 7-DoF robot action."""
        act = np.array(action, dtype=np.float32, copy=True)
        meta = {"fault_active": False, "fault_event": None}

        # 1. Initial wrist jitter / approach deflection on first steps
        if self.config.initial_drift_bias is not None and step < self.config.initial_drift_steps:
            bias = np.asarray(self.config.initial_drift_bias, dtype=np.float32)
            act[:3] = np.clip(act[:3] + bias[:3], -1.0, 1.0)
            meta["fault_active"] = True
            meta["fault_event"] = "approach_deflection"

        if self.config.initial_eef_jitter > 0.0 and step < 12:
            jitter = self.rng.normal(0.0, self.config.initial_eef_jitter, size=3)
            act[:3] = np.clip(act[:3] + jitter, -1.0, 1.0)
            meta["fault_active"] = True
            if meta["fault_event"] is None:
                meta["fault_event"] = "initial_eef_jitter"

        # 2. Continuous low-level execution noise
        if self.config.action_noise_std > 0.0:
            noise = self.rng.normal(0.0, self.config.action_noise_std, size=6)
            act[:6] = np.clip(act[:6] + noise, -1.0, 1.0)
            meta["fault_active"] = True
            if meta["fault_event"] is None:
                meta["fault_event"] = "action_noise"

        # 3. Mid-episode grasp slip (forces gripper open + slight downward twitch)
        slip_start = self.config.mid_episode_slip_step
        if slip_start is not None and slip_start <= step < slip_start + self.config.mid_episode_slip_duration:
            act[6] = -1.0  # Open gripper in robosuite/LIBERO convention (-1 = open, +1 = close)
            act[2] = np.clip(act[2] - 0.15, -1.0, 1.0)
            self._slip_injected = True
            meta["fault_active"] = True
            meta["fault_event"] = "mid_episode_grasp_slip"

        return act, meta
