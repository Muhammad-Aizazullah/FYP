import { apiRequest } from "../core/api";

interface SystemSettings {
  app_name: string;
  environment: string;
  session: {
    max_age_seconds: number;
    secure_cookie: boolean;
    same_site: string;
  };
  storage: {
    maximum_gb: number;
    reserve_gb: number;
    retention_days: number;
  };
  management: {
    editable_in_app: boolean;
    source: string;
  };
  email: {
    delivery_configured: boolean;
  };
  ai: {
    indexing_enabled: boolean;
    model_id: string;
    frame_interval_seconds: number;
    maximum_frames_per_recording: number;
    maximum_upload_mb: number;
  };
  object_detection: {
    enabled: boolean;
    model_path: string;
    confidence_threshold: number;
    frame_interval_seconds: number;
    maximum_frames_per_recording: number;
  };
}

export async function renderSettings(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading system configuration</span></div>';

  try {
    const data = await apiRequest<SystemSettings>("/api/system/settings");
    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">CONFIGURATION</span><h1>System settings</h1><p class="page-description">Review the active application and infrastructure configuration.</p></div>
      </div>
      <div class="settings-grid">
        <section class="panel settings-card">
          <div class="panel-heading"><div><span class="eyebrow">APPLICATION</span><h2>Environment</h2></div></div>
          ${settingRow("Application", data.app_name)}
          ${settingRow("Environment", data.environment)}
          ${settingRow("Session lifetime", formatDuration(data.session.max_age_seconds))}
          ${settingRow("Secure cookies", data.session.secure_cookie ? "Enabled" : "Disabled")}
          ${settingRow("SameSite policy", data.session.same_site)}
        </section>
        <section class="panel settings-card">
          <div class="panel-heading"><div><span class="eyebrow">MEDIA STORAGE</span><h2>Storage policy</h2></div></div>
          ${settingRow("Storage limit", `${data.storage.maximum_gb} GB`)}
          ${settingRow("Reserved capacity", `${data.storage.reserve_gb} GB`)}
          ${settingRow("Recording retention", `${data.storage.retention_days} days`)}
          <p class="settings-note">Retention is capped at 14 days by the backend policy.</p>
        </section>
        <section class="panel settings-card">
          <div class="panel-heading"><div><span class="eyebrow">EMAIL DELIVERY</span><h2>SMTP configuration</h2></div><span class="settings-state ${data.email.delivery_configured ? "settings-good" : "settings-warning"}">${data.email.delivery_configured ? "Configured" : "Not configured"}</span></div>
          <p class="settings-description">${data.email.delivery_configured ? "The required SMTP host and sender address are present. Send a test invitation and password reset before production release." : "SMTP host or sender address is missing. Invitation and password reset email delivery is not ready."}</p>
        </section>
        <section class="panel settings-card">
          <div class="panel-heading"><div><span class="eyebrow">LOCAL AI</span><h2>Semantic indexing</h2></div><span class="settings-state ${data.ai.indexing_enabled ? "settings-good" : "settings-warning"}">${data.ai.indexing_enabled ? "Enabled" : "Disabled"}</span></div>
          ${settingRow("CLIP model", data.ai.model_id)}
          ${settingRow("Frame sampling", `Every ${data.ai.frame_interval_seconds} seconds`)}
          ${settingRow("Frame limit per recording", String(data.ai.maximum_frames_per_recording))}
          ${settingRow("Image upload limit", `${data.ai.maximum_upload_mb} MB`)}
          <p class="settings-description">AI inference runs locally. Enable indexing and install the optional AI dependencies to activate text and image search.</p>
        </section>
        <section class="panel settings-card">
          <div class="panel-heading"><div><span class="eyebrow">OBJECT TRACKING</span><h2>YOLO and ByteTrack</h2></div><span class="settings-state ${data.object_detection.enabled ? "settings-good" : "settings-warning"}">${data.object_detection.enabled ? "Enabled" : "Disabled"}</span></div>
          ${settingRow("YOLO model", data.object_detection.model_path)}
          ${settingRow("Confidence threshold", String(data.object_detection.confidence_threshold))}
          ${settingRow("Frame sampling", `Every ${data.object_detection.frame_interval_seconds} seconds`)}
          ${settingRow("Frame limit per recording", String(data.object_detection.maximum_frames_per_recording))}
          <p class="settings-description">Completed recordings are processed locally. Install the optional vision dependencies and enable object detection to build tracked-object events.</p>
        </section>
      </div>
      <div class="settings-readonly"><span>Read-only configuration</span><p>These values are managed through the deployment environment. They cannot be edited from this screen.</p></div>
    `;
  } catch (error) {
    const message = error instanceof Error ? error.message : "System settings could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load system settings</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderSettings(target);
    });
  }
}

function settingRow(label: string, value: string): string {
  return `<div class="setting-row"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`;
}

function formatDuration(seconds: number): string {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours ? `${hours} hours ${minutes ? `${minutes} minutes` : ""}`.trim() : `${minutes} minutes`;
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
