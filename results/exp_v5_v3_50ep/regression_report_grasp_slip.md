# EvoSort Regression Gate Report — ⛔ ROLLBACK TRIGGERED

- **Timestamp**: 2026-12-15 10:40:03 UTC
- **Baseline**: `vanilla_smolvla_libero_50ep`
- **Candidate**: `evosort_harness_v3_overtime_gated_zero_leak`
- **Decision**: **ROLLBACK**
- **Rationale**: FAILED (INSUFFICIENT GAIN): Fault suite gain -4.0% is below minimum threshold +5.0%. Rollback triggered.

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 90.0% | 92.0% | +2.0% | ≥ -2.0% | ✅ PASS |
| **Logistics Fault Suite** | 44.0% | 40.0% | -4.0% | ≥ +5.0% | ❌ FAIL |

## Breakdown by Suite

```json
{
  "standard_baseline": {
    "suite_label": "baseline_clean_libero_object",
    "num_episodes": 50,
    "success_count": 45,
    "success_rate": 0.9,
    "avg_steps_success": 136.2,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 3,
      "GRASP_SLIP": 2
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 3,
      "HYBRID_HARNESS_AND_MODEL": 2
    }
  },
  "standard_candidate": {
    "suite_label": "harness_clean_libero_object",
    "num_episodes": 50,
    "success_count": 46,
    "success_rate": 0.92,
    "avg_steps_success": 137.8,
    "recovery_triggers": 6,
    "recovered_count": 2,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 2,
      "GRASP_SLIP": 2
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 2,
      "HYBRID_HARNESS_AND_MODEL": 2
    }
  },
  "fault_baseline": {
    "suite_label": "baseline_grasp_slip_libero_object",
    "num_episodes": 50,
    "success_count": 22,
    "success_rate": 0.44,
    "avg_steps_success": 128.1,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 20,
      "PLACEMENT_OFFSET": 8
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 20,
      "HARNESS_RETRY_RESET": 8
    }
  },
  "fault_candidate": {
    "suite_label": "harness_grasp_slip_libero_object",
    "num_episodes": 50,
    "success_count": 20,
    "success_rate": 0.4,
    "avg_steps_success": 124.0,
    "recovery_triggers": 30,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 10,
      "PLACEMENT_OFFSET": 20
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 10,
      "HARNESS_RETRY_RESET": 20
    }
  }
}
```
