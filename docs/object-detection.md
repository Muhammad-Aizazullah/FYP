# Local YOLO Object Detection and ByteTrack

EyeSecure can optionally process completed recordings with a local YOLO model and ByteTrack tracker. This creates searchable detection events with object class, confidence, track ID, bounding box, camera snapshot, and video timestamp.

## Processing flow

1. A recording is marked completed.
2. When `OBJECT_DETECTION_ENABLED=true`, the detection worker queues completed recordings.
3. OpenCV reads the video's frame rate and frame count.
4. YOLO processes sampled frames. The sampling stride is increased when needed to respect the configured maximum frame count.
5. Ultralytics ByteTrack assigns track IDs across sampled frames within the recording.
6. Detection events are stored in PostgreSQL and linked to the recording timestamp.
7. Users can browse and filter events. Operators only see events from cameras assigned to them.

Detection and inference run locally. The model may be downloaded the first time it is loaded; video frames are not sent to a hosted inference API.

## Optional installation

From the backend directory:

```powershell
pip install -e ".[vision]"
```

Configure the environment:

- `OBJECT_DETECTION_ENABLED=true`
- `YOLO_MODEL_PATH=yolov8n.pt`
- `OBJECT_DETECTION_LOCAL_ONLY=false` for the first model download
- `OBJECT_DETECTION_CONFIDENCE=0.35`
- `OBJECT_DETECTION_FRAME_INTERVAL_SECONDS=5`
- `OBJECT_DETECTION_MAX_FRAMES=500`

After the model file is available locally, set `OBJECT_DETECTION_LOCAL_ONLY=true` to prevent automatic model downloads.

## API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/detections/status` | Processing progress and event counts |
| GET | `/api/detections` | Permission-filtered detection history |
| POST | `/api/detections/reindex/{recording_id}` | Manager-only reprocessing of a completed recording |

The event list supports `camera_id`, `recording_id`, `class_name`, `from_time`, `to_time`, and `limit` filters. Reindex requests require CSRF validation.

## Processing states

Each recording has a detection state: `pending`, `processing`, `completed`, or `failed`. The worker makes up to three attempts. Managers can request a reprocess for a completed recording. A failed run removes partial detection events so incomplete results are not exposed.

## Current scope and limitations

- Processing is performed on completed recordings, not directly on live HLS feeds.
- ByteTrack IDs are scoped to an individual recording.
- Frames are sampled to control CPU usage; objects that appear only between sampled frames may not be detected.
- Detection events do not automatically create incidents. Incident rules and alert thresholds are a separate layer.
- The YOLO runtime is optional and disabled by default.
- CLIP and YOLO inference share a local AI lock to avoid simultaneous heavy inference workloads.
- The detection worker runs in the API process. Keep a single API worker until background jobs are moved to a shared queue.
