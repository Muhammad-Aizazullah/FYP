import "./css/tokens.css";
import "./css/common.css";
import "./css/components.css";
import "./css/layout.css";
import "./css/pages/login.css";
import "./css/pages/dashboard.css";

import { getCurrentUser, signOut, type AuthUser } from "./js/core/auth";
import { renderApplicationShell } from "./js/core/sidebar";
import { renderDashboard } from "./js/pages/dashboard";
import {
  renderForgotPassword,
  renderLogin,
  renderResetPassword
} from "./js/pages/login";

const app = document.querySelector<HTMLDivElement>("#app");

if (!app) {
  throw new Error("Application root element not found");
}

const root: HTMLDivElement = app;

function showWorkspace(user: AuthUser): void {
  const page = renderApplicationShell(root, user, async () => {
    try {
      await signOut();
    } finally {
      window.location.assign("/");
    }
  });

  void renderDashboard(page);
}

function showLogin(): void {
  renderLogin(root, () => {
    window.history.replaceState(null, "", "/");
    void boot();
  });
}

async function boot(): Promise<void> {
  const path = window.location.pathname;

  if (path === "/forgot-password") {
    renderForgotPassword(root);
    return;
  }

  if (path === "/reset-password") {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) {
      renderForgotPassword(root);
      return;
    }
    renderResetPassword(root, token);
    return;
  }

  try {
    const user = await getCurrentUser();
    showWorkspace(user);
  } catch {
    showLogin();
  }
}

void boot();
