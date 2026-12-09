export function renderAlerts(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">NOTIFICATIONS</span><h1>Alert settings</h1><p class="page-description">See how EyeSecure keeps your team informed.</p></div>
    </div>
    <div class="alert-settings-grid">
      <section class="panel alert-setting-card">
        <div class="section-heading"><div><span class="eyebrow">AVAILABLE NOW</span><h2>In-app notifications</h2></div><span class="setting-state setting-on">Active</span></div>
        <p>Important updates appear in the notification center.</p>
        <div class="alert-info-list">
          <div><span class="alert-info-indicator"></span><span><strong>Incident updates</strong><small>When an incident is created or resolved.</small></span></div>
          <div><span class="alert-info-indicator"></span><span><strong>Camera and recording updates</strong><small>When a camera or recording needs attention.</small></span></div>
        </div>
      </section>
      <section class="panel alert-setting-card">
        <div class="section-heading"><div><span class="eyebrow">COMING SOON</span><h2>Sound alerts</h2></div><span class="setting-state setting-planned">In development</span></div>
        <p>Sound alerts will help draw attention to important events when a supported alert device is connected.</p>
        <div class="alert-coming-soon">You do not need to change anything here yet.</div>
      </section>
    </div>
  `;
}
