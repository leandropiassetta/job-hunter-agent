// Builds the static catalog of Brazilian states and municipalities used by the
// location selectors from a SAVED response of the IBGE Localidades API. It
// never touches the network: obtaining the response is a separate, manual and
// controlled step (docs/work/2026-12-03-ux-22b-onboarding-explanations.md).
//
//   curl -sS --max-time 60 --max-filesize 20000000 -o municipios.json \
//     'https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado'
//   node scripts/build-br-localities.mjs municipios.json 2026-12-03
//
// Same file and date give the same catalog byte for byte. The catalog keys
// states and municipalities by their official IBGE ids; the profile and job
// forms still store the state abbreviation and the city name, as the API
// contract defines. These municipalities are not the location groups of the
// matching policy.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";

export const SOURCE_URL = "https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado";
const OUTPUT = new URL("../src/catalogs/br-localities.json", import.meta.url);

function field(row, name, type) {
  const value = row?.[name];
  if (typeof value !== type || (type === "string" && !value.trim())) {
    throw new Error(`invalid row: ${JSON.stringify(row)?.slice(0, 120)}`);
  }
  return value;
}

export function buildCatalog(rows, { retrievedAt, rawSha256, minimumStates = 27, minimumMunicipalities = 5500 }) {
  if (!Array.isArray(rows)) throw new Error("the IBGE response is not a list");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(retrievedAt)) throw new Error("retrieval date must be YYYY-MM-DD");
  const states = new Map();
  const municipalities = new Map();
  const seen = new Set();
  for (const row of rows) {
    const id = field(row, "municipio-id", "number");
    const name = field(row, "municipio-nome", "string").trim();
    const stateId = field(row, "UF-id", "number");
    const sigla = field(row, "UF-sigla", "string").trim();
    const stateName = field(row, "UF-nome", "string").trim();
    // IBGE municipality codes start with the code of their state.
    if (Math.floor(id / 100000) !== stateId) throw new Error(`municipality ${id} is outside state ${stateId}`);
    if (seen.has(id)) throw new Error(`repeated municipality ${id}`);
    seen.add(id);
    const known = states.get(stateId);
    if (known && (known.sigla !== sigla || known.nome !== stateName)) {
      throw new Error(`state ${stateId} has divergent names`);
    }
    states.set(stateId, { id: stateId, sigla, nome: stateName });
    municipalities.set(stateId, [...(municipalities.get(stateId) ?? []), [id, name]]);
  }
  if (states.size < minimumStates) throw new Error(`only ${states.size} states in the response`);
  if (seen.size < minimumMunicipalities) throw new Error(`only ${seen.size} municipalities in the response`);
  const byName = (a, b) => a[1].localeCompare(b[1], "pt-BR") || a[0] - b[0];
  const orderedStates = [...states.values()].sort((a, b) => a.sigla.localeCompare(b.sigla));
  return {
    source: {
      publisher: "IBGE - Instituto Brasileiro de Geografia e Estatistica",
      api: "API de Localidades (servicodados.ibge.gov.br)",
      url: SOURCE_URL,
      retrieved_at: retrievedAt,
      raw_sha256: rawSha256,
      rows: rows.length,
    },
    states: orderedStates,
    municipalities: Object.fromEntries(
      orderedStates.map((state) => [String(state.id), municipalities.get(state.id).sort(byName)]),
    ),
  };
}

function main() {
  const [rawPath, retrievedAt] = process.argv.slice(2);
  if (!rawPath || !retrievedAt) throw new Error("usage: build-br-localities.mjs <municipios.json> <YYYY-MM-DD>");
  const raw = readFileSync(rawPath);
  const rawSha256 = createHash("sha256").update(raw).digest("hex");
  const catalog = buildCatalog(JSON.parse(raw.toString("utf8")), { retrievedAt, rawSha256 });
  writeFileSync(OUTPUT, `${JSON.stringify(catalog)}\n`);
  const total = Object.values(catalog.municipalities).reduce((sum, list) => sum + list.length, 0);
  console.log(`states=${catalog.states.length} municipalities=${total} raw_sha256=${rawSha256}`);
}

if (import.meta.url === `file://${process.argv[1]}`) main();
