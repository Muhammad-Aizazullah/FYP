import { apiRequest } from "../core/api";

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

export async function renderNotifications(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading notifications</span></div>';

  try {
    const data = await apiRequest<NotificationResponse>("/api/notifications?limit=50");
    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">SYSTEM MESSAGES</span><h1>Notifications</h1><p class="page-description">Alerts and updates for your account and assigned cameras.</p></div>
        <div class="heading-actions">
          <span class="panel-meta">${data.items.filter((item) => !item.is_read).length} unread</span>
          <button class="button button-secondary" data-read-all type="button" ${data.items.every((item) => item.is_read) ? "disabled" : ""}>Mark all read</button>
        </div>
      </div>
      <section class="panel notification-panel">
        ${data.items.length ? data.items.map((item) => `
          <article class="notification-row ${item.is_read ? "is-read" : "is-unread"}">
            <span class="notification-indicator"></span>
            <div class="notification-content">
              <div class="notification-title-line"><strong>${escapeHtml(item.title)}</strong><span>${formatDateTime(item.created_at)}</span></div>
              <p>${escapeHtml(item.message)}</p>
              <span class="notification-type">${escapeHtml(formatType(item.type))}</span>
            </div>
            ${item.is_read ? "" : `<button class="text-button" data-read-id="${escapeHtml(item.id)}" type="button">Mark read</button>`}
          </article>
        `).join("") : '<div class="empty-state">There are no notifications yet.</div>'}
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-read-all]")?.addEventListener("click", async (event) => {
      const button = event.currentTarget as HTMLButtonElement;
      button.disabled = true;
      try {
        await apiRequest("/api/notifications/read-all", { method: "POST" });
        await renderNotifications(target);
      } catch (error) {
        button.disabled = false;
        showPageError(target, error);
      }
    });

    target.querySelectorAll<HTMLButtonElement>("[data-read-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        const id = button.dataset.readId;
        if (!id) return;
        button.disabled = true;
        try {
          await apiRequest(`/api/notifications/${encodeURIComponent(id)}/read`, {
            method: "PATCH"
          });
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
