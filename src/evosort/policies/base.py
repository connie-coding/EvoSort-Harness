"""Unified VLA Policy execution interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

import numpy as np

from evosort.envs.base import EnvObservation


class VLAPolicy(ABC):
    """Generic VLA executor interface plugged into the EvoSort Agent Harness."""

    @abstractmethod
    def reset(self) -> None:
        """Clear internal action chunk queues / history before a new episode or recovery."""

    @abstractmethod
    def select_action(self, obs: EnvObservation, instruction: str) -> np.ndarray:
        """Return a 7-DoF continuous action [dx, dy, dz, droll, dpitch, dyaw, gripper]."""

    def propose_actions(
        self,
        obs: EnvObservation,
        instruction: str,
        num_samples: int = 1,
    ) -> list[np.ndarray]:
        """Optional multi-sample action proposal hook (for WAM / critic verification)."""
        return [self.select_action(obs, instruction) for _ in range(num_samples)]

    @property
    def name(self) -> str:
        return self.__class__.__name__
