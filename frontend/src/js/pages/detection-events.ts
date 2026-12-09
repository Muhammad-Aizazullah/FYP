export function renderDetectionEvents(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">AI OBSERVATIONS</span><h1>Detection events</h1><p class="page-description">Review object detections and tracked activity reported by the camera intelligence pipeline.</p></div><span class="preview-status">PIPELINE PENDING</span></div>
    <div class="metric-grid event-metrics">
      <article class="metric-card"><span class="metric-label">Events today</span><div class="metric-value">—</div><div class="metric-foot">Awaiting detection service</div></article>
      <article class="metric-card"><span class="metric-label">Tracked objects</span><div class="metric-value">—</div><div class="metric-foot">YOLO + ByteTrack</div></article>
      <article class="metric-card"><span class="metric-label">Cameras reporting</span><div class="metric-value">—</div><div class="metric-foot">Frame-processing status</div></article>
    </div>
    <section class="panel event-filter-panel"><div class="section-heading"><div><span class="eyebrow">EVENT EXPLORER</span><h2>Detection feed</h2></div><span class="panel-meta">No event source connected</span></div>
      <div class="event-filter-grid"><label>Search<input type="search" placeholder="Object, track ID or description" disabled /></label><label>Event type<select disabled><option>All event types</option><option>Person detected</option><option>Object detected</option><option>Zone activity</option></select></label><label>Camera<select disabled><option>All cameras</option></select></label><label>Time range<select disabled><option>Today</option><option>Last 24 hours</option><option>Last 7 days</option></select></label></div>
      <div class="search-empty-state compact-empty"><div class="empty-visual"><span></span><span></span><span></span></div><h3>Detection events will appear here</h3><p>Prepared for YOLO detections, ByteTrack object IDs, timestamps, camera references and confidence values. It will populate after frame processing and event APIs are implemented.</p></div>
    </section>
  `;
}
