#!/usr/bin/env bash
# Ready-to-run Model-Layer Post-Training (LoRA / SFT) on curated positive recovery trajectories.
# Run this on an H100 (80G) or RTX PRO 6000 (96G) once TrajectoryDataCurator has collected
# sufficient positive_recovery trajectories and exported them to LeRobot dataset format.

set -euo pipefail

POLICY_TYPE="${POLICY_TYPE:-pi05}"
PRETRAINED="${PRETRAINED:-lerobot/pi05_libero_finetuned}"
DATASET_REPO="${DATASET_REPO:-lerobot/libero}"
OUTPUT_DIR="${OUTPUT_DIR:-outputs/evosort_v2_posttrain}"
STEPS="${STEPS:-3000}"
BATCH_SIZE="${BATCH_SIZE:-16}"

echo "[EvoSort Model-Layer Post-Training]"
echo "  policy=${POLICY_TYPE} pretrained=${PRETRAINED} dataset=${DATASET_REPO} steps=${STEPS}"

lerobot-train \
  --policy.type="${POLICY_TYPE}" \
  --policy.pretrained_path="${PRETRAINED}" \
  --policy.push_to_hub=false \
  --dataset.repo_id="${DATASET_REPO}" \
  --output_dir="${OUTPUT_DIR}" \
  --steps="${STEPS}" \
  --batch_size="${BATCH_SIZE}" \
  --save_freq=1000
