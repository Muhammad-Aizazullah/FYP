import type { AuthUser } from "./auth";

const navigation = [
  { page: "overview", label: "Overview", icon: "overview", enabled: true },
  { page: "monitoring", label: "Live monitoring", icon: "monitoring", enabled: true },
  { page: "cameras", label: "Cameras", icon: "camera", enabled: true },
  { page: "recordings", label: "Recordings", icon: "recordings", enabled: true },
  { page: "storage", label: "Storage", icon: "storage", enabled: true },
  { page: "incidents", label: "Incidents", icon: "incidents", enabled: true },
  { page: "notifications", label: "Notifications", icon: "notifications", enabled: true },
  { page: "users", label: "User management", icon: "users", enabled: true },
  { page: "profile", label: "Profile", icon: "profile", enabled: true }
];

function icon(name: string): string {
  const paths: Record<string, string> = {
    overview: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>',
    monitoring: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    camera: '<path d="M14 5 16 3h3l2 3v12H3V6h4l2-2h3l2 1Z"/><circle cx="12" cy="12" r="3"/>',
    recordings: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m10 9 5 3-5 3z"/>',
    incidents: '<path d="M12 3 2.8 20h18.4L12 3Z"/><path d="M12 9v4m0 3h.01"/>',
    notifications: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12h4"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m7-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm8-7a4 4 0 0 1 0 7m5 10v-2a4 4 0 0 0-3-3.87"/>',
    profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    storage: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1a1.7 1.7 0 0 0-1.2-2.9H4a1.7 1.7 0 0 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2V2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 0 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z"/>'
  };

  return `<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${paths[name] ?? ""}</g></svg>`;
}

export function renderApplicationShell(
  root: HTMLElement,
  user: AuthUser,
  onLogout: () => void
): HTMLElement {
  root.innerHTML = `
    <div class="app-shell">
      <aside class="sidebar">
        <a class="brand" href="#overview" aria-label="EyeSecure overview">
          <span class="brand-mark"><span></span><span></span><span></span></span>
          <span class="brand-name">EyeSecure</span>
        </a>
        <div class="sidebar-section-label">WORKSPACE</div>
        <nav class="primary-nav" aria-label="Main navigation">
          ${navigation.filter((item) => item.page !== "users" || user.role !== "security_operator").map((item) => `
            <a class="nav-item ${item.page === "overview" ? "is-active" : ""} ${item.enabled ? "" : "is-disabled"}"
               data-page="${item.page}"
               href="${item.enabled ? `#${item.page}` : "#"}"
               ${item.enabled ? "" : 'aria-disabled="true" tabindex="-1"'}>
              <span class="nav-icon">${icon(item.icon)}</span>
              <span>${item.label}</span>
              ${item.label === "Incidents" ? '<span class="nav-live-dot"></span>' : ""}
            </a>
          `).join("")}
        </nav>
        <div class="sidebar-bottom">
          <div class="sidebar-section-label">SYSTEM</div>
          <a class="nav-item ${user.role === "security_operator" ? "is-disabled" : ""}" data-page="settings" href="${user.role === "security_operator" ? "#" : "#settings"}" ${user.role === "security_operator" ? 'aria-disabled="true" tabindex="-1"' : ""}>
            <span class="nav-icon">${icon("settings")}</span><span>Settings</span>
          </a>

        </div>
      </aside>
      <main class="main-area">
        <header class="topbar">
          <div class="breadcrumb"><span>Workspace</span><span class="breadcrumb-divider">/</span><strong id="current-page-label">Overview</strong></div>
          <div class="topbar-right">
            <span class="topbar-date" id="current-date"></span>
            <span class="topbar-separator"></span>
            <button class="topbar-action theme-toggle" type="button" aria-label="Switch theme" title="Switch theme">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg>
            </button>
            <div class="profile-menu-wrap">
              <button class="topbar-action profile-menu-button" type="button" aria-label="Open profile menu" aria-expanded="false" title="Account">${icon("profile")}</button>
              <div class="profile-menu" hidden>
                <div class="profile-menu-heading"><strong>${escapeHtml(user.full_name)}</strong><span>${escapeHtml(user.email)} · ${escapeHtml(formatRole(user.role))}</span></div>
                <a class="profile-menu-link" href="#profile">Manage profile</a>
                <button class="profile-menu-logout" type="button">Sign out</button>
              </div>
            </div>
          </div>
        </header>
        <section class="page-content" id="page-content"></section>
      </main>
    </div>
  `;

  const date = root.querySelector<HTMLElement>("#current-date");
  if (date) {
    date.textContent = new Intl.DateTimeFormat("en", {
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric"
    }).format(new Date());
  }

  const themeButton = root.querySelector<HTMLButtonElement>(".theme-toggle");
  const profileButton = root.querySelector<HTMLButtonElement>(".profile-menu-button");
  const profileMenu = root.querySelector<HTMLElement>(".profile-menu");
  const applyTheme = (theme: "dark" | "light"): void => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("eyesecure:theme", theme); } catch { return; }
  };
  const getTheme = (): "dark" | "light" => {
    try { return localStorage.getItem("eyesecure:theme") === "light" ? "light" : "dark"; } catch { return "dark"; }
  };
  const updateThemeButton = (): void => {
    const selected = getTheme();
    if (!themeButton) return;
    themeButton.setAttribute("aria-label", selected === "dark" ? "Switch to light theme" : "Switch to dark theme");
    themeButton.title = selected === "dark" ? "Light theme" : "Dark theme";
    themeButton.innerHTML = selected === "dark"
      ? '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5 8.5 8.5 0 1 0 20.5 14.2Z"/></svg>';
  };
  applyTheme(getTheme());
  updateThemeButton();
  themeButton?.addEventListener("click", () => { applyTheme(getTheme() === "dark" ? "light" : "dark"); updateThemeButton(); });
  profileButton?.addEventListener("click", () => {
    if (!profileMenu) return;
    const open = profileMenu.hidden;
    profileMenu.hidden = !open;
    profileButton.setAttribute("aria-expanded", String(open));
  });
  root.querySelector<HTMLAnchorElement>(".profile-menu-link")?.addEventListener("click", () => {
    if (profileMenu) profileMenu.hidden = true;
    profileButton?.setAttribute("aria-expanded", "false");
  });
  root.querySelector<HTMLButtonElement>(".profile-menu-logout")?.addEventListener("click", onLogout);
  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Node) || !profileMenu || !profileButton) return;
    if (!profileMenu.contains(target) && !profileButton.contains(target)) { profileMenu.hidden = true; profileButton.setAttribute("aria-expanded", "false"); }
  });
  root.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && profileMenu && profileButton) { profileMenu.hidden = true; profileButton.setAttribute("aria-expanded", "false"); profileButton.focus(); }
  });
  return root.querySelector<HTMLElement>("#page-content") as HTMLElement;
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

function escapeInitials(value: string): string {
  return escapeHtml(value.split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase());
}

function formatRole(role: AuthUser["role"]): string {
  return role.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}
