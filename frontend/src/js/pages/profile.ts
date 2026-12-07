import { apiRequest } from "../core/api";
import type { AuthUser, AuthMessage } from "../core/auth";

export function renderProfile(target: HTMLElement, user: AuthUser): void {
  target.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">ACCOUNT</span><h1>Profile</h1><p class="page-description">Your EyeSecure account details and security controls.</p></div>
    </div>
    <div class="profile-grid">
      <section class="panel profile-card">
        <div class="profile-identity">
          <div class="profile-avatar">${escapeHtml(user.full_name.split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase())}</div>
          <div><h2>${escapeHtml(user.full_name)}</h2><span>${escapeHtml(formatRole(user.role))}</span></div>
        </div>
        <div class="setting-row"><span>Email address</span><strong>${escapeHtml(user.email)}</strong></div>
        <div class="setting-row"><span>Account ID</span><strong class="profile-id">${escapeHtml(user.id)}</strong></div>
      </section>
      <section class="panel profile-card">
        <div class="panel-heading"><div><span class="eyebrow">ACCOUNT SECURITY</span><h2>Change password</h2></div></div>
        <form id="change-password-form" class="profile-form">
          <label>Current password<input type="password" name="current_password" autocomplete="current-password" required /></label>
          <label>New password<input type="password" name="new_password" autocomplete="new-password" required /></label>
          <label>Confirm new password<input type="password" name="confirm_password" autocomplete="new-password" required /></label>
          <p class="profile-password-hint">Use at least 8 characters with an uppercase letter, lowercase letter, number and special character.</p>
          <div class="auth-message" id="profile-message" role="status"></div>
          <button class="button button-primary" type="submit">Update password</button>
        </form>
      </section>
    </div>
  `;

  target.querySelector<HTMLFormElement>("#change-password-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget as HTMLFormElement;
    const data = new FormData(form);
    const currentPassword = String(data.get("current_password") ?? "");
    const newPassword = String(data.get("new_password") ?? "");
    const confirmPassword = String(data.get("confirm_password") ?? "");
    const message = target.querySelector<HTMLElement>("#profile-message");
    const button = form.querySelector<HTMLButtonElement>('button[type="submit"]');
    if (!message || !button) return;

    if (newPassword !== confirmPassword) {
      message.textContent = "The new passwords do not match.";
      return;
    }

    button.disabled = true;
    message.textContent = "";
    try {
      const result = await apiRequest<AuthMessage>("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword
        })
      });
      message.textContent = result.message;
      message.classList.add("message-success");
      form.reset();
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "Password could not be changed.";
    } finally {
      button.disabled = false;
    }
  });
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
