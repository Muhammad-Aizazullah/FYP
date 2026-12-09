export function renderVideoSearch(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">VISUAL INVESTIGATION</span><h1>Video search</h1><p class="page-description">Find relevant moments across your camera recordings.</p></div></div>
    <section class="panel search-workbench">
      <div class="search-mode-tabs"><button class="search-mode is-active" type="button" data-mode="text">Describe a moment</button><button class="search-mode" type="button" data-mode="image">Use an image</button></div>
      <form id="video-search-form" class="video-search-form">
        <div class="search-input-wrap" data-text-search><label for="search-query">What would you like to find?</label><textarea id="search-query" name="query" placeholder="Describe a person, object or moment..."></textarea><p class="field-hint">Use a few words to describe the moment you remember.</p></div>
        <div class="search-input-wrap" data-image-search hidden><label for="reference-image">Choose a reference image</label><input id="reference-image" name="image" type="file" accept="image/png,image/jpeg,image/webp" /><p class="field-hint">Choose a PNG, JPG or WEBP image.</p></div>
        <div class="search-filter-grid"><label>Camera<select name="camera"><option value="">All accessible cameras</option></select></label><label>From<input type="datetime-local" name="from" /></label><label>To<input type="datetime-local" name="to" /></label></div>
        <div class="search-form-actions"><button class="button button-primary" type="submit" disabled>Search recordings</button></div>
      </form>
      <div class="workspace-notice" id="video-search-notice" role="status">Video search is not available yet.</div>
    </section>
    <section class="search-results-shell"><div class="section-heading"><div><span class="eyebrow">SEARCH RESULTS</span><h2>Matching moments</h2></div><span class="panel-meta">No results</span></div><div class="search-empty-state"><div class="empty-visual"><span></span><span></span><span></span></div><h3>Your matching clips will appear here</h3><p>Search results will include relevant recordings, camera names and timestamps.</p></div></section>
  `;
  const textPanel = target.querySelector<HTMLElement>("[data-text-search]");
  const imagePanel = target.querySelector<HTMLElement>("[data-image-search]");
  target.querySelectorAll<HTMLButtonElement>("[data-mode]").forEach((button) => button.addEventListener("click", () => {
    const imageMode = button.dataset.mode === "image";
    target.querySelectorAll("[data-mode]").forEach((item) => item.classList.toggle("is-active", item === button));
    if (textPanel) textPanel.hidden = imageMode;
    if (imagePanel) imagePanel.hidden = !imageMode;
  }));
  target.querySelector<HTMLFormElement>("#video-search-form")?.addEventListener("submit", (event) => event.preventDefault());
}
