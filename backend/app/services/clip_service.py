import threading
from io import BytesIO
from pathlib import Path

from app.core.ai_runtime import ai_processing_lock
from app.core.config import get_settings


class CLIPEmbeddingService:
    def __init__(self):
        self._lock = threading.RLock()
        self._torch = None
        self._numpy = None
        self._model = None
        self._processor = None
        self._device = None

    def _load(self) -> None:
        if self._model is not None:
            return

        with self._lock:
            if self._model is not None:
                return

            try:
                import numpy
                import torch
                from transformers import CLIPModel, CLIPProcessor
            except ImportError as exc:
                raise RuntimeError(
                    "Local AI dependencies are not installed. Install the backend ai extra."
                ) from exc

            settings = get_settings()
            try:
                processor = CLIPProcessor.from_pretrained(
                    settings.clip_model_id,
                    local_files_only=settings.ai_model_local_only,
                )
                model = CLIPModel.from_pretrained(
                    settings.clip_model_id,
                    local_files_only=settings.ai_model_local_only,
                )
            except Exception as exc:
                raise RuntimeError(
                    "The configured CLIP model could not be loaded. Check model availability "
                    "and CLIP_MODEL_ID."
                ) from exc

            device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            model.to(device)
            model.eval()

            self._torch = torch
            self._numpy = numpy
            self._model = model
            self._processor = processor
            self._device = device

    def embed_text(self, text: str):
        with ai_processing_lock:
            self._load()
            with self._lock, self._torch.inference_mode():
                inputs = self._processor(
                    text=[text],
                    return_tensors="pt",
                    padding=True,
                    truncation=True,
                )
                inputs = {key: value.to(self._device) for key, value in inputs.items()}
                features = self._model.get_text_features(**inputs)
                return self._normalize(features)[0]

    def embed_images(self, image_paths: list[Path]):
        with ai_processing_lock:
            with ai_processing_lock:
            self._load()
        try:
            from PIL import Image
        except ImportError as exc:
            raise RuntimeError("Pillow is not installed. Install the backend ai extra.") from exc

        images = []
        for image_path in image_paths:
            with Image.open(image_path) as image:
                images.append(image.convert("RGB"))

        with ai_processing_lock, self._lock, self._torch.inference_mode():
            inputs = self._processor(images=images, return_tensors="pt")
            pixel_values = inputs["pixel_values"].to(self._device)
            features = self._model.get_image_features(pixel_values=pixel_values)
            return self._normalize(features)

    def embed_image_bytes(self, image_bytes: bytes):
        self._load()
        try:
            from PIL import Image
        except ImportError as exc:
            raise RuntimeError("Pillow is not installed. Install the backend ai extra.") from exc

        with Image.open(BytesIO(image_bytes)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise ValueError("Unsupported image format.")
            if image.width * image.height > 25_000_000:
                raise ValueError("Image dimensions exceed the supported limit.")
            rgb_image = image.convert("RGB")

        with ai_processing_lock, self._lock, self._torch.inference_mode():
            inputs = self._processor(images=[rgb_image], return_tensors="pt")
            pixel_values = inputs["pixel_values"].to(self._device)
            features = self._model.get_image_features(pixel_values=pixel_values)
            return self._normalize(features)[0]

    def _normalize(self, features):
        normalized = self._torch.nn.functional.normalize(features, p=2, dim=-1)
        return normalized.detach().cpu().numpy().astype(self._numpy.float32)


clip_embedding_service = CLIPEmbeddingService()
