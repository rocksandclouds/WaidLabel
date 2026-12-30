import { expect, it } from "vitest";
import { positionOf, toPosition } from "./map";

it("prüft und rundet Positionen", () => {
  expect(toPosition(48.12345678, 9.5)).toEqual({ lat: 48.123457, lon: 9.5 });
  for (const [lat, lon] of [[NaN, 9], [91, 9], [48, 181], [0, 0]]) expect(toPosition(lat, lon)).toBeNull();
  expect(positionOf({ lat: null, lon: null })).toBeNull();
});
