/// <reference types="vite/client" />
import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";

// 22A: WCAG 2.2 AA contrast of the design tokens in both themes.

function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`missing ${selector}`);
  const body = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries(
    [...body.matchAll(/(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1], (m[2] ?? "").toLowerCase()]),
  );
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const [r, g, b] = channels.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * (r ?? 0) + 0.7152 * (g ?? 0) + 0.0722 * (b ?? 0);
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return ((hi ?? 0) + 0.05) / ((lo ?? 0) + 0.05);
}

const TEXT_PAIRS: Array<[string, string]> = [
  ["--ink", "--canvas"], ["--ink", "--surface"], ["--ink", "--surface-2"],
  ["--muted", "--surface"], ["--muted", "--canvas"], ["--brand", "--surface"],
  ["--brand-strong", "--brand-soft"], ["--on-brand", "--brand"],
  ["--review", "--review-soft"], ["--danger", "--danger-soft"],
  ["--success", "--success-soft"], ["--info", "--info-soft"], ["--danger", "--surface"],
];
const UI_PAIRS: Array<[string, string]> = [
  ["--line-strong", "--surface"], ["--focus", "--surface"], ["--focus", "--canvas"],
];

describe.each([
  ["light", ":root"],
  ["dark", ':root[data-theme="dark"]'],
])("%s theme tokens", (_name, selector) => {
  const base = block(":root");
  const tokens = { ...base, ...block(selector) };
  it.each(TEXT_PAIRS)("text %s on %s reaches 4.5:1", (fg, bg) => {
    expect(contrast(tokens[fg] ?? "", tokens[bg] ?? "")).toBeGreaterThanOrEqual(4.5);
  });
  it.each(UI_PAIRS)("component %s on %s reaches 3:1", (fg, bg) => {
    expect(contrast(tokens[fg] ?? "", tokens[bg] ?? "")).toBeGreaterThanOrEqual(3);
  });
});

describe("dark theme follows the system preference", () => {
  it("repeats the dark tokens for prefers-color-scheme", () => {
    expect(css).toContain("@media (prefers-color-scheme: dark)");
    expect(css).toContain(':root:not([data-theme="light"])');
  });
});
