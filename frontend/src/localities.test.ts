import { describe, expect, it } from "vitest";
import { type LocalityCatalog, municipalitiesOf, searchKey, searchMunicipalities, stateBySigla } from "./localities";

const CATALOG: LocalityCatalog = {
  source: { publisher: "IBGE", api: "fictitious", url: "https://example.invalid", retrieved_at: "2026-12-03", raw_sha256: "0", rows: 4 },
  states: [
    { id: 42, sigla: "SC", nome: "Santa Catarina" },
    { id: 35, sigla: "SP", nome: "São Paulo" },
  ],
  municipalities: {
    "42": [
      [4200001, "Água Exemplo"],
      [4200002, "Nova Água"],
      [4200003, "São Exemplo do Sul"],
    ],
    "35": [[3500001, "Cidade Exemplo"]],
  },
};

describe("searchKey", () => {
  it("ignores accents, case and extra spaces", () => {
    expect(searchKey("  São   JOSÉ ")).toBe("sao jose");
  });
});

describe("localities", () => {
  it("finds a state by its abbreviation in any case", () => {
    expect(stateBySigla(CATALOG, "sc")?.id).toBe(42);
    expect(stateBySigla(CATALOG, "XX")).toBeNull();
  });

  it("lists only the municipalities of the selected state", () => {
    expect(municipalitiesOf(CATALOG, "SP").map((item) => item.name)).toEqual(["Cidade Exemplo"]);
    expect(municipalitiesOf(CATALOG, "")).toEqual([]);
  });

  it("matches with or without accents, prefixes first", () => {
    const list = municipalitiesOf(CATALOG, "SC");
    expect(searchMunicipalities(list, "agua").map((item) => item.name)).toEqual(["Água Exemplo", "Nova Água"]);
    expect(searchMunicipalities(list, "SÃO").map((item) => item.id)).toEqual([4200003]);
  });

  it("returns the first entries for an empty query and respects the limit", () => {
    const list = municipalitiesOf(CATALOG, "SC");
    expect(searchMunicipalities(list, "", 2)).toHaveLength(2);
    expect(searchMunicipalities(list, "exemplo", 1).map((item) => item.name)).toEqual(["Água Exemplo"]);
  });
});

describe("versioned IBGE catalog", () => {
  it("has every state, official ids consistent with their state and its source", async () => {
    const { loadCatalog } = await import("./localities");
    const catalog = await loadCatalog();
    expect(catalog.source.url).toBe("https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado");
    expect(catalog.source.retrieved_at).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    expect(catalog.source.raw_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(catalog.states).toHaveLength(27);
    let total = 0;
    for (const state of catalog.states) {
      const list = catalog.municipalities[String(state.id)] ?? [];
      expect(list.length).toBeGreaterThan(0);
      for (const [id, name] of list) {
        expect(Math.floor(id / 100000)).toBe(state.id);
        expect(name.trim()).toBe(name);
      }
      total += list.length;
    }
    expect(total).toBe(catalog.source.rows);
    expect(stateBySigla(catalog, "SC")?.nome).toBe("Santa Catarina");
  });
});
