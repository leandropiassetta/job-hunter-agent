import { describe, expect, it } from "vitest";
import { comboboxKey } from "./combobox";

describe("comboboxKey", () => {
  it("opens on ArrowDown and moves through the options, wrapping", () => {
    expect(comboboxKey({ open: false, active: -1 }, "ArrowDown", 3)).toEqual({ open: true, active: 0 });
    expect(comboboxKey({ open: true, active: 2 }, "ArrowDown", 3)).toEqual({ open: true, active: 0 });
    expect(comboboxKey({ open: true, active: 0 }, "ArrowUp", 3)).toEqual({ open: true, active: 2 });
  });

  it("selects the active option on Enter and closes", () => {
    expect(comboboxKey({ open: true, active: 1 }, "Enter", 3)).toEqual({ open: false, active: -1, select: 1 });
  });

  it("does not take Enter when nothing is active", () => {
    expect(comboboxKey({ open: true, active: -1 }, "Enter", 3)).toBeNull();
  });

  it("closes on Escape and Tab without selecting", () => {
    expect(comboboxKey({ open: true, active: 1 }, "Escape", 3)).toEqual({ open: false, active: -1 });
    expect(comboboxKey({ open: true, active: 1 }, "Tab", 3)).toEqual({ open: false, active: -1, passThrough: true });
  });

  it("ignores arrows when there are no options", () => {
    expect(comboboxKey({ open: false, active: -1 }, "ArrowDown", 0)).toEqual({ open: true, active: -1 });
  });

  it("leaves other keys to the input", () => {
    expect(comboboxKey({ open: true, active: 1 }, "a", 3)).toBeNull();
  });
});
