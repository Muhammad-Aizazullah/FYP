import { apiRequest } from "../core/api";

interface AuditLogItem {
  id: string;
  actor_id: string | null;
  actor_name: string;
  actor_email: string;
  actor_role: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  method: string;
  path: string;
  status_code: number;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

interface AuditLogsResponse {
  items: AuditLogItem[];
  total: number;
  limit: number;
  offset: number;
}

const pageSize = 25;

export async function renderActivityLogs(target: HTMLElement): Promise<void> {
  let filters = { q: "", date_from: "", date_to: "" };
  let offset = 0;

  const load = async (): Promise<void> => {
    target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading activity</span></div>';
    const params = new URLSearchParams({ limit: String(pageSize), offset: String(offset) });
    if (filters.q) params.set("q", filters.q);
    if (filters.date_from) params.set("date_from", new Date(`${filters.date_from}T00:00:00`).toISOString());
    if (filters.date_to) params.set("date_to", new Date(`${filters.date_to}T23:59:59.999`).toISOString());

    try {
      const data = await apiRequest<AuditLogsResponse>(`/api/audit-logs?${params.toString()}`);
      target.innerHTML = `
        <div class="page-heading">
          <div><span class="eyebrow">ACCOUNT HISTORY</span><h1>Activity logs</h1><p class="page-description">See when people sign in and what changes are made.</p></div>
          <button class="button button-secondary" type="button" data-refresh>Refresh</button>
        </div>
        <section class="panel audit-filters">
          <form data-audit-filters>
            <label><span>Search activity</span><input name="q" type="search" maxlength="120" placeholder="Try “camera added” or “user invited”" value="${escapeHtml(filters.q)}"></label>
            <label><span>From</span><input name="date_from" type="date" value="${escapeHtml(filters.date_from)}"></label>
            <label><span>To</span><input name="date_to" type="date" value="${escapeHtml(filters.date_to)}"></label>
            <div class="audit-filter-actions"><button class="button button-primary" type="submit">Search</button><button class="button button-secondary" type="button" data-clear>Clear</button></div>
          </form>
        </section>
        <section class="panel audit-table-panel">
          <div class="audit-table-heading"><div><h2>Recent activity</h2><p>${data.total.toLocaleString()} results</p></div></div>
          ${data.items.length ? `
            <div class="audit-table-wrap">
              <table class="audit-table">
                <thead><tr><th>Time</th><th>Person</th><th>Activity</th><th>Item</th><th>Status</th></tr></thead>
                <tbody>
                  ${data.items.map((item) => `
                    <tr>
                      <td><time datetime="${escapeHtml(item.created_at)}">${escapeHtml(formatDate(item.created_at))}</time></td>
                      <td><strong>${escapeHtml(item.actor_name)}</strong><small>${escapeHtml(item.actor_email)}</small></td>
                      <td><strong>${escapeHtml(formatAction(item.action))}</strong></td>
                      <td>${escapeHtml(formatResource(item.resource_type))}</td>
                      <td><span class="audit-result">${item.status_code < 400 ? "Completed" : "Check"}</span></td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : '<div class="empty-state audit-empty"><strong>No matching activity</strong><p>Try a different word or date range.</p></div>'}
          <div class="audit-pagination"><span>Showing ${data.items.length ? offset + 1 : 0}-${offset + data.items.length} of ${data.total}</span><div><button class="button button-secondary" type="button" data-previous ${offset === 0 ? "disabled" : ""}>Previous</button><button class="button button-secondary" type="button" data-next ${offset + pageSize >= data.total ? "disabled" : ""}>Next</button></div></div>
        </section>
      `;

      target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => void load());
      target.querySelector<HTMLFormElement>("[data-audit-filters]")?.addEventListener("submit", (event) => {
        event.preventDefault();
        const formData = new FormData(event.currentTarget as HTMLFormElement);
        filters = {
          q: String(formData.get("q") ?? "").trim(),
          date_from: String(formData.get("date_from") ?? ""),
          date_to: String(formData.get("date_to") ?? "")
        };
        offset = 0;
        void load();
      });
      target.querySelector<HTMLButtonElement>("[data-clear]")?.addEventListener("click", () => {
        filters = { q: "", date_from: "", date_to: "" };
        offset = 0;
        void load();
      });
      target.querySelector<HTMLButtonElement>("[data-previous]")?.addEventListener("click", () => {
        offset = Math.max(0, offset - pageSize);
        void load();
      });
      target.querySelector<HTMLButtonElement>("[data-next]")?.addEventListener("click", () => {
        offset += pageSize;
        void load();
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : "Activity could not be loaded.";
      target.innerHTML = `<div class="error-panel"><strong>Unable to load activity</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
      target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => void load());
    }
  };

  await load();
}

function formatAction(value: string): string {
  const [resource, operation] = value.split(".");
  const names: Record<string, string> = {
    cameras: "Camera",
    recordings: "Recording",
    users: "User",
    auth: "Account",
    incidents: "Incident",
    notifications: "Notification",
    system: "Settings"
  };
  const verbs: Record<string, string> = {
    CREATE: "added",
    UPDATE: "updated",
    DELETE: "removed",
    READ_ALL: "marked as read",
    LOGIN: "signed in",
    LOGOUT: "signed out",
    INVITE: "invited",
    CHANGE_PASSWORD: "changed password"
  };
  return `${names[resource] ?? "Account"} ${verbs[operation] ?? "updated"}`;
}

function formatResource(value: string): string {
  const labels: Record<string, string> = {
    cameras: "Camera",
    recordings: "Recording",
    users: "User",
    auth: "Account",
    incidents: "Incident",
    notifications: "Notification",
    system: "Settings"
  };
  return labels[value] ?? value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(date);
}

function escapeHtml(value: string): string {
  const entities: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}
