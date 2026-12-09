import { installPasswordRequirements, passwordRequirementsMarkup } from "../components/password-strength";
import {
  acceptInvitation,
  confirmPasswordReset,
  requestPasswordReset,
  signIn
} from "../core/auth";

export function renderLogin(
  root: HTMLElement,
  onAuthenticated: () => void
): void {
  root.innerHTML = `
    <main class="auth-screen">
      <section class="auth-card">
        <a class="brand auth-brand" href="/">
          <img class="brand-logo" data-brand-logo src="/images/logo.png" alt="" /><span class="brand-mark" data-brand-fallback hidden><span></span><span></span><span></span></span>
          <span class="brand-name">EyeSecure</span>
        </a>
        <div class="auth-heading">
          <span class="eyebrow">EYESECURE WORKSPACE</span>
          <h1>Welcome back</h1>
          <p>Sign in to access your surveillance workspace.</p>
        </div>
        <form id="login-form" class="auth-form">
          <label for="email">Email address</label>
          <input id="email" name="email" type="email" autocomplete="username" placeholder="name@company.com" required />
          <label for="password">Password</label>
          <input id="password" name="password" type="password" autocomplete="current-password" placeholder="Enter your password" required />
          <div class="auth-message" id="auth-message" role="alert"></div>
          <button class="button button-primary auth-submit" type="submit">Sign in <span>→</span></button>
        </form>
        <div class="auth-links"><a href="/forgot-password">Forgot password?</a></div>
        
      </section>
      <div class="auth-aside">
        <div class="auth-aside-content">
          <span class="eyebrow">EYEQ TECH · FAST NUCES</span>
          <h2>See what matters.<br /><span>Find it faster.</span></h2>
          <p>A central workspace for monitoring cameras, reviewing recordings and responding to security incidents.</p>
          <div class="auth-aside-line"></div>
          <span class="auth-aside-caption">AI-POWERED MULTI-CAMERA VIDEO INVESTIGATION</span>
        </div>
      </div>
    </main>
  `;

  root.querySelector<HTMLFormElement>("#login-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget as HTMLFormElement;
    const data = new FormData(form);
    const button = form.querySelector<HTMLButtonElement>("button[type=submit]");
    const message = root.querySelector<HTMLElement>("#auth-message");
    if (!button || !message) return;

    button.disabled = true;
    button.textContent = "Signing in...";
    message.textContent = "";

    try {
      await signIn(String(data.get("email") ?? ""), String(data.get("password") ?? ""));
      onAuthenticated();
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "Sign in failed.";
      button.disabled = false;
      button.innerHTML = 'Sign in <span>→</span>';
    }
  });
}

export function renderForgotPassword(root: HTMLElement): void {
  root.innerHTML = `
    <main class="auth-screen auth-screen-single">
      <section class="auth-card">
        <a class="brand auth-brand" href="/">
          <img class="brand-logo" data-brand-logo src="/images/logo.png" alt="" /><span class="brand-mark" data-brand-fallback hidden><span></span><span></span><span></span></span>
          <span class="brand-name">EyeSecure</span>
        </a>
        <div class="auth-heading">
          <span class="eyebrow">ACCOUNT RECOVERY</span>
          <h1>Reset your password</h1>
          <p>Enter your account email and we will send a password reset link if the account is eligible.</p>
        </div>
        <form id="forgot-form" class="auth-form">
          <label for="email">Email address</label>
          <input id="email" name="email" type="email" autocomplete="email" placeholder="name@company.com" required />
          <div class="auth-message" id="auth-message" role="status"></div>
          <button class="button button-primary auth-submit" type="submit">Send reset link <span>→</span></button>
        </form>
        <div class="auth-links"><a href="/">Return to sign in</a></div>
      </section>
    </main>
  `;

  root.querySelector<HTMLFormElement>("#forgot-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget as HTMLFormElement;
    const email = String(new FormData(form).get("email") ?? "");
    const button = form.querySelector<HTMLButtonElement>("button[type=submit]");
    const message = root.querySelector<HTMLElement>("#auth-message");
    if (!button || !message) return;

    button.disabled = true;
    button.textContent = "Sending...";
    try {
      const result = await requestPasswordReset(email);
      message.textContent = result.message;
      message.classList.add("message-success");
      button.textContent = "Request sent";
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "The request could not be completed.";
      button.disabled = false;
      button.textContent = "Send reset link";
    }
  });
}

export function renderResetPassword(root: HTMLElement, token: string): void {
  root.innerHTML = `
    <main class="auth-screen auth-screen-single">
      <section class="auth-card">
        <a class="brand auth-brand" href="/">
          <img class="brand-logo" data-brand-logo src="/images/logo.png" alt="" /><span class="brand-mark" data-brand-fallback hidden><span></span><span></span><span></span></span>
          <span class="brand-name">EyeSecure</span>
        </a>
        <div class="auth-heading">
          <span class="eyebrow">ACCOUNT RECOVERY</span>
          <h1>Choose a new password</h1>
          <p>Your reset link can only be used once and expires after 30 minutes.</p>
        </div>
        <form id="reset-form" class="auth-form">
          <label for="new-password">New password</label>
          <input id="new-password" name="new-password" type="password" autocomplete="new-password" required aria-describedby="password-requirements" />
          ${passwordRequirementsMarkup()}
          <label for="confirm-password">Confirm new password</label>
          <input id="confirm-password" name="confirm-password" type="password" autocomplete="new-password" required />
          <div class="auth-message" id="auth-message" role="alert"></div>
          <button class="button button-primary auth-submit" type="submit">Update password <span>→</span></button>
        </form>
        <div class="auth-links"><a href="/">Return to sign in</a></div>
      </section>
    </main>
  `;

  const resetForm = root.querySelector<HTMLFormElement>("#reset-form");
  const resetPasswordInput = root.querySelector<HTMLInputElement>("#new-password");
  const resetMessage = root.querySelector<HTMLElement>("#auth-message");
  const validateResetPassword = resetPasswordInput ? installPasswordRequirements(root, resetPasswordInput) : () => false;
  resetPasswordInput?.addEventListener("input", () => { resetMessage?.classList.remove("message-error"); if (resetMessage) resetMessage.textContent = ""; });

  resetForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget as HTMLFormElement;
    const data = new FormData(form);
    const password = String(data.get("new-password") ?? "");
    const confirmation = String(data.get("confirm-password") ?? "");
    const message = root.querySelector<HTMLElement>("#auth-message");
    const button = form.querySelector<HTMLButtonElement>("button[type=submit]");
    if (!message || !button) return;

    if (!validateResetPassword()) {
      message.textContent = "Please meet every password requirement before continuing.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }
    if (password !== confirmation) {
      message.textContent = "The passwords do not match.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }

    button.disabled = true;
    button.textContent = "Updating...";
    message.textContent = "";

    try {
      const result = await confirmPasswordReset(token, password);
      message.textContent = result.message;
      message.classList.add("message-success");
      button.textContent = "Password updated";
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "The password could not be updated.";
      button.disabled = false;
      button.textContent = "Update password";
    }
  });
}

export function renderAcceptInvitation(root: HTMLElement, token: string): void {
  root.innerHTML = `
    <main class="auth-screen auth-screen-single">
      <section class="auth-card">
        <a class="brand auth-brand" href="/">
          <img class="brand-logo" data-brand-logo src="/images/logo.png" alt="" /><span class="brand-mark" data-brand-fallback hidden><span></span><span></span><span></span></span>
          <span class="brand-name">EyeSecure</span>
        </a>
        <div class="auth-heading">
          <span class="eyebrow">TEAM ACCESS</span>
          <h1>Complete your account</h1>
          <p>Create a password to activate your EyeSecure account invitation.</p>
        </div>
        <form id="accept-invitation-form" class="auth-form">
          <label for="new-password">Create password</label>
          <input id="new-password" name="new-password" type="password" autocomplete="new-password" required aria-describedby="password-requirements" />
          ${passwordRequirementsMarkup()}
          <label for="confirm-password">Confirm password</label>
          <input id="confirm-password" name="confirm-password" type="password" autocomplete="new-password" required />
          <div class="auth-message" id="auth-message" role="alert"></div>
          <button class="button button-primary auth-submit" type="submit">Activate account <span>→</span></button>
        </form>
        <div class="auth-links"><a href="/">Return to sign in</a></div>
      </section>
    </main>
  `;

  const invitationForm = root.querySelector<HTMLFormElement>("#accept-invitation-form");
  const invitationPasswordInput = root.querySelector<HTMLInputElement>("#new-password");
  const invitationMessage = root.querySelector<HTMLElement>("#auth-message");
  const validateInvitationPassword = invitationPasswordInput ? installPasswordRequirements(root, invitationPasswordInput) : () => false;
  invitationPasswordInput?.addEventListener("input", () => { invitationMessage?.classList.remove("message-error"); if (invitationMessage) invitationMessage.textContent = ""; });

  invitationForm?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget as HTMLFormElement;
    const data = new FormData(form);
    const password = String(data.get("new-password") ?? "");
    const confirmation = String(data.get("confirm-password") ?? "");
    const message = root.querySelector<HTMLElement>("#auth-message");
    const button = form.querySelector<HTMLButtonElement>('button[type="submit"]');
    if (!message || !button) return;

    if (!validateInvitationPassword()) {
      message.textContent = "Please meet every password requirement before continuing.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }
    if (password !== confirmation) {
      message.textContent = "The passwords do not match.";
      message.classList.add("message-error");
      message.classList.remove("message-success");
      return;
    }

    button.disabled = true;
    button.textContent = "Activating...";
    try {
      await acceptInvitation(token, password);
      message.textContent = "Your account is active. You can now sign in.";
      message.classList.add("message-success");
      button.textContent = "Account activated";
    } catch (error) {
      message.textContent = error instanceof Error ? error.message : "The invitation could not be accepted.";
      button.disabled = false;
      button.textContent = "Activate account";
    }
  });
}
