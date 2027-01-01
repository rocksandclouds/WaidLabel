/** Passkeys: Umwandlung zwischen den JSON-Daten des Servers und der Browser-Schnittstelle */

interface Descriptor {
  id: string;
  type: "public-key";
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type ServerOptions = any;

export const fromB64 = (s: string): ArrayBuffer => {
  const bin = atob(s.replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(bin, (c) => c.charCodeAt(0)).buffer;
};
export const toB64 = (buf: ArrayBuffer): string =>
  btoa(Array.from(new Uint8Array(buf), (b) => String.fromCharCode(b)).join(""))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");

const ids = (list?: Descriptor[]) => (list ?? []).map((d) => ({ ...d, id: fromB64(d.id) }));

const run = async <T>(ask: () => Promise<Credential | null>, map: (c: PublicKeyCredential) => T): Promise<T> => {
  try {
    const c = await ask();
    if (!c) throw new Error("Abgebrochen");
    return map(c as PublicKeyCredential);
  } catch (e) {
    if (e instanceof DOMException) {
      if (e.name === "InvalidStateError") throw new Error("Auf diesem Gerät gibt es schon einen Passkey für dieses Konto", { cause: e });
      if (e.name === "NotAllowedError") throw new Error("Passkey abgebrochen oder nicht gefunden", { cause: e });
      if (e.name === "SecurityError") throw new Error("Passkeys gehen unter dieser Adresse nicht", { cause: e });
    }
    throw e;
  }
};

export const passkeysSupported = () => window.isSecureContext && "PublicKeyCredential" in window;

export const createPasskey = (o: ServerOptions) =>
  run(
    () =>
      navigator.credentials.create({
        publicKey: {
          ...o,
          challenge: fromB64(o.challenge),
          user: { ...o.user, id: fromB64(o.user.id) },
          excludeCredentials: ids(o.excludeCredentials),
        },
      }),
    (c) => {
      const r = c.response as AuthenticatorAttestationResponse;
      return {
        id: c.id, rawId: toB64(c.rawId), type: c.type,
        response: { clientDataJSON: toB64(r.clientDataJSON), attestationObject: toB64(r.attestationObject) },
      };
    },
  );

export const usePasskey = (o: ServerOptions) =>
  run(
    () =>
      navigator.credentials.get({
        publicKey: { ...o, challenge: fromB64(o.challenge), allowCredentials: ids(o.allowCredentials) },
      }),
    (c) => {
      const r = c.response as AuthenticatorAssertionResponse;
      return {
        id: c.id, rawId: toB64(c.rawId), type: c.type,
        response: { clientDataJSON: toB64(r.clientDataJSON), authenticatorData: toB64(r.authenticatorData), signature: toB64(r.signature) },
      };
    },
  );
