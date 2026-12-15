# EvoSort Regression Gate Report — ✅ MERGE APPROVED

- **Timestamp**: 2026-12-15 07:55:56 UTC
- **Baseline**: `vanilla_smolvla_libero_50ep`
- **Candidate**: `evosort_harness_v3_overtime_gated_zero_leak`
- **Decision**: **MERGE**
- **Rationale**: PASSED: Fault suite improved by +14.0% (>= +5.0%) with standard suite delta +2.0% (within -2.0% tolerance).

## Summary Comparison

| Evaluation Suite | Baseline SR | Candidate SR | Delta | Gate Threshold | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Standard Nominal Suite** | 90.0% | 92.0% | +2.0% | ≥ -2.0% | ✅ PASS |
| **Logistics Fault Suite** | 4.0% | 18.0% | +14.0% | ≥ +5.0% | ✅ PASS |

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
    "suite_label": "baseline_approach_deflection_libero_object",
    "num_episodes": 50,
    "success_count": 2,
    "success_rate": 0.04,
    "avg_steps_success": 253.0,
    "recovery_triggers": 0,
    "recovered_count": 0,
    "failure_breakdown": {
      "PLACEMENT_OFFSET": 28,
      "GRASP_SLIP": 20
    },
    "fix_layer_breakdown": {
      "HARNESS_RETRY_RESET": 28,
      "HYBRID_HARNESS_AND_MODEL": 20
    }
  },
  "fault_candidate": {
    "suite_label": "harness_approach_deflection_libero_object",
    "num_episodes": 50,
    "success_count": 9,
    "success_rate": 0.18,
    "avg_steps_success": 292.0,
    "recovery_triggers": 47,
    "recovered_count": 6,
    "failure_breakdown": {
      "GRASP_SLIP": 14,
      "PLACEMENT_OFFSET": 27
    },
    "fix_layer_breakdown": {
      "HYBRID_HARNESS_AND_MODEL": 14,
      "HARNESS_RETRY_RESET": 27
    }
  }
}
```
