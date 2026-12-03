import { describe, expect, it } from "vitest";
import {
  COUNTRY_CODES,
  SPOKEN_LANGUAGES,
  countryOptions,
  jobLanguageOptions,
  monthOptions,
  spokenLanguageOptions,
  targetPriorityOptions,
} from "./options";

describe("country options", () => {
  it("lists ISO 3166-1 alpha-2 codes once each", () => {
    expect(COUNTRY_CODES).toHaveLength(249);
    expect(new Set(COUNTRY_CODES).size).toBe(249);
    expect(COUNTRY_CODES.every((code) => /^[A-Z]{2}$/.test(code))).toBe(true);
  });

  it("shows names, Brazil first, and keeps a stored code outside the list", () => {
    expect(countryOptions("")[0]).toEqual({ value: "BR", label: "Brasil" });
    const options = countryOptions("XK");
    expect(options[0]).toEqual({ value: "XK", label: "XK" });
    expect(options.find((option) => option.value === "PT")?.label).toBe("Portugal");
    expect(options.some((option) => option.value === "XK")).toBe(true);
    expect(countryOptions("").filter((option) => option.value === "BR")).toHaveLength(1);
  });
});

describe("language options", () => {
  it("stores Portuguese names the matching projection understands", () => {
    expect(SPOKEN_LANGUAGES).toContain("Inglês");
    expect(SPOKEN_LANGUAGES).toContain("Português");
  });

  it("keeps a stored spoken language outside the list", () => {
    expect(spokenLanguageOptions("Ingles")[0]).toEqual({ value: "Ingles", label: "Ingles" });
    expect(spokenLanguageOptions("Inglês").filter((option) => option.value === "Inglês")).toHaveLength(1);
  });

  it("names job language codes and keeps stored codes outside the list", () => {
    const options = jobLanguageOptions(["pt-BR", "xx-FICT"]);
    expect(options.find((option) => option.value === "pt-BR")?.label).toMatch(/português/i);
    expect(options.find((option) => option.value === "en")?.label).toMatch(/inglês/i);
    expect(options.some((option) => option.value === "xx-FICT")).toBe(true);
  });
});

describe("other options", () => {
  it("names the months in Portuguese with their numbers as values", () => {
    const months = monthOptions();
    expect(months).toHaveLength(12);
    expect(months[0]).toEqual({ value: "1", label: "janeiro" });
  });

  it("offers Principal and Também considero, keeping another stored priority", () => {
    expect(targetPriorityOptions("high").map((option) => option.label)).toEqual(["Principal", "Também considero"]);
    expect(targetPriorityOptions("very_high").map((option) => option.value)).toEqual(["very_high", "high", "medium"]);
  });
});
