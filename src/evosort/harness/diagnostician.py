"""VLM + Telemetry Failure Diagnostician.

Extracts timestamped keyframe montage strips from failed/recovered rollouts and uses
either local Qwen2.5-VL-7B-Instruct, an OpenAI-compatible VLM API, or a telemetry-grounded
hybrid analyzer to produce a structured FailureDiagnosis.
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np
from PIL import Image, ImageDraw

from evosort.schema import FailureDiagnosis, FailureType, FixLayer, StepTelemetry


DIAGNOSIS_SYSTEM_PROMPT = """You are an embodied robotics failure diagnostician for warehouse pick-and-place sorting.
You are given a 4-frame chronological visual strip of a robot arm rollout (left-to-right: start, approach/grasp, transport, end) along with robot telemetry summary.
Classify the primary failure into exactly ONE of:
- GRASP_SLIP: failed grasp, empty gripper, or object dropped mid-transfer
- OBSTACLE_COLLISION: arm jammed, collided with container/obstacle, or blocked path
- PLACEMENT_OFFSET: object carried near target but released outside or misaligned
- TIMEOUT: hesitation, oscillation, or slow drift without completing task

Also recommend the fix layer:
- HARNESS_RETRY_RESET (if online reset/re-approach can recover)
- HARNESS_SUBGOAL_REPLAN (if breaking down or clarifying the subgoal instruction helps)
- MODEL_POST_TRAINING (if repeated low-level grasp/contact skill needs LoRA fine-tuning)
- HYBRID_HARNESS_AND_MODEL (both online recovery + trajectory curation for fine-tuning)

Reply ONLY with valid JSON:
{
  "failure_type": "GRASP_SLIP | OBSTACLE_COLLISION | PLACEMENT_OFFSET | TIMEOUT",
  "confidence": 0.0-1.0,
  "root_cause": "concise 1-sentence explanation",
  "visual_evidence": "what you see across the 4 frames",
  "recommended_fix_layer": "HARNESS_RETRY_RESET | HARNESS_SUBGOAL_REPLAN | MODEL_POST_TRAINING | HYBRID_HARNESS_AND_MODEL",
  "suggested_subgoal": "optional concrete recovery sub-instruction or null"
}
"""


def build_keyframe_strip(
    frames: Sequence[np.ndarray],
    num_keyframes: int = 4,
    save_path: Optional[str] = None,
) -> Image.Image:
    """Sample evenly spaced frames and stitch them into a labeled horizontal strip."""
    if not frames:
        img = Image.new("RGB", (256 * num_keyframes, 256), color=(30, 30, 30))
        if save_path:
            Path(save_path).parent.mkdir(parents=True, exist_ok=True)
            img.save(save_path)
        return img

    total = len(frames)
    indices = np.linspace(0, total - 1, min(num_keyframes, total), dtype=int).tolist()
    pil_frames = []
    for idx in indices:
        im = Image.fromarray(np.asarray(frames[idx], dtype=np.uint8)).convert("RGB")
        draw = ImageDraw.Draw(im)
        draw.rectangle([4, 4, 88, 24], fill=(0, 0, 0))
        draw.text((8, 8), f"t={idx:03d}", fill=(255, 255, 0))
        pil_frames.append(im)

    w, h = pil_frames[0].size
    strip = Image.new("RGB", (w * len(pil_frames), h))
    for i, im in enumerate(pil_frames):
        strip.paste(im, (i * w, 0))

    if save_path:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        strip.save(save_path)
    return strip


def summarize_telemetry(telemetry: Sequence[StepTelemetry]) -> tuple[str, FailureType, Optional[int]]:
    """Produce a concise physical telemetry summary and rule-based failure prior."""
    if not telemetry:
        return "No telemetry recorded.", FailureType.UNKNOWN, None

    total_steps = len(telemetry)
    grasp_steps = [t.step for t in telemetry if t.is_grasping_heuristic]
    fault_events = [(t.step, t.info.get("fault_event")) for t in telemetry if t.info.get("fault_event")]

    positions = np.array([t.eef_pos for t in telemetry], dtype=np.float32)
    total_path = float(np.sum(np.linalg.norm(np.diff(positions, axis=0), axis=1))) if total_steps > 1 else 0.0
    final_z = float(positions[-1, 2])
    max_z = float(positions[:, 2].max())

    # Heuristic failure prior from telemetry
    prior_type = FailureType.TIMEOUT
    fail_step: Optional[int] = total_steps - 1

    slip_events = [s for s, ev in fault_events if ev == "mid_episode_grasp_slip"]
    if slip_events:
        prior_type = FailureType.GRASP_SLIP
        fail_step = slip_events[0]
    elif grasp_steps and grasp_steps[-1] < total_steps - 25:
        # Held object earlier, lost it well before episode end
        prior_type = FailureType.GRASP_SLIP
        fail_step = grasp_steps[-1]
    elif grasp_steps and grasp_steps[-1] >= total_steps - 25:
        # Carried object until near the end but task still not complete -> placement offset
        prior_type = FailureType.PLACEMENT_OFFSET
        fail_step = grasp_steps[-1]
    elif total_path < 0.25:
        prior_type = FailureType.OBSTACLE_COLLISION
        fail_step = total_steps // 2

    summary = (
        f"steps={total_steps}, grasped_steps={len(grasp_steps)} "
        f"(first={grasp_steps[0] if grasp_steps else 'none'}, last={grasp_steps[-1] if grasp_steps else 'none'}), "
        f"eef_path_len={total_path:.2f}m, max_z={max_z:.3f}m, final_z={final_z:.3f}m, "
        f"fault_events={[ev for _, ev in fault_events[:3]]}"
    )
    return summary, prior_type, fail_step


class FailureDiagnostician:
    """Multi-backend VLM Failure Diagnostician (local Qwen2.5-VL / OpenAI API / telemetry hybrid)."""

    def __init__(
        self,
        backend: str = "telemetry_hybrid",
        model_id: str = "Qwen/Qwen2.5-VL-7B-Instruct",
        device: str = "cuda",
        num_keyframes: int = 4,
    ) -> None:
        self.backend = backend
        self.model_id = model_id
        self.device = device
        self.num_keyframes = num_keyframes
        self._qwen_model = None
        self._qwen_processor = None

    def _ensure_qwen_loaded(self) -> None:
        if self._qwen_model is not None:
            return
        import torch
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

        self._qwen_processor = AutoProcessor.from_pretrained(self.model_id)
        self._qwen_model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            self.model_id,
            torch_dtype=torch.bfloat16,
            device_map=self.device,
        )
        self._qwen_model.eval()

    def unload(self) -> None:
        """Release VLM VRAM cleanly when sharing a single GPU with a VLA policy."""
        if self._qwen_model is not None:
            import gc
            import torch

            del self._qwen_model
            del self._qwen_processor
            self._qwen_model = None
            self._qwen_processor = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

    @staticmethod
    def _parse_json_response(text: str) -> Optional[dict]:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except Exception:
            return None

    def _diagnose_qwen_local(
        self,
        strip: Image.Image,
        instruction: str,
        telemetry_summary: str,
    ) -> Optional[dict]:
        import torch

        self._ensure_qwen_loaded()
        user_text = (
            f"Task instruction: {instruction}\n"
            f"Telemetry summary: {telemetry_summary}\n"
            f"Analyze the 4-frame strip and return ONLY the JSON diagnosis."
        )
        messages = [
            {"role": "system", "content": DIAGNOSIS_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "image", "image": strip},
                    {"type": "text", "text": user_text},
                ],
            },
        ]
        prompt = self._qwen_processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        inputs = self._qwen_processor(
            text=[prompt],
            images=[strip],
            padding=True,
            return_tensors="pt",
        ).to(self._qwen_model.device)

        with torch.inference_mode():
            output_ids = self._qwen_model.generate(**inputs, max_new_tokens=256, do_sample=False)
        trimmed = output_ids[0][inputs["input_ids"].shape[1] :]
        decoded = self._qwen_processor.decode(trimmed, skip_special_tokens=True)
        return self._parse_json_response(decoded)

    def _diagnose_openai_api(
        self,
        strip: Image.Image,
        instruction: str,
        telemetry_summary: str,
    ) -> Optional[dict]:
        from openai import OpenAI

        buf = io.BytesIO()
        strip.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

        client = OpenAI(
            api_key=os.environ.get("OPENAI_API_KEY", ""),
            base_url=os.environ.get("OPENAI_BASE_URL") or None,
        )
        resp = client.chat.completions.create(
            model=self.model_id,
            temperature=0.0,
            max_tokens=300,
            messages=[
                {"role": "system", "content": DIAGNOSIS_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": f"Task: {instruction}\nTelemetry: {telemetry_summary}\nReturn JSON only.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"},
                        },
                    ],
                },
            ],
        )
        return self._parse_json_response(resp.choices[0].message.content or "")

    def diagnose(
        self,
        frames: Sequence[np.ndarray],
        telemetry: Sequence[StepTelemetry],
        instruction: str,
        save_strip_path: Optional[str] = None,
    ) -> FailureDiagnosis:
        """Run end-to-end failure diagnosis from rollout frames + telemetry."""
        strip = build_keyframe_strip(frames, num_keyframes=self.num_keyframes, save_path=save_strip_path)
        tele_summary, prior_type, fail_step = summarize_telemetry(telemetry)

        parsed: Optional[dict] = None
        used_backend = self.backend

        if self.backend == "qwen25_vl_local":
            try:
                parsed = self._diagnose_qwen_local(strip, instruction, tele_summary)
            except Exception as exc:
                used_backend = f"telemetry_hybrid(fallback:{type(exc).__name__})"
        elif self.backend == "openai_api" and os.environ.get("OPENAI_API_KEY"):
            try:
                parsed = self._diagnose_openai_api(strip, instruction, tele_summary)
            except Exception as exc:
                used_backend = f"telemetry_hybrid(fallback:{type(exc).__name__})"

        if parsed is not None:
            ftype = FailureType(parsed.get("failure_type", prior_type.value)) if parsed.get("failure_type") in FailureType._value2member_map_ else prior_type
            flayer_raw = parsed.get("recommended_fix_layer", "HYBRID_HARNESS_AND_MODEL")
            flayer = FixLayer(flayer_raw) if flayer_raw in FixLayer._value2member_map_ else FixLayer.HYBRID_HARNESS_AND_MODEL
            return FailureDiagnosis(
                failure_type=ftype,
                failure_step=fail_step,
                confidence=float(parsed.get("confidence", 0.8)),
                root_cause=str(parsed.get("root_cause", f"Detected {ftype.value}")),
                visual_evidence=str(parsed.get("visual_evidence", "4-frame strip analyzed by VLM.")),
                telemetry_evidence=tele_summary,
                recommended_fix_layer=flayer,
                suggested_subgoal=parsed.get("suggested_subgoal"),
                diagnostician_backend=used_backend,
            )

        # Deterministic telemetry-grounded fallback
        layer_map = {
            FailureType.GRASP_SLIP: FixLayer.HYBRID_HARNESS_AND_MODEL,
            FailureType.OBSTACLE_COLLISION: FixLayer.HARNESS_SUBGOAL_REPLAN,
            FailureType.PLACEMENT_OFFSET: FixLayer.HARNESS_RETRY_RESET,
            FailureType.TIMEOUT: FixLayer.HARNESS_RETRY_RESET,
            FailureType.UNKNOWN: FixLayer.MODEL_POST_TRAINING,
        }
        return FailureDiagnosis(
            failure_type=prior_type,
            failure_step=fail_step,
            confidence=0.75,
            root_cause=f"Telemetry analysis classified episode failure as {prior_type.value} near step {fail_step}.",
            visual_evidence=f"Saved {self.num_keyframes}-frame chronological strip for inspection.",
            telemetry_evidence=tele_summary,
            recommended_fix_layer=layer_map.get(prior_type, FixLayer.HYBRID_HARNESS_AND_MODEL),
            suggested_subgoal=f"carefully re-approach and {instruction}",
            diagnostician_backend=used_backend,
        )
