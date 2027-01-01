import { expect, test } from "vitest";
import { fromB64, toB64 } from "./webauthn";

test("base64url hin und zurück, ohne Füllzeichen", () => {
  for (const bytes of [[], [255], [251, 255], [1, 2, 3], [0, 250, 255, 190]]) {
    const s = toB64(new Uint8Array(bytes).buffer);
    expect(s).toMatch(/^[\w-]*$/);
    expect([...new Uint8Array(fromB64(s))]).toEqual(bytes);
  }
});
