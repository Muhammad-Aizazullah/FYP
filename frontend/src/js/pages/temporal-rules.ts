interface RuleDraft { id: number; name: string; event: string; camera: string; start: string; end: string; action: string; }

export function renderTemporalRules(target: HTMLElement): void {
  const drafts: RuleDraft[] = [];
  let nextId = 1;
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">AUTOMATION LOGIC</span><h1>Temporal rules</h1><p class="page-description">Define when camera events should become incidents or alerts.</p></div><span class="preview-status">DESIGN PREVIEW · NOT SAVED</span></div>
    <div class="rules-layout">
      <section class="panel rule-builder"><div class="section-heading"><div><span class="eyebrow">RULE CONFIGURATION</span><h2>Create a rule</h2></div></div>
        <form id="rule-draft-form" class="rule-form">
          <label>Rule name<input name="name" required maxlength="100" placeholder="After-hours inventory access" /></label>
          <label>When this event occurs<select name="event"><option value="person_detected">Person detected</option><option value="restricted_area_entry">Restricted-area entry</option><option value="object_left_behind">Object left behind</option><option value="unusual_activity">Unusual activity</option></select></label>
          <label>Camera scope<select name="camera"><option value="all">All accessible cameras</option><option value="inventory">Inventory room camera</option><option value="entrance">Main entrance camera</option></select></label>
          <div class="rule-time-grid"><label>Start time<input name="start" type="time" value="20:00" required /></label><label>End time<input name="end" type="time" value="06:00" required /></label></div>
          <label>Then perform<select name="action"><option value="create_incident">Create an incident</option><option value="notify">Send dashboard notification</option><option value="buzzer">Trigger buzzer alert</option></select></label>
          <p class="field-hint">These controls demonstrate the planned builder. Drafts are temporary and are not sent to a backend.</p><button class="button button-primary" type="submit">Add draft rule</button>
        </form>
      </section>
      <section class="panel rule-list-panel"><div class="section-heading"><div><span class="eyebrow">RULE LIBRARY</span><h2>Draft rules</h2></div><span class="panel-meta" id="rule-draft-count">0 drafts</span></div><div id="rule-draft-list" class="rule-draft-list"><div class="empty-state">No draft rules yet.</div></div></section>
    </div>
    <div class="workspace-notice">Backend integration starts after 25 December 2026: rule validation, scheduling, event evaluation, deduplication and incident creation.</div>
  `;
  const form = target.querySelector<HTMLFormElement>("#rule-draft-form");
  const list = target.querySelector<HTMLElement>("#rule-draft-list");
  const count = target.querySelector<HTMLElement>("#rule-draft-count");
  const renderDrafts = (): void => {
    if (count) count.textContent = `${drafts.length} drafts`;
    if (!list) return;
    list.innerHTML = drafts.length ? drafts.map((rule) => `<article class="rule-draft-row"><div class="rule-draft-copy"><strong>${escapeHtml(rule.name)}</strong><span>${escapeHtml(label(rule.event))} · ${escapeHtml(label(rule.camera))}</span><small>${escapeHtml(rule.start)} to ${escapeHtml(rule.end)} · ${escapeHtml(label(rule.action))}</small></div><button class="text-button" type="button" data-remove-rule="${rule.id}">Remove</button></article>`).join("") : '<div class="empty-state">No draft rules yet.</div>';
    list.querySelectorAll<HTMLButtonElement>("[data-remove-rule]").forEach((button) => button.addEventListener("click", () => {
      const index = drafts.findIndex((item) => item.id === Number(button.dataset.removeRule));
      if (index >= 0) drafts.splice(index, 1);
      renderDrafts();
    }));
  };
  if (form) form.addEventListener("submit", (event) => {
    event.preventDefault();
    const values = new FormData(form);
    drafts.unshift({ id: nextId++, name: String(values.get("name") ?? "").trim(), event: String(values.get("event") ?? ""), camera: String(values.get("camera") ?? ""), start: String(values.get("start") ?? ""), end: String(values.get("end") ?? ""), action: String(values.get("action") ?? "") });
    form.reset();
    renderDrafts();
  });
}
function label(value: string): string { return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase()); }
function escapeHtml(value: string): string { return value.replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character] ?? character); }
