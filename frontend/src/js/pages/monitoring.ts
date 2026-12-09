import { apiRequest } from "../core/api";
import type { AuthUser } from "../core/auth";

interface CameraItem {
  id: string;
  name: string;
  location: string | null;
  description: string | null;
  is_active: boolean;
}

interface CameraHealth {
  camera_id: string;
  status: string;
}

interface StorageStatus {
  can_record: boolean;
  available_bytes: number;
  physical_free_bytes: number;
}

interface LiveStatus {
  camera_id: string;
  is_live: boolean;
  playlist_ready: boolean;
  started_at: string | null;
}

interface HlsPlayer {
  loadSource(source: string): void;
  attachMedia(media: HTMLMediaElement): void;
  destroy(): void;
  on(event: string, listener: (...args: unknown[]) => void): void;
}

interface HlsConstructor {
  new (config?: {
    lowLatencyMode?: boolean;
    liveSyncDurationCount?: number;
    liveMaxLatencyDurationCount?: number;
    maxLiveSyncPlaybackRate?: number;
    backBufferLength?: number;
  }): HlsPlayer;
  isSupported(): boolean;
  Events: { ERROR: string };
}

declare global {
  interface Window {
    Hls?: HlsConstructor;
  }
}

const managerRoles = new Set(["main_admin", "admin"]);
const players = new Map<string, HlsPlayer>();
const attachedCameraIds = new Set<string>();
const hiddenCameraIds = new Set<string>();
const tileObservers = new Map<string, ResizeObserver>();
let statusPollTimer: number | undefined;

export function disconnectMonitoringObservers(): void {
  if (statusPollTimer !== undefined) {
    window.clearInterval(statusPollTimer);
    statusPollTimer = undefined;
  }
  for (const observer of tileObservers.values()) observer.disconnect();
  tileObservers.clear();
}

export function disconnectAllPlayers(): void {
  for (const player of players.values()) {
    player.destroy();
  }
  players.clear();
  document.querySelectorAll<HTMLVideoElement>(".monitor-video").forEach((video) => {
    video.pause();
    video.removeAttribute("src");
    video.load();
  });
  attachedCameraIds.clear();
  disconnectMonitoringObservers();
}

export async function renderMonitoring(
  target: HTMLElement,
  user: AuthUser
): Promise<void> {
  disconnectAllPlayers();
  target.innerHTML = '<div class="loading-state"><span class="loading-spinner"></span><span>Connecting to camera network</span></div>';

  try {
    const [cameras, healthResponse, storage] = await Promise.all([
      apiRequest<CameraItem[]>("/api/cameras"),
      apiRequest<{ items: CameraHealth[] }>("/api/cameras/health"),
      apiRequest<StorageStatus>("/api/storage/status")
    ]);
    const health = new Map(healthResponse.items.map((item) => [item.camera_id, item]));
    const statuses = await Promise.all(
      cameras.map((camera) =>
        apiRequest<LiveStatus>(`/api/cameras/${encodeURIComponent(camera.id)}/live/status`)
      )
    );
    const liveStatuses = new Map(statuses.map((item) => [item.camera_id, item]));
    const canStop = managerRoles.has(user.role);
    const pinnedCameraIds = loadPinnedCameras(user.id);
    const cameraDimensions = loadCameraDimensions(user.id);
    const cameraOrder = loadCameraOrder(user.id);

    target.innerHTML = `
      <div class="page-heading">
        <div><span class="eyebrow">LIVE VIDEO</span><h1>Live monitoring</h1><p class="page-description">Watch connected cameras. Recording continues while you visit other pages.</p></div>
        <div class="page-heading-actions"><button class="button button-secondary" data-reset-layout type="button">Reset layout</button><button class="button button-secondary" data-refresh type="button">Refresh</button></div>
      </div>
      <div class="monitoring-notice">Cameras record automatically when they are online. Choose View stream to watch a live feed.</div>
      ${storage.can_record ? "" : '<div class="storage-full-warning" data-storage-warning role="alert"><strong>Recording paused because storage space is full.</strong><span>Free up space by removing recordings you no longer need, then refresh this page.</span></div>'}
      <section class="monitoring-grid">
        ${cameras.length ? [...cameras].sort((a, b) => {
          const ai = cameraOrder.indexOf(a.id);
          const bi = cameraOrder.indexOf(b.id);
          if (ai >= 0 || bi >= 0) return (ai < 0 ? Number.MAX_SAFE_INTEGER : ai) - (bi < 0 ? Number.MAX_SAFE_INTEGER : bi);
          return Number(pinnedCameraIds.has(b.id)) - Number(pinnedCameraIds.has(a.id));
        }).map((camera) => {
          const cameraHealth = health.get(camera.id)?.status ?? "unknown";
          const live = liveStatuses.get(camera.id);
          return `
            <article class="monitor-card" data-monitor-card="${escapeHtml(camera.id)}" draggable="true">
              <div class="monitor-card-heading">
                <div><h2>${escapeHtml(camera.name)}</h2><span>${escapeHtml(camera.location ?? "Location not set")}</span></div>
                <div class="monitor-heading-actions">
                  <span class="camera-state state-${escapeHtml(cameraHealth)}"><i></i>${escapeHtml(formatStatus(cameraHealth))}</span>
                  <button class="monitor-pin-button ${pinnedCameraIds.has(camera.id) ? "is-pinned" : ""}" data-pin="${escapeHtml(camera.id)}" type="button" aria-pressed="${pinnedCameraIds.has(camera.id)}">${pinnedCameraIds.has(camera.id) ? "★ Pinned" : "☆ Pin"}</button><button class="monitor-pin-button" data-maximize="${escapeHtml(camera.id)}" type="button" aria-pressed="false">Maximize</button>
                </div>
              </div>
              <div class="monitor-video-wrap">
                <video class="monitor-video" controls muted playsinline autoplay preload="none" hidden></video>
                <div class="monitor-placeholder">
                  <span class="monitor-placeholder-icon">◎</span>
                  <strong>${live?.is_live ? "Stream is running" : "Camera not connected"}</strong>
                  <span>${live?.is_live ? (live.playlist_ready ? "Ready to view" : "Preparing live feed") : "Waiting for camera connection"}</span>
                </div>
              </div>
              <div class="monitor-card-footer">
                <span class="monitor-live-state ${live?.is_live ? "is-live" : ""}"><i></i>${live?.is_live ? "Live stream active" : "Not streaming"}</span>
                <div class="monitor-actions">
                  <button class="button button-primary" data-connect="${escapeHtml(camera.id)}" type="button" ${camera.is_active ? "" : "disabled"}>${live?.is_live ? "View stream" : "Start live"}</button>
                  <button class="button button-secondary" data-disconnect="${escapeHtml(camera.id)}" type="button" hidden>Disconnect</button>
                  ${canStop ? `<button class="text-button" data-stop="${escapeHtml(camera.id)}" type="button" ${live?.is_live ? "" : "disabled"}>Stop stream</button>` : ""}
                </div>
              </div>
              <span class="resize-handle resize-n" data-resize-handle="n" aria-hidden="true"></span>
              <span class="resize-handle resize-e" data-resize-handle="e" aria-hidden="true"></span>
              <span class="resize-handle resize-s" data-resize-handle="s" aria-hidden="true"></span>
              <span class="resize-handle resize-w" data-resize-handle="w" aria-hidden="true"></span>
              <span class="resize-handle resize-ne" data-resize-handle="ne" aria-hidden="true"></span>
              <span class="resize-handle resize-se" data-resize-handle="se" aria-hidden="true"></span>
              <span class="resize-handle resize-sw" data-resize-handle="sw" aria-hidden="true"></span>
              <span class="resize-handle resize-nw" data-resize-handle="nw" aria-hidden="true"></span>
            </article>
          `;
        }).join("") : '<div class="empty-state">No cameras are assigned to your account.</div>'}
      </section>
    `;

    target.querySelectorAll<HTMLElement>("[data-monitor-card]").forEach((card) => {
      const cameraId = card.dataset.monitorCard;
      if (!cameraId) return;
      const saved = cameraDimensions[cameraId];
      if (saved && !window.matchMedia("(max-width: 760px)").matches) { card.style.flex = "0 1 auto"; card.style.width = `${saved.width}px`; card.style.height = `${saved.height}px`; }
      const observer = new ResizeObserver((entries) => {
        const size = entries[0]?.contentRect;
        if (!size || size.width < 280 || size.height < 220 || window.matchMedia("(max-width: 760px)").matches) return;
        cameraDimensions[cameraId] = { width: Math.round(size.width), height: Math.round(size.height) };
        saveCameraDimensions(user.id, cameraDimensions);
      });
      observer.observe(card);
      tileObservers.set(cameraId, observer);
      card.querySelectorAll<HTMLElement>("[data-resize-handle]").forEach((handle) => {
        handle.addEventListener("pointerdown", (event) => {
          if (window.matchMedia("(max-width: 760px)").matches) return;
          event.preventDefault();
          event.stopPropagation();
          const direction = handle.dataset.resizeHandle ?? "";
          const startX = event.clientX;
          const startY = event.clientY;
          const startWidth = card.getBoundingClientRect().width;
          const startHeight = card.getBoundingClientRect().height;
          handle.setPointerCapture(event.pointerId);
          const move = (moveEvent: PointerEvent): void => {
            const dx = moveEvent.clientX - startX;
            const dy = moveEvent.clientY - startY;
            const width = direction.includes("e") ? startWidth + dx : direction.includes("w") ? startWidth - dx : startWidth;
            const height = direction.includes("s") ? startHeight + dy : direction.includes("n") ? startHeight - dy : startHeight;
            card.style.flex = "0 1 auto";
            card.style.width = `${Math.max(280, Math.min(width, 1100))}px`;
            card.style.height = `${Math.max(240, Math.min(height, 1000))}px`;
          };
          const finish = (): void => {
            handle.removeEventListener("pointermove", move);
            handle.removeEventListener("pointerup", finish);
            handle.removeEventListener("pointercancel", finish);
            const rect = card.getBoundingClientRect();
            cameraDimensions[cameraId] = { width: Math.round(rect.width), height: Math.round(rect.height) };
            saveCameraDimensions(user.id, cameraDimensions);
          };
          handle.addEventListener("pointermove", move);
          handle.addEventListener("pointerup", finish, { once: true });
          handle.addEventListener("pointercancel", finish, { once: true });
        });
      });
    });
    let draggedCameraId: string | null = null;
    target.querySelectorAll<HTMLElement>("[data-monitor-card]").forEach((card) => {
      card.addEventListener("dragstart", (event) => {
        if (event.target instanceof HTMLElement && event.target.closest("button")) { event.preventDefault(); return; }
        draggedCameraId = card.dataset.monitorCard ?? null;
        card.classList.add("is-dragging");
        if (event.dataTransfer) {
          event.dataTransfer.effectAllowed = "move";
          event.dataTransfer.setData("text/plain", draggedCameraId ?? "");
        }
      });
      card.addEventListener("dragend", () => {
        card.classList.remove("is-dragging");
        target.querySelectorAll(".monitor-card").forEach((item) => item.classList.remove("is-drop-target"));
      });
      card.addEventListener("dragover", (event) => {
        event.preventDefault();
        card.classList.add("is-drop-target");
      });
      card.addEventListener("dragleave", () => card.classList.remove("is-drop-target"));
      card.addEventListener("drop", (event) => {
        event.preventDefault();
        card.classList.remove("is-drop-target");
        const destinationId = card.dataset.monitorCard;
        if (!draggedCameraId || !destinationId || draggedCameraId === destinationId) return;
        const ids = [...target.querySelectorAll<HTMLElement>("[data-monitor-card]")].map((item) => item.dataset.monitorCard ?? "").filter(Boolean);
        const from = ids.indexOf(draggedCameraId);
        const to = ids.indexOf(destinationId);
        if (from < 0 || to < 0) return;
        ids.splice(from, 1);
        ids.splice(to, 0, draggedCameraId);
        saveCameraOrder(user.id, ids);
        void renderMonitoring(target, user);
      });
    });
    target.querySelectorAll<HTMLButtonElement>("[data-maximize]").forEach((button) => {
      button.addEventListener("click", () => {
        const cameraId = button.dataset.maximize;
        if (!cameraId) return;
        const card = target.querySelector<HTMLElement>('[data-monitor-card="' + cameraId + '"]');
        if (!card) return;
        const maximized = !card.classList.contains("is-maximized");
        target.querySelectorAll<HTMLElement>(".monitor-card.is-maximized").forEach((item) => {
          item.classList.remove("is-maximized");
          const control = item.querySelector<HTMLButtonElement>("[data-maximize]");
          if (control) { control.textContent = "Maximize"; control.setAttribute("aria-pressed", "false"); }
        });
        if (maximized) { card.classList.add("is-maximized"); button.textContent = "Restore"; button.setAttribute("aria-pressed", "true"); }
      });
    });
    target.querySelector<HTMLButtonElement>("[data-reset-layout]")?.addEventListener("click", () => {
      try {
        localStorage.removeItem("eyesecure:camera-dimensions:" + user.id);
        localStorage.removeItem("eyesecure:camera-order:" + user.id);
      } catch { return; }
      void renderMonitoring(target, user);
    });
    target.querySelector<HTMLButtonElement>("[data-refresh]")?.addEventListener("click", () => {
      void renderMonitoring(target, user);
    });

    target.querySelectorAll<HTMLButtonElement>("[data-pin]").forEach((button) => {
      button.addEventListener("click", () => {
        const cameraId = button.dataset.pin;
        if (!cameraId) return;
        const pinned = loadPinnedCameras(user.id);
        if (pinned.has(cameraId)) pinned.delete(cameraId);
        else pinned.add(cameraId);
        savePinnedCameras(user.id, pinned);
        void renderMonitoring(target, user);
      });
    });

    target.querySelectorAll<HTMLButtonElement>("[data-connect]").forEach((button) => {
      button.addEventListener("click", async () => {
        const cameraId = button.dataset.connect;
        if (!cameraId) return;
        button.disabled = true;
        try {
          hiddenCameraIds.delete(cameraId);
          const status = await apiRequest<LiveStatus>(
            `/api/cameras/${encodeURIComponent(cameraId)}/live/status`
          );
          if (!status.is_live) {
            await apiRequest(`/api/cameras/${encodeURIComponent(cameraId)}/live/start`, {
              method: "POST"
            });
          }
          const ready = await waitForPlaylist(cameraId);
          if (!ready) {
            throw new Error("The camera could not connect. Check that it is online and try again.");
          }
          const card = target.querySelector<HTMLElement>(`[data-monitor-card="${cameraId}"]`);
          const video = card?.querySelector<HTMLVideoElement>(".monitor-video");
          if (!card || !video) return;
          await attachLivePlayer(cameraId, video);
          card.querySelector<HTMLElement>(".monitor-placeholder")?.setAttribute("hidden", "");
          video.hidden = false;
          const disconnect = card.querySelector<HTMLButtonElement>("[data-disconnect]");
          if (disconnect) disconnect.hidden = false;
          button.textContent = "Connected";
          const stopButton = card.querySelector<HTMLButtonElement>("[data-stop]");
          if (stopButton) stopButton.disabled = false;
          const liveState = card.querySelector<HTMLElement>(".monitor-live-state");
          if (liveState) {
            liveState.classList.add("is-live");
            liveState.innerHTML = "<i></i>Live view ready";
          }
        } catch (error) {
          showCardError(target, cameraId, error);
          button.disabled = false;
        }
      });
    });

    target.querySelectorAll<HTMLButtonElement>("[data-disconnect]").forEach((button) => {
      button.addEventListener("click", () => {
        const cameraId = button.dataset.disconnect;
        if (!cameraId) return;
        hiddenCameraIds.add(cameraId);
        disconnectPlayer(cameraId);
        const card = target.querySelector<HTMLElement>(`[data-monitor-card="${cameraId}"]`);
        const video = card?.querySelector<HTMLVideoElement>(".monitor-video");
        if (video) {
          video.pause();
          video.removeAttribute("src");
          video.load();
          video.hidden = true;
        }
        card?.querySelector<HTMLElement>(".monitor-placeholder")?.removeAttribute("hidden");
        button.hidden = true;
        const connect = card?.querySelector<HTMLButtonElement>("[data-connect]");
        if (connect) {
          connect.disabled = false;
          connect.textContent = "View stream";
        }
      });
    });

    target.querySelectorAll<HTMLButtonElement>("[data-stop]").forEach((button) => {
      button.addEventListener("click", async () => {
        const cameraId = button.dataset.stop;
        if (!cameraId) return;
        button.disabled = true;
        try {
          await apiRequest(`/api/cameras/${encodeURIComponent(cameraId)}/live/stop`, {
            method: "POST"
          });
          disconnectPlayer(cameraId);
          await renderMonitoring(target, user);
        } catch (error) {
          showCardError(target, cameraId, error);
          button.disabled = false;
        }
      });
    });

    await Promise.all(cameras.map(async (camera) => {
      const status = liveStatuses.get(camera.id);
      if (!status?.is_live || hiddenCameraIds.has(camera.id)) return;
      const card = target.querySelector<HTMLElement>(`[data-monitor-card="${camera.id}"]`);
      const video = card?.querySelector<HTMLVideoElement>(".monitor-video");
      if (!card || !video) return;
      try {
        const ready = status.playlist_ready || await waitForPlaylist(camera.id);
        if (!ready) return;
        await attachLivePlayer(camera.id, video);
        video.hidden = false;
        card.querySelector<HTMLElement>(".monitor-placeholder")?.setAttribute("hidden", "");
        const disconnect = card.querySelector<HTMLButtonElement>("[data-disconnect]");
        if (disconnect) disconnect.hidden = false;
        const connect = card.querySelector<HTMLButtonElement>("[data-connect]");
        if (connect) {
          connect.disabled = false;
          connect.textContent = "Connected";
        }
        const liveState = card.querySelector<HTMLElement>(".monitor-live-state");
        if (liveState) {
          liveState.classList.add("is-live");
          liveState.innerHTML = "<i></i>Live view ready";
        }
      } catch (error) {
        showCardError(target, camera.id, error);
      }
    }));
    startLiveStatusPolling(target, cameras);
  } catch (error) {
    const message = error instanceof Error ? error.message : "Live monitoring could not be loaded.";
    target.innerHTML = `<div class="error-panel"><strong>Unable to load live monitoring</strong><p>${escapeHtml(message)}</p><button class="button button-secondary" data-retry type="button">Try again</button></div>`;
    target.querySelector<HTMLButtonElement>("[data-retry]")?.addEventListener("click", () => {
      void renderMonitoring(target, user);
    });
  }
}

function loadPinnedCameras(userId: string): Set<string> {
  try {
    const value = localStorage.getItem(`eyesecure:pinned-cameras:${userId}`);
    const parsed: unknown = value ? JSON.parse(value) : [];
    return new Set(Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : []);
  } catch {
    return new Set();
  }
}

function savePinnedCameras(userId: string, pinned: Set<string>): void {
  try {
    localStorage.setItem(`eyesecure:pinned-cameras:${userId}`, JSON.stringify([...pinned]));
  } catch {
    return;
  }
}

function loadCameraOrder(userId: string): string[] {
  try {
    const value = localStorage.getItem(`eyesecure:camera-order:${userId}`);
    const parsed: unknown = value ? JSON.parse(value) : [];
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function saveCameraOrder(userId: string, order: string[]): void {
  try {
    localStorage.setItem(`eyesecure:camera-order:${userId}`, JSON.stringify(order));
  } catch {
    return;
  }
}

interface CameraDimensions {
  width: number;
  height: number;
}

function loadCameraDimensions(userId: string): Record<string, CameraDimensions> {
  try {
    const value = localStorage.getItem(`eyesecure:camera-dimensions:${userId}`);
    const parsed: unknown = value ? JSON.parse(value) : {};
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
    return Object.fromEntries(Object.entries(parsed).filter((entry): entry is [string, CameraDimensions] => {
      const item = entry[1] as Partial<CameraDimensions>;
      return typeof item?.width === "number" && typeof item?.height === "number" && item.width >= 280 && item.height >= 220;
    }));
  } catch {
    return {};
  }
}

function saveCameraDimensions(userId: string, dimensions: Record<string, CameraDimensions>): void {
  try {
    localStorage.setItem(`eyesecure:camera-dimensions:${userId}`, JSON.stringify(dimensions));
  } catch {
    return;
  }
}
async function waitForPlaylist(cameraId: string): Promise<boolean> {
  for (let attempt = 0; attempt < 30; attempt += 1) {
    const status = await apiRequest<LiveStatus>(
      `/api/cameras/${encodeURIComponent(cameraId)}/live/status`
    );
    if (!status.is_live) return false;
    if (status.playlist_ready) return true;
    await new Promise((resolve) => window.setTimeout(resolve, 500));
  }
  return false;
}

async function attachLivePlayer(cameraId: string, video: HTMLVideoElement): Promise<void> {
  disconnectPlayer(cameraId);
  video.pause();
  video.removeAttribute("src");
  video.load();
  const playlistUrl = `/api/cameras/${encodeURIComponent(cameraId)}/live/playlist.m3u8`;

  if (video.canPlayType("application/vnd.apple.mpegurl")) {
    video.src = playlistUrl;
    await video.play().catch(() => undefined);
    attachedCameraIds.add(cameraId);
    return;
  }

  const Hls = await loadHlsLibrary();
  if (!Hls.isSupported()) {
    throw new Error("This browser cannot play the live video stream.");
  }

  const player = new Hls({
    lowLatencyMode: true,
    liveSyncDurationCount: 1,
    liveMaxLatencyDurationCount: 3,
    maxLiveSyncPlaybackRate: 1.5,
    backBufferLength: 15
  });
  players.set(cameraId, player);
  attachedCameraIds.add(cameraId);
  player.loadSource(playlistUrl);
  player.attachMedia(video);
  player.on(Hls.Events.ERROR, () => {
    const card = document.querySelector<HTMLElement>(`[data-monitor-card="${cameraId}"]`);
    const placeholder = card?.querySelector<HTMLElement>(".monitor-placeholder");
    if (placeholder) placeholder.textContent = "The live video encountered an error.";
  });
  await video.play().catch(() => undefined);
}

function disconnectPlayer(cameraId: string): void {
  players.get(cameraId)?.destroy();
  players.delete(cameraId);
  attachedCameraIds.delete(cameraId);
}

function startLiveStatusPolling(target: HTMLElement, cameras: CameraItem[]): void {
  if (statusPollTimer !== undefined) window.clearInterval(statusPollTimer);
  let requestInProgress = false;

  statusPollTimer = window.setInterval(async () => {
    if (!target.querySelector(".monitoring-grid")) {
      disconnectMonitoringObservers();
      return;
    }
    if (requestInProgress) return;
    requestInProgress = true;

    try {
      const storage = await apiRequest<StorageStatus>("/api/storage/status");
      const warning = target.querySelector<HTMLElement>("[data-storage-warning]");
      if (!storage.can_record && !warning) {
        target.querySelector(".monitoring-notice")?.insertAdjacentHTML("afterend", '<div class="storage-full-warning" data-storage-warning role="alert"><strong>Recording paused because storage space is full.</strong><span>Free up space by removing recordings you no longer need, then refresh this page.</span></div>');
      } else if (storage.can_record) {
        warning?.remove();
      }
      await Promise.all(cameras.map(async (camera) => {
        const status = await apiRequest<LiveStatus>(
          `/api/cameras/${encodeURIComponent(camera.id)}/live/status`
        );
        const card = target.querySelector<HTMLElement>(`[data-monitor-card="${camera.id}"]`);
        const video = card?.querySelector<HTMLVideoElement>(".monitor-video");
        if (!card || !video) return;

        const connect = card.querySelector<HTMLButtonElement>("[data-connect]");
        const disconnect = card.querySelector<HTMLButtonElement>("[data-disconnect]");
        const stop = card.querySelector<HTMLButtonElement>("[data-stop]");
        const liveState = card.querySelector<HTMLElement>(".monitor-live-state");
        const placeholder = card.querySelector<HTMLElement>(".monitor-placeholder");

        if (!status.is_live) {
          if (attachedCameraIds.has(camera.id)) {
            disconnectPlayer(camera.id);
            video.pause();
            video.removeAttribute("src");
            video.load();
            video.hidden = true;
          }
          if (disconnect) disconnect.hidden = true;
          if (connect) {
            connect.disabled = !camera.is_active;
            connect.textContent = "Start live";
          }
          if (stop) stop.disabled = true;
          if (liveState) {
            liveState.classList.remove("is-live");
            liveState.innerHTML = "<i></i>Not streaming";
          }
          if (placeholder) {
            placeholder.innerHTML = "<strong>Waiting for camera connection</strong><span>Live view will appear when the camera is online.</span>";
            placeholder.hidden = false;
          }
          return;
        }

        if (stop) stop.disabled = false;
        if (liveState) {
          liveState.classList.add("is-live");
          liveState.innerHTML = "<i></i>Live view active";
        }

        if (!status.playlist_ready || hiddenCameraIds.has(camera.id) || attachedCameraIds.has(camera.id)) return;

        try {
          await attachLivePlayer(camera.id, video);
          video.hidden = false;
          placeholder?.setAttribute("hidden", "");
          if (disconnect) disconnect.hidden = false;
          if (connect) {
            connect.disabled = false;
            connect.textContent = "Connected";
          }
        } catch (error) {
          showCardError(target, camera.id, error);
        }
      }));
    } catch {
      return;
    } finally {
      requestInProgress = false;
    }
  }, 5000);
}

function showCardError(target: HTMLElement, cameraId: string, error: unknown): void {
  const card = target.querySelector<HTMLElement>(`[data-monitor-card="${cameraId}"]`);
  const placeholder = card?.querySelector<HTMLElement>(".monitor-placeholder");
  if (placeholder) {
    const message = error instanceof Error ? error.message : "The camera could not be connected. Please try again.";
    placeholder.innerHTML = `<strong>Stream unavailable</strong><span>${escapeHtml(message)}</span>`;
    placeholder.removeAttribute("hidden");
  }
}

function formatStatus(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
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

async function loadHlsLibrary(): Promise<HlsConstructor> {
  if (window.Hls) return window.Hls;

  await new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://cdn.jsdelivr.net/npm/hls.js@1.5.17/dist/hls.min.js";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("The video player could not be loaded."));
    document.head.append(script);
  });

  if (!window.Hls) {
    throw new Error("The video player could not be initialized.");
  }

  return window.Hls;
}
