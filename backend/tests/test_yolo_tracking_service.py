from pathlib import Path

from app.services.yolo_tracking_service import YOLOTrackingService


class FakeTensor:
    def __init__(self, values):
        self.values = values

    def cpu(self):
        return self

    def tolist(self):
        return self.values


class FakeBoxes:
    def __init__(self):
        self.xyxy = FakeTensor([[10.0, 20.0, 100.0, 200.0]])
        self.conf = FakeTensor([0.91])
        self.cls = FakeTensor([0.0])
        self.id = FakeTensor([7.0])

    def __len__(self):
        return 1


class FakeCapture:
    def isOpened(self):
        return True

    def get(self, property_id):
        if property_id == 1:
            return 30.0
        if property_id == 2:
            return 600
        return 0

    def release(self):
        return None


class FakeCV2:
    CAP_PROP_FPS = 1
    CAP_PROP_FRAME_COUNT = 2

    @staticmethod
    def VideoCapture(_path):
        return FakeCapture()


class FakeResult:
    boxes = FakeBoxes()
    names = {0: "person"}


class FakeModel:
    def __init__(self):
        self.arguments = None

    def track(self, **kwargs):
        self.arguments = kwargs
        return [FakeResult(), FakeResult()]


def test_yolo_tracking_uses_bytetrack_and_samples_frames(monkeypatch, tmp_path):
    service = YOLOTrackingService()
    model = FakeModel()
    service._model = model
    service._cv2 = FakeCV2
    monkeypatch.setattr(
        "app.services.yolo_tracking_service.get_settings",
        lambda: type(
            "Settings",
            (),
            {
                "object_detection_frame_interval_seconds": 5,
                "object_detection_max_frames": 500,
                "object_detection_confidence": 0.35,
            },
        )(),
    )

    events = list(service.detect_video(Path(tmp_path / "video.mp4")))

    assert len(events) == 2
    assert events[0]["class_name"] == "person"
    assert events[0]["track_id"] == 7
    assert events[0]["timestamp_seconds"] == 0
    assert events[1]["timestamp_seconds"] == 5
    assert events[0]["bounding_box"]["x1"] == 10
    assert model.arguments["tracker"] == "bytetrack.yaml"
    assert model.arguments["vid_stride"] == 150
    assert model.arguments["persist"] is False
