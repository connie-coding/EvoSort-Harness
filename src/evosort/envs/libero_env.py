"""LIBERO (MuJoCo) EmbodiedEnv implementation with standardized preprocessing and telemetry."""

from __future__ import annotations

import math
import os
from typing import Any, Dict, Optional

import numpy as np

from evosort.envs.base import EmbodiedEnv, EnvObservation
from evosort.envs.fault_injector import FaultInjector
from evosort.schema import FaultConfig


def _quat2axisangle(quat: np.ndarray) -> np.ndarray:
    """Convert xyzw quaternion to 3D axis-angle vector (robosuite/openpi convention)."""
    q = np.array(quat, dtype=np.float64)
    if q[3] > 1.0:
        q[3] = 1.0
    elif q[3] < -1.0:
        q[3] = -1.0
    den = math.sqrt(max(1.0 - q[3] * q[3], 0.0))
    if math.isclose(den, 0.0):
        return np.zeros(3, dtype=np.float32)
    return ((q[:3] * 2.0 * math.acos(q[3])) / den).astype(np.float32)


class LiberoEmbodiedEnv(EmbodiedEnv):
    """Wraps a LIBERO OffScreenRenderEnv with fault injection and 180-deg image alignment."""

    def __init__(
        self,
        suite_name: str = "libero_object",
        task_id: int = 0,
        image_size: int = 256,
        flip_image: bool = True,
        fault_config: Optional[FaultConfig] = None,
        seed: int = 42,
    ) -> None:
        # Ensure headless EGL on Linux servers when no display is attached
        if os.name == "posix" and "DISPLAY" not in os.environ and "MUJOCO_GL" not in os.environ:
            if os.uname().sysname == "Linux":
                os.environ["MUJOCO_GL"] = "egl"

        from libero.libero import benchmark, get_libero_path
        from libero.libero.envs import OffScreenRenderEnv

        self.suite_name = suite_name
        self.task_id = task_id
        self.image_size = image_size
        self.flip_image = flip_image
        self.seed = seed

        benchmark_dict = benchmark.get_benchmark_dict()
        self._task_suite = benchmark_dict[suite_name]()
        self._task = self._task_suite.get_task(task_id)
        self._init_states = self._task_suite.get_task_init_states(task_id)

        bddl_file = os.path.join(
            get_libero_path("bddl_files"),
            self._task.problem_folder,
            self._task.bddl_file,
        )
        self._env = OffScreenRenderEnv(
            bddl_file_name=bddl_file,
            camera_heights=image_size,
            camera_widths=image_size,
        )
        self._env.seed(seed)

        self.fault_config = fault_config or FaultConfig()
        self.fault_injector = FaultInjector(self.fault_config, seed=seed)
        self._step_count = 0

    @property
    def task_name(self) -> str:
        return self._task.name

    @property
    def instruction(self) -> str:
        return self._task.language

    @property
    def num_init_states(self) -> int:
        return len(self._init_states)

    def _format_obs(self, raw_obs: Dict[str, Any]) -> EnvObservation:
        agent_img = raw_obs["agentview_image"]
        wrist_img = raw_obs.get("robot0_eye_in_hand_image")
        if self.flip_image:
            agent_img = np.ascontiguousarray(agent_img[::-1, ::-1])
            if wrist_img is not None:
                wrist_img = np.ascontiguousarray(wrist_img[::-1, ::-1])

        eef_pos = np.asarray(raw_obs["robot0_eef_pos"], dtype=np.float32)
        eef_aa = _quat2axisangle(raw_obs["robot0_eef_quat"])
        gripper_qpos = np.asarray(raw_obs["robot0_gripper_qpos"], dtype=np.float32)
        state_vec = np.concatenate([eef_pos, eef_aa, gripper_qpos], axis=0).astype(np.float32)

        return EnvObservation(
            agentview_rgb=agent_img,
            wrist_rgb=wrist_img,
            eef_pos=eef_pos,
            eef_axis_angle=eef_aa,
            gripper_qpos=gripper_qpos,
            state_vec=state_vec,
            raw_obs=raw_obs,
        )

    def reset(self, init_state_idx: int = 0) -> EnvObservation:
        self._step_count = 0
        self._env.reset()
        idx = init_state_idx % len(self._init_states)
        raw_obs = self._env.set_init_state(self._init_states[idx])

        # Apply physics fault (e.g. friction scaling) on underlying MuJoCo model
        mj_model = getattr(getattr(self._env, "sim", None), "model", None)
        self.fault_injector.on_reset(mj_model)

        # Standard LIBERO settle steps so objects rest stably on the table
        dummy = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0], dtype=np.float32)
        for _ in range(10):
            raw_obs, _, _, _ = self._env.step(dummy)
        return self._format_obs(raw_obs)

    def step(
        self,
        action: np.ndarray,
        apply_fault: bool = True,
    ) -> tuple[EnvObservation, float, bool, Dict[str, Any]]:
        act = np.asarray(action, dtype=np.float32)
        fault_meta: Dict[str, Any] = {"fault_active": False, "fault_event": None}
        if apply_fault:
            act, fault_meta = self.fault_injector.perturb_action(act, self._step_count)

        raw_obs, reward, done, info = self._env.step(act.tolist())
        self._step_count += 1
        info = dict(info or {})
        info.update(fault_meta)
        return self._format_obs(raw_obs), float(reward), bool(done), info

    def check_success(self) -> bool:
        return bool(self._env.check_success())

    def close(self) -> None:
        self._env.close()
