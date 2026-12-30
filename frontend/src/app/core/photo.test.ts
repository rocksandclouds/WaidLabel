import { expect, it } from "vitest";
import { fitSize } from "./photo";

it("verkleinert auf die längste Seite, vergrößert nie", () => {
  expect(fitSize(4032, 3024, 1920)).toEqual([1920, 1440]);
  expect(fitSize(3024, 4032, 480)).toEqual([360, 480]);
  expect(fitSize(800, 600, 1920)).toEqual([800, 600]);
});
