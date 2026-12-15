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
| **Logistics Fault Suite** | 90.0% | 86.0% | -4.0% | ≥ +5.0% | ❌ FAIL |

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
    "suite_label": "baseline_execution_perturbation_libero_object",
    "num_episodes": 50,
    "success_count": 45,
    "success_rate": 0.9,
    "avg_steps_success": 139.0,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 2,
      "PLACEMENT_OFFSET": 3
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 2,
      "HARNESS_RETRY_RESET": 3
    }
  },
  "fault_candidate": {
    "suite_label": "harness_execution_perturbation_libero_object",
    "num_episodes": 50,
    "success_count": 43,
    "success_rate": 0.86,
    "avg_steps_success": 139.4,
    "recovery_triggers": 6,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 6,
      "GRASP_SLIP": 1
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 6,
      "HYBRID_HARNESS_AND_MODEL": 1
    }
  }
}
```
