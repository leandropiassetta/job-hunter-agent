// Brazilian states and municipalities from the static IBGE catalog
// (src/catalogs/br-localities.json, built by scripts/build-br-localities.mjs).
// The catalog is loaded on demand and never fetched from IBGE at runtime.
// Forms keep storing the state abbreviation and the city name; the IBGE ids
// stay internal. These municipalities are not matching location groups.

export interface LocalityCatalog {
  source: {
    publisher: string;
    api: string;
    url: string;
    retrieved_at: string;
    raw_sha256: string;
    rows: number;
  };
  states: { id: number; sigla: string; nome: string }[];
  municipalities: Record<string, [number, string][]>;
}

export interface Municipality {
  id: number;
  name: string;
  key: string;
}

let pending: Promise<LocalityCatalog> | null = null;

/** Loads the catalog chunk once per page; it is served by the API itself. */
export function loadCatalog(): Promise<LocalityCatalog> {
  pending ??= import("./catalogs/br-localities.json").then(
    // Versioned, generated and validated by the build script; tuples are not inferred from JSON.
    (module) => module.default as unknown as LocalityCatalog,
  );
  return pending;
}

/** Comparison key: no accents, lower case, single spaces. */
export function searchKey(value: string): string {
  return value
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

export function stateBySigla(catalog: LocalityCatalog, sigla: string) {
  const wanted = sigla.trim().toUpperCase();
  return catalog.states.find((state) => state.sigla === wanted) ?? null;
}

export function municipalitiesOf(catalog: LocalityCatalog, sigla: string): Municipality[] {
  const state = stateBySigla(catalog, sigla);
  if (!state) return [];
  return (catalog.municipalities[String(state.id)] ?? []).map(([id, name]) => ({
    id,
    name,
    key: searchKey(name),
  }));
}

/** Names that start with the query come first, then names that contain it. */
export function searchMunicipalities(list: Municipality[], query: string, limit = 50): Municipality[] {
  const key = searchKey(query);
  if (!key) return list.slice(0, limit);
  const starts = list.filter((item) => item.key.startsWith(key));
  const contains = list.filter((item) => !item.key.startsWith(key) && item.key.includes(key));
  return [...starts, ...contains].slice(0, limit);
}
