/** Hell/Dunkel: folgt dem System, bis der Nutzer umschaltet (pro Gerät gemerkt) */
type Theme = "light" | "dark";

const KEY = "waidlabel.theme";
const media = window.matchMedia("(prefers-color-scheme: dark)");

const stored = (): Theme | null => {
  try {
    const v = localStorage.getItem(KEY);
    return v === "light" || v === "dark" ? v : null;
  } catch {
    return null;
  }
};

class ThemeState {
  current = $state<Theme>(stored() ?? (media.matches ? "dark" : "light"));

  constructor() {
    this.apply();
    media.addEventListener("change", () => {
      if (stored() === null) {
        this.current = media.matches ? "dark" : "light";
        this.apply();
      }
    });
  }

  toggle() {
    this.current = this.current === "dark" ? "light" : "dark";
    try {
      localStorage.setItem(KEY, this.current);
    } catch {
      /* ignorieren */
    }
    this.apply();
  }

  private apply() {
    document.documentElement.setAttribute("data-bs-theme", this.current);
  }
}

export const theme = new ThemeState();
