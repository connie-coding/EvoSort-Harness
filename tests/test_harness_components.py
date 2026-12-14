"""Unit tests for EvoSort-Harness core components (simulator-free, runs on Mac or Linux)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

from evosort.envs.fault_injector import FaultInjector
from evosort.harness.data_curator import TrajectoryDataCurator
from evosort.harness.diagnostician import FailureDiagnostician
from evosort.harness.evaluator import ExecutionMonitor
from evosort.harness.recovery_router import RecoveryRouter
from evosort.regression.gate import RegressionGate
from evosort.schema import EpisodeResult, FailureType, FaultConfig, StepTelemetry


def test_fault_injector_mid_episode_slip() -> None:
    cfg = FaultConfig(name="grasp_slip", mid_episode_slip_step=50, mid_episode_slip_duration=5)
    inj = FaultInjector(cfg, seed=0)
    act = np.array([0.1, 0.0, 0.2, 0.0, 0.0, 0.0, 1.0], dtype=np.float32)

    out_before, meta_before = inj.perturb_action(act, step=49)
    assert out_before[6] == 1.0
    assert not meta_before["fault_active"]

    out_slip, meta_slip = inj.perturb_action(act, step=52)
    assert out_slip[6] == -1.0  # Forced gripper open
    assert meta_slip["fault_event"] == "mid_episode_grasp_slip"


def test_monitor_detects_grasp_slip_and_stagnation() -> None:
    mon = ExecutionMonitor(stagnation_window=20, stagnation_eef_thresh=0.01, min_step_before_trigger=20)
    telemetry = []
    # Steps 0..24: holding object cleanly
    for s in range(25):
        telemetry.append(
            StepTelemetry(
                step=s,
                gripper_qpos=[0.018, -0.018],
                eef_pos=[0.0, 0.0, 0.8 + 0.005 * s],
                action=[0.0, 0.0, 0.1, 0.0, 0.0, 0.0, 1.0],
                action_norm=0.1,
                is_grasping_heuristic=True,
                info={},
            )
        )
    # Steps 25..34: gripper snaps shut empty (slip!)
    for s in range(25, 35):
        telemetry.append(
            StepTelemetry(
                step=s,
                gripper_qpos=[0.001, -0.001],
                eef_pos=[0.0, 0.0, 0.95],
                action=[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0],
                action_norm=0.0,
                is_grasping_heuristic=False,
                info={},
            )
        )
    triggered, ftype, _ = mon.check_online_anomaly(telemetry)
    assert triggered
    assert ftype == FailureType.GRASP_SLIP


def test_router_and_diagnostician_and_curator() -> None:
    router = RecoveryRouter(reset_lift_steps=12)
    plan = router.plan_online_recovery(FailureType.GRASP_SLIP, 60, "pick up box", 0)
    assert plan.strategy == "reset_and_retry"
    actions = router.generate_reset_primitive(plan.strategy, plan.reset_steps)
    assert len(actions) == 12
    assert all(a[6] == -1.0 for a in actions)

    with tempfile.TemporaryDirectory() as tmp:
        diag = FailureDiagnostician(backend="telemetry_hybrid")
        frames = [np.zeros((64, 64, 3), dtype=np.uint8) for _ in range(10)]
        tele = [
            StepTelemetry(i, [0.02, -0.02], [0.0, 0.0, 0.8], [0.0] * 7, 0.0, i < 4, info={})
            for i in range(10)
        ]
        d = diag.diagnose(frames, tele, "pick up box", save_strip_path=str(Path(tmp) / "strip.png"))
        assert Path(tmp, "strip.png").exists()
        assert d.failure_type in list(FailureType)

        curator = TrajectoryDataCurator(tmp)
        res = EpisodeResult(
            episode_id="ep_0",
            suite="libero_object",
            task_id=0,
            task_name="pick_box",
            instruction="pick up box",
            fault_name="grasp_slip",
            mode="harness",
            success=True,
            total_steps=10,
            elapsed_sec=1.0,
            num_recoveries_triggered=1,
            recovered_from_failure=True,
        )
        res = curator.evaluate_and_save(res, frames, tele)
        assert res.advantage_tag == "positive_recovery"
        assert res.curated_for_finetune is True
        assert (Path(tmp) / "curated_trajectories" / "manifest.jsonl").exists()


def test_regression_gate_merge_and_rollback() -> None:
    gate = RegressionGate(max_allowed_standard_drop=0.02, min_required_fault_gain=0.05)

    r_merge = gate.evaluate("base", "cand_good", 0.90, 0.90, 0.40, 0.70)
    assert r_merge.decision == "MERGE"

    r_reg = gate.evaluate("base", "cand_regressed", 0.90, 0.80, 0.40, 0.75)
    assert r_reg.decision == "ROLLBACK"

    r_low = gate.evaluate("base", "cand_weak", 0.90, 0.90, 0.40, 0.42)
    assert r_low.decision == "ROLLBACK"


def test_zero_oracle_leakage_in_harness() -> None:
    """Verify neither ExecutionMonitor nor FailureDiagnostician depends on simulator fault_event tags."""
    src_dir = Path(__file__).resolve().parents[1] / "src" / "evosort" / "harness"
    for fname in ("evaluator.py", "diagnostician.py", "recovery_router.py"):
        text = (src_dir / fname).read_text(encoding="utf-8")
        assert "fault_event" not in text, f"Oracle leakage found in {fname}!"
        assert "fault_active" not in text, f"Oracle leakage found in {fname}!"


if __name__ == "__main__":
    test_fault_injector_mid_episode_slip()
    test_monitor_detects_grasp_slip_and_stagnation()
    test_router_and_diagnostician_and_curator()
    test_regression_gate_merge_and_rollback()
    test_zero_oracle_leakage_in_harness()
    print("ALL UNIT TESTS PASSED!")
