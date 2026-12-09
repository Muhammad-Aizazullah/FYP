import { confirmAction } from "../core/confirm";
import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface StorageStatus {
  maximum_bytes: number;
  used_bytes: number;
  available_bytes: number;
  reserve_bytes: number;
  physical_total_bytes: number;
  physical_free_bytes: number;
  usage_percent: number;
  can_record: boolean;
  minimum_recording_headroom_bytes: number;
  retention_days: number;
}

interface CleanupResult {
  deleted_count: number;
  deleted_bytes: number;
  failed_count: number;
  retention_days: number;
}

const managerRoles = new Set(["main_admin", "admin"]);

export async function renderStorage(target: HTMLElement, user: AuthUser): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Checking storage capacity</span></div>';

  try {
    const data = await apiRequest<StorageStatus>("/api/storage/status");
    const canManage = managerRoles.has(user.role);
    const width = Math.min(100, Math.max(0, data.usage_percent));

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">RECORDINGS</span><h1>Storage</h1><p class="page-description">See how much space recordings use and how much room is left.</p></div>
        <button class="button button-secondary" data-refresh type="button">Refresh</button>
      </div>
      <section class="panel storage-overview-panel">
        <div class="storage-overview-top">
          <div><span class="eyebrow">RECORDING QUOTA</span><h2>${formatBytes(data.used_bytes)} <small>used of ${formatBytes(data.maximum_bytes)}</small></h2></div>
          <span class="storage-state ${data.can_record ? "state-ready" : "state-warning"}"><span></span>${data.can_record ? "Recording capacity available" : "Recording capacity low"}</span>
        </div>
        <div class="storage-track storage-track-large"><span style="width:${width}%"></span></div>
        <div class="storage-details"><span>${width.toFixed(1)}% of the configured recording quota used</span><span>${formatBytes(data.available_bytes)} usable disk space for new recordings</span></div>
      </section>
      <div class="storage-metrics-grid">
        <article class="metric-card"><span class="metric-label">Space kept free</span><div class="metric-value">${formatBytes(data.reserve_bytes)}</div><div class="metric-foot">Held back so the disk does not fill completely</div></article>
        <article class="metric-card"><span class="metric-label">Free space on this drive</span><div class="metric-value">${formatBytes(data.physical_free_bytes)}</div><div class="metric-foot">Out of ${formatBytes(data.physical_total_bytes)} total drive capacity</div></article>
        <article class="metric-card"><span class="metric-label">Keep recordings for</span><div class="metric-value">${data.retention_days}<small>days</small></div><div class="metric-foot">Current automatic cleanup period</div></article>
      </div>
      <section class="panel retention-panel">
        <div class="panel-heading"><div><span class="eyebrow">AUTOMATED CLEANUP</span><h2>Recording retention</h2></div></div>
        <p>Completed and failed recordings older than the configured retention period are removed by the background retention worker. Active recordings are not deleted by retention cleanup.</p>
        <div class="storage-headroom-note">Minimum free headroom required to start a recording: <strong>${formatBytes(data.minimum_recording_headroom_bytes)}</strong></div>
        <div class="retention-actions">
          <span class="retention-note">Cleanup removes expired recording files and their database records.</span>
          ${canManage ? '<button class="button button-secondary" data-cleanup type="button">Run cleanup now</button>' : ""}
        </div>
        <div class="storage-message" id="storage-message" role="status"></div>
      </section>
    `;

    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderStorage(target, user);
    });

    target.querySelector<HTMLButtonElement>("[data-cleanup]")?.addEventListener("click", async (event) => {
      const button = event.currentTarget as HTMLButtonElement;
      const accepted = await confirmAction({ title: "Run recording cleanup?", message: "Expired recordings beyond the retention period will be permanently removed. Active recordings are not affected.", confirmLabel: "Run cleanup", danger: true });
      if (!accepted) return;
      const message = target.querySelector<HTMLElement>("#storage-message");
      button.disabled = true;
      try {
        const result = await apiRequest<CleanupResult>("/api/storage/cleanup", {
          method: "POST"
        });
        await renderStorage(target, user);
        const updatedMessage = target.querySelector<HTMLElement>("#storage-message");
        if (updatedMessage) {
          updatedMessage.textContent = `Cleanup finished. ${result.deleted_count} recordings removed, ${formatBytes(result.deleted_bytes)} reclaimed, ${result.failed_count} failed.`;
          updatedMessage.classList.add("message-success");
        }
      } catch (error) {
        if (message) message.textContent = error instanceof Error ? error.message : "Cleanup could not be completed.";
        button.disabled = false;
      }
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Storage information could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load storage information</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderStorage(target, user);
    });
  }
}

function formatBytes(value: number): string {
  if (value <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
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
