const installedRoots = new WeakSet<HTMLElement>();
const eyeIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.4-6 9.5-6 9.5 6 9.5 6-3.4 6-9.5 6-9.5-6-9.5-6Z"/><circle cx="12" cy="12" r="2.7"/></svg>';
const eyeOffIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 3 18 18M10.6 6.2A10.8 10.8 0 0 1 12 6c6.1 0 9.5 6 9.5 6a15 15 0 0 1-3.1 3.7M6.2 6.3C3.8 7.8 2.5 12 2.5 12s3.4 6 9.5 6c1 0 1.9-.2 2.7-.5"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';
export function installPasswordToggles(root: HTMLElement): void {
  if (installedRoots.has(root)) return;
  installedRoots.add(root);
  const enhance = (): void => {
    root.querySelectorAll<HTMLInputElement>('input[type="password"]').forEach((input) => {
      if (input.parentElement?.classList.contains("password-field")) return;
      const wrapper = document.createElement("div");
      wrapper.className = "password-field";
      input.parentNode?.insertBefore(wrapper, input);
      wrapper.append(input);
      const button = document.createElement("button");
      button.className = "password-toggle";
      button.type = "button";
      button.setAttribute("aria-label", "Show password");
      button.setAttribute("aria-pressed", "false");
      button.innerHTML = eyeIcon;
      button.addEventListener("click", () => {
        const visible = input.type === "password";
        input.type = visible ? "text" : "password";
        button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
        button.setAttribute("aria-pressed", String(visible));
        button.innerHTML = visible ? eyeOffIcon : eyeIcon;
        input.focus();
      });
      wrapper.append(button);
    });
  };
  enhance();
  const observer = new MutationObserver(enhance);
  observer.observe(root, { childList: true, subtree: true });
}
