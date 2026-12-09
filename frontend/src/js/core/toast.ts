type ToastKind = "success" | "error" | "info";

let region: HTMLElement | null = null;

export function showToast(message: string, kind: ToastKind = "info"): void {
  if (!message.trim()) return;
  if (!region || !document.body.contains(region)) {
    region = document.createElement("div");
    region.className = "app-toast-region";
    region.setAttribute("aria-live", "polite");
    region.setAttribute("aria-relevant", "additions");
    document.body.append(region);
  }

  const toast = document.createElement("div");
  toast.className = `app-toast app-toast-${kind}`;
  toast.setAttribute("role", kind === "error" ? "alert" : "status");
  toast.textContent = message;
  region.append(toast);

  window.setTimeout(() => {
    toast.classList.add("is-leaving");
    window.setTimeout(() => {
      toast.remove();
      if (region && region.childElementCount === 0) {
        region.remove();
        region = null;
      }
    }, 180);
  }, 3800);
}
