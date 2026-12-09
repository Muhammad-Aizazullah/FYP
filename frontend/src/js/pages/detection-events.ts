export function renderDetectionEvents(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">CAMERA ACTIVITY</span><h1>Detection events</h1><p class="page-description">Review notable activity captured across your cameras.</p></div></div>
    <section class="panel event-filter-panel">
      <div class="section-heading"><div><h2>Recent activity</h2></div></div>
      <div class="search-empty-state compact-empty">
        <div class="empty-visual"><span></span><span></span><span></span></div>
        <h3>No activity to review yet</h3>
        <p>New camera activity will appear here when event detection is available.</p>
      </div>
    </section>
  `;
}
