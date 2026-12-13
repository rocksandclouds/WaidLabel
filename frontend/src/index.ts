import "$/styles/style.scss";
import "$/app/app.scss";
import "@fontsource-variable/josefin-sans";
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

// Canvas zeichnet nur mit bereits geladenen Schriften – Josefin Sans (Labels/Logos) vorab laden
try {
  await Promise.all(
    ["300", "400", "700"].map((w) => document.fonts.load(`${w} 20px "Josefin Sans Variable"`)),
  );
} catch (e) {
  console.warn("Josefin Sans nicht geladen", e);
}

const app = mount(App, {
  target: document.getElementById("app")!,
});

export default app;
