export interface ConfirmationOptions {
  title: string;
  message: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
}

export function confirmAction(options: ConfirmationOptions): Promise<boolean> {
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.className = "app-confirm-dialog";
    dialog.setAttribute("aria-labelledby", "app-confirm-title");
    dialog.setAttribute("aria-describedby", "app-confirm-description");
    const panel = document.createElement("section");
    panel.className = "app-confirm-panel";
    const heading = document.createElement("h2");
    heading.id = "app-confirm-title";
    heading.textContent = options.title;
    const description = document.createElement("p");
    description.id = "app-confirm-description";
    description.textContent = options.message;
    const actions = document.createElement("div");
    actions.className = "app-confirm-actions";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "button button-secondary";
    cancel.textContent = options.cancelLabel ?? "Cancel";
    const accept = document.createElement("button");
    accept.type = "button";
    accept.className = options.danger ? "button button-danger" : "button button-primary";
    accept.textContent = options.confirmLabel ?? "Continue";
    actions.append(cancel, accept);
    panel.append(heading, description, actions);
    dialog.append(panel);
    document.body.append(dialog);
    let settled = false;
    const finish = (value: boolean): void => {
      if (settled) return;
      settled = true;
      if (dialog.open) dialog.close();
      dialog.remove();
      resolve(value);
    };
    cancel.addEventListener("click", () => finish(false));
    accept.addEventListener("click", () => finish(true));
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); finish(false); });
    dialog.addEventListener("click", (event) => { if (event.target === dialog) finish(false); });
    dialog.showModal();
    cancel.focus();
  });
}
