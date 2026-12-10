"""Local PyTorch VLA adapter powered by HuggingFace LeRobot (supports π0.5, π0, SmolVLA)."""

from __future__ import annotations

from typing import Any, Dict, Optional

import numpy as np

from evosort.envs.base import EnvObservation
from evosort.policies.base import VLAPolicy


class LeRobotVLAPolicy(VLAPolicy):
    """Wraps a LeRobot pretrained policy (e.g. lerobot/pi05_libero_finetuned or SmolVLA)."""

    def __init__(
        self,
        pretrained_path: str = "lerobot/pi05_libero_finetuned",
        policy_type: str = "pi05",
        device: str = "cuda",
        n_action_steps: Optional[int] = None,
    ) -> None:
        import torch

        self.pretrained_path = pretrained_path
        self.policy_type = policy_type.lower()
        self.device = torch.device(device if torch.cuda.is_available() else "cpu")

        self._policy = self._load_policy(pretrained_path, self.policy_type)
        self._policy.to(self.device)
        self._policy.eval()

        if n_action_steps is not None and hasattr(self._policy, "config"):
            if hasattr(self._policy.config, "n_action_steps"):
                self._policy.config.n_action_steps = n_action_steps

        # Load LeRobot v3 pre/post processors if available
        self._preprocessor = None
        self._postprocessor = None
        try:
            from lerobot.policies.factory import make_pre_post_processors

            self._preprocessor, self._postprocessor = make_pre_post_processors(
                policy_cfg=self._policy.config,
                pretrained_path=pretrained_path,
            )
        except Exception:
            self._preprocessor = None
            self._postprocessor = None

        # Detect expected image / state feature keys from policy config
        self._input_features: Dict[str, Any] = {}
        if hasattr(self._policy, "config") and hasattr(self._policy.config, "input_features"):
            self._input_features = dict(self._policy.config.input_features or {})

    @staticmethod
    def _load_policy(pretrained_path: str, policy_type: str):
        if policy_type in ("pi05", "pi0.5", "pi_05"):
            from lerobot.policies.pi05.modeling_pi05 import PI05Policy

            return PI05Policy.from_pretrained(pretrained_path)
        if policy_type in ("pi0", "pi_0"):
            from lerobot.policies.pi0.modeling_pi0 import PI0Policy

            return PI0Policy.from_pretrained(pretrained_path)
        if policy_type == "smolvla":
            from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

            return SmolVLAPolicy.from_pretrained(pretrained_path)

        # Fallback: auto-detect via LeRobot factory
        from lerobot.configs.policies import PreTrainedConfig
        from lerobot.policies.factory import get_policy_class

        cfg = PreTrainedConfig.from_pretrained(pretrained_path)
        cls = get_policy_class(cfg.type)
        return cls.from_pretrained(pretrained_path)

    @property
    def name(self) -> str:
        return f"LeRobot({self.policy_type}:{self.pretrained_path})"

    def reset(self) -> None:
        self._policy.reset()

    def _build_batch(self, obs: EnvObservation, instruction: str) -> Dict[str, Any]:
        import torch

        def _to_chw_tensor(img: np.ndarray) -> torch.Tensor:
            t = torch.from_numpy(np.ascontiguousarray(img)).permute(2, 0, 1).float() / 255.0
            return t.unsqueeze(0).to(self.device)

        agent_t = _to_chw_tensor(obs.agentview_rgb)
        wrist_t = _to_chw_tensor(obs.wrist_rgb) if obs.wrist_rgb is not None else agent_t
        state_t = torch.from_numpy(obs.state_vec).float().unsqueeze(0).to(self.device)

        batch: Dict[str, Any] = {"task": [instruction]}

        # Dynamically match expected LeRobot input keys (supports LIBERO v2/v3 conventions)
        img_keys = [k for k in self._input_features if "image" in k]
        state_keys = [k for k in self._input_features if "state" in k]

        if img_keys:
            for k in img_keys:
                if any(tok in k for tok in ("wrist", "image2", "camera2", "hand")):
                    batch[k] = wrist_t
                elif "empty" in k:
                    batch[k] = torch.zeros_like(agent_t)
                else:
                    batch[k] = agent_t
        else:
            batch["observation.images.image"] = agent_t
            batch["observation.images.image2"] = wrist_t

        if state_keys:
            for k in state_keys:
                batch[k] = state_t
        else:
            batch["observation.state"] = state_t

        return batch

    def select_action(self, obs: EnvObservation, instruction: str) -> np.ndarray:
        import torch

        batch = self._build_batch(obs, instruction)
        with torch.inference_mode():
            if self._preprocessor is not None:
                batch = self._preprocessor(batch)
            action = self._policy.select_action(batch)
            if self._postprocessor is not None:
                action = self._postprocessor(action)

        if isinstance(action, dict):
            action = action.get("action", next(iter(action.values())))
        if hasattr(action, "detach"):
            action = action.detach().cpu().numpy()
        action = np.asarray(action, dtype=np.float32).squeeze()

        # Ensure 7-DoF LIBERO format; clip gripper to [-1, 1]
        if action.ndim > 1:
            action = action[0]
        if len(action) >= 7:
            action = action[:7].copy()
            # Convert binary/normalized gripper if needed
            action[6] = float(np.clip(action[6], -1.0, 1.0))
        return action
