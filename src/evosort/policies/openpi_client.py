"""Remote WebSocket client adapter for Physical-Intelligence/openpi PolicyServer.

Enables running the Agent Harness + MuJoCo simulator on Mac or a lightweight node
while serving π0 / π0.5 inference on a remote H100 / RTX PRO 6000 GPU server.
"""

from __future__ import annotations

from collections import deque
from typing import Deque

import numpy as np

from evosort.envs.base import EnvObservation
from evosort.policies.base import VLAPolicy


class OpenPiWebSocketPolicy(VLAPolicy):
    """Connects to an `openpi` WebSocket PolicyServer with local action-chunk buffering."""

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 8000,
        replan_steps: int = 5,
    ) -> None:
        from openpi_client import websocket_client_policy

        self.host = host
        self.port = port
        self.replan_steps = replan_steps
        self._client = websocket_client_policy.WebsocketClientPolicy(host=host, port=port)
        self._action_plan: Deque[np.ndarray] = deque()

    @property
    def name(self) -> str:
        return f"OpenPiWS({self.host}:{self.port})"

    def reset(self) -> None:
        self._action_plan.clear()

    def select_action(self, obs: EnvObservation, instruction: str) -> np.ndarray:
        if not self._action_plan:
            payload = {
                "observation/image": obs.agentview_rgb,
                "observation/wrist_image": obs.wrist_rgb if obs.wrist_rgb is not None else obs.agentview_rgb,
                "observation/state": obs.state_vec,
                "prompt": instruction,
            }
            response = self._client.infer(payload)
            action_chunk = np.asarray(response["actions"], dtype=np.float32)
            for act in action_chunk[: self.replan_steps]:
                self._action_plan.append(act)

        return self._action_plan.popleft()
