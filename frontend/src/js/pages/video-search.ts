export function renderVideoSearch(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">VISUAL INVESTIGATION</span><h1>Video search</h1><p class="page-description">Find relevant moments across your camera recordings.</p></div></div>
    <section class="panel search-workbench">
      <div class="search-empty-state">
        <div class="empty-visual"><span></span><span></span><span></span></div>
        <h3>Video search is being prepared</h3>
        <p>Image and description search will appear here when it is ready. You can browse, preview and download saved footage from Recordings in the meantime.</p>
        <a class="button button-secondary" href="#recordings">Open recordings</a>
      </div>
    </section>
  `;
}
