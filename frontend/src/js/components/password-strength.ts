const passwordRules = [
  { label: "At least 8 characters", test: (value: string) => value.length >= 8 },
  { label: "One uppercase letter", test: (value: string) => /[A-Z]/.test(value) },
  { label: "One lowercase letter", test: (value: string) => /[a-z]/.test(value) },
  { label: "One number", test: (value: string) => /\d/.test(value) },
  { label: "One special character", test: (value: string) => /[^A-Za-z0-9]/.test(value) }
];

export function passwordRequirementsMarkup(): string {
  return `
    <div id="password-requirements" class="profile-password-guidance" data-password-guidance hidden>
      <strong>Your new password must have:</strong>
      <ul class="password-requirements">
        ${passwordRules.map((rule, index) => `<li data-password-rule="${index}"><span aria-hidden="true">○</span>${rule.label}</li>`).join("")}
      </ul>
    </div>
  `;
}

export function installPasswordRequirements(
  root: HTMLElement,
  input: HTMLInputElement
): () => boolean {
  const guidance = root.querySelector<HTMLElement>("[data-password-guidance]");
  const update = (): boolean => {
    let valid = true;
    passwordRules.forEach((rule, index) => {
      const passed = rule.test(input.value);
      const item = root.querySelector<HTMLElement>(`[data-password-rule="${index}"]`);
      if (item) {
        item.classList.toggle("is-met", passed);
        const indicator = item.querySelector("span");
        if (indicator) indicator.textContent = passed ? "✓" : "○";
      }
      if (!passed) valid = false;
    });
    return valid;
  };

  input.addEventListener("focus", () => guidance?.removeAttribute("hidden"));
  input.addEventListener("blur", () => {
    if (!input.value) guidance?.setAttribute("hidden", "");
  });
  input.addEventListener("input", () => {
    guidance?.removeAttribute("hidden");
    update();
  });

  return update;
}
