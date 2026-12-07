import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface CameraItem {
  id: string;
  name: string;
  location: string | null;
  description: string | null;
  stream_type: string;
  is_active: boolean;
}

interface CameraHealth {
  camera_id: string;
  status: "online" | "offline" | "degraded" | "inactive" | "unknown";
  available: boolean | null;
  last_checked_at: string | null;
}

interface ActiveRecording {
  camera_id: string;
  recording_id: string;
}

const managerRoles = new Set(["main_admin", "admin"]);

export async function renderCameras(target: HTMLElement, user: AuthUser): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading camera network</span></div>';

  try {
    const [cameras, healthResponse, activeRecordings] = await Promise.all([
      apiRequest<CameraItem[]>("/api/cameras"),
      apiRequest<{ items: CameraHealth[] }>("/api/cameras/health"),
      apiRequest<ActiveRecording[]>("/api/recordings/active")
    ]);

    const health = new Map(healthResponse.items.map((item) => [item.camera_id, item]));
    const recordingIds = new Set(activeRecordings.map((item) => item.camera_id));
    const canManage = managerRoles.has(user.role);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">CAMERA NETWORK</span><h1>Cameras</h1><p class="page-description">Manage available cameras and review their connection status.</p></div>
        ${canManage ? '<button class="button button-primary" data-add-camera type="button">Add camera <span>+</span></button>' : ""}
      </div>
      ${canManage ? renderCameraForm() : ""}
      <div class="camera-list-heading"><span>${cameras.length} cameras available</span><button class="button button-secondary" data-refresh type="button">Refresh</button></div>
      <section class="camera-grid">
        ${cameras.length ? cameras.map((camera) => {
          const state = health.get(camera.id);
          const status = state?.status ?? "unknown";
          const recording = recordingIds.has(camera.id);
          return `
            <article class="camera-card">
              <div class="camera-card-top">
                <span class="camera-state state-${status}"><i></i>${escapeHtml(formatStatus(status))}</span>
                <span class="camera-type">${escapeHtml(camera.stream_type.toUpperCase())}</span>
              </div>
              <div class="camera-card-title"><h2>${escapeHtml(camera.name)}</h2><span>${escapeHtml(camera.location ?? "Location not set")}</span></div>
              <p class="camera-description">${escapeHtml(camera.description ?? "No camera description provided.")}</p>
              <div class="camera-card-bottom">
                <span class="camera-enabled">${camera.is_active ? "Enabled" : "Disabled"}</span>
                <button class="button ${recording ? "button-secondary" : "button-primary"} camera-record-button"
                  data-camera-id="${escapeHtml(camera.id)}"
                  data-recording="${recording}"
                  type="button"
                  ${camera.is_active ? "" : "disabled"}>
                  ${recording ? "Stop recording" : "Start recording"}
                </button>
              </div>
            </article>
          `;
        }).join("") : '<div class="empty-state camera-empty">No cameras have been added to this account.</div>'}
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderCameras(target, user);
    });

    target.querySelectorAll<HTMLButtonElement>("[data-camera-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        const cameraId = button.dataset.cameraId;
        if (!cameraId) return;
        button.disabled = true;
        const isRecording = button.dataset.recording === "true";
        try {
          if (isRecording) {
            await apiRequest(`/api/recordings/stop/${encodeURIComponent(cameraId)}`, {
              method: "POST"
            });
          } else {
            await apiRequest(`/api/recordings/start?camera_id=${encodeURIComponent(cameraId)}`, {
              method: "POST"
            });
          }
          await renderCameras(target, user);
        } catch (error) {
          button.disabled = false;
          showError(target, error);
        }
      });
    });

    if (canManage) {
      bindCameraForm(target, user);
    }
  } catch (error) {
    showError(target, error);
  }
}

function renderCameraForm(): string {
  return `
    <form id="camera-form" class="panel camera-form" hidden>
      <div class="panel-heading"><div><span class="eyebrow">NEW SOURCE</span><h2>Add camera</h2></div></div>
      <div class="camera-form-grid">
        <label>Camera name<input name="name" minlength="2" maxlength="150" required placeholder="Inventory entrance" /></label>
        <label>Location<input name="location" maxlength="255" placeholder="Inventory room" /></label>
        <label>Stream type<select name="stream_type"><option value="rtsp">RTSP</option><option value="rtsps">RTSPS</option><option value="mjpeg">MJPEG</option><option value="http">HTTP</option><option value="https">HTTPS</option></select></label>
        <label class="camera-url-field">Stream URL<input name="stream_url" required placeholder="rtsp://camera-address/stream" /></label>
        <label class="camera-description-field">Description<input name="description" maxlength="2000" placeholder="Camera coverage details" /></label>
      </div>
      <div class="camera-form-actions"><span class="camera-form-message" id="camera-form-message" role="alert"></span><button class="button button-secondary" data-cancel-camera type="button">Cancel</button><button class="button button-primary" type="submit">Save camera</button></div>
    </form>
  `;
}

function bindCameraForm(target: HTMLElement, user: AuthUser): void {
  const form = target.querySelector<HTMLFormElement>("#camera-form");
  if (!form) return;

  target.querySelector<HTMLButtonElement>("[data-add-camera]")?.addEventListener("click", () => {
    form.hidden = !form.hidden;
  });
  target.querySelector<HTMLButtonElement>("[data-cancel-camera]")?.addEventListener("click", () => {
    form.reset();
    form.hidden = true;
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    const button = form.querySelector<HTMLButtonElement>('button[type="submit"]');
    const message = form.querySelector<HTMLElement>("#camera-form-message");
    if (!button || !message) return;

    button.disabled = true;
    message.textContent = "";
    try {
      await apiRequest("/api/cameras", {
        method: "POST",
        body: JSON.stringify({
          name: data.get("name"),
          location: data.get("location") || null,
          description: data.get("description") || null,
          stream_type: data.get("stream_type"),
          stream_url: data.get("stream_url")
        })
      });
      await renderCameras(target, user);
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "Camera could not be saved.";
      button.disabled = false;
    }
  });
}

function showError(target: HTMLElement, error: unknown): void {
  const message = error instanceof Error ? error.message : "Camera data could not be loaded.";
  target.innerHTML = `<div class="error-panel"><strong>Unable to load cameras</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
  target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
    window.location.hash = "#cameras";
  });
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
