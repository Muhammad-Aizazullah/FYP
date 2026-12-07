# Live Camera Monitoring

EyeSecure uses FFmpeg to convert authorized camera inputs into short HLS playlists and transport-stream segments for browser playback.

## API routes

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `/api/cameras/{camera_id}/live/start` | Start a live stream for an accessible camera |
| POST | `/api/cameras/{camera_id}/live/stop` | Stop the camera's live stream |
| GET | `/api/cameras/{camera_id}/live/status` | Check process and playlist readiness |
| GET | `/api/cameras/{camera_id}/live/playlist.m3u8` | Read the HLS playlist |
| GET | `/api/cameras/{camera_id}/live/{segment_name}` | Read a validated HLS segment |

All routes require an authenticated session and camera access. Start and stop requests also require CSRF validation. HLS playlist and segment responses are not cached.

## Process behavior

- A maximum of four live stream processes can run concurrently in one application process.
- A camera can have only one live stream process at a time.
- FFmpeg transcodes video to H.264 and creates two-second HLS segments.
- Temporary HLS output is written under the operating system temporary directory, not the recording archive quota.
- A stream is stopped when its camera is disabled or reaches the camera monitor's offline threshold.
- Streams with no playlist/status/segment activity are stopped after 90 seconds of inactivity.
- All managed live streams are stopped during application shutdown.

## Browser playback

The frontend uses native HLS playback when supported and HLS.js for browsers that do not support HLS natively. The frontend loads a pinned HLS.js build from jsDelivr. Production deployments must allow that script source or bundle HLS.js locally.

## Operational notes

FFmpeg must be installed and discoverable through `FFMPEG_BINARY`. The selected FFmpeg build must include the `libx264` encoder and HLS muxer. The browser needs access to the frontend origin and the same-origin `/api` routes.

The live stream manager is process-local. Run a single API worker unless live stream ownership is moved to a shared process coordinator. Multiple independent API workers would each maintain their own live stream process registry and concurrency limit.
