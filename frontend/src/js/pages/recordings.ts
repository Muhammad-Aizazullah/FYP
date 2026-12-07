import { apiRequest } from "../core/api";

interface RecordingItem {
  id: string;
  camera_id: string | null;
  camera_name_snapshot: string;
  file_name: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number;
  file_size_bytes: number;
  index_status: string;
  indexed_at: string | null;
  detection_status: string;
  detected_at: string | null;
}

interface RecordingResponse {
  items: RecordingItem[];
  total: number;
  limit: number;
  offset: number;
}

export async function renderRecordings(target: HTMLElement): Promise<void> {
  const statusFilter = target.dataset.statusFilter ?? "";
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading recordings</span></div>';

  try {
    const query = new URLSearchParams({ limit: "50" });
    if (statusFilter) query.set("status", statusFilter);
    const data = await apiRequest<RecordingResponse>(`/api/recordings?${query.toString()}`);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">VIDEO ARCHIVE</span><h1>Recordings</h1><p class="page-description">Browse, preview and download camera recordings.</p></div>
        <button class="button button-secondary" data-refresh type="button">Refresh</button>
      </div>
      <section class="panel recordings-panel">
        <div class="recordings-toolbar">
          <span class="panel-meta">${data.total} recordings in archive</span>
          <label class="recording-filter">Status
            <select id="recording-status">
              <option value="" ${statusFilter === "" ? "selected" : ""}>All statuses</option>
              <option value="recording" ${statusFilter === "recording" ? "selected" : ""}>Recording</option>
              <option value="completed" ${statusFilter === "completed" ? "selected" : ""}>Completed</option>
              <option value="failed" ${statusFilter === "failed" ? "selected" : ""}>Failed</option>
            </select>
          </label>
        </div>
        ${data.items.length ? `
          <div class="recording-table-wrap">
            <table class="recording-table">
              <thead><tr><th>Camera</th><th>Started</th><th>Duration</th><th>File size</th><th>Status</th><th>AI index</th><th>Object tracking</th><th>Actions</th></tr></thead>
              <tbody>
                ${data.items.map((item) => `
                  <tr>
                    <td><strong>${escapeHtml(item.camera_name_snapshot)}</strong><small>${escapeHtml(item.file_name)}</small></td>
                    <td>${formatDateTime(item.started_at)}</td>
                    <td>${formatDuration(item.duration_seconds)}</td>
                    <td>${formatBytes(item.file_size_bytes)}</td>
                    <td><span class="recording-status-badge status-${escapeHtml(item.status)}">${escapeHtml(formatStatus(item.status))}</span></td>
                    <td><span class="recording-status-badge index-${escapeHtml(item.index_status)}">${escapeHtml(formatStatus(item.index_status))}</span></td>
                    <td><span class="recording-status-badge tracking-${escapeHtml(item.detection_status)}">${escapeHtml(formatStatus(item.detection_status))}</span></td>
                    <td>
                      <div class="recording-actions">
                        ${item.status === "completed" ? `
                          <button class="text-button" data-preview="${escapeHtml(item.id)}" type="button">Preview</button>
                          <a class="text-button" href="/api/recordings/${encodeURIComponent(item.id)}/download">Download</a>
                        ` : '<span class="table-muted">Unavailable</span>'}
                      </div>
                    </td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
          <div id="recording-preview" class="recording-preview" hidden></div>
        ` : '<div class="empty-state">No recordings match this filter.</div>'}
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderRecordings(target);
    });

    target.querySelector<HTMLSelectElement>("#recording-status")?.addEventListener("change", (event) => {
      target.dataset.statusFilter = (event.currentTarget as HTMLSelectElement).value;
      void renderRecordings(target);
    });

    target.querySelectorAll<HTMLButtonElement>("[data-preview]").forEach((button) => {
      button.addEventListener("click", () => {
        const id = button.dataset.preview;
        const preview = target.querySelector<HTMLElement>("#recording-preview");
        if (!id || !preview) return;
        preview.hidden = false;
        preview.innerHTML = `
          <div class="preview-heading"><strong>Recording preview</strong><button class="text-button" data-close-preview type="button">Close</button></div>
          <video controls preload="metadata" src="/api/recordings/${encodeURIComponent(id)}/playback"></video>
        `;
        preview.querySelector<HTMLButtonElement>("[data-close-preview]")?.addEventListener("click", () => {
          const video = preview.querySelector("video");
          video?.pause();
          preview.hidden = true;
          preview.innerHTML = "";
        });
      });
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Recordings could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load recordings</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderRecordings(target);
    });
  }
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function formatDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  if (minutes < 1) return `${remainingSeconds}s`;
  return `${minutes}m ${remainingSeconds}s`;
}

function formatBytes(value: number): string {
  if (value <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
}

function formatStatus(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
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
