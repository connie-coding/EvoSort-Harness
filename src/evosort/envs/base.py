"""Generic EmbodiedEnv interface decoupling the Agent Harness from any specific simulator.

Both MuJoCo (LIBERO / RoboCasa) and Isaac Lab (LeIsaac) implement this contract.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import numpy as np


@dataclass
class EnvObservation:
    """Standardized multi-view visual + proprioceptive observation."""

    agentview_rgb: np.ndarray          # (H, W, 3) uint8 RGB
    wrist_rgb: Optional[np.ndarray]    # (H, W, 3) uint8 RGB
    eef_pos: np.ndarray                # (3,) float32
    eef_axis_angle: np.ndarray         # (3,) float32
    gripper_qpos: np.ndarray           # (2,) float32
    state_vec: np.ndarray              # (8,) float32 [eef_pos(3), eef_aa(3), gripper(2)]
    raw_obs: Dict[str, Any] = field(default_factory=dict)


class EmbodiedEnv(ABC):
    """Simulator-agnostic interface for VLA execution and Agent Harness control."""

    @property
    @abstractmethod
    def task_name(self) -> str:
        """Identifier of the current task."""

    @property
    @abstractmethod
    def instruction(self) -> str:
        """Default natural-language task instruction."""

    @abstractmethod
    def reset(self, init_state_idx: int = 0) -> EnvObservation:
        """Reset environment to a deterministic initial state and return observation."""

    @abstractmethod
    def step(self, action: np.ndarray) -> tuple[EnvObservation, float, bool, Dict[str, Any]]:
        """Execute a 7-DoF action [dx, dy, dz, droll, dpitch, dyaw, gripper]."""

    @abstractmethod
    def check_success(self) -> bool:
        """Return ground-truth task completion signal from simulator."""

    @abstractmethod
    def close(self) -> None:
        """Release simulator resources."""
