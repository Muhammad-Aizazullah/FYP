export function renderAlerts(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">RESPONSE CONFIGURATION</span><h1>Alert settings</h1><p class="page-description">Plan how important system and AI events should reach operators.</p></div><span class="preview-status">FRONTEND PREVIEW</span></div>
    <div class="alert-settings-grid">
      <section class="panel alert-setting-card"><div class="section-heading"><div><span class="eyebrow">DASHBOARD</span><h2>In-app notifications</h2></div><span class="setting-state setting-on">Available</span></div><p>Show incident and system notifications in the EyeSecure notification center.</p>
        <label class="toggle-row"><span><strong>Incident notifications</strong><small>Notify relevant users when an incident is created or resolved.</small></span><input type="checkbox" checked disabled /></label>
        <label class="toggle-row"><span><strong>Camera and recording status</strong><small>Surface camera availability and recording updates.</small></span><input type="checkbox" checked disabled /></label>
      </section>
      <section class="panel alert-setting-card"><div class="section-heading"><div><span class="eyebrow">PHYSICAL ALERT</span><h2>Buzzer response</h2></div><span class="setting-state setting-planned">Planned</span></div><p>Prepare the response interface for a local buzzer controller connected to the alert engine.</p>
        <label class="toggle-row"><span><strong>Enable buzzer on critical rules</strong><small>Requires the temporal rule engine and hardware controller.</small></span><input type="checkbox" disabled /></label>
        <label class="toggle-row"><span><strong>Repeat alert until acknowledged</strong><small>Requires an acknowledgement workflow.</small></span><input type="checkbox" disabled /></label>
      </section>
    </div>
    <section class="panel alert-flow-panel"><div class="section-heading"><div><span class="eyebrow">PLANNED EVENT FLOW</span><h2>How alerts will work</h2></div></div><div class="alert-flow"><div><span>01</span><strong>Detection</strong><small>Camera intelligence identifies an event</small></div><i>→</i><div><span>02</span><strong>Rule evaluation</strong><small>Temporal rules decide severity and action</small></div><i>→</i><div><span>03</span><strong>Notification</strong><small>Dashboard alert and optional buzzer response</small></div></div></section>
    <div class="workspace-notice">Existing in-app notifications are connected to the backend. Alert-routing controls are a frontend preview; buzzer control and configurable alert policies will connect after the AI event and temporal-rule services are implemented.</div>
  `;
}
