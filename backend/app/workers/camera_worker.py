from app.services.stream_service import inspect_stream


def check_camera_stream(camera) -> dict:
    result = inspect_stream(camera.stream_url)
    return {
        "camera_id": str(camera.id),
        "available": result["available"],
        "streams": result["streams"],
    }
