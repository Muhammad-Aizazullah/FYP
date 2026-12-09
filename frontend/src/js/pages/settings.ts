import { apiRequest } from "../core/api";
import { showToast } from "../core/toast";

interface SystemSettings {
  storage: {
    maximum_gb: number;
    reserve_gb: number;
    physical_free_bytes: number;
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

type StorageUnit = "MB" | "GB" | "TB";

const unitFactors: Record<StorageUnit, number> = {
  MB: 1 / 1024,
  GB: 1,
  TB: 1024
};

function gbToUnit(value: number, unit: StorageUnit): number {
  return Number((value / unitFactors[unit]).toFixed(2));
}

function unitToGb(value: number, unit: StorageUnit): number {
  return value * unitFactors[unit];
}

export async function renderSettings(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading settings</span></div>';

  try {
    const data = await apiRequest<SystemSettings>("/api/system/settings");
    const canEdit = data.permissions.can_edit_storage_policy;

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">PREFERENCES</span><h1>Settings</h1><p class="page-description">Manage recording space and how long footage is kept.</p></div>
      </div>
      <section class="panel settings-card settings-policy-card">
        <div class="panel-heading"><div><h2>Recording storage</h2></div><span class="settings-state ${canEdit ? "settings-good" : "settings-warning"}">${canEdit ? "Can edit" : "View only"}</span></div>
        <form class="settings-policy-form" data-storage-policy>
          <label class="settings-field"><span>Maximum recording space</span><div class="storage-unit-control"><input name="maximum_value" type="number" min="0.01" max="10485760" step="0.01" required value="${gbToUnit(data.storage.maximum_gb, "GB")}" ${canEdit ? "" : "disabled"}><select name="maximum_unit" aria-label="Maximum storage unit" ${canEdit ? "" : "disabled"}><option>MB</option><option selected>GB</option><option>TB</option></select></div><small>Available on this drive: <strong>${formatBytes(data.storage.physical_free_bytes)}</strong>.</small></label>
          <label class="settings-field"><span>Keep free space</span><div class="storage-unit-control"><input name="reserve_value" type="number" min="0" max="10485760" step="0.01" required value="${gbToUnit(data.storage.reserve_gb, "GB")}" ${canEdit ? "" : "disabled"}><select name="reserve_unit" aria-label="Reserved storage unit" ${canEdit ? "" : "disabled"}><option>MB</option><option selected>GB</option><option>TB</option></select></div><small>Space kept free on the recording drive.</small></label>
          <label class="settings-field"><span>Keep recordings for</span><div class="storage-unit-control"><input name="retention_days" type="number" min="1" max="14" step="1" required value="${data.storage.retention_days}" ${canEdit ? "" : "disabled"}><span class="unit-suffix">Days</span></div><small>Recordings older than this are removed automatically.</small></label>
          <div class="settings-form-footer">
            <p class="settings-description">${canEdit ? "Your changes will apply to new recordings and saved footage." : "Only the main administrator can change these settings."}</p>
            <button class="button button-primary" type="submit" ${canEdit ? "" : "disabled"}>Save changes</button>
          </div>
          <p class="settings-note">Reducing how long recordings are kept may remove older footage. Download anything you want to keep before saving.</p>
          <div class="settings-feedback" data-settings-feedback role="status" aria-live="polite"></div>
        </form>
      </section>
    `;

    const form = target.querySelector<HTMLFormElement>("[data-storage-policy]");
    if (!form) return;

    for (const [inputName, unitName] of [["maximum_value", "maximum_unit"], ["reserve_value", "reserve_unit"]] as const) {
      const input = form.querySelector<HTMLInputElement>(`[name="${inputName}"]`);
      const unit = form.querySelector<HTMLSelectElement>(`[name="${unitName}"]`);
      unit?.addEventListener("change", () => {
        if (!input || !unit) return;
        const previousUnit = (unit.dataset.previousUnit || "GB") as StorageUnit;
        const nextUnit = unit.value as StorageUnit;
        const valueInGb = unitToGb(Number(input.value), previousUnit);
        input.value = String(gbToUnit(valueInGb, nextUnit));
        unit.dataset.previousUnit = nextUnit;
      });
      if (unit) unit.dataset.previousUnit = "GB";
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!canEdit) return;

      const submit = form.querySelector<HTMLButtonElement>('button[type="submit"]');
      const feedback = form.querySelector<HTMLElement>("[data-settings-feedback]");
      const formData = new FormData(form);
      const maximumUnit = String(formData.get("maximum_unit")) as StorageUnit;
      const reserveUnit = String(formData.get("reserve_unit")) as StorageUnit;
      const payload: StoragePolicyUpdate = {
        maximum_gb: unitToGb(Number(formData.get("maximum_value")), maximumUnit),
        reserve_gb: unitToGb(Number(formData.get("reserve_value")), reserveUnit),
        retention_days: Number(formData.get("retention_days"))
      };

      if (!Number.isFinite(payload.maximum_gb) || payload.maximum_gb <= 0 || !Number.isFinite(payload.reserve_gb) || payload.reserve_gb < 0) {
        if (feedback) {
          feedback.textContent = "Enter valid storage amounts.";
          feedback.className = "settings-feedback message-error";
        }
        return;
      }
      if (payload.reserve_gb >= payload.maximum_gb) {
        if (feedback) {
          feedback.textContent = "Keep free space below the maximum recording space.";
          feedback.className = "settings-feedback message-error";
        }
        return;
      }
      if ((payload.maximum_gb + payload.reserve_gb) * 1024 ** 3 > data.storage.physical_free_bytes) {
        if (feedback) {
          feedback.textContent = `Maximum recording space and kept-free space must fit within the ${formatBytes(data.storage.physical_free_bytes)} currently available on this drive.`;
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
        showToast("Recording settings saved.", "success");
        if (feedback) {
          feedback.textContent = "Your recording settings have been saved.";
          feedback.className = "settings-feedback message-success";
        }
      } catch (error) {
        showToast(error instanceof Error ? error.message : "Settings could not be saved.", "error");
        if (feedback) {
          feedback.textContent = error instanceof Error ? error.message : "Settings could not be saved. Please try again.";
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
  const entities: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}

function formatBytes(value: number): string {
  if (value <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const index = Math.min(Math.floor(Math.log(value) / Math.log(1024)), units.length - 1);
  return `${(value / 1024 ** index).toFixed(index > 1 ? 1 : 0)} ${units[index]}`;
}
