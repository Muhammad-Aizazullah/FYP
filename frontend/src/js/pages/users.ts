import { confirmAction } from "../core/confirm";
import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface ManagedUser {
  id: string;
  full_name: string;
  email: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

interface InvitationResponse {
  message: string;
  invitation_url: string | null;
  expires_at: string;
}

export async function renderUsers(target: HTMLElement, currentUser: AuthUser): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading users</span></div>';

  try {
    const users = await apiRequest<ManagedUser[]>("/api/users");
    const isMainAdmin = currentUser.role === "main_admin";

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">ACCESS CONTROL</span><h1>User management</h1><p class="page-description">Manage team access and send account invitations.</p></div>
        <button class="button button-primary" data-invite type="button">Invite user <span>+</span></button>
      </div>
      <form id="invite-form" class="panel invite-form" hidden>
        <div class="panel-heading"><div><span class="eyebrow">NEW ACCOUNT</span><h2>Send invitation</h2></div></div>
        <div class="invite-grid">
          <label>Full name<input name="full_name" minlength="2" maxlength="150" required placeholder="Team member name" /></label>
          <label>Email address<input name="email" type="email" required placeholder="person@company.com" /></label>
          <label>Role<select name="role">${isMainAdmin ? '<option value="admin">Admin</option>' : ""}<option value="security_operator">Security Operator</option></select></label>
        </div>
        <div class="invite-result" id="invite-result" role="status"></div>
        <div class="invite-actions"><button class="button button-secondary" data-cancel type="button">Cancel</button><button class="button button-primary" type="submit">Send invitation</button></div>
      </form>
      <section class="panel user-list-panel">
        <div class="panel-heading"><div><span class="eyebrow">TEAM DIRECTORY</span><h2>Accounts</h2></div><span class="panel-meta" id="user-count">${users.length} users</span></div>
        <div class="user-filters">
          <label>Search<input id="user-search" type="search" placeholder="Search name or email"></label>
          <label>Role<select id="user-role-filter"><option value="">All roles</option><option value="admin">Admin</option><option value="security_operator">Security operator</option></select></label>
          <label>Status<select id="user-status-filter"><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
        </div>
        <div class="user-table-wrap">
          <table class="recording-table user-table">
            <thead><tr><th>User</th><th>Role</th><th>Status</th><th>Joined</th><th>Access</th></tr></thead>
            <tbody>
              ${users.map((user) => `
                <tr data-user-row data-name="${escapeHtml(user.full_name.toLowerCase())}" data-email="${escapeHtml(user.email.toLowerCase())}" data-role="${escapeHtml(user.role)}" data-status="${user.is_active ? "active" : "inactive"}">
                  <td><strong>${escapeHtml(user.full_name)}</strong><small>${escapeHtml(user.email)}</small></td>
                  <td>${escapeHtml(formatRole(user.role))}</td>
                  <td><span class="user-status ${user.is_active ? "user-active" : "user-inactive"}">${user.is_active ? "Active" : "Inactive"}</span></td>
                  <td>${formatDate(user.created_at)}</td>
                  <td>${canChangeStatus(currentUser, user) ? `<button class="text-button" data-user-id="${escapeHtml(user.id)}" data-active="${user.is_active}" type="button">${user.is_active ? "Deactivate" : "Activate"}</button>` : '<span class="table-muted">Protected</span>'}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
        <div class="user-filter-empty" id="user-filter-empty" hidden>No users match these filters.</div>
      </section>
    `;

    const form = target.querySelector<HTMLFormElement>("#invite-form");
    target.querySelector<HTMLButtonElement>("[data-invite]")?.addEventListener("click", () => {
      if (form) form.hidden = !form.hidden;
    });
    target.querySelector<HTMLButtonElement>("[data-cancel]")?.addEventListener("click", () => {
      form?.reset();
      if (form) form.hidden = true;
    });

    form?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const formData = new FormData(form);
      const button = form.querySelector<HTMLButtonElement>('button[type="submit"]');
      const result = form.querySelector<HTMLElement>("#invite-result");
      if (!button || !result) return;

      button.disabled = true;
      result.textContent = "";
      try {
        const invitation = await apiRequest<InvitationResponse>("/api/users/invitations", {
          method: "POST",
          body: JSON.stringify({
            full_name: formData.get("full_name"),
            email: formData.get("email"),
            role: formData.get("role")
          })
        });
        result.textContent = invitation.invitation_url
          ? "Invitation was created, but email delivery is disabled in this environment. No invitation email was sent."
          : "Invitation email sent successfully.";
        result.classList.add("message-success");
        button.disabled = false;
        button.textContent = "Send another invitation";
      } catch (error) {
        result.textContent = error instanceof Error ? error.message : "Invitation could not be sent.";
        button.disabled = false;
      }
    });

    const applyUserFilters = (): void => {
      const search = (target.querySelector<HTMLInputElement>("#user-search")?.value ?? "").trim().toLowerCase();
      const role = target.querySelector<HTMLSelectElement>("#user-role-filter")?.value ?? "";
      const status = target.querySelector<HTMLSelectElement>("#user-status-filter")?.value ?? "";
      let visible = 0;
      target.querySelectorAll<HTMLTableRowElement>("[data-user-row]").forEach((row) => {
        const matches = (!search || row.dataset.name?.includes(search) || row.dataset.email?.includes(search))
          && (!role || row.dataset.role === role)
          && (!status || row.dataset.status === status);
        row.hidden = !matches;
        if (matches) visible += 1;
      });
      const count = target.querySelector<HTMLElement>("#user-count");
      const empty = target.querySelector<HTMLElement>("#user-filter-empty");
      if (count) count.textContent = `${visible} of ${users.length} users`;
      if (empty) empty.hidden = visible !== 0;
    };
    target.querySelector<HTMLInputElement>("#user-search")?.addEventListener("input", applyUserFilters);
    target.querySelector<HTMLSelectElement>("#user-role-filter")?.addEventListener("change", applyUserFilters);
    target.querySelector<HTMLSelectElement>("#user-status-filter")?.addEventListener("change", applyUserFilters);

    target.querySelectorAll<HTMLButtonElement>("[data-user-id]").forEach((button) => {
      button.addEventListener("click", async () => {
        const userId = button.dataset.userId;
        if (!userId) return;
        const isDeactivation = button.dataset.active === "true";
        if (isDeactivation && !(await confirmAction({ title: "Deactivate account?", message: "This account will lose access and its active sessions will be revoked.", confirmLabel: "Deactivate", danger: true }))) return;
        button.disabled = true;
        try {
          await apiRequest(`/api/users/${encodeURIComponent(userId)}/status`, {
            method: "PATCH",
            body: JSON.stringify({ is_active: button.dataset.active !== "true" })
          });
          await renderUsers(target, currentUser);
        } catch (error) {
          button.disabled = false;
          const message = error instanceof Error ? error.message : "User status could not be updated.";
          button.textContent = message;
          button.setAttribute("aria-label", message);
        }
      });
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "User data could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load users</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderUsers(target, currentUser);
    });
  }
}

function canChangeStatus(actor: AuthUser, target: ManagedUser): boolean {
  if (actor.id === target.id || target.role === "main_admin") return false;
  if (actor.role === "main_admin") return true;
  return actor.role === "admin" && target.role === "security_operator";
}

function formatRole(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unavailable";
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(date);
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
