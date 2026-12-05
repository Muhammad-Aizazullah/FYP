
import "./css/common.css";
import "./css/components.css";
import "./css/layout.css";

const app = document.querySelector<HTMLDivElement>("#app");

if (!app) {
  throw new Error("Application root element not found");
}

app.textContent = "EyeSecure";
