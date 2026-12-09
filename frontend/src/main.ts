import "./css/tokens.css";
import "./css/common.css";
import "./css/components.css";
import "./css/layout.css";
import "./css/pages/login.css";
import "./css/pages/dashboard.css";
import "./css/pages/cameras.css";
import "./css/pages/recordings.css";
import "./css/pages/users.css";
import "./css/pages/settings.css";
import "./css/pages/profile.css";
import "./css/pages/storage.css";
import "./css/pages/monitoring.css";
import "./css/pages/notifications.css";
import "./css/pages/incidents.css";
import "./css/pages/activity-logs.css";
import "./css/pages/ai-workspace.css";

import { getCurrentUser, signOut, type AuthUser } from "./js/core/auth";
import { installPasswordToggles } from "./js/components/password-toggle";
import { renderApplicationShell } from "./js/core/sidebar";
import { renderDashboard } from "./js/pages/dashboard";
import { renderCameras } from "./js/pages/cameras";
import { renderRecordings } from "./js/pages/recordings";
import { renderIncidents } from "./js/pages/incidents";
import { renderVideoSearch } from "./js/pages/video-search";
import { renderDetectionEvents } from "./js/pages/detection-events";
import { renderTemporalRules } from "./js/pages/temporal-rules";
import { renderAlerts } from "./js/pages/alerts";
import { renderNotifications } from "./js/pages/notifications";
import { renderActivityLogs } from "./js/pages/activity-logs";
import { renderUsers } from "./js/pages/users";
import { renderSettings } from "./js/pages/settings";
import { renderProfile } from "./js/pages/profile";
import { renderStorage } from "./js/pages/storage";
import { disconnectMonitoringObservers, renderMonitoring } from "./js/pages/monitoring";
import {
  renderAcceptInvitation,
  renderForgotPassword,
  renderLogin,
  renderResetPassword
} from "./js/pages/login";

const app = document.querySelector<HTMLDivElement>("#app");

if (!app) {
  throw new Error("Application root element not found");
}

const root: HTMLDivElement = app;
let workspaceActive = false;
root.addEventListener("error", (event) => {
  const image = event.target;
  if (!(image instanceof HTMLImageElement) || image.dataset.brandLogo === undefined) return;
  image.hidden = true;
  const fallback = image.nextElementSibling;
  if (fallback instanceof HTMLElement) fallback.hidden = false;
}, true);
window.addEventListener("eyesecure:session-expired", () => {
  if (!workspaceActive) return;
  workspaceActive = false;
  disconnectMonitoringObservers();
  showLogin();
});
installPasswordToggles(root);

function showWorkspace(user: AuthUser): void {
  workspaceActive = true;
  const page = renderApplicationShell(root, user, async () => {
    try {
      await signOut();
    } finally {
      window.location.assign("/");
    }
  });

  const pageLabels: Record<string, string> = {
    overview: "Overview",
    monitoring: "Live monitoring",
    cameras: "Cameras",
    recordings: "Recordings",
    storage: "Storage",
    incidents: "Incidents",
    "video-search": "Video search",
    "detection-events": "Detection events",
    "temporal-rules": "Temporal rules",
    alerts: "Alert settings",
    notifications: "Notifications",
    "activity-logs": "Activity logs",
    users: "User management",
    settings: "Settings",
    profile: "Profile"
  };

  const renderCurrentPage = (): void => {
    const requestedPage = window.location.hash.replace("#", "") || "overview";
    const selectedPage = pageLabels[requestedPage] ? requestedPage : "overview";
    if (selectedPage !== "monitoring") disconnectMonitoringObservers();
    root.querySelectorAll<HTMLAnchorElement>(".nav-item[data-page]").forEach((link) => {
      const active = link.dataset.page === selectedPage;
      link.classList.toggle("is-active", active);
      if (active) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });

    const label = root.querySelector<HTMLElement>("#current-page-label");
    if (label) label.textContent = pageLabels[selectedPage];

    if (selectedPage === "monitoring") {
      void renderMonitoring(page, user);
    } else if (selectedPage === "cameras") {
      void renderCameras(page, user);
    } else if (selectedPage === "recordings") {
      void renderRecordings(page, user);
    } else if (selectedPage === "storage") {
      void renderStorage(page, user);
    } else if (selectedPage === "incidents") {
      void renderIncidents(page);
    } else if (selectedPage === "video-search") {
      renderVideoSearch(page);
    } else if (selectedPage === "detection-events") {
      renderDetectionEvents(page);
    } else if (selectedPage === "temporal-rules") {
      renderTemporalRules(page);
    } else if (selectedPage === "alerts") {
      renderAlerts(page);
    } else if (selectedPage === "notifications") {
      void renderNotifications(page);
    } else if (selectedPage === "activity-logs") {
      void renderActivityLogs(page);
    } else if (selectedPage === "users") {
      void renderUsers(page, user);
    } else if (selectedPage === "settings") {
      void renderSettings(page);
    } else if (selectedPage === "profile") {
      renderProfile(page, user);
    } else {
      void renderDashboard(page);
    }
  };

  window.addEventListener("hashchange", renderCurrentPage);
  if (!window.location.hash) {
    window.history.replaceState(null, "", "#overview");
  }
  renderCurrentPage();
}

function showLogin(): void {
  workspaceActive = false;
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

  if (path === "/accept-invitation") {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) {
      renderLogin(root, () => window.location.assign("/"));
      return;
    }
    renderAcceptInvitation(root, token);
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
