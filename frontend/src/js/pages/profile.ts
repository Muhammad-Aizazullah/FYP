import { apiRequest } from "../core/api";
import { showToast } from "../core/toast";
import type { AuthUser, AuthMessage } from "../core/auth";

const passwordRules = [
  { label: "At least 8 characters", test: (value: string) => value.length >= 8 },
  { label: "One uppercase letter", test: (value: string) => /[A-Z]/.test(value) },
  { label: "One lowercase letter", test: (value: string) => /[a-z]/.test(value) },
  { label: "One number", test: (value: string) => /\d/.test(value) },
  { label: "One special character", test: (value: string) => /[^A-Za-z0-9]/.test(value) }
];

export function renderProfile(target: HTMLElement, user: AuthUser): void {
  const initials = user.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
  target.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">ACCOUNT</span><h1>My profile</h1><p class="page-description">Your account details and password settings.</p></div>
    </div>
    <div class="profile-overview-grid">
      <section class="panel profile-hero-card">
        <div class="profile-identity">
          <div class="profile-avatar profile-avatar-large">${escapeHtml(initials || "U")}</div>
          <div><h2>${escapeHtml(user.full_name)}</h2><span class="profile-role">${escapeHtml(formatRole(user.role))}</span></div>
        </div>
        <div class="profile-account-note"><span class="profile-status-dot"></span><span>Account active</span></div>
      </section>
      <section class="panel profile-details-card">
        <div class="panel-heading"><div><h2>Account details</h2></div></div>
        <div class="profile-detail-row"><span>Full name</span><strong>${escapeHtml(user.full_name)}</strong></div>
        <div class="profile-detail-row"><span>Email address</span><strong>${escapeHtml(user.email)}</strong></div>
        <div class="profile-detail-row"><span>Role</span><strong>${escapeHtml(formatRole(user.role))}</strong></div>
      </section>
    </div>
    <section class="panel profile-security-card">
      <div class="profile-security-heading"><div><h2>Change password</h2><p class="page-description">Choose a strong password you have not used before.</p></div></div>
      <form id="change-password-form" class="profile-form profile-password-grid">
        <label>Current password<input type="password" name="current_password" autocomplete="current-password" required /></label>
        <label>New password<input id="new-password" type="password" name="new_password" autocomplete="new-password" required aria-describedby="password-requirements" /></label>
        <label>Confirm new password<input type="password" name="confirm_password" autocomplete="new-password" required /></label>
        <div class="profile-password-guidance" id="password-requirements" hidden>
          <strong>Your new password must have:</strong>
          <ul class="password-requirements">
            ${passwordRules.map((rule, index) => `<li data-password-rule="${index}"><span aria-hidden="true">○</span>${rule.label}</li>`).join("")}
          </ul>
        </div>
        <div class="profile-form-footer"><div class="auth-message" id="profile-message" role="status" aria-live="polite"></div><button class="button button-primary" type="submit">Update password</button></div>
      </form>
    </section>
  `;

  const form = target.querySelector<HTMLFormElement>("#change-password-form");
  const newPasswordInput = target.querySelector<HTMLInputElement>("#new-password");
  const message = target.querySelector<HTMLElement>("#profile-message");
  const submit = form?.querySelector<HTMLButtonElement>('button[type="submit"]');
  if (!form || !newPasswordInput || !message || !submit) return;

  const updatePasswordRules = (): boolean => {
    const value = newPasswordInput.value;
    let valid = true;
    passwordRules.forEach((rule, index) => {
      const passed = rule.test(value);
      const item = target.querySelector<HTMLElement>(`[data-password-rule="${index}"]`);
      if (item) {
        item.classList.toggle("is-met", passed);
        const indicator = item.querySelector("span");
        if (indicator) indicator.textContent = passed ? "✓" : "○";
      }
      if (!passed) valid = false;
    });
    return valid;
  };

  newPasswordInput.addEventListener("focus", () => { target.querySelector<HTMLElement>("#password-requirements")?.removeAttribute("hidden"); });
  newPasswordInput.addEventListener("blur", () => { if (!newPasswordInput.value) target.querySelector<HTMLElement>("#password-requirements")?.setAttribute("hidden", ""); });
  newPasswordInput.addEventListener("input", () => {
    target.querySelector<HTMLElement>("#password-requirements")?.removeAttribute("hidden");
    updatePasswordRules();
    message.textContent = "";
    message.classList.remove("message-success", "message-error");
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = new FormData(form);
    const currentPassword = String(data.get("current_password") ?? "");
    const newPassword = newPasswordInput.value;
    const confirmPassword = String(data.get("confirm_password") ?? "");

    if (!updatePasswordRules()) {
      message.textContent = "Please meet every password requirement before continuing.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }
    if (newPassword !== confirmPassword) {
      message.textContent = "The new passwords do not match.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }

    submit.disabled = true;
    message.textContent = "";
    message.classList.remove("message-success", "message-error");
    try {
      const result = await apiRequest<AuthMessage>("/api/auth/change-password", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
      });
      message.textContent = result.message;
      message.classList.add("message-success");
      showToast("Password changed successfully.", "success");
      form.reset();
      target.querySelector<HTMLElement>("#password-requirements")?.setAttribute("hidden", "");
      updatePasswordRules();
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "Your password could not be changed. Please try again.";
      showToast(error instanceof Error ? error.message : "Your password could not be changed. Please try again.", "error");
      message.classList.add("message-error");
    } finally {
      submit.disabled = false;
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
