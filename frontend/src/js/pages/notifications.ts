import { apiRequest } from "../core/api";
import { showToast } from "../core/toast";

interface NotificationItem {
  id: string;
  type: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
  details: Record<string, unknown> | null;
}

interface NotificationResponse {
  items: NotificationItem[];
  limit: number;
  offset: number;
}

interface UnreadCountResponse {
  unread_count: number;
}

const PAGE_SIZE = 25;

export async function renderNotifications(target: HTMLElement): Promise<void> {
  const unreadOnly = target.dataset.unreadOnly === "true";
  const offset = Number(target.dataset.offset ?? "0");
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading notifications</span></div>';

  try {
    const query = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
    if (unreadOnly) query.set("unread_only", "true");
    const [data, unread] = await Promise.all([
      apiRequest<NotificationResponse>(`/api/notifications?${query.toString()}`),
      apiRequest<UnreadCountResponse>("/api/notifications/unread-count")
    ]);
    target.dataset.offset = String(offset);
    target.dataset.unreadOnly = String(unreadOnly);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">UPDATES</span><h1>Notifications</h1><p class="page-description">Alerts and updates for your account and assigned cameras.</p></div>
        <div class="heading-actions"><span class="panel-meta">${unread.unread_count} unread</span><button class="button button-secondary" data-read-all type="button" ${unread.unread_count === 0 ? "disabled" : ""}>Mark all read</button></div>
      </div>
      <section class="panel notification-panel">
        <div class="notification-toolbar">
          <div class="notification-filter-tabs">
            <button class="notification-filter ${unreadOnly ? "" : "is-active"}" data-filter-all type="button">All notifications</button>
            <button class="notification-filter ${unreadOnly ? "is-active" : ""}" data-filter-unread type="button">Unread</button>
          </div>
          <span class="panel-meta">Showing ${data.items.length} notifications</span>
        </div>
        ${data.items.length ? data.items.map((item) => `
          <article class="notification-row ${item.is_read ? "is-read" : "is-unread"}">
            <span class="notification-indicator"></span>
            <div class="notification-content">
              <div class="notification-title-line"><strong>${escapeHtml(item.title)}</strong><span>${formatDateTime(item.created_at)}</span></div>
              <p>${escapeHtml(item.message)}</p>
              <span class="notification-type">${escapeHtml(formatType(item.type))}</span>
            </div>
            ${item.is_read ? '<span class="notification-read-label">Read</span>' : `<button class="text-button" data-read-id="${escapeHtml(item.id)}" type="button">Mark read</button>`}
          </article>
        `).join("") : '<div class="empty-state">${unreadOnly ? "You have no unread notifications." : "There are no notifications yet."}</div>'}
        <div class="notification-pagination">
          <span>Page ${Math.floor(offset / PAGE_SIZE) + 1}</span>
          <div><button class="button button-secondary" data-prev type="button" ${offset === 0 ? "disabled" : ""}>Previous</button><button class="button button-secondary" data-next type="button" ${data.items.length < PAGE_SIZE ? "disabled" : ""}>Next</button></div>
        </div>
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-filter-all]")?.addEventListener("click", () => {
      target.dataset.unreadOnly = "false";
      target.dataset.offset = "0";
      void renderNotifications(target);
    });
    target.querySelector<HTMLButtonElement>("[data-filter-unread]")?.addEventListener("click", () => {
      target.dataset.unreadOnly = "true";
      target.dataset.offset = "0";
      void renderNotifications(target);
    });
    target.querySelector<HTMLButtonElement>("[data-prev]")?.addEventListener("click", () => {
      target.dataset.offset = String(Math.max(0, offset - PAGE_SIZE));
      void renderNotifications(target);
    });
    target.querySelector<HTMLButtonElement>("[data-next]")?.addEventListener("click", () => {
      target.dataset.offset = String(offset + PAGE_SIZE);
      void renderNotifications(target);
    });
    target.querySelector<HTMLButtonElement>("[data-read-all]")?.addEventListener("click", async (event) => {
      const button = event.currentTarget as HTMLButtonElement;
      button.disabled = true;
      try {
        await apiRequest("/api/notifications/read-all", { method: "POST" });
        showToast("All notifications marked as read.", "success");
        target.dataset.offset = "0";
        await renderNotifications(target);
      } catch (error) {
        button.disabled = false;
        showToast(error instanceof Error ? error.message : "The notification could not be updated.", "error");
        showPageError(target, error);
      }
    });
    target.querySelectorAll<HTMLButtonElement>("[data-read-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        const id = button.dataset.readId;
        if (!id) return;
        button.disabled = true;
        try {
          await apiRequest(`/api/notifications/${encodeURIComponent(id)}/read`, { method: "PATCH" });
          showToast("Notification marked as read.", "success");
          await renderNotifications(target);
        } catch (error) {
          button.disabled = false;
          showPageError(target, error);
        }
      });
    });
  } catch (error) {
    showPageError(target, error);
  }
}

function showPageError(target: HTMLElement, error: unknown): void {
  const message = error instanceof Error ? error.message : "Notifications could not be loaded.";
  target.innerHTML = `<div class="error-panel"><strong>Unable to load notifications</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
  target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
    void renderNotifications(target);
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

function formatType(value: string): string {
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
