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
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading activity logs</span></div>';

  let filters = { q: "", action: "", date_from: "", date_to: "" };
  let offset = 0;

  const load = async (): Promise<void> => {
    target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading activity logs</span></div>';

    const params = new URLSearchParams({
      limit: String(pageSize),
      offset: String(offset)
    });
    if (filters.q) params.set("q", filters.q);
    if (filters.action) params.set("action", filters.action);
    if (filters.date_from) params.set("date_from", new Date(`${filters.date_from}T00:00:00`).toISOString());
    if (filters.date_to) params.set("date_to", new Date(`${filters.date_to}T23:59:59.999`).toISOString());

    try {
      const data = await apiRequest<AuditLogsResponse>(`/api/audit-logs?${params.toString()}`);
      target.innerHTML = `
        <div class="page-heading">
          <div><span class="eyebrow">SECURITY & ACCOUNTABILITY</span><h1>Activity logs</h1><p class="page-description">Review successful sign-ins and account or system changes performed by users.</p></div>
          <button class="button button-secondary" type="button" data-refresh>Refresh</button>
        </div>
        <section class="panel audit-filters">
          <form data-audit-filters>
            <label><span>Search</span><input name="q" type="search" maxlength="120" placeholder="User, action or resource" value="${escapeHtml(filters.q)}"></label>
            <label><span>Action</span><input name="action" type="text" maxlength="120" placeholder="e.g. cameras.CREATE" value="${escapeHtml(filters.action)}"></label>
            <label><span>From</span><input name="date_from" type="date" value="${escapeHtml(filters.date_from)}"></label>
            <label><span>To</span><input name="date_to" type="date" value="${escapeHtml(filters.date_to)}"></label>
            <div class="audit-filter-actions"><button class="button button-primary" type="submit">Apply filters</button><button class="button button-secondary" type="button" data-clear>Clear</button></div>
          </form>
        </section>
        <section class="panel audit-table-panel">
          <div class="audit-table-heading"><div><h2>Recorded activity</h2><p>${data.total.toLocaleString()} matching events</p></div><span class="audit-access-note">Access is restricted by user role</span></div>
          ${data.items.length ? `
            <div class="audit-table-wrap">
              <table class="audit-table">
                <thead><tr><th>Time</th><th>User</th><th>Action</th><th>Resource</th><th>Result</th></tr></thead>
                <tbody>
                  ${data.items.map((item) => `
                    <tr>
                      <td><time datetime="${escapeHtml(item.created_at)}">${escapeHtml(formatDate(item.created_at))}</time></td>
                      <td><strong>${escapeHtml(item.actor_name)}</strong><small>${escapeHtml(item.actor_email)}</small><span class="audit-role">${escapeHtml(formatRole(item.actor_role))}</span>${item.ip_address ? `<small>IP ${escapeHtml(item.ip_address)}</small>` : ""}</td>
                      <td><strong>${escapeHtml(item.action)}</strong><small>${escapeHtml(item.method)} · ${escapeHtml(item.path)}</small></td>
                      <td>${escapeHtml(item.resource_type)}${item.resource_id ? `<small>${escapeHtml(item.resource_id)}</small>` : ""}</td>
                      <td><span class="audit-result">${item.status_code}</span></td>
                    </tr>
                  `).join("")}
                </tbody>
              </table>
            </div>
          ` : '<div class="empty-state audit-empty"><strong>No activity found</strong><p>Successful changes will appear here when users perform actions in EyeSecure.</p></div>'}
          <div class="audit-pagination"><span>Showing ${data.items.length ? offset + 1 : 0}-${offset + data.items.length} of ${data.total}</span><div><button class="button button-secondary" type="button" data-previous ${offset === 0 ? "disabled" : ""}>Previous</button><button class="button button-secondary" type="button" data-next ${offset + pageSize >= data.total ? "disabled" : ""}>Next</button></div></div>
        </section>
      `;

      target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => void load());
      target.querySelector<HTMLFormElement>("[data-audit-filters]")?.addEventListener("submit", (event) => {
        event.preventDefault();
        const formData = new FormData(event.currentTarget as HTMLFormElement);
        filters = {
          q: String(formData.get("q") ?? "").trim(),
          action: String(formData.get("action") ?? "").trim(),
          date_from: String(formData.get("date_from") ?? ""),
          date_to: String(formData.get("date_to") ?? "")
        };
        offset = 0;
        void load();
      });
      target.querySelector<HTMLButtonElement>("[data-clear]")?.addEventListener("click", () => {
        filters = { q: "", action: "", date_from: "", date_to: "" };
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
      const message = error instanceof Error ? error.message : "Activity logs could not be loaded.";
      target.innerHTML = `<div class="error-panel"><strong>Unable to load activity logs</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
      target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => void load());
    }
  };

  await load();
}

function formatDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  }).format(date);
}

function formatRole(value: string): string {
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
