export function renderDetectionEvents(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">CAMERA ACTIVITY</span><h1>Detection events</h1><p class="page-description">Review notable activity captured across your cameras.</p></div></div>
    <div class="metric-grid event-metrics">
      <article class="metric-card"><span class="metric-label">Events today</span><div class="metric-value">—</div><div class="metric-foot">No activity available</div></article>
      <article class="metric-card"><span class="metric-label">People and objects</span><div class="metric-value">—</div><div class="metric-foot">Activity overview</div></article>
      <article class="metric-card"><span class="metric-label">Cameras reporting</span><div class="metric-value">—</div><div class="metric-foot">Camera activity</div></article>
    </div>
    <section class="panel event-filter-panel"><div class="section-heading"><div><span class="eyebrow">ACTIVITY HISTORY</span><h2>Recent events</h2></div><span class="panel-meta">No recent events</span></div>
      <div class="event-filter-grid"><label>Search<input type="search" placeholder="Search activity" disabled /></label><label>Event type<select disabled><option>All event types</option><option>Person detected</option><option>Object detected</option><option>Zone activity</option></select></label><label>Camera<select disabled><option>All cameras</option></select></label><label>Time range<select disabled><option>Today</option><option>Last 24 hours</option><option>Last 7 days</option></select></label></div>
      <div class="search-empty-state compact-empty"><div class="empty-visual"><span></span><span></span><span></span></div><h3>No events to display</h3><p>When camera activity is available, recent events and their timestamps will appear here.</p></div>
    </section>
  `;
}
