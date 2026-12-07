import { apiRequest } from "../core/api";

interface DetectionStatus {
  enabled: boolean;
  indexed_recordings: number;
  pending_recordings: number;
  failed_recordings: number;
  detection_events: number;
}

interface CameraItem {
  id: string;
  name: string;
}

interface DetectionEventItem {
  id: string;
  recording_id: string;
  camera_id: string | null;
  camera_name: string;
  detected_at: string;
  timestamp_seconds: number;
  class_id: number;
  class_name: string;
  confidence: number;
  track_id: number | null;
  bounding_box: {
    x1: number;
    y1: number;
    x2: number;
    y2: number;
  };
  playback_url: string;
}

export async function renderDetections(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading tracked objects</span></div>';

  try {
    const [status, cameras] = await Promise.all([
      apiRequest<DetectionStatus>("/api/detections/status"),
      apiRequest<CameraItem[]>("/api/cameras")
    ]);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">OBJECT TRACKING</span><h1>Detected objects</h1><p class="page-description">Review objects detected and tracked in completed recordings.</p></div>
      </div>
      <section class="detection-summary">
        <div><span>Processed recordings</span><strong>${status.indexed_recordings}</strong></div>
        <div><span>Detection events</span><strong>${status.detection_events.toLocaleString("en")}</strong></div>
        <div><span>Waiting for processing</span><strong>${status.pending_recordings}</strong></div>
        <div><span>Processing failures</span><strong>${status.failed_recordings}</strong></div>
      </section>
      ${status.enabled ? "" : '<div class="detection-disabled-notice"><strong>Object detection is disabled.</strong><span>Install the optional vision dependencies and enable OBJECT_DETECTION_ENABLED to process recordings with YOLO and ByteTrack.</span></div>'}
      <section class="panel detection-panel">
        <div class="panel-heading"><div><span class="eyebrow">EVENT HISTORY</span><h2>Tracked objects</h2></div><span class="panel-meta">Latest 500 events</span></div>
        <form id="detection-filter-form" class="detection-filters">
          <label>Object class<input type="text" name="class_name" placeholder="e.g. person, backpack, car" /></label>
          <label>Camera<select name="camera_id"><option value="">All accessible cameras</option>${cameras.map((camera) => `<option value="${escapeHtml(camera.id)}">${escapeHtml(camera.name)}</option>`).join("")}</select></label>
          <button class="button button-primary" type="submit">Apply filters</button>
        </form>
        <div class="detection-table-wrap">
          <table class="data-table detection-table">
            <thead><tr><th>Object</th><th>Camera</th><th>Detected at</th><th>Confidence</th><th>Track ID</th><th>Recording</th></tr></thead>
            <tbody id="detection-events"><tr><td colspan="6" class="table-empty">Loading events...</td></tr></tbody>
          </table>
        </div>
      </section>
      <div class="detection-message" id="detection-message" role="status"></div>
    `;

    const form = target.querySelector<HTMLFormElement>("#detection-filter-form");
    if (form) {
      form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const data = new FormData(form);
        const className = String(data.get("class_name") ?? "").trim();
        const cameraId = String(data.get("camera_id") ?? "");
        const params = new URLSearchParams({ limit: "500" });
        if (className) params.set("class_name", className);
        if (cameraId) params.set("camera_id", cameraId);
        await loadEvents(target, params);
      });
    }

    await loadEvents(target, new URLSearchParams({ limit: "500" }));
  } catch (error) {
    const message = error instanceof Error ? error.message : "Detection events could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load detections</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderDetections(target);
    });
  }
}

async function loadEvents(target: HTMLElement, params: URLSearchParams): Promise<void> {
  const body = target.querySelector<HTMLElement>("#detection-events");
  const message = target.querySelector<HTMLElement>("#detection-message");
  if (!body) return;

  body.innerHTML = '<tr><td colspan="6" class="table-empty">Loading events...</td></tr>';
  try {
    const events = await apiRequest<DetectionEventItem[]>(`/api/detections?${params.toString()}`);
    body.innerHTML = events.length
      ? events.map((event) => `
        <tr>
          <td><span class="detection-class">${escapeHtml(event.class_name)}</span></td>
          <td>${escapeHtml(event.camera_name)}</td>
          <td>${formatDate(event.detected_at)}<span class="detection-subtime">${formatTimestamp(event.timestamp_seconds)}</span></td>
          <td>${Math.round(event.confidence * 100)}%</td>
          <td>${event.track_id === null ? "Not tracked" : `#${event.track_id}`}</td>
          <td><a class="text-button" href="${escapeHtml(event.playback_url)}" target="_blank" rel="noopener">Open video ↗</a></td>
        </tr>
      `).join("")
      : '<tr><td colspan="6" class="table-empty">No tracked object events match these filters.</td></tr>';
    if (message) message.textContent = "";
  } catch (error) {
    body.innerHTML = '<tr><td colspan="6" class="table-empty">Could not load detection events.</td></tr>';
    if (message) message.textContent = error instanceof Error ? error.message : "Detection events could not be loaded.";
  }
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unavailable";
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function formatTimestamp(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  return `At ${minutes}m ${remainingSeconds}s`;
}

function escapeHtml(value: string): string {
  const entities: Record<string, string> = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}
