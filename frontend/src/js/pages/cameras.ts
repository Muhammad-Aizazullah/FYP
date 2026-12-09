import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface CameraItem {
  id: string;
  name: string;
  location: string | null;
  description: string | null;
  stream_type: string;
  stream_url?: string;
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

interface ManagedUser {
  id: string;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
}

interface CameraOperators {
  camera_id: string;
  operator_ids: string[];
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
        <div><span class="eyebrow">CAMERA NETWORK</span><h1>Cameras</h1><p class="page-description">Add cameras and manage who can view them. Recording and live viewing start automatically when a camera is online.</p></div>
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
            <article class="camera-card" data-camera-card="${escapeHtml(camera.id)}">
              <div class="camera-card-top">
                <span class="camera-state state-${status}"><i></i>${escapeHtml(formatStatus(status))}</span>
                <span class="camera-type">${escapeHtml(camera.stream_type.toUpperCase())}</span>
              </div>
              <div class="camera-card-title"><h2>${escapeHtml(camera.name)}</h2><span>${escapeHtml(camera.location ?? "Location not set")}</span></div>
              <p class="camera-description">${escapeHtml(camera.description ?? "No camera description provided.")}</p>
              <div class="camera-card-bottom">
                <span class="camera-enabled">${camera.is_active ? "Enabled" : "Disabled"}</span>
                <button class="button ${recording ? "button-secondary" : "button-primary"} camera-record-button"
                  data-camera-record="${escapeHtml(camera.id)}"
                  data-recording="${recording}"
                  type="button"
                  ${camera.is_active ? "" : "disabled"}>
                  ${recording ? "Stop recording" : "Start recording"}
                </button>
              </div>
              ${canManage ? `
                <div class="camera-management-actions">
                  <button class="text-button" data-edit-camera="${escapeHtml(camera.id)}" type="button">Edit details</button>
                  <button class="text-button" data-operators-camera="${escapeHtml(camera.id)}" type="button">Operator access</button>
                  <button class="text-button text-button-danger" data-delete-camera="${escapeHtml(camera.id)}" type="button">Delete</button>
                </div>
              ` : ""}
            </article>
          `;
        }).join("") : '<div class="empty-state camera-empty">No cameras have been added to this account.</div>'}
      </section>
      <div id="camera-dialog" class="camera-dialog" hidden>
        <div class="camera-dialog-backdrop" data-dialog-close></div>
        <section class="panel camera-dialog-panel" role="dialog" aria-modal="true" aria-labelledby="camera-dialog-title">
          <div class="panel-heading"><div><span class="eyebrow">CAMERA SETTINGS</span><h2 id="camera-dialog-title">Camera details</h2></div><button class="text-button" data-dialog-close type="button">Close</button></div>
          <div id="camera-dialog-content"></div>
        </section>
      </div>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderCameras(target, user);
    });

    target.querySelectorAll<HTMLButtonElement>("[data-camera-record]").forEach((button) => {
      button.addEventListener("click", async () => {
        const cameraId = button.dataset.cameraRecord;
        if (!cameraId) return;
        button.disabled = true;
        try {
          if (button.dataset.recording === "true") {
            await apiRequest(`/api/recordings/stop/${encodeURIComponent(cameraId)}`, { method: "POST" });
          } else {
            await apiRequest(`/api/recordings/start?camera_id=${encodeURIComponent(cameraId)}`, { method: "POST" });
          }
          await renderCameras(target, user);
        } catch (error) {
          button.disabled = false;
          showCameraOperationError(target, cameraId, error);
        }
      });
    });

    if (canManage) {
      bindCameraForm(target, user);
      bindCameraManagement(target, user);
    }
  } catch (error) {
    showPageError(target, error);
  }
}

function renderCameraForm(): string {
  return `
    <form id="camera-form" class="panel camera-form" hidden>
      <div class="panel-heading"><div><span class="eyebrow">NEW SOURCE</span><h2>Add camera</h2></div></div>
      <div class="camera-form-grid">
        <label>Camera name<input name="name" minlength="2" maxlength="150" required placeholder="Inventory entrance" /></label>
        <label>Location<input name="location" maxlength="255" placeholder="Inventory room" /></label>
        <label>Connection type<select name="stream_type"><option value="rtsp">RTSP</option><option value="rtsps">RTSPS</option><option value="mjpeg">MJPEG</option><option value="http">HTTP</option><option value="https">HTTPS</option></select></label>
        <label class="camera-url-field">Camera video address<input name="stream_url" required placeholder="http://camera-address:8080/video" /><small>Paste the video address provided by your camera or camera app.</small></label>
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

function bindCameraManagement(target: HTMLElement, user: AuthUser): void {
  target.querySelectorAll<HTMLButtonElement>("[data-edit-camera]").forEach((button) => {
    button.addEventListener("click", async () => {
      const cameraId = button.dataset.editCamera;
      if (!cameraId) return;
      button.disabled = true;
      try {
        const camera = await apiRequest<CameraItem>(`/api/cameras/${encodeURIComponent(cameraId)}`);
        openDialog(target, "Edit camera", `
          <form id="edit-camera-form" class="camera-dialog-form">
            <label>Camera name<input name="name" minlength="2" maxlength="150" required value="${escapeHtml(camera.name)}"></label>
            <label>Location<input name="location" maxlength="255" value="${escapeHtml(camera.location ?? "")}"></label>
            <label>Connection type<select name="stream_type">${["rtsp", "rtsps", "mjpeg", "http", "https"].map((type) => `<option value="${type}" ${camera.stream_type === type ? "selected" : ""}>${type.toUpperCase()}</option>`).join("")}</select></label>
            <label>New camera video address (optional)<input name="stream_url" maxlength="2048" placeholder="Leave blank to keep the current address"></label>
            <label>Description<textarea name="description" maxlength="2000" rows="3">${escapeHtml(camera.description ?? "")}</textarea></label>
            <label class="camera-toggle-label"><input type="checkbox" name="is_active" ${camera.is_active ? "checked" : ""}> Camera enabled</label>
            <p class="camera-dialog-message" role="alert"></p>
            <div class="camera-dialog-actions"><button class="button button-secondary" data-dialog-close type="button">Cancel</button><button class="button button-primary" type="submit">Save changes</button></div>
          </form>
        `);
        bindDialogClose(target);
        const form = target.querySelector<HTMLFormElement>("#edit-camera-form");
        form?.addEventListener("submit", async (event) => {
          event.preventDefault();
          const data = new FormData(form);
          const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
          if (!submit) return;
          submit.disabled = true;
          try {
            await apiRequest(`/api/cameras/${encodeURIComponent(cameraId)}`, {
              method: "PATCH",
              body: JSON.stringify({
                name: data.get("name"),
                location: data.get("location") || null,
                description: data.get("description") || null,
                stream_type: data.get("stream_type"),
                ...(String(data.get("stream_url") ?? "").trim() ? { stream_url: String(data.get("stream_url")).trim() } : {}),
                is_active: data.get("is_active") === "on"
              })
            });
            await renderCameras(target, user);
          } catch (error) {
            setDialogError(target, error);
            submit.disabled = false;
          }
        });
      } catch (error) {
        showPageError(target, error);
      } finally {
        button.disabled = false;
      }
    });
  });

  target.querySelectorAll<HTMLButtonElement>("[data-operators-camera]").forEach((button) => {
    button.addEventListener("click", async () => {
      const cameraId = button.dataset.operatorsCamera;
      if (!cameraId) return;
      button.disabled = true;
      try {
        const [users, permissions] = await Promise.all([
          apiRequest<ManagedUser[]>("/api/users"),
          apiRequest<CameraOperators>(`/api/cameras/${encodeURIComponent(cameraId)}/operators`)
        ]);
        const operators = users.filter((item) => item.role === "security_operator" && item.is_active);
        const assigned = new Set(permissions.operator_ids);
        openDialog(target, "Operator access", `
          <form id="operator-access-form" class="camera-dialog-form">
            <p class="camera-dialog-help">Select which active security operators can view this camera and its recordings.</p>
            <div class="operator-checklist">
              ${operators.length ? operators.map((operator) => `
                <label><input type="checkbox" name="operator_ids" value="${escapeHtml(operator.id)}" ${assigned.has(operator.id) ? "checked" : ""}><span><strong>${escapeHtml(operator.full_name)}</strong><small>${escapeHtml(operator.email)}</small></span></label>
              `).join("") : '<p class="empty-state">No active security operators are available.</p>'}
            </div>
            <p class="camera-dialog-message" role="alert"></p>
            <div class="camera-dialog-actions"><button class="button button-secondary" data-dialog-close type="button">Cancel</button><button class="button button-primary" type="submit">Save access</button></div>
          </form>
        `);
        bindDialogClose(target);
        const form = target.querySelector<HTMLFormElement>("#operator-access-form");
        form?.addEventListener("submit", async (event) => {
          event.preventDefault();
          const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
          if (!submit) return;
          submit.disabled = true;
          const operatorIds = Array.from(form.querySelectorAll<HTMLInputElement>('input[name="operator_ids"]:checked')).map((input) => input.value);
          try {
            await apiRequest(`/api/cameras/${encodeURIComponent(cameraId)}/operators`, {
              method: "PUT",
              body: JSON.stringify({ operator_ids: operatorIds })
            });
            closeDialog(target);
          } catch (error) {
            setDialogError(target, error);
            submit.disabled = false;
          }
        });
      } catch (error) {
        showPageError(target, error);
      } finally {
        button.disabled = false;
      }
    });
  });

  target.querySelectorAll<HTMLButtonElement>("[data-delete-camera]").forEach((button) => {
    button.addEventListener("click", async () => {
      const cameraId = button.dataset.deleteCamera;
      if (!cameraId) return;
      button.disabled = true;
      try {
        const camera = await apiRequest<CameraItem>(`/api/cameras/${encodeURIComponent(cameraId)}`);
        openDialog(target, "Delete camera", `
          <form id="delete-camera-form" class="camera-dialog-form">
            <p class="camera-dialog-help">Delete <strong>${escapeHtml(camera.name)}</strong>? This action cannot be undone.</p>
            <label class="camera-toggle-label"><input type="checkbox" name="preserve_recordings" checked> Keep historical recordings</label>
            <label>Confirm your current password<input type="password" name="current_password" autocomplete="current-password" required maxlength="256"></label>
            <p class="camera-dialog-message" role="alert"></p>
            <div class="camera-dialog-actions"><button class="button button-secondary" data-dialog-close type="button">Cancel</button><button class="button button-danger" type="submit">Delete camera</button></div>
          </form>
        `);
        bindDialogClose(target);
        const form = target.querySelector<HTMLFormElement>("#delete-camera-form");
        form?.addEventListener("submit", async (event) => {
          event.preventDefault();
          const data = new FormData(form);
          const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
          if (!submit) return;
          submit.disabled = true;
          try {
            await apiRequest(`/api/cameras/${encodeURIComponent(cameraId)}`, {
              method: "DELETE",
              body: JSON.stringify({
                current_password: data.get("current_password"),
                preserve_recordings: data.get("preserve_recordings") === "on"
              })
            });
            await renderCameras(target, user);
          } catch (error) {
            setDialogError(target, error);
            submit.disabled = false;
          }
        });
      } catch (error) {
        showPageError(target, error);
      } finally {
        button.disabled = false;
      }
    });
  });
}

function openDialog(target: HTMLElement, title: string, content: string): void {
  const dialog = target.querySelector<HTMLElement>("#camera-dialog");
  const heading = target.querySelector<HTMLElement>("#camera-dialog-title");
  const body = target.querySelector<HTMLElement>("#camera-dialog-content");
  if (!dialog || !heading || !body) return;
  heading.textContent = title;
  body.innerHTML = content;
  dialog.hidden = false;
}

function bindDialogClose(target: HTMLElement): void {
  target.querySelectorAll<HTMLElement>("[data-dialog-close]").forEach((element) => {
    element.addEventListener("click", () => closeDialog(target));
  });
}

function closeDialog(target: HTMLElement): void {
  const dialog = target.querySelector<HTMLElement>("#camera-dialog");
  const password = dialog?.querySelector<HTMLInputElement>('input[type="password"]');
  if (password) password.value = "";
  if (dialog) dialog.hidden = true;
}

function setDialogError(target: HTMLElement, error: unknown): void {
  const message = target.querySelector<HTMLElement>(".camera-dialog-message");
  if (message) message.textContent = error instanceof Error ? error.message : "The requested change could not be saved.";
}

function showCameraOperationError(target: HTMLElement, cameraId: string, error: unknown): void {
  const card = target.querySelector<HTMLElement>(`[data-camera-card="${cameraId}"]`);
  if (!card) return;
  let message = card.querySelector<HTMLElement>(".camera-operation-message");
  if (!message) {
    message = document.createElement("p");
    message.className = "camera-operation-message";
    message.setAttribute("role", "alert");
    card.append(message);
  }
  const raw = error instanceof Error ? error.message : "Recording could not be started.";
  message.textContent = raw.replace(/((?:rtsp|rtsps|https?):\/\/)[^/@\s]+:[^/@\s]+@/gi, "$1[credentials]@");
}

function showPageError(target: HTMLElement, error: unknown): void {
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
