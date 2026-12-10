#!/usr/bin/env bash
# Reproducible environment setup for EvoSort-Harness on Linux GPU servers (RTX 4090 / RTX PRO 6000 / H100).
set -euo pipefail

ENV_NAME="${ENV_NAME:-evosort}"
echo "[EvoSort] Creating conda environment '${ENV_NAME}' (Python 3.10)..."

conda create -y -n "${ENV_NAME}" python=3.10 || true
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${ENV_NAME}"

echo "[EvoSort] Installing PyTorch 2.7.1 + CUDA 12.8 (supports RTX 4090 / H100 / Blackwell PRO 6000)..."
pip install --upgrade pip
pip install torch==2.7.1 torchvision==0.22.1 --index-url https://download.pytorch.org/whl/cu128

echo "[EvoSort] Installing LeRobot (pi0.5 / SmolVLA / LIBERO) and VLM diagnosis dependencies..."
pip install "lerobot[pi,libero,smolvla]" qwen-vl-utils openai pyyaml imageio imageio-ffmpeg
pip install --no-deps --force-reinstall "git+https://github.com/huggingface/transformers.git@fix/lerobot_openpi"

echo "[EvoSort] Installing EvoSort-Harness in editable mode..."
pip install -e . --no-deps

echo "[EvoSort] Setup complete! Verify with: MUJOCO_GL=egl python -c 'import torch, mujoco, libero, lerobot; print(\"OK\")'"
