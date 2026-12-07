import math
import threading
from pathlib import Path

from app.core.ai_runtime import ai_processing_lock
from app.core.config import get_settings


class YOLOTrackingService:
    def __init__(self):
        self._lock = threading.RLock()
        self._model = None
        self._cv2 = None

    def _load(self) -> None:
        if self._model is not None:
            return

        with self._lock:
            if self._model is not None:
                return

            try:
                import cv2
                from ultralytics import YOLO
            except ImportError as exc:
                raise RuntimeError(
                    "YOLO dependencies are not installed. Install the backend vision extra."
                ) from exc

            settings = get_settings()
            model_path = Path(settings.yolo_model_path).expanduser()

            if settings.object_detection_local_only and not model_path.is_file():
                raise RuntimeError(
                    "The configured YOLO model file is not available locally."
                )

            try:
                model = YOLO(str(model_path))
            except Exception as exc:
                raise RuntimeError(
                    "The configured YOLO model could not be loaded. Check YOLO_MODEL_PATH."
                ) from exc

            self._cv2 = cv2
            self._model = model

    def detect_video(self, video_path: Path):
        with ai_processing_lock:
            self._load()
        settings = get_settings()

        capture = self._cv2.VideoCapture(str(video_path))
        if not capture.isOpened():
            capture.release()
            raise RuntimeError("OpenCV could not open this recording.")

        fps = float(capture.get(self._cv2.CAP_PROP_FPS) or 0)
        frame_count = int(capture.get(self._cv2.CAP_PROP_FRAME_COUNT) or 0)
        capture.release()

        if fps <= 0:
            fps = 25.0

        maximum_stride = (
            math.ceil(frame_count / settings.object_detection_max_frames)
            if frame_count > 0
            else 1
        )
        interval_stride = max(
            1,
            round(fps * settings.object_detection_frame_interval_seconds),
        )
        frame_stride = max(1, maximum_stride, interval_stride)

        with self._lock:
            results = iter(
                self._model.track(
                    source=str(video_path),
                    tracker="bytetrack.yaml",
                    conf=settings.object_detection_confidence,
                    vid_stride=frame_stride,
                    stream=True,
                    verbose=False,
                    persist=False,
                )
            )

            frame_number = 0
            while True:
                try:
                    with ai_processing_lock:
                        result = next(results)
                except StopIteration:
                    break

                boxes = result.boxes
                if boxes is not None and len(boxes) > 0:
                    coordinates = boxes.xyxy.cpu().tolist()
                    confidences = boxes.conf.cpu().tolist()
                    class_ids = boxes.cls.cpu().tolist()
                    track_ids = boxes.id.cpu().tolist() if boxes.id is not None else None
                    names = result.names or self._model.names
                    timestamp_seconds = frame_number * frame_stride / fps

                    for detection_index, coordinates_for_box in enumerate(coordinates):
                        class_id = int(class_ids[detection_index])
                        if isinstance(names, dict):
                            class_name = str(names.get(class_id, class_id))
                        else:
                            class_name = str(names[class_id])

                        yield {
                            "timestamp_seconds": round(timestamp_seconds, 3),
                            "class_id": class_id,
                            "class_name": class_name[:100],
                            "confidence": round(float(confidences[detection_index]), 5),
                            "track_id": (
                                int(track_ids[detection_index])
                                if track_ids is not None
                                else None
                            ),
                            "bounding_box": {
                                "x1": round(float(coordinates_for_box[0]), 2),
                                "y1": round(float(coordinates_for_box[1]), 2),
                                "x2": round(float(coordinates_for_box[2]), 2),
                                "y2": round(float(coordinates_for_box[3]), 2),
                            },
                        }

                frame_number += 1



yolo_tracking_service = YOLOTrackingService()
