from app.services import stream_service


def test_live_stream_command_builds_rtsp_hls_transcode(tmp_path, monkeypatch):
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "/usr/bin/ffmpeg")

    command = stream_service.build_live_stream_command(
        "rtsp://camera.local/stream",
        tmp_path,
    )

    assert command[0] == "/usr/bin/ffmpeg"
    assert command[command.index("-rtsp_transport") + 1] == "tcp"
    assert command[command.index("-c:v") + 1] == "libx264"
    assert command[command.index("-f") + 1] == "hls"
    assert command[command.index("-hls_time") + 1] == "1"
    assert command[command.index("-hls_list_size") + 1] == "3"
    assert command[command.index("-force_key_frames") + 1] == "expr:gte(t,n_forced*1)"
    assert command[command.index("-preset") + 1] == "ultrafast"
    assert str(tmp_path / "index.m3u8") == command[-1]


def test_live_stream_command_does_not_force_rtsp_transport_for_http(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg")

    command = stream_service.build_live_stream_command(
        "https://camera.local/live",
        tmp_path,
    )

    assert "-rtsp_transport" not in command
    assert "-hls_segment_filename" in command
    assert str(tmp_path / "segment_%05d.ts") in command
