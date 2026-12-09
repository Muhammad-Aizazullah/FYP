import { apiRequest } from "../core/api";

interface SystemSettings {
  storage: {
    maximum_gb: number;
    reserve_gb: number;
    retention_days: number;
  };
  permissions: {
    can_edit_storage_policy: boolean;
  };
}

interface StoragePolicyUpdate {
  maximum_gb: number;
  reserve_gb: number;
  retention_days: number;
}

export async function renderSettings(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading settings</span></div>';

  try {
    const data = await apiRequest<SystemSettings>("/api/system/settings");
    const canEdit = data.permissions.can_edit_storage_policy;

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">SYSTEM</span><h1>Settings</h1><p class="page-description">Configure the storage capacity and retention policy used by EyeSecure.</p></div>
      </div>
      <section class="panel settings-card settings-policy-card">
        <div class="panel-heading"><div><span class="eyebrow">RECORDING & STORAGE</span><h2>Storage policy</h2></div><span class="settings-state ${canEdit ? "settings-good" : "settings-warning"}">${canEdit ? "Editable" : "View only"}</span></div>
        <form class="settings-policy-form" data-storage-policy>
          <label class="settings-field"><span>Recording storage limit (GB)</span><input name="maximum_gb" type="number" min="1" max="10240" step="1" required value="${data.storage.maximum_gb}" ${canEdit ? "" : "disabled"}><small>Maximum space EyeSecure may use for recordings.</small></label>
          <label class="settings-field"><span>Reserved disk capacity (GB)</span><input name="reserve_gb" type="number" min="0" max="10239" step="1" required value="${data.storage.reserve_gb}" ${canEdit ? "" : "disabled"}><small>Space kept free and excluded from recording capacity.</small></label>
          <label class="settings-field"><span>Recording retention (days)</span><input name="retention_days" type="number" min="1" max="14" step="1" required value="${data.storage.retention_days}" ${canEdit ? "" : "disabled"}><small>Completed and failed recordings older than this period are cleaned up automatically. Maximum: 14 days.</small></label>
          <div class="settings-form-footer">
            <p class="settings-description">${canEdit ? "Changes are saved to the database and applied to storage checks and automatic retention cleanup." : "Only the Main Admin can change system-wide recording and storage policies."}</p>
            <button class="button button-primary" type="submit" ${canEdit ? "" : "disabled"}>Save changes</button>
          </div>
          <p class="settings-note">Reducing the retention period can permanently remove older recordings during the next automatic cleanup.</p>
          <div class="settings-feedback" data-settings-feedback role="status" aria-live="polite"></div>
        </form>
      </section>
    `;

    const form = target.querySelector<HTMLFormElement>("[data-storage-policy]");
    form?.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!canEdit) return;

      const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
      const feedback = form.querySelector<HTMLElement>("[data-settings-feedback]");
      const formData = new FormData(form);
      const payload: StoragePolicyUpdate = {
        maximum_gb: Number(formData.get("maximum_gb")),
        reserve_gb: Number(formData.get("reserve_gb")),
        retention_days: Number(formData.get("retention_days"))
      };

      if (payload.reserve_gb >= payload.maximum_gb) {
        if (feedback) {
          feedback.textContent = "Reserved capacity must be lower than the storage limit.";
          feedback.className = "settings-feedback message-error";
        }
        return;
      }

      if (submit) {
        submit.disabled = true;
        submit.textContent = "Saving...";
      }
      if (feedback) feedback.textContent = "";

      try {
        await apiRequest<{ message: string; storage: StoragePolicyUpdate }>("/api/system/settings/storage-policy", {
          method: "PUT",
          body: JSON.stringify(payload)
        });
        if (feedback) {
          feedback.textContent = "Storage policy saved. New values are now active.";
          feedback.className = "settings-feedback message-success";
        }
      } catch (error) {
        if (feedback) {
          feedback.textContent = error instanceof Error ? error.message : "Settings could not be saved.";
          feedback.className = "settings-feedback message-error";
        }
      } finally {
        if (submit) {
          submit.disabled = false;
          submit.textContent = "Save changes";
        }
      }
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Settings could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load settings</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderSettings(target);
    });
  }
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
