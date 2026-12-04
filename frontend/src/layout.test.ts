/// <reference types="vite/client" />
import { describe, expect, it } from "vitest";
import css from "./styles.css?raw";

// F22A-004: with the sidebar beside the content (above 960 px) the form panel
// can be narrower than the row editor's minimum. Its columns must follow the
// width of the container it is in, not only the viewport.
describe("responsive form rows", () => {
  it("measures the form panels as size containers", () => {
    expect(css).toMatch(/fieldset\s*\{[^}]*container-type:\s*inline-size/);
  });

  it("collapses the row editor by the width of its container", () => {
    const rules = [...css.matchAll(/@container\s*\(max-width:\s*(\d+)px\)\s*\{([\s\S]*?)\n\}/g)];
    const collapsing = rules.filter(([, , body]) => /\.row-editor[^{]*\{[^}]*grid-template-columns/.test(body ?? ""));
    expect(collapsing.length).toBeGreaterThanOrEqual(2);
    // The widest collapse must cover the row's minimum content width:
    // 160 + 150 + 90 + checkbox + button + gaps is above 640 px.
    expect(Math.max(...collapsing.map(([, width]) => Number(width)))).toBeGreaterThanOrEqual(720);
  });
});

// Below 960 px the menu becomes a horizontal strip that scrolls by itself.
// A plain 1fr column would grow to the strip's full width (about 830 px) and
// make the whole page scroll sideways.
describe("single column shell", () => {
  it("lets the column shrink below the menu width so the menu scrolls instead", () => {
    const narrow = css.match(/@media\s*\(max-width:\s*960px\)\s*\{([\s\S]*?)\n\}/)?.[1] ?? "";
    expect(narrow).toMatch(/\.shell\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/);
    expect(narrow).toMatch(/\.sidebar\s*\{[^}]*min-width:\s*0/);
  });
});

// 22C: the count's visually hidden text is absolutely positioned. Without a
// positioned ancestor inside the scrolling strip it escapes the strip's
// clipping and widens the page on narrow screens.
describe("menu counts", () => {
  it("keep their hidden text inside the scrolling menu strip", () => {
    expect(css).toMatch(/\.nav-count\s*\{[^}]*position:\s*relative/);
  });
});
