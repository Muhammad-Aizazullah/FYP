import { apiRequest } from "../core/api";

interface SearchStatus {
  ai_enabled: boolean;
  completed_recordings: number;
  indexed_recordings: number;
  pending_recordings: number;
  failed_recordings: number;
  indexed_frames: number;
}

interface SearchResult {
  frame_id: string;
  recording_id: string;
  camera_name: string;
  frame_timestamp_seconds: number;
  similarity: number;
  started_at: string;
  duration_seconds: number;
  preview_url: string;
  playback_url: string;
}

interface SearchResponse {
  query_type: string;
  query?: string;
  results: SearchResult[];
}

export async function renderSearch(target: HTMLElement): Promise<void> {
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Loading visual search</span></div>';

  try {
    const status = await apiRequest<SearchStatus>("/api/search/status");
    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">VISUAL INVESTIGATION</span><h1>Semantic search</h1><p class="page-description">Find relevant moments in indexed CCTV recordings using a description or reference image.</p></div>
      </div>
      <section class="search-index-summary">
        <div><span>Indexed recordings</span><strong>${status.indexed_recordings} / ${status.completed_recordings}</strong></div>
        <div><span>Indexed frames</span><strong>${status.indexed_frames.toLocaleString("en")}</strong></div>
        <div><span>Waiting for indexing</span><strong>${status.pending_recordings}</strong></div>
        <div><span>Index failures</span><strong>${status.failed_recordings}</strong></div>
      </section>
      ${status.ai_enabled ? "" : '<div class="search-disabled-notice"><strong>Local AI indexing is disabled.</strong><span>Enable AI_INDEXING_ENABLED and install the optional backend AI dependencies to activate CLIP indexing and search.</span></div>'}
      <section class="panel search-workspace">
        <div class="panel-heading"><div><span class="eyebrow">SEARCH RECORDINGS</span><h2>Describe what you are looking for</h2></div></div>
        <form id="text-search-form" class="text-search-form">
          <label for="search-query">Natural-language description</label>
          <textarea id="search-query" name="query" rows="3" maxlength="500" placeholder="Example: a person carrying a dark backpack near the inventory shelves" required ${status.ai_enabled ? "" : "disabled"}></textarea>
          <div class="search-form-footer"><span>Use a clear description of the visual details.</span><button class="button button-primary" type="submit" ${status.ai_enabled ? "" : "disabled"}>Search recordings</button></div>
        </form>
        <div class="search-divider"><span>OR SEARCH WITH AN IMAGE</span></div>
        <form id="image-search-form" class="image-search-form">
          <label class="image-upload-box" for="search-image">
            <span class="image-upload-icon">＋</span>
            <strong>Choose a reference image</strong>
            <span>JPEG, PNG or WebP, up to 10 MB</span>
            <input id="search-image" name="file" type="file" accept="image/jpeg,image/png,image/webp" required ${status.ai_enabled ? "" : "disabled"} />
          </label>
          <div class="search-form-footer"><span id="selected-image-name">No image selected</span><button class="button button-secondary" type="submit" ${status.ai_enabled ? "" : "disabled"}>Find similar frames</button></div>
        </form>
      </section>
      <section class="search-results-section" id="search-results-section" hidden>
        <div class="search-results-heading"><div><span class="eyebrow">MATCHING MOMENTS</span><h2 id="search-results-title">Search results</h2></div><span class="panel-meta" id="search-result-count"></span></div>
        <div class="search-results-grid" id="search-results"></div>
      </section>
      <div class="search-message" id="search-message" role="status"></div>
    `;

    target.querySelector<HTMLInputElement>("#search-image")?.addEventListener("change", (event) => {
      const input = event.currentTarget as HTMLInputElement;
      const fileName = input.files?.[0]?.name ?? "No image selected";
      const label = target.querySelector<HTMLElement>("#selected-image-name");
      if (label) label.textContent = fileName;
    });

    target.querySelector<HTMLFormElement>("#text-search-form")?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget as HTMLFormElement;
      const query = String(new FormData(form).get("query") ?? "").trim();
      if (!query) return;
      await runSearch(target, "/api/search/text", {
        method: "POST",
        body: JSON.stringify({ query, limit: 20 })
      }, "Text search");
    });

    target.querySelector<HTMLFormElement>("#image-search-form")?.addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget as HTMLFormElement;
      const file = new FormData(form).get("file");
      if (!(file instanceof File) || file.size === 0) return;
      const body = new FormData();
      body.set("file", file);
      await runSearch(target, "/api/search/image?limit=20", {
        method: "POST",
        body
      }, "Image search");
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Semantic search status could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load semantic search</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderSearch(target);
    });
  }
}

async function runSearch(
  target: HTMLElement,
  endpoint: string,
  options: RequestInit,
  label: string
): Promise<void> {
  const message = target.querySelector<HTMLElement>("#search-message");
  const resultSection = target.querySelector<HTMLElement>("#search-results-section");
  const buttons = target.querySelectorAll<HTMLButtonElement>("#text-search-form button, #image-search-form button");
  buttons.forEach((button) => {
    button.disabled = true;
  });
  if (message) {
    message.textContent = "Searching indexed video frames...";
    message.classList.remove("message-error");
  }

  try {
    const response = await apiRequest<SearchResponse>(endpoint, options);
    renderResults(target, response, label);
    if (message) message.textContent = "";
  } catch (error) {
    if (resultSection) resultSection.hidden = true;
    if (message) {
      message.textContent = error instanceof Error ? error.message : "Search could not be completed.";
      message.classList.add("message-error");
    }
  } finally {
    buttons.forEach((button) => {
      button.disabled = false;
    });
  }
}

function renderResults(target: HTMLElement, response: SearchResponse, label: string): void {
  const section = target.querySelector<HTMLElement>("#search-results-section");
  const results = target.querySelector<HTMLElement>("#search-results");
  const title = target.querySelector<HTMLElement>("#search-results-title");
  const count = target.querySelector<HTMLElement>("#search-result-count");
  if (!section || !results || !title || !count) return;

  section.hidden = false;
  title.textContent = response.query ? `Results for “${response.query}”` : label;
  count.textContent = `${response.results.length} matches`;

  results.innerHTML = response.results.length
    ? response.results.map((item) => `
      <article class="search-result-card">
        <img src="${escapeHtml(item.preview_url)}" alt="Matching frame from ${escapeHtml(item.camera_name)}" loading="lazy" />
        <div class="search-result-content">
          <div class="search-result-top"><strong>${escapeHtml(item.camera_name)}</strong><span>${Math.round(item.similarity * 100)}% match</span></div>
          <span class="search-result-time">${formatDate(item.started_at)} · ${formatTimestamp(item.frame_timestamp_seconds)}</span>
          <a class="text-button" href="${escapeHtml(item.playback_url)}" target="_blank" rel="noopener">Open recording at this moment ↗</a>
        </div>
      </article>
    `).join("")
    : '<div class="empty-state search-no-results">No matching frames were found in the indexed recordings.</div>';
}

function formatDate(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Date unavailable";
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit"
  }).format(date);
}

function formatTimestamp(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  return `At ${minutes}m ${remainingSeconds}s`;
}

function escapeHtml(value: string): string {
  const entities: Record<string, string> = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };
  return value.replace(/[&<>"']/g, (character) => entities[character] ?? character);
}
