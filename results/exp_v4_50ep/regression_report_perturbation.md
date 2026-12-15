# EvoSort Regression Gate Report — ⛔ ROLLBACK TRIGGERED

- **Timestamp**: 2026-12-15 03:32:12 UTC
- **Baseline**: `vanilla_smolvla_libero_50ep`
- **Candidate**: `evosort_harness_v2_zero_leakage_50ep`
- **Decision**: **ROLLBACK**
- **Rationale**: FAILED (REGRESSION): Standard nominal suite regressed by -4.0% (exceeds max allowed drop -2.0%). Rollback triggered.

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 90.0% | 86.0% | -4.0% | ≥ -2.0% | ❌ FAIL |
| **Logistics Fault Suite** | 90.0% | 86.0% | -4.0% | ≥ +5.0% | ❌ FAIL |

## Breakdown by Suite

```json
{
  "standard_baseline": {
    "suite_label": "baseline_clean_libero_object",
    "num_episodes": 50,
    "success_count": 45,
    "success_rate": 0.9,
    "avg_steps_success": 140.1,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "TIMEOUT": 1,
      "GRASP_SLIP": 1,
      "PLACEMENT_OFFSET": 3
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 4,
      "HYBRID_HARNESS_AND_MODEL": 1
    }
  },
  "standard_candidate": {
    "suite_label": "harness_clean_libero_object",
    "num_episodes": 50,
    "success_count": 43,
    "success_rate": 0.86,
    "avg_steps_success": 137.5,
    "recovery_triggers": 13,
    "recovered_count": 1,
    "failure_breakdown": {
      "GRASP_SLIP": 4,
      "PLACEMENT_OFFSET": 3
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 4,
      "HARNESS_RETRY_RESET": 3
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
    "avg_steps_success": 141.2,
    "recovery_triggers": 15,
    "recovered_count": 1,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 4,
      "GRASP_SLIP": 3
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 4,
      "HYBRID_HARNESS_AND_MODEL": 3
    }
  }
}
```
