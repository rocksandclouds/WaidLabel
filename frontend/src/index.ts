import "$/styles/style.scss";
import "$/app/app.scss";
import "@popperjs/core";
import "toastify-js/src/toastify.css";
import "bootstrap/js/dist/dropdown";
import "bootstrap/js/dist/collapse";
import App from "$/App.svelte";
import { mount } from "svelte";
import { configureFabric } from "$/defaults";
import { syncAssets } from "$/app/core/assetSync";

configureFabric();

// Hell/Dunkel nach Systemeinstellung
const dark = window.matchMedia("(prefers-color-scheme: dark)");
const applyTheme = () => document.documentElement.setAttribute("data-bs-theme", dark.matches ? "dark" : "light");
applyTheme();
dark.addEventListener("change", applyTheme);

syncAssets();

const app = mount(App, {
  target: document.getElementById("app")!,
});

export default app;
