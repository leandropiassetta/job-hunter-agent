// Guards of the Brazilian localities catalog generator: the output depends
// only on the saved IBGE response and the stated retrieval date, and a
// malformed or incomplete response fails instead of producing a partial list.
import { describe, expect, it } from "vitest";
import { buildCatalog } from "./build-br-localities.mjs";

const META = {
  retrievedAt: "2026-12-03",
  rawSha256: "0".repeat(64),
  minimumStates: 2,
  minimumMunicipalities: 3,
};

function row(id, name, ufId, sigla, ufName) {
  return { "municipio-id": id, "municipio-nome": name, "UF-id": ufId, "UF-sigla": sigla, "UF-nome": ufName };
}

const ROWS = [
  row(4299999, "Zeta do Sul", 42, "SC", "Santa Catarina"),
  row(4200001, "Água Exemplo", 42, "SC", "Santa Catarina"),
  row(3500001, "Cidade Exemplo", 35, "SP", "São Paulo"),
];

describe("buildCatalog", () => {
  it("keys states and municipalities by their official IBGE ids", () => {
    const catalog = buildCatalog(ROWS, META);
    expect(catalog.states).toEqual([
      { id: 42, sigla: "SC", nome: "Santa Catarina" },
      { id: 35, sigla: "SP", nome: "São Paulo" },
    ]);
    // Sorted by name in Portuguese, accents included.
    expect(catalog.municipalities["42"]).toEqual([
      [4200001, "Água Exemplo"],
      [4299999, "Zeta do Sul"],
    ]);
    expect(catalog.source).toMatchObject({ retrieved_at: "2026-12-03", raw_sha256: META.rawSha256, rows: 3 });
  });

  it("is deterministic for the same response, whatever the row order", () => {
    expect(JSON.stringify(buildCatalog([...ROWS].reverse(), META))).toBe(JSON.stringify(buildCatalog(ROWS, META)));
  });

  it("fails on a row without the expected fields", () => {
    expect(() => buildCatalog([...ROWS, { "municipio-id": 1 }], META)).toThrow(/invalid row/);
  });

  it("fails on a municipality id outside its state", () => {
    expect(() => buildCatalog([...ROWS, row(3500002, "Fora", 42, "SC", "Santa Catarina")], META)).toThrow(/state/);
  });

  it("fails on a repeated municipality id", () => {
    expect(() => buildCatalog([...ROWS, ROWS[0]], META)).toThrow(/repeated/);
  });

  it("fails on an incomplete response", () => {
    expect(() => buildCatalog(ROWS.slice(0, 2), { ...META, minimumStates: 27 })).toThrow(/states/);
    expect(() => buildCatalog(ROWS, { ...META, minimumMunicipalities: 5000 })).toThrow(/municipalities/);
  });
});
