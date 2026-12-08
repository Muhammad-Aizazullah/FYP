import { apiRequest } from "../core/api";

interface DashboardSummary {
  cameras: {
    total: number;
    active: number;
    online: number;
    offline: number;
    degraded: number;
    unknown: number;
  };
  recordings: {
    active: number;
    completed_last_24_hours: number;
    total: number;
  };
  incidents: {
    active: number;
  };
  recent_recordings: Array<{
    id: string;
    camera_name: string;
    status: string;
    started_at: string;
    duration_seconds: number;
    file_size_bytes: number;
  }>;
  recent_incidents: Array<{
    id: string;
    type: string;
    camera_name: string | null;
    started_at: string;
    details: Record<string, unknown> | null;
  }>;
  notifications: {
    unread: number;
  };
  storage: {
    maximum_bytes: number;
    used_bytes: number;
    available_bytes: number;
    usage_percent: number;
    can_record: boolean;
    retention_days: number;
  };
  generated_at: string;
}

export async function renderDashboard(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading live system data</span></div>';

  try {
    const data = await apiRequest<DashboardSummary>("/api/dashboard/summary");
    target.innerHTML = renderSummary(data);
    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderDashboard(target);
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Dashboard data could not be loaded.";
    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">SYSTEM OVERVIEW</span><h1>Dashboard</h1></div>
      </div>
      <div class="error-panel"><strong>Unable to load dashboard</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-refresh type="button">Try again</button></div>
    `;
    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderDashboard(target);
    });
  }
}

function renderSummary(data: DashboardSummary): string {
  const storageWidth = Math.min(100, Math.max(0, data.storage.usage_percent));
  const updatedAt = formatDateTime(data.generated_at);

  return `
    <div class="page-heading">
      <div>
        <span class="eyebrow">SYSTEM OVERVIEW</span>
        <h1>Dashboard</h1>
        <p class="page-description">A live view of your camera network and investigation activity.</p>
      </div>
      <button class="button button-secondary refresh-button" data-refresh type="button">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 7v5h-5M4 17v-5h5M5.6 9a7 7 0 0 1 11.7-2L20 12M4 12l2.7 5a7 7 0 0 0 11.7-2"/></svg>
        Refresh data
      </button>
    </div>

    <div class="summary-grid">
      <article class="metric-card">
        <div class="metric-top"><span class="metric-label">Cameras</span><span class="metric-icon metric-icon-teal">◎</span></div>
        <div class="metric-value">${number(data.cameras.total)}</div>
        <div class="metric-foot"><span class="metric-positive">${number(data.cameras.online)} online</span><span>${number(data.cameras.offline)} offline</span></div>
      </article>
      <article class="metric-card">
        <div class="metric-top"><span class="metric-label">Active recordings</span><span class="metric-icon metric-icon-blue">▣</span></div>
        <div class="metric-value">${number(data.recordings.active)}</div>
        <div class="metric-foot"><span>${number(data.recordings.completed_last_24_hours)} completed</span><span>last 24 hours</span></div>
      </article>
      <article class="metric-card">
        <div class="metric-top"><span class="metric-label">Active incidents</span><span class="metric-icon metric-icon-amber">!</span></div>
        <div class="metric-value">${number(data.incidents.active)}</div>
        <div class="metric-foot"><span>${number(data.notifications.unread)} unread alerts</span></div>
      </article>
      <article class="metric-card">
        <div class="metric-top"><span class="metric-label">Storage used</span><span class="metric-icon metric-icon-slate">▤</span></div>
        <div class="metric-value">${data.storage.usage_percent.toFixed(1)}<small>%</small></div>
        <div class="metric-foot"><span>${formatBytes(data.storage.used_bytes)} used</span><span>${formatBytes(data.storage.available_bytes)} free</span></div>
      </article>
    </div>

    <div class="dashboard-grid">
      <section class="panel camera-health-panel">
        <div class="panel-heading">
          <div><span class="eyebrow">NETWORK STATUS</span><h2>Camera health</h2></div>
          <span class="panel-meta">${number(data.cameras.total)} total</span>
        </div>
        <div class="health-list">
          ${healthRow("Online", data.cameras.online, "health-online")}
          ${healthRow("Offline", data.cameras.offline, "health-offline")}
          ${healthRow("Degraded", data.cameras.degraded, "health-degraded")}
          ${healthRow("Awaiting check", data.cameras.unknown, "health-unknown")}
        </div>
        <div class="panel-footnote">${number(data.cameras.active)} cameras enabled for monitoring</div>
      </section>

      <section class="panel storage-panel">
        <div class="panel-heading">
          <div><span class="eyebrow">RECORDING CAPACITY</span><h2>Storage</h2></div>
          <span class="storage-state ${data.storage.can_record ? "state-ready" : "state-warning"}">
            <span></span>${data.storage.can_record ? "Ready to record" : "Low capacity"}
          </span>
        </div>
        <div class="storage-amount"><strong>${formatBytes(data.storage.used_bytes)}</strong><span>of ${formatBytes(data.storage.maximum_bytes)}</span></div>
        <div class="storage-track"><span style="width:${storageWidth}%"></span></div>
        <div class="storage-details"><span>${storageWidth.toFixed(1)}% used</span><span>${data.storage.retention_days} day retention</span></div>
      </section>

      <section class="panel activity-panel">
        <div class="panel-heading">
          <div><span class="eyebrow">LATEST ACTIVITY</span><h2>Recent recordings</h2></div>
          <span class="panel-meta">${number(data.recordings.total)} total</span>
        </div>
        ${data.recent_recordings.length ? `
          <div class="activity-list">
            ${data.recent_recordings.map((item) => `
              <div class="activity-row">
                <span class="activity-symbol recording-symbol">▶</span>
                <div class="activity-copy"><strong>${escapeHtml(item.camera_name)}</strong><span>${formatDateTime(item.started_at)} · ${formatDuration(item.duration_seconds)}</span></div>
                <span class="recording-status">${escapeHtml(item.status)}</span>
              </div>
            `).join("")}
          </div>
        ` : '<div class="empty-state">No recordings have been created yet.</div>'}
      </section>

      <section class="panel incident-panel">
        <div class="panel-heading">
          <div><span class="eyebrow">ATTENTION REQUIRED</span><h2>Active incidents</h2></div>
          <span class="panel-meta">${number(data.incidents.active)} active</span>
        </div>
        ${data.recent_incidents.length ? `
          <div class="activity-list">
            ${data.recent_incidents.map((item) => `
              <div class="activity-row">
                <span class="activity-symbol incident-symbol">!</span>
                <div class="activity-copy"><strong>${escapeHtml(item.camera_name ?? "Camera unavailable")}</strong><span>${escapeHtml(formatIncidentType(item.type))} · ${formatDateTime(item.started_at)}</span></div>
                <span class="incident-status">Active</span>
              </div>
            `).join("")}
          </div>
        ` : '<div class="empty-state">No active incidents in the cameras available to your account.</div>'}
      </section>
    </div>

    <section class="panel dashboard-shortcuts">
      <div class="panel-heading"><div><span class="eyebrow">WORKSPACE</span><h2>Quick access</h2></div></div>
      <div class="dashboard-shortcut-grid">
        <a href="#monitoring"><strong>Live monitoring</strong><span>View accessible camera feeds</span></a>
        <a href="#recordings"><strong>Recording archive</strong><span>Search and review stored footage</span></a>
        <a href="#incidents"><strong>Active incidents</strong><span>Review current system events</span></a>
        <a href="#storage"><strong>Storage management</strong><span>Review capacity and retention</span></a>
      </div>
    </section>

    <div class="dashboard-footer"><span>Data refreshed ${escapeHtml(updatedAt)}</span><span>Values are sourced from the EyeSecure backend.</span></div>
  `;
}

function healthRow(label: string, count: number, className: string): string {
  return `<div class="health-row"><span class="health-key"><i class="${className}"></i>${label}</span><strong>${number(count)}</strong></div>`;
}

function number(value: number): string {
  return new Intl.NumberFormat("en").format(value);
}

function formatBytes(value: number): string {
  if (value <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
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

function formatIncidentType(value: string): string {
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
