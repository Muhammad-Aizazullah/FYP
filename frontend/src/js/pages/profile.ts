import { apiRequest } from "../core/api";
import type { AuthUser, AuthMessage } from "../core/auth";

export function renderProfile(target: HTMLElement, user: AuthUser): void {
  const initials = user.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
  target.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">ACCOUNT CENTRE</span><h1>My profile</h1><p class="page-description">Review your account information and manage sign-in security.</p></div>
    </div>
    <div class="profile-overview-grid">
      <section class="panel profile-hero-card">
        <div class="profile-identity">
          <div class="profile-avatar profile-avatar-large">${escapeHtml(initials || "U")}</div>
          <div><span class="eyebrow">SIGNED-IN ACCOUNT</span><h2>${escapeHtml(user.full_name)}</h2><span class="profile-role">${escapeHtml(formatRole(user.role))}</span></div>
        </div>
        <div class="profile-account-note"><span class="profile-status-dot"></span><span>Authenticated account</span></div>
      </section>
      <section class="panel profile-details-card">
        <div class="panel-heading"><div><span class="eyebrow">PERSONAL INFORMATION</span><h2>Account details</h2></div></div>
        <div class="profile-detail-row"><span>Full name</span><strong>${escapeHtml(user.full_name)}</strong></div>
        <div class="profile-detail-row"><span>Email address</span><strong>${escapeHtml(user.email)}</strong></div>
        <div class="profile-detail-row"><span>Assigned role</span><strong>${escapeHtml(formatRole(user.role))}</strong></div>
import type { AuthUser, AuthMessage } from "../core/auth";

export function renderProfile(target: HTMLElement, user: AuthUser): void {
  const initials = user.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
  target.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">ACCOUNT CENTRE</span><h1>My profile</h1><p class="page-description">Review your account information and manage sign-in security.</p></div>
    </div>
    <div class="profile-overview-grid">
      <section class="panel profile-hero-card">
        <div class="profile-identity">
          <div class="profile-avatar profile-avatar-large">${escapeHtml(initials || "U")}</div>
          <div><span class="eyebrow">SIGNED-IN ACCOUNT</span><h2>${escapeHtml(user.full_name)}</h2><span class="profile-role">${escapeHtml(formatRole(user.role))}</span></div>
        </div>
        <div class="profile-account-note"><span class="profile-status-dot"></span><span>Authenticated account</span></div>
      </section>
      <section class="panel profile-details-card">
        <div class="panel-heading"><div><span class="eyebrow">PERSONAL INFORMATION</span><h2>Account details</h2></div></div>
        <div class="profile-detail-row"><span>Full name</span><strong>${escapeHtml(user.full_name)}</strong></div>
        <div class="profile-detail-row"><span>Email address</span><strong>${escapeHtml(user.email)}</strong></div>
        <div class="profile-detail-row"><span>Assigned role</span><strong>${escapeHtml(formatRole(user.role))}</strong></div>
        <div class="profile-detail-row profile-id-row"><span>Account ID</span><div><code>${escapeHtml(user.id)}</code><button class="text-button" id="copy-account-id" type="button">Copy</button></div></div>
      </section>
    </div>
    <section class="panel profile-security-card">
      <div class="profile-security-heading"><div><span class="eyebrow">ACCOUNT SECURITY</span><h2>Change password</h2><p class="page-description">Use your current password to set a new password for this account.</p></div><span class="profile-security-mark">SECURITY</span></div>
      <form id="change-password-form" class="profile-form profile-password-grid">
        <label>Current password<input type="password" name="current_password" autocomplete="current-password" required /></label>
        <label>New password<input type="password" name="new_password" autocomplete="new-password" required /></label>
        <label>Confirm new password<input type="password" name="confirm_password" autocomplete="new-password" required /></label>
        <div class="profile-password-guidance"><strong>Password requirements</strong><span>At least 8 characters, including uppercase and lowercase letters, a number and a special character.</span></div>
        <div class="profile-form-footer"><div class="auth-message" id="profile-message" role="status"></div><button class="button button-primary" type="submit">Update password</button></div>
      </form>
    </section>
    <div class="workspace-notice">Profile editing for name and email is not enabled yet. These fields are read-only until a validated account-update workflow is added.</div>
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
      message.classList.remove("message-success");
      return;
    }

    button.disabled = true;
    message.textContent = "";
    message.classList.remove("message-success");
    try {
      const result = await apiRequest<AuthMessage>("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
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
  const entities: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}
