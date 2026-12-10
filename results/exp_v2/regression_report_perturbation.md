# EvoSort Regression Gate Report — ✅ MERGE APPROVED

- **Timestamp**: 2026-12-10 07:15:07 UTC
- **Baseline**: `vanilla_smolvla_libero`
- **Candidate**: `evosort_harness_v2_home_pctrl`
- **Decision**: **MERGE**
- **Rationale**: PASSED: Fault suite improved by +6.7% (>= +5.0%) with standard suite delta +6.7% (within -2.0% tolerance).

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 86.7% | 93.3% | +6.7% | ≥ -2.0% | ✅ PASS |
| **Logistics Fault Suite** | 93.3% | 100.0% | +6.7% | ≥ +5.0% | ✅ PASS |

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
    "avg_steps_success": 140.0,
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
    "suite_label": "baseline_execution_perturbation_libero_object",
    "num_episodes": 15,
    "success_count": 14,
    "success_rate": 0.9333,
    "avg_steps_success": 136.9,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 1
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 1
    }
  },
  "fault_candidate": {
    "suite_label": "harness_execution_perturbation_libero_object",
    "num_episodes": 15,
    "success_count": 15,
    "success_rate": 1.0,
    "avg_steps_success": 138.9,
    "recovery_triggers": 2,
    "recovered_count": 1,
    "failure_breakdown": {},
    "fix_layer_breakdown": {}
  }
}
```
