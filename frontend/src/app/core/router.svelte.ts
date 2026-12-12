/** Minimaler Hash-Router: #/pfad?x=1 */
const parse = () => {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, qs] = raw.split("?", 2);
  return { path: path || "/", query: new URLSearchParams(qs ?? "") };
};

class Router {
  current = $state(parse());

  constructor() {
    window.addEventListener("hashchange", () => (this.current = parse()));
  }

  get path() {
    return this.current.path;
  }

  get query() {
    return this.current.query;
  }

  go(path: string) {
    location.hash = path;
  }
}

export const router = new Router();

/** Zuletzt gewähltes Template je Art im Browser merken */
export const lastTemplate = {
  get: (kind: string): number | null => {
    try {
      const v = localStorage.getItem(`waidlabel.lastTemplate.${kind}`);
      return v ? Number(v) : null;
    } catch {
      return null;
    }
  },
  set: (kind: string, id: number) => {
    try {
      localStorage.setItem(`waidlabel.lastTemplate.${kind}`, String(id));
    } catch {
      /* ignorieren */
    }
  },
};
