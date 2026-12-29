"""Optional CLIP zero-shot image classifier (openai/clip-vit-base-patch32)."""

import os
from pathlib import Path

from PIL import Image

from app.ai.constants import CLIP_PROMPTS

CLIP_MODEL_ID = "openai/clip-vit-base-patch32"


class CLIPClassifier:
    """Lazy-loading adapter for Hugging Face CLIP.

    Reports availability honestly and never fabricates CLIP predictions when
    torch/transformers are unavailable or CLIP is disabled via environment.
    """

    def __init__(self, enabled: bool | None = None):
        if enabled is None:
            env_flag = os.getenv("ENABLE_CLIP", "0").lower()
            mode = os.getenv("AI_MODEL_MODE", "hybrid").lower()
            enabled = env_flag in ("1", "true", "yes") or mode == "clip"
        self.enabled = enabled
        self._model = None
        self._processor = None
        self._torch = None
        self._load_error: str | None = None

    def _ensure_loaded(self) -> bool:
        if not self.enabled:
            self._load_error = "CLIP disabled (set ENABLE_CLIP=1 or AI_MODEL_MODE=clip)."
            return False
        if self._model is not None and self._processor is not None:
            return True
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor

            self._torch = torch
            self._processor = CLIPProcessor.from_pretrained(CLIP_MODEL_ID)
            self._model = CLIPModel.from_pretrained(CLIP_MODEL_ID)
            self._model.eval()
            return True
        except Exception as exc:  # pragma: no cover - optional heavy dependency
            self._load_error = f"CLIP unavailable: {exc}"
            return False

    def predict(self, image_path: str | None) -> dict:
        if not image_path or not Path(image_path).is_file():
            return {
                "available": False,
                "model_id": CLIP_MODEL_ID,
                "predicted_category": None,
                "confidence": None,
                "scores": {},
                "reason": "No image provided.",
            }

        if not self._ensure_loaded():
            return {
                "available": False,
                "model_id": CLIP_MODEL_ID,
                "predicted_category": None,
                "confidence": None,
                "scores": {},
                "reason": self._load_error,
            }

        categories = list(CLIP_PROMPTS.keys())
        prompts = [CLIP_PROMPTS[c] for c in categories]

        with Image.open(image_path) as img:
            rgb = img.convert("RGB")
            inputs = self._processor(
                text=prompts, images=rgb, return_tensors="pt", padding=True
            )
            with self._torch.no_grad():
                outputs = self._model(**inputs)
                probs = outputs.logits_per_image.softmax(dim=1)[0].tolist()

        scores = {cat: round(float(prob), 4) for cat, prob in zip(categories, probs)}
        best_cat = max(scores, key=scores.get)
        return {
            "available": True,
            "model_id": CLIP_MODEL_ID,
            "predicted_category": best_cat,
            "confidence": scores[best_cat],
            "scores": scores,
            "reason": None,
        }
