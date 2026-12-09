import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface RecordingItem {
  id: string;
  camera_id: string | null;
  camera_name_snapshot: string;
  camera_location_snapshot: string | null;
  file_name: string;
  status: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number;
  file_size_bytes: number;
}

interface RecordingResponse {
  items: RecordingItem[];
  total: number;
  limit: number;
  offset: number;
}

interface CameraOption {
  id: string;
  name: string;
}

interface ActiveRecording {
  camera_id: string;
  recording_id: string;
}

const PAGE_SIZE = 25;
const MANAGER_ROLES = new Set(["main_admin", "admin"]);

export async function renderRecordings(target: HTMLElement, user: AuthUser): Promise<void> {
  const state = {
    status: target.dataset.statusFilter ?? "",
    camera: target.dataset.cameraFilter ?? "",
    startDate: target.dataset.startDate ?? "",
    endDate: target.dataset.endDate ?? "",
    offset: Number(target.dataset.offset ?? "0")
  };
  const canManage = MANAGER_ROLES.has(user.role);
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading recordings</span></div>';

  try {
    const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(state.offset) });
    if (state.status) query.set("status", state.status);
    if (state.camera) query.set("camera_id", state.camera);
    if (state.startDate) query.set("start_date", new Date(`${state.startDate}T00:00:00`).toISOString());
    if (state.endDate) query.set("end_date", new Date(`${state.endDate}T23:59:59.999`).toISOString());

    const [data, cameras, active] = await Promise.all([
      apiRequest<RecordingResponse>(`/api/recordings?${query.toString()}`),
      apiRequest<CameraOption[]>("/api/cameras"),
      apiRequest<ActiveRecording[]>("/api/recordings/active")
    ]);
    const activeIds = new Set(active.map((item) => item.recording_id));
    const totalPages = Math.max(1, Math.ceil(data.total / PAGE_SIZE));
    const currentPage = Math.floor(state.offset / PAGE_SIZE) + 1;

    target.dataset.statusFilter = state.status;
    target.dataset.cameraFilter = state.camera;
    target.dataset.startDate = state.startDate;
    target.dataset.endDate = state.endDate;
    target.dataset.offset = String(state.offset);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">VIDEO ARCHIVE</span><h1>Recordings</h1><p class="page-description">Search, preview, download and manage camera recordings.</p></div>
        <button class="button button-secondary" data-refresh type="button">Refresh</button>
      </div>
      <section class="panel recordings-panel">
        <div class="recordings-toolbar">
          <span class="panel-meta">${data.total} recordings in archive</span>
          <div class="recording-toolbar-actions">
            <span class="recording-live-count">${active.length} active ${active.length === 1 ? "recording" : "recordings"}</span>
            <button class="button button-secondary" data-clear-filters type="button">Clear filters</button>
          </div>
        </div>
        <form class="recording-filters" id="recording-filters">
          <label>Camera
            <select name="camera_id">
              <option value="">All cameras</option>
              ${cameras.map((camera) => `<option value="${escapeHtml(camera.id)}" ${state.camera === camera.id ? "selected" : ""}>${escapeHtml(camera.name)}</option>`).join("")}
            </select>
          </label>
          <label>Status
            <select name="status">
              <option value="" ${state.status === "" ? "selected" : ""}>All statuses</option>
              <option value="recording" ${state.status === "recording" ? "selected" : ""}>Recording</option>
              <option value="completed" ${state.status === "completed" ? "selected" : ""}>Completed</option>
              <option value="failed" ${state.status === "failed" ? "selected" : ""}>Failed</option>
            </select>
          </label>
          <label>From<input type="date" name="start_date" value="${escapeHtml(state.startDate)}"></label>
          <label>To<input type="date" name="end_date" value="${escapeHtml(state.endDate)}"></label>
          <button class="button button-primary" type="submit">Apply filters</button>
        </form>
        ${data.items.length ? `
          <div class="recording-table-wrap">
            <table class="recording-table">
              <thead><tr><th>Camera</th><th>Started</th><th>Duration</th><th>File size</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                ${data.items.map((item) => {
                  const isActive = activeIds.has(item.id) || item.status === "recording";
                  return `
                    <tr>
                      <td><strong>${escapeHtml(item.camera_name_snapshot)}</strong><small>${escapeHtml(item.camera_location_snapshot ?? item.file_name)}</small></td>
                      <td>${formatDateTime(item.started_at)}</td>
                      <td>${formatDuration(item.duration_seconds)}</td>
                      <td>${formatBytes(item.file_size_bytes)}</td>
                      <td><span class="recording-status-badge status-${escapeHtml(item.status)}">${isActive ? "Recording now" : escapeHtml(formatStatus(item.status))}</span></td>
                      <td>
                        <div class="recording-actions">
                          ${item.status === "completed" ? `
                            <button class="text-button" data-preview="${escapeHtml(item.id)}" type="button">Preview</button>
                            <a class="text-button" href="/api/recordings/${encodeURIComponent(item.id)}/download">Download</a>
                          ` : '<span class="table-muted">Media unavailable</span>'}
                          ${canManage && !isActive ? `<button class="text-button text-button-danger" data-delete-recording="${escapeHtml(item.id)}" type="button">Delete</button>` : ""}
                        </div>
                      </td>
                    </tr>
                  `;
                }).join("")}
              </tbody>
            </table>
          </div>
          <div id="recording-preview" class="recording-preview" hidden></div>
          <div class="recording-pagination">
            <span>Page ${currentPage} of ${totalPages}</span>
            <div><button class="button button-secondary" data-page-prev type="button" ${state.offset <= 0 ? "disabled" : ""}>Previous</button><button class="button button-secondary" data-page-next type="button" ${state.offset + PAGE_SIZE >= data.total ? "disabled" : ""}>Next</button></div>
          </div>
        ` : '<div class="empty-state">No recordings match these filters.</div>'}
      </section>
      <div class="recording-dialog" id="recording-delete-dialog" hidden>
        <div class="recording-dialog-backdrop" data-close-delete></div>
        <section class="panel recording-dialog-panel" role="dialog" aria-modal="true" aria-labelledby="recording-delete-title">
          <div class="panel-heading"><div><span class="eyebrow">ARCHIVE MANAGEMENT</span><h2 id="recording-delete-title">Delete recording</h2></div><button class="text-button" data-close-delete type="button">Close</button></div>
          <form id="recording-delete-form">
            <p>This permanently deletes the selected recording and its stored video file.</p>
            <label>Confirm your current password<input type="password" name="current_password" autocomplete="current-password" maxlength="256" required></label>
            <p class="recording-delete-error" role="alert"></p>
            <div class="recording-delete-actions"><button class="button button-secondary" data-close-delete type="button">Cancel</button><button class="button button-danger" type="submit">Delete permanently</button></div>
          </form>
        </section>
      </div>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderRecordings(target, user);
    });
    target.querySelector<HTMLButtonElement>("[data-clear-filters]")?.addEventListener("click", () => {
      target.dataset.statusFilter = "";
      target.dataset.cameraFilter = "";
      target.dataset.startDate = "";
      target.dataset.endDate = "";
      target.dataset.offset = "0";
      void renderRecordings(target, user);
    });
    target.querySelector<HTMLFormElement>("#recording-filters")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const form = event.currentTarget as HTMLFormElement;
      const values = new FormData(form);
      const start = String(values.get("start_date") ?? "");
      const end = String(values.get("end_date") ?? "");
      if (start && end && start > end) {
        form.querySelector<HTMLInputElement>('input[name="end_date"]')?.setCustomValidity("End date must be on or after the start date.");
        form.reportValidity();
        return;
      }
      target.dataset.cameraFilter = String(values.get("camera_id") ?? "");
      target.dataset.statusFilter = String(values.get("status") ?? "");
      target.dataset.startDate = start;
      target.dataset.endDate = end;
      target.dataset.offset = "0";
      void renderRecordings(target, user);
    });
    target.querySelector<HTMLButtonElement>("[data-page-prev]")?.addEventListener("click", () => {
      target.dataset.offset = String(Math.max(0, state.offset - PAGE_SIZE));
      void renderRecordings(target, user);
    });
    target.querySelector<HTMLButtonElement>("[data-page-next]")?.addEventListener("click", () => {
      target.dataset.offset = String(state.offset + PAGE_SIZE);
      void renderRecordings(target, user);
    });

    target.querySelectorAll<HTMLButtonElement>("[data-preview]").forEach((button) => {
      button.addEventListener("click", () => {
        const id = button.dataset.preview;
        const preview = target.querySelector<HTMLElement>("#recording-preview");
        if (!id || !preview) return;
        preview.hidden = false;
        preview.innerHTML = `
          <div class="preview-heading"><strong>Recording preview</strong><div><a class="text-button" href="/api/recordings/${encodeURIComponent(id)}/download">Download</a><button class="text-button" data-close-preview type="button">Close</button></div></div>
          <video controls playsinline preload="metadata" src="/api/recordings/${encodeURIComponent(id)}/playback"></video>
          <p class="recording-playback-error" hidden>This video could not be played here. Try downloading the recording.</p>
        `;
        const previewVideo = preview.querySelector<HTMLVideoElement>("video");
        const playbackError = preview.querySelector<HTMLElement>(".recording-playback-error");
        previewVideo?.addEventListener("error", () => {
          if (playbackError) playbackError.hidden = false;
        });
        preview.querySelector<HTMLButtonElement>("[data-close-preview]")?.addEventListener("click", () => {
          preview.querySelector("video")?.pause();
          preview.hidden = true;
          preview.innerHTML = "";
        });
      });
    });

    if (canManage) bindRecordingDeletion(target, user);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Recordings could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load recordings</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderRecordings(target, user);
    });
  }
}

function bindRecordingDeletion(target: HTMLElement, user: AuthUser): void {
  let selectedId = "";
  const dialog = target.querySelector<HTMLElement>("#recording-delete-dialog");
  const form = target.querySelector<HTMLFormElement>("#recording-delete-form");
  if (!dialog || !form) return;

  target.querySelectorAll<HTMLButtonElement>("[data-delete-recording]").forEach((button) => {
    button.addEventListener("click", () => {
      selectedId = button.dataset.deleteRecording ?? "";
      if (!selectedId) return;
      dialog.hidden = false;
      form.querySelector<HTMLInputElement>('input[name="current_password"]')?.focus();
    });
  });

  target.querySelectorAll<HTMLElement>("[data-close-delete]").forEach((button) => {
    button.addEventListener("click", () => {
      form.reset();
      dialog.hidden = true;
      selectedId = "";
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!selectedId) return;
    const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
    const message = form.querySelector<HTMLElement>(".recording-delete-error");
    const password = new FormData(form).get("current_password");
    if (!submit || !message) return;
    submit.disabled = true;
    message.textContent = "";
    try {
      await apiRequest(`/api/recordings/${encodeURIComponent(selectedId)}`, {
        method: "DELETE",
        body: JSON.stringify({ current_password: password })
      });
      dialog.hidden = true;
      form.reset();
      selectedId = "";
      await renderRecordings(target, user);
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "Recording could not be deleted.";
      submit.disabled = false;
    }
  });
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
  const safeSeconds = Math.max(0, seconds);
  const hours = Math.floor(safeSeconds / 3600);
  const minutes = Math.floor((safeSeconds % 3600) / 60);
  const remainingSeconds = safeSeconds % 60;
  if (hours) return `${hours}h ${minutes}m`;
  if (minutes) return `${minutes}m ${remainingSeconds}s`;
  return `${remainingSeconds}s`;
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
