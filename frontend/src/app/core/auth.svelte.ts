/** Anmeldung und eigenes Konto */
import { hooks, request } from "./api";
import { createPasskey, passkeysSupported, usePasskey } from "./webauthn";

export interface Me {
  id: string;
  username: string;
  display_name: string;
  role: "admin" | "user";
}
interface State {
  setup_needed: boolean;
  origin: string;
  user: Me | null;
  untrusted_proxy: string | null;
  version: string | null;
}
export interface TotpSetup {
  challenge: string;
  secret: string;
  uri: string;
}
export interface Account {
  user: Me;
  has_password: boolean;
  recovery_left: number;
  passkeys: { id: number; name: string; created_at: string; last_used: string | null }[];
  sessions: { id: number; user_agent: string; ip: string; created: string; seen: string; current: boolean }[];
}
export interface UserInfo extends Me {
  active: boolean;
  last_login: string | null;
  has_password: boolean;
  passkeys: number;
  link_expires: string | null;
}
export interface AuthEvent {
  id: number;
  at: string;
  name: string;
  action: string;
  detail: string;
  ip: string;
}
export interface LinkProfile {
  token: string;
  username: string;
  display_name: string;
}
interface PasskeyRequest {
  challenge: string;
  options: unknown;
}

const post = <T>(path: string, body?: unknown) => request<T>("POST", `/api${path}`, body);

class Auth {
  status = $state<"loading" | "error" | "out" | "in">("loading");
  state = $state<State | null>(null);
  /** offene Frage nach Passkey/Passwort, von ConfirmLogin.svelte beantwortet */
  asking = $state<((ok: boolean) => void) | null>(null);

  constructor() {
    hooks.signedOut = () => {
      if (this.status === "in") this.status = "out";
    };
    hooks.confirm = () =>
      new Promise((resolve) => {
        this.asking?.(false);
        this.asking = (ok) => {
          this.asking = null;
          resolve(ok);
        };
      });
  }

  get user() {
    return this.state?.user ?? null;
  }
  get isAdmin() {
    return this.user?.role === "admin";
  }
  /** Passkeys sind an die feste Adresse gebunden */
  get passkeysHere() {
    return passkeysSupported() && (!this.state?.origin || this.state.origin === location.origin);
  }

  load = async () => {
    try {
      this.state = await request<State>("GET", "/api/auth/state");
      this.status = this.state.user ? "in" : "out";
    } catch (e) {
      console.error(e);
      this.status = "error";
    }
  };

  loginPasskey = async () => {
    const { challenge, options } = await post<PasskeyRequest>("/auth/passkey/options");
    await post("/auth/passkey", { challenge, credential: await usePasskey(options) });
    await this.load();
  };
  loginPassword = async (username: string, password: string, code: string) => {
    await post("/auth/login", { username, password, code });
    await this.load();
  };
  logout = async () => {
    await post("/auth/logout");
    // nichts vom bisherigen Benutzer im Speicher behalten
    this.status = "out";
    location.hash = "/";
    location.reload();
  };

  confirmPasskey = async () => {
    const { challenge, options } = await post<PasskeyRequest>("/auth/confirm/passkey/options");
    await post("/auth/confirm/passkey", { challenge, credential: await usePasskey(options) });
  };
  confirmPassword = (password: string, code: string) => post<void>("/auth/confirm", { password, code });
  /** fragt bei Bedarf nach; für Downloads, die der Browser selbst abruft */
  ensureFresh = () => request<void>("GET", "/api/auth/fresh");

  linkInfo = (token: string) => post<{ username: string; display_name: string; first: boolean }>("/auth/link", { token });
  linkTotp = (p: LinkProfile) => post<TotpSetup>("/auth/link/totp", p);
  linkPassword = async (p: LinkProfile, password: string, challenge: string, code: string) =>
    (await post<{ recovery_codes: string[] }>("/auth/link/password", { ...p, password, challenge, code })).recovery_codes;
  linkPasskey = async (p: LinkProfile) => {
    const { challenge, options } = await post<PasskeyRequest>("/auth/link/passkey/options", p);
    await post("/auth/link/passkey", { ...p, challenge, credential: await createPasskey(options), name: deviceName(navigator.userAgent) });
  };

  account = () => request<Account>("GET", "/api/account");
  saveName = async (display_name: string) => {
    const user = await request<Me>("PUT", "/api/account", { display_name });
    if (this.state) this.state.user = user;
  };
  accountTotp = () => post<TotpSetup>("/account/totp");
  setPassword = async (password: string, challenge: string, code: string) =>
    (await request<{ recovery_codes: string[] }>("PUT", "/api/account/password", { password, challenge, code })).recovery_codes;
  removePassword = () => request<void>("DELETE", "/api/account/password");
  newRecoveryCodes = async () => (await post<{ recovery_codes: string[] }>("/account/recovery")).recovery_codes;
  addPasskey = async (name: string) => {
    const { challenge, options } = await post<PasskeyRequest>("/account/passkeys/options");
    await post("/account/passkeys", { challenge, credential: await createPasskey(options), name });
  };
  removePasskey = (id: number) => request<void>("DELETE", `/api/account/passkeys/${id}`);
  endSession = (id: number) => request<void>("DELETE", `/api/account/sessions/${id}`);
  endOtherSessions = () => post<void>("/account/sessions/end-others");

  users = () => request<UserInfo[]>("GET", "/api/users");
  createUser = (username: string, display_name: string, role: string) =>
    post<{ user: UserInfo; link: { token: string; expires: string } }>("/users", { username, display_name, role });
  updateUser = (id: string, patch: Partial<Pick<UserInfo, "display_name" | "role" | "active">>) =>
    request<UserInfo>("PATCH", `/api/users/${id}`, patch);
  userLink = (id: string) => post<{ token: string; expires: string }>(`/users/${id}/link`);
  deleteUser = (id: string) => request<void>("DELETE", `/api/users/${id}`);
  events = () => request<AuthEvent[]>("GET", "/api/users/events");
}

export const auth = new Auth();

/** „Chrome auf Android“ aus dem User-Agent, für die Geräteliste */
export const deviceName = (ua: string): string => {
  const browser = /Edg/.test(ua) ? "Edge" : /OPR/.test(ua) ? "Opera" : /Firefox|FxiOS/.test(ua) ? "Firefox" : /Chrom|CriOS/.test(ua) ? "Chrome" : /Safari/.test(ua) ? "Safari" : "Browser";
  const os = /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) ? "iPad" : /Android/.test(ua) ? "Android" : /Mac OS/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows" : /Linux/.test(ua) ? "Linux" : "";
  return os ? `${browser} auf ${os}` : browser;
};
