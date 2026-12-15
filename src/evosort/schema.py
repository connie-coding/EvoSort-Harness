"""Core typed data schemas for EvoSort-Harness.

Defines the structured contract passed across the closed loop:
Execute -> Auto-Evaluate -> Failure Diagnosis -> Recovery Routing -> Data Curation -> Regression Gate.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class FailureType(str, Enum):
    """Canonical failure taxonomy aligned with logistics pick-and-place / sorting."""

    NONE = "NONE"
    GRASP_SLIP = "GRASP_SLIP"                 # Empty grasp, slip during lift, or dropped object
    OBSTACLE_COLLISION = "OBSTACLE_COLLISION" # Collision with container rim / neighboring obstacle
    PLACEMENT_OFFSET = "PLACEMENT_OFFSET"     # Misaligned release / object outside target bin
    TIMEOUT = "TIMEOUT"                       # Stagnation, oscillation, or horizon exhaustion
    UNKNOWN = "UNKNOWN"


class FixLayer(str, Enum):
    """Routing decision: should this failure be addressed at the Harness layer or Model layer?"""

    NONE = "NONE"
    HARNESS_RETRY_RESET = "HARNESS_RETRY_RESET"         # Safe lift/re-open reset + retry
    HARNESS_SUBGOAL_REPLAN = "HARNESS_SUBGOAL_REPLAN"   # Decompose / rewrite instruction subgoal
    MODEL_POST_TRAINING = "MODEL_POST_TRAINING"         # Curate recovery trajectory for LoRA / RECAP fine-tuning
    HYBRID_HARNESS_AND_MODEL = "HYBRID_HARNESS_AND_MODEL"


@dataclass
class StepTelemetry:
    """Lightweight per-step physical telemetry recorded from simulation."""

    step: int
    gripper_qpos: List[float]
    eef_pos: List[float]
    action: List[float]
    action_norm: float
    is_grasping_heuristic: bool
    reward: float = 0.0
    info: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FaultConfig:
    """Configurable fault injection profile simulating real-world logistics disturbances."""

    name: str = "clean"
    description: str = "Clean nominal LIBERO environment without injected disturbances."
    friction_scale: float = 1.0          # < 1.0 simulates slippery plastic parcels
    action_noise_std: float = 0.0        # Low-level execution perturbation
    mid_episode_slip_step: Optional[int] = None  # Force gripper open / drop mid-transfer
    mid_episode_slip_duration: int = 8
    initial_eef_jitter: float = 0.0      # Randomize initial robot wrist pose
    initial_drift_bias: Optional[List[float]] = None  # Directional deflection during initial approach
    initial_drift_steps: int = 25
    max_steps_override: Optional[int] = None


@dataclass
class FailureDiagnosis:
    """Structured diagnostic report produced by the VLM + Telemetry Diagnostician."""

    failure_type: FailureType
    failure_step: Optional[int]
    confidence: float
    root_cause: str
    visual_evidence: str
    telemetry_evidence: str
    recommended_fix_layer: FixLayer
    suggested_subgoal: Optional[str] = None
    diagnostician_backend: str = "hybrid"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["failure_type"] = self.failure_type.value
        d["recommended_fix_layer"] = self.recommended_fix_layer.value
        return d


@dataclass
class RecoveryAction:
    """Concrete intervention executed by the Agent Harness."""

    strategy: str  # "none", "reset_and_retry", "subgoal_replan", "lift_and_realign"
    trigger_step: int
    new_instruction: Optional[str] = None
    reset_steps: int = 0
    reason: str = ""


@dataclass
class EpisodeResult:
    """Complete record of one evaluation episode (nominal or harness-assisted)."""

    episode_id: str
    suite: str
    task_id: int
    task_name: str
    instruction: str
    fault_name: str
    mode: str  # "baseline" or "harness"
    success: bool
    total_steps: int
    elapsed_sec: float
    num_recoveries_triggered: int = 0
    recovered_from_failure: bool = False
    diagnosis: Optional[FailureDiagnosis] = None
    recovery_history: List[RecoveryAction] = field(default_factory=list)
    video_path: Optional[str] = None
    keyframe_strip_path: Optional[str] = None
    advantage_tag: str = "neutral"  # "positive" / "negative" / "neutral" (RECAP-style)
    curated_for_finetune: bool = False
    extra_metrics: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if self.diagnosis is not None:
            d["diagnosis"] = self.diagnosis.to_dict()
        return d


@dataclass
class SuiteMetrics:
    """Aggregated evaluation metrics for a given suite (standard or fault-injected)."""

    suite_label: str
    num_episodes: int
    success_count: int
    success_rate: float
    avg_steps_success: float
    recovery_triggers: int
    recovered_count: int
    failure_breakdown: Dict[str, int] = field(default_factory=dict)
    fix_layer_breakdown: Dict[str, int] = field(default_factory=dict)


@dataclass
class RegressionReport:
    """Merge-or-Rollback decision produced by the automated Regression Gate."""

    candidate_name: str
    baseline_name: str
    standard_baseline_sr: float
    standard_candidate_sr: float
    standard_delta: float
    fault_baseline_sr: float
    fault_candidate_sr: float
    fault_delta: float
    max_allowed_standard_drop: float
    min_required_fault_gain: float
    decision: str  # "MERGE" or "ROLLBACK"
    reason: str
    timestamp: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
