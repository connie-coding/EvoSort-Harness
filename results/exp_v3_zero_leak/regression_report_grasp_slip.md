# EvoSort Regression Gate Report — ⛔ ROLLBACK TRIGGERED

- **Timestamp**: 2026-12-14 17:12:44 UTC
- **Baseline**: `vanilla_smolvla_libero`
- **Candidate**: `evosort_harness_v2_zero_leakage`
- **Decision**: **ROLLBACK**
- **Rationale**: FAILED (REGRESSION): Standard nominal suite regressed by -6.7% (exceeds max allowed drop -2.0%). Rollback triggered.

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 93.3% | 86.7% | -6.7% | ≥ -2.0% | ❌ FAIL |
| **Logistics Fault Suite** | 40.0% | 40.0% | +0.0% | ≥ +5.0% | ❌ FAIL |

## Breakdown by Suite

```json
{
  "standard_baseline": {
    "suite_label": "baseline_clean_libero_object",
    "num_episodes": 15,
    "success_count": 14,
    "success_rate": 0.9333,
    "avg_steps_success": 131.6,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 1
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 1
    }
  },
  "standard_candidate": {
    "suite_label": "harness_clean_libero_object",
    "num_episodes": 15,
    "success_count": 13,
    "success_rate": 0.8667,
    "avg_steps_success": 128.3,
    "recovery_triggers": 2,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 1,
      "GRASP_SLIP": 1
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 1,
      "HYBRID_HARNESS_AND_MODEL": 1
    }
  },
  "fault_baseline": {
    "suite_label": "baseline_grasp_slip_libero_object",
    "num_episodes": 15,
    "success_count": 6,
    "success_rate": 0.4,
    "avg_steps_success": 118.3,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 7,
      "PLACEMENT_OFFSET": 2
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 7,
      "HARNESS_RETRY_RESET": 2
    }
  },
  "fault_candidate": {
    "suite_label": "harness_grasp_slip_libero_object",
    "num_episodes": 15,
    "success_count": 6,
    "success_rate": 0.4,
    "avg_steps_success": 116.0,
    "recovery_triggers": 15,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 5,
      "PLACEMENT_OFFSET": 4
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 5,
      "HARNESS_RETRY_RESET": 4
    }
  }
}
```
