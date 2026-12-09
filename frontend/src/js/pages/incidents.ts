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
        <div><span class="eyebrow">EVENT REVIEW</span><h1>Incidents</h1><p class="page-description">Review events reported by EyeSecure and the cameras they affect.</p></div>
        <button class="button button-secondary" data-refresh type="button">Refresh</button>
      </div>
      <div class="workspace-notice incident-roadmap-note">Automated incident generation currently covers low-storage recording events. AI-based incidents such as restricted-area entry or unusual activity will appear here after the detection pipeline and temporal rule engine are connected.</div>
      <section class="panel incident-list-panel">
        <div class="incident-toolbar">
          <div><span class="eyebrow">NEEDS ATTENTION</span><h2>Open incidents</h2></div>
          <span class="panel-meta">${data.items.length} open</span>
        </div>
        <div class="incident-search"><input id="incident-search" type="search" placeholder="Search by camera or event" aria-label="Search incidents" /></div>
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
          <article class="incident-row" data-incident-search="${escapeHtml(`${item.camera_name ?? ""} ${item.type} ${formatDetails(item.details ?? {})}`.toLowerCase())}">
            <span class="incident-severity">!</span>
            <div class="incident-copy">
              <strong>${escapeHtml(item.camera_name ?? "Camera unavailable")}</strong>
              <span>${escapeHtml(formatType(item.type))} · Reported ${formatDateTime(item.started_at)}</span>
              ${item.details ? `<small>${escapeHtml(formatDetails(item.details))}</small>` : ""}
            </div>
            <span class="incident-status">Active</span>
          </article>
        `).join("") : '<div class="empty-state">No incident records are available. This register displays events reported by EyeSecure; it does not generate detections itself.</div>'}
      </section>
    `;

    target.querySelector<HTMLInputElement>("#incident-search")?.addEventListener("input", (event) => {
      const term = (event.currentTarget as HTMLInputElement).value.trim().toLowerCase();
      target.querySelectorAll<HTMLElement>("[data-incident-search]").forEach((row) => {
        row.hidden = !row.dataset.incidentSearch?.includes(term);
      });
    });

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
