# EvoSort Regression Gate Report — ⛔ ROLLBACK TRIGGERED

- **Timestamp**: 2026-12-10 07:04:46 UTC
- **Baseline**: `vanilla_smolvla_libero`
- **Candidate**: `evosort_harness_v1`
- **Decision**: **ROLLBACK**
- **Rationale**: FAILED (INSUFFICIENT GAIN): Fault suite gain +0.0% is below minimum threshold +5.0%. Rollback triggered.

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 86.7% | 93.3% | +6.7% | ≥ -2.0% | ✅ PASS |
| **Logistics Fault Suite** | 40.0% | 40.0% | +0.0% | ≥ +5.0% | ❌ FAIL |

## Breakdown by Suite

```json
{
  "standard_baseline": {
    "suite_label": "baseline_clean_libero_object",
    "num_episodes": 15,
    "success_count": 13,
    "success_rate": 0.8667,
    "avg_steps_success": 127.6,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 2
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 2
    }
  },
  "standard_candidate": {
    "suite_label": "harness_clean_libero_object",
    "num_episodes": 15,
    "success_count": 14,
    "success_rate": 0.9333,
    "avg_steps_success": 138.8,
    "recovery_triggers": 3,
    "recovered_count": 1,
    "failure_breakdown": {
      "GRASP_SLIP": 1
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 1
    }
  },
  "fault_baseline": {
    "suite_label": "baseline_grasp_slip_libero_object",
    "num_episodes": 15,
    "success_count": 6,
    "success_rate": 0.4,
    "avg_steps_success": 120.3,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "GRASP_SLIP": 9
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 9
    }
  },
  "fault_candidate": {
    "suite_label": "harness_grasp_slip_libero_object",
    "num_episodes": 15,
    "success_count": 6,
    "success_rate": 0.4,
    "avg_steps_success": 129.0,
    "recovery_triggers": 18,
    "recovered_count": 2,
    "failure_breakdown": {
      "GRASP_SLIP": 9
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 9
    }
  }
}
```
