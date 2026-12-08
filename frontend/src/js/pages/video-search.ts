export function renderVideoSearch(target: HTMLElement): void {
  target.innerHTML = `
    <div class="page-heading"><div><span class="eyebrow">VISUAL INVESTIGATION</span><h1>Video search</h1><p class="page-description">Find relevant moments across camera recordings using text or a reference image.</p></div><span class="preview-status">FRONTEND READY · AI BACKEND PENDING</span></div>
    <section class="panel search-workbench">
      <div class="search-mode-tabs"><button class="search-mode is-active" type="button" data-mode="text">Natural language</button><button class="search-mode" type="button" data-mode="image">Reference image</button></div>
      <form id="video-search-form" class="video-search-form">
        <div class="search-input-wrap" data-text-search><label for="search-query">Describe what you want to find</label><textarea id="search-query" name="query" placeholder="A person carrying a dark bag near the inventory room"></textarea><p class="field-hint">Describe a person, object, action or scene in your own words.</p></div>
        <div class="search-input-wrap" data-image-search hidden><label for="reference-image">Upload a reference image</label><input id="reference-image" name="image" type="file" accept="image/png,image/jpeg,image/webp" /><p class="field-hint">PNG, JPG or WEBP. Image embeddings will connect after the visual-search backend is implemented.</p></div>
        <div class="search-filter-grid"><label>Camera<select name="camera"><option value="">All accessible cameras</option></select></label><label>From<input type="datetime-local" name="from" /></label><label>To<input type="datetime-local" name="to" /></label></div>
        <div class="search-form-actions"><button class="button button-primary" type="submit">Prepare search</button><span class="field-hint">Execution will be enabled with CLIP and vector indexing.</span></div>
      </form>
      <div class="workspace-notice" id="video-search-notice" role="status">Interface ready. No search is executed until AI search services are connected.</div>
    </section>
    <section class="search-results-shell"><div class="section-heading"><div><span class="eyebrow">INVESTIGATION RESULTS</span><h2>Matching moments</h2></div><span class="panel-meta">No search executed</span></div><div class="search-empty-state"><div class="empty-visual"><span></span><span></span><span></span></div><h3>Search across your visual memory</h3><p>Results will show matching clips, camera names, timestamps and relevant frames after semantic search is connected.</p></div></section>
  `;
  const textPanel = target.querySelector<HTMLElement>("[data-text-search]");
  const imagePanel = target.querySelector<HTMLElement>("[data-image-search]");
  target.querySelectorAll<HTMLButtonElement>("[data-mode]").forEach((button) => button.addEventListener("click", () => {
    const imageMode = button.dataset.mode === "image";
    target.querySelectorAll("[data-mode]").forEach((item) => item.classList.toggle("is-active", item === button));
    if (textPanel) textPanel.hidden = imageMode;
    if (imagePanel) imagePanel.hidden = !imageMode;
  }));
  target.querySelector<HTMLFormElement>("#video-search-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const notice = target.querySelector<HTMLElement>("#video-search-notice");
    if (notice) notice.textContent = "Search criteria are ready. Search execution is not connected yet; CLIP embeddings, video indexing and retrieval will be implemented in the AI backend phase.";
  });
}
