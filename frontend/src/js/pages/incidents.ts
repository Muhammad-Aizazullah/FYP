import { apiRequest } from "../core/api";

interface IncidentItem {
  id: string;
  type: string;
  camera_id: string | null;
  camera_name: string | null;
  status: string;
  details: Record<string, unknown> | null;
  started_at: string;
  resolved_at: string | null;
}

interface IncidentResponse {
  items: IncidentItem[];
}

interface CameraOption {
  id: string;
  name: string;
}

export async function renderIncidents(target: HTMLElement): Promise<void> {
  const cameraFilter = target.dataset.cameraFilter ?? "";
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading active incidents</span></div>';

  try {
    const query = new URLSearchParams();
    if (cameraFilter) query.set("camera_id", cameraFilter);
    const [data, cameras] = await Promise.all([
      apiRequest<IncidentResponse>(`/api/incidents/active${query.size ? `?${query.toString()}` : ""}`),
      apiRequest<CameraOption[]>("/api/cameras")
    ]);
    target.dataset.cameraFilter = cameraFilter;

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">SECURITY EVENTS</span><h1>Active incidents</h1><p class="page-description">Current issues detected by EyeSecure monitoring services.</p></div>
        <button class="button button-secondary" data-refresh type="button">Refresh</button>
      </div>
      <section class="panel incident-list-panel">
        <div class="incident-toolbar">
          <div><span class="eyebrow">OPEN EVENTS</span><h2>Incident register</h2></div>
          <span class="panel-meta">${data.items.length} active</span>
        </div>
        <form class="incident-filters" id="incident-filters">
          <label>Camera
            <select name="camera_id">
              <option value="">All accessible cameras</option>
              ${cameras.map((camera) => `<option value="${escapeHtml(camera.id)}" ${cameraFilter === camera.id ? "selected" : ""}>${escapeHtml(camera.name)}</option>`).join("")}
            </select>
          </label>
          <button class="button button-primary" type="submit">Apply filter</button>
          <button class="button button-secondary" data-clear-filter type="button">Clear</button>
        </form>
        ${data.items.length ? data.items.map((item) => `
          <article class="incident-row">
            <span class="incident-severity">!</span>
            <div class="incident-copy">
              <strong>${escapeHtml(item.camera_name ?? "Camera unavailable")}</strong>
              <span>${escapeHtml(formatType(item.type))} · ${formatDateTime(item.started_at)}</span>
              ${item.details ? `<small>${escapeHtml(formatDetails(item.details))}</small>` : ""}
            </div>
            <span class="incident-status">Active</span>
          </article>
        `).join("") : '<div class="empty-state">No active incidents for the selected camera.</div>'}
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderIncidents(target);
    });
    target.querySelector<HTMLFormElement>("#incident-filters")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const form = event.currentTarget as HTMLFormElement;
      target.dataset.cameraFilter = String(new FormData(form).get("camera_id") ?? "");
      void renderIncidents(target);
    });
    target.querySelector<HTMLButtonElement>("[data-clear-filter]")?.addEventListener("click", () => {
      target.dataset.cameraFilter = "";
      void renderIncidents(target);
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Incidents could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load incidents</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderIncidents(target);
    });
  }
}

function formatDetails(details: Record<string, unknown>): string {
  return Object.entries(details)
    .map(([key, value]) => `${formatType(key)}: ${typeof value === "object" && value !== null ? JSON.stringify(value) : String(value)}`)
    .join(" · ");
}

function formatType(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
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
