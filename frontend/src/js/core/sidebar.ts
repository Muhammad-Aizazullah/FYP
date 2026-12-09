import type { AuthUser } from "./auth";

const navigation = [
  { page: "overview", label: "Overview", icon: "overview", enabled: true },
  { page: "monitoring", label: "Live monitoring", icon: "monitoring", enabled: true },
  { page: "cameras", label: "Cameras", icon: "camera", enabled: true },
  { page: "recordings", label: "Recordings", icon: "recordings", enabled: true },
  { page: "video-search", label: "Video search", icon: "search", enabled: true },
  { page: "detection-events", label: "Detection events", icon: "events", enabled: true },
  { page: "temporal-rules", label: "Temporal rules", icon: "rules", enabled: true },
  { page: "incidents", label: "Incidents", icon: "incidents", enabled: true },
  { page: "alerts", label: "Alert settings", icon: "alerts", enabled: true },
  { page: "notifications", label: "Notifications", icon: "notifications", enabled: true },
  { page: "storage", label: "Storage", icon: "storage", enabled: true },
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
    activity: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m7-10a4 4 0 1 0 0-8 4 4 0 0 0 0 8Zm8-7a4 4 0 0 1 0 7m5 10v-2a4 4 0 0 0-3-3.87"/>',
    profile: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
    storage: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    search: '<circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 5 5"/>',
    events: '<path d="M4 5h16M4 12h10M4 19h7"/><circle cx="18" cy="16" r="3"/>',
    rules: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    alerts: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9m-8 12h4"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1a1.7 1.7 0 0 1-2.4 2.4l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a1.7 1.7 0 0 1-3.4 0v-.2a1.7 1.7 0 0 0-2.9-1.2l-.1.1a1.7 1.7 0 0 1-2.4-2.4l.1-.1a1.7 1.7 0 0 0-1.2-2.9H4a1.7 1.7 0 0 1 0-3.4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a1.7 1.7 0 0 1 2.4-2.4l.1.1a1.7 1.7 0 0 0 2.9-1.2V2a1.7 1.7 0 0 1 3.4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a1.7 1.7 0 0 1 2.4 2.4l-.1.1a1.7 1.7 0 0 0 1.2 2.9h.2a1.7 1.7 0 0 1 0 3.4h-.2a1.7 1.7 0 0 0-1.2 2.9Z"/>'
  };
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${paths[name] ?? ""}</g></svg>`;
}

export function renderApplicationShell(root: HTMLElement, user: AuthUser, onLogout: () => void): HTMLElement {
  const initials = user.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0] ?? "").join("").toUpperCase();
  root.innerHTML = `
    <div class="app-shell">
      <div class="sidebar-overlay" data-sidebar-overlay aria-hidden="true"></div>
      <aside class="sidebar" id="app-sidebar" aria-label="Application navigation">
        <div class="sidebar-brand-row">
          <a class="brand" href="#overview" aria-label="EyeSecure dashboard">
            <img class="brand-logo" data-brand-logo src="/images/logo.png" alt="" /><span class="brand-mark" data-brand-fallback hidden><span></span><span></span><span></span></span>
            <span class="brand-name">EyeSecure</span>
          </a>
          <button class="sidebar-collapse-button" type="button" data-sidebar-toggle aria-label="Hide navigation" title="Hide navigation"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5 8 12l7 7M8 12h13"/></svg></button>
        </div>
        <div class="sidebar-scroll">
          <div class="sidebar-section-label">WORKSPACE</div>
          <nav class="primary-nav" aria-label="Main navigation">
            ${navigation.filter((item) => (item.page !== "users" && item.page !== "activity-logs" && item.page !== "temporal-rules") || user.role !== "security_operator").map((item) => `
              <a class="nav-item" data-page="${item.page}" href="#${item.page}">
                <span class="nav-icon">${icon(item.icon)}</span><span>${item.label}</span>
              </a>
            `).join("")}
          </nav>
          <div class="sidebar-bottom">
            <div class="sidebar-section-label">ADMINISTRATION</div>
            ${user.role !== "security_operator" ? `<a class="nav-item" data-page="activity-logs" href="#activity-logs"><span class="nav-icon">${icon("activity")}</span><span>Activity logs</span></a><a class="nav-item" data-page="settings" href="#settings"><span class="nav-icon">${icon("settings")}</span><span>Settings</span></a>` : ""}
          </div>
        </div>
      </aside>
      <main class="main-area">
        <button class="sidebar-reopen-button" type="button" data-sidebar-toggle aria-label="Show navigation" title="Show navigation"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5 16 12l-7 7M3 12h13"/></svg></button>
        <header class="topbar">
          <button class="topbar-action mobile-menu-button" type="button" data-menu-toggle aria-controls="app-sidebar" aria-expanded="false" aria-label="Open navigation menu">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/></svg>
          </button>
          <div class="breadcrumb"><span>Workspace</span><span class="breadcrumb-divider">/</span><strong id="current-page-label">Overview</strong></div>
          <div class="topbar-right">
            <span class="topbar-date" id="current-date"></span>
            <span class="topbar-separator"></span>
            <button class="topbar-action theme-toggle" type="button" aria-label="Switch theme" title="Switch theme">
              <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/></svg>
            </button>
            <div class="profile-menu-wrap">
              <button class="topbar-action profile-menu-button" type="button" aria-label="Open account menu" aria-expanded="false" aria-haspopup="menu">
                <span class="profile-avatar" aria-hidden="true">${escapeHtml(initials || "U")}</span>
                <span class="profile-button-copy"><strong>${escapeHtml(user.full_name)}</strong><small>${escapeHtml(formatRole(user.role))}</small></span>
              </button>
              <div class="profile-menu" role="menu" hidden>
                <div class="profile-menu-heading"><strong>${escapeHtml(user.full_name)}</strong><span>${escapeHtml(user.email)}</span><span>${escapeHtml(formatRole(user.role))}</span></div>
                <a class="profile-menu-link" role="menuitem" href="#profile">Manage profile</a>
                ${user.role !== "security_operator" ? '<a class="profile-menu-link" role="menuitem" href="#settings">Account settings</a>' : ""}
                <button class="profile-theme-toggle" role="menuitem" type="button"><span>Appearance</span><span data-theme-label>Dark</span></button>
                <button class="profile-menu-logout" role="menuitem" type="button">Sign out</button>
              </div>
            </div>
          </div>
        </header>
        <section class="page-content" id="page-content" tabindex="-1"></section>
      </main>
    </div>
  `;

  const date = root.querySelector<HTMLElement>("#current-date");
  if (date) date.textContent = new Intl.DateTimeFormat("en", { weekday: "short", month: "short", day: "numeric", year: "numeric" }).format(new Date());

  const themeButton = root.querySelector<HTMLButtonElement>(".theme-toggle");
  const themeMenuButton = root.querySelector<HTMLButtonElement>(".profile-theme-toggle");
  const themeLabel = root.querySelector<HTMLElement>("[data-theme-label]");
  const profileButton = root.querySelector<HTMLButtonElement>(".profile-menu-button");
  const profileMenu = root.querySelector<HTMLElement>(".profile-menu");
  const menuToggle = root.querySelector<HTMLButtonElement>("[data-menu-toggle]");
  const sidebar = root.querySelector<HTMLElement>("#app-sidebar");
  const overlay = root.querySelector<HTMLElement>("[data-sidebar-overlay]");
  const appShell = root.querySelector<HTMLElement>(".app-shell");
  const isMobile = (): boolean => window.matchMedia("(max-width: 760px)").matches;
  const setDesktopSidebar = (collapsed: boolean): void => {
    appShell?.classList.toggle("sidebar-collapsed", collapsed);
    try { localStorage.setItem(`eyesecure:sidebar:${user.id}`, collapsed ? "closed" : "open"); } catch { }
    root.querySelectorAll<HTMLButtonElement>("[data-sidebar-toggle]").forEach((button) => {
      button.setAttribute("aria-expanded", String(!collapsed));
      button.setAttribute("aria-label", collapsed ? "Show navigation" : "Hide navigation");
      button.title = collapsed ? "Show navigation" : "Hide navigation";
    });
  };
  const applyTheme = (theme: "dark" | "light"): void => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem(`eyesecure:theme:${user.id}`, theme); } catch { return; }
    if (themeLabel) themeLabel.textContent = theme === "dark" ? "Dark" : "Light";
  };
  const getTheme = (): "dark" | "light" => {
    try {
      const saved = localStorage.getItem(`eyesecure:theme:${user.id}`) ?? localStorage.getItem("eyesecure:theme");
      return saved === "light" ? "light" : "dark";
    } catch { return "dark"; }
  };
  const updateThemeButton = (): void => {
    const selected = getTheme();
    if (!themeButton) return;
    themeButton.setAttribute("aria-label", selected === "dark" ? "Switch to light theme" : "Switch to dark theme");
    themeButton.title = selected === "dark" ? "Light theme" : "Dark theme";
    themeButton.innerHTML = selected === "dark"
      ? '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.93 4.93l1.42 1.42M17.65 17.65l1.42 1.42M19.07 4.93l-1.42 1.42M6.35 17.65l-1.42 1.42"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 0 1 9.8 3.5 8.5 8.5 0 1 0 20.5 14.2Z"/></svg>';
    if (themeLabel) themeLabel.textContent = selected === "dark" ? "Dark" : "Light";
  };
  const closeProfile = (): void => {
    if (profileMenu) profileMenu.hidden = true;
    profileButton?.setAttribute("aria-expanded", "false");
  };
  const closeDrawer = (restoreFocus = false): void => {
    sidebar?.classList.remove("is-open");
    overlay?.classList.remove("is-visible");
    menuToggle?.setAttribute("aria-expanded", "false");
    menuToggle?.setAttribute("aria-label", "Open navigation menu");
    document.body.classList.remove("drawer-open");
    if (restoreFocus) menuToggle?.focus();
  };
  const openDrawer = (): void => {
    sidebar?.classList.add("is-open");
    overlay?.classList.add("is-visible");
    menuToggle?.setAttribute("aria-expanded", "true");
    menuToggle?.setAttribute("aria-label", "Close navigation menu");
    document.body.classList.add("drawer-open");
    sidebar?.querySelector<HTMLAnchorElement>(".nav-item")?.focus();
  };
  applyTheme(getTheme());
  updateThemeButton();
  try {
    if (!isMobile()) setDesktopSidebar(localStorage.getItem(`eyesecure:sidebar:${user.id}`) === "closed");
    else menuToggle?.setAttribute("aria-expanded", "false");
  } catch { if (isMobile()) menuToggle?.setAttribute("aria-expanded", "false"); }
  root.querySelectorAll<HTMLImageElement>("[data-brand-logo]").forEach((image) => image.addEventListener("error", () => {
    image.hidden = true;
    const fallback = image.nextElementSibling;
    if (fallback instanceof HTMLElement) fallback.hidden = false;
  }, { once: true }));
  themeButton?.addEventListener("click", () => { applyTheme(getTheme() === "dark" ? "light" : "dark"); updateThemeButton(); });
  themeMenuButton?.addEventListener("click", () => { applyTheme(getTheme() === "dark" ? "light" : "dark"); updateThemeButton(); });
  profileButton?.addEventListener("click", () => {
    if (!profileMenu) return;
    const open = profileMenu.hidden;
    profileMenu.hidden = !open;
    profileButton.setAttribute("aria-expanded", String(open));
  });
  root.querySelectorAll<HTMLAnchorElement>(".profile-menu-link").forEach((link) => link.addEventListener("click", closeProfile));
  root.querySelector<HTMLButtonElement>(".profile-menu-logout")?.addEventListener("click", onLogout);
  menuToggle?.addEventListener("click", () => {
    sidebar?.classList.contains("is-open") ? closeDrawer() : openDrawer();
  });
  root.querySelectorAll<HTMLButtonElement>("[data-sidebar-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!isMobile()) setDesktopSidebar(!appShell?.classList.contains("sidebar-collapsed"));
    });
  });
  window.addEventListener("resize", () => {
    if (isMobile()) {
      appShell?.classList.remove("sidebar-collapsed");
      menuToggle?.setAttribute("aria-expanded", sidebar?.classList.contains("is-open") ? "true" : "false");
      menuToggle?.setAttribute("aria-label", sidebar?.classList.contains("is-open") ? "Close navigation menu" : "Open navigation menu");
    } else {
      closeDrawer();
      try { setDesktopSidebar(localStorage.getItem(`eyesecure:sidebar:${user.id}`) === "closed"); } catch { setDesktopSidebar(false); }
    }
  });
  overlay?.addEventListener("click", () => closeDrawer(true));
  root.querySelectorAll<HTMLAnchorElement>(".nav-item[data-page]").forEach((link) => link.addEventListener("click", () => { closeDrawer(); root.querySelector<HTMLElement>("#page-content")?.focus(); }));
  document.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Node) || !profileMenu || !profileButton) return;
    if (!profileMenu.contains(target) && !profileButton.contains(target)) closeProfile();
  });
  root.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (sidebar?.classList.contains("is-open")) closeDrawer(true);
      if (profileMenu && !profileMenu.hidden) { closeProfile(); profileButton?.focus(); }
      return;
    }
    if (event.key !== "Tab" || !sidebar?.classList.contains("is-open")) return;
    const focusable = Array.from(sidebar.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'));
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
  });
  return root.querySelector<HTMLElement>("#page-content") as HTMLElement;
}

function escapeHtml(value: string): string {
  const entities: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}

function formatRole(role: AuthUser["role"]): string {
  return role.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}
