/** Anfragen an den WaidLabel-Server; kümmert sich um abgelaufene Anmeldung und Bestätigung heikler Aktionen */

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
  // Meldungen gehen so an den Benutzer, ohne „Error:“ davor
  override toString() {
    return this.message;
  }
}

/** von auth.svelte.ts gesetzt */
export const hooks = {
  signedOut: () => {},
  /** nach Passkey/Passwort fragen; false = abgebrochen */
  confirm: async (): Promise<boolean> => false,
};

export const request = async <T>(method: string, url: string, body?: unknown, retry = true): Promise<T> => {
  const raw = body instanceof Blob;
  const headers: Record<string, string> = {};
  // Der Server nimmt Änderungen nur mit diesem Header an: Fremde Webseiten können ihn nicht setzen
  if (method !== "GET") headers["X-WaidLabel"] = "1";
  if (body !== undefined) headers["Content-Type"] = raw ? "application/octet-stream" : "application/json";
  const res = await fetch(url, {
    method, headers, body: raw ? body : body !== undefined ? JSON.stringify(body) : undefined, credentials: "same-origin",
  });
  if (res.ok) return res.status === 204 ? (undefined as T) : ((await res.json()) as T);

  if (res.status === 403 && res.headers.has("X-WaidLabel-Confirm") && retry) {
    if (await hooks.confirm()) return request<T>(method, url, body, false);
    throw new ApiError(403, "Abgebrochen");
  }
  let msg = `${res.status} ${res.statusText}`;
  try {
    const data = await res.json();
    if (typeof data.detail === "string") msg = data.detail;
    else if (Array.isArray(data.detail)) msg = data.detail.map((d: { msg: string }) => d.msg.replace(/^Value error, /, "")).join("; ");
  } catch {
    /* keine JSON-Antwort */
  }
  // Anmeldeversuche selbst antworten ebenfalls mit 401
  if (res.status === 401 && !url.startsWith("/api/auth/")) hooks.signedOut();
  throw new ApiError(res.status, msg);
};
