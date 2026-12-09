import json
import shutil
import subprocess
from pathlib import Path

from app.core.config import get_settings


def get_ffmpeg_binary() -> str:
    binary = shutil.which(get_settings().ffmpeg_binary)
    if binary is None:
        raise RuntimeError(
            "FFmpeg executable was not found. Install FFmpeg or configure FFMPEG_BINARY."
        )
    return binary


def get_ffprobe_binary() -> str:
    binary = shutil.which(get_settings().ffprobe_binary)
    if binary is None:
        raise RuntimeError(
            "FFprobe executable was not found. Install FFmpeg or configure FFPROBE_BINARY."
        )
    return binary


def build_recording_command(stream_url: str, output_path: Path) -> list[str]:
    command = [
        get_ffmpeg_binary(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-y",
    ]
    if stream_url.lower().startswith(("rtsp://", "rtsps://")):
        command.extend(["-rtsp_transport", "tcp"])
    command.extend(
        [
            "-i",
            stream_url,
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            "-max_muxing_queue_size",
            "1024",
            str(output_path),
        ]
    )
    return command


def inspect_stream(stream_url: str, timeout_seconds: int = 12) -> dict:
    command = [
        get_ffprobe_binary(),
        "-v",
        "error",
        "-show_entries",
        "stream=codec_type,codec_name,width,height",
        "-of",
        "json",
    ]
    if stream_url.lower().startswith(("rtsp://", "rtsps://")):
        command.extend(["-rtsp_transport", "tcp"])
    command.append(stream_url)

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "streams": []}

    if result.returncode != 0:
        return {"available": False, "streams": []}

    try:
        streams = json.loads(result.stdout).get("streams", [])
    except ValueError:
        return {"available": False, "streams": []}

    return {"available": bool(streams), "streams": streams}


def build_live_stream_command(
    stream_url: str,
    output_directory: Path,
) -> list[str]:
    playlist_path = output_directory / "index.m3u8"
    segment_pattern = output_directory / "segment_%05d.ts"

    command = [
        get_ffmpeg_binary(),
        "-hide_banner",
        "-loglevel",
        "warning",
        "-nostats",
        "-fflags",
        "nobuffer",
        "-probesize",
        "1000000",
        "-analyzeduration",
        "1000000",
        "-y",
    ]

    if stream_url.lower().startswith(("rtsp://", "rtsps://")):
        command.extend(["-rtsp_transport", "tcp"])

    command.extend(
        [
            "-i",
            stream_url,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "zerolatency",
            "-pix_fmt",
            "yuv420p",
            "-g",
            "30",
            "-keyint_min",
            "30",
            "-sc_threshold",
            "0",
            "-force_key_frames",
            "expr:gte(t,n_forced*1)",
            "-f",
            "hls",
            "-hls_time",
            "1",
            "-hls_list_size",
            "3",
            "-hls_delete_threshold",
            "2",
            "-hls_flags",
            "delete_segments+append_list+omit_endlist+independent_segments+program_date_time",
            "-hls_segment_filename",
            str(segment_pattern),
            str(playlist_path),
        ]
    )

    return command

def validate_recording_file(file_path: Path, timeout_seconds: int = 15) -> bool:
    try:
        command = [
            get_ffprobe_binary(),
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,duration",
            "-of",
            "json",
            str(file_path),
        ]
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return False

    if result.returncode != 0:
        return False

    try:
        payload = json.loads(result.stdout)
    except (TypeError, ValueError):
        return False

    if not isinstance(payload, dict):
        return False

    streams = payload.get("streams", [])
    if not isinstance(streams, list):
        return False

    video_streams = [
        stream
        for stream in streams
        if isinstance(stream, dict) and stream.get("codec_type") == "video"
    ]
    if not video_streams:
        return False

    format_data = payload.get("format")
    format_duration = format_data.get("duration") if isinstance(format_data, dict) else None
    durations = [format_duration]
    durations.extend(stream.get("duration") for stream in video_streams)
    for duration in durations:
        try:
            if float(duration) > 0:
                return True
        except (TypeError, ValueError):
            continue

    return False
