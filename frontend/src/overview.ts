// Pure helpers for the 22C dashboard reads: real counts and registered
// collection state, never simulated progress. Labels follow F22C-001 (one per
// evaluation state) and F22C-002 (public error categories only).
import type { EvaluationCounts, LocationGroupCatalog, Overview, SourceErrorCategory, SourceStatus } from "./types";

export type EvaluationState = keyof EvaluationCounts;

const EVALUATION_ORDER: EvaluationState[] = ["completed", "pending", "stale", "failed", "archived", "not_evaluated"];

export const EVALUATION_STATE_LABELS: Record<EvaluationState, string> = {
  completed: "Avaliadas",
  // A match is born pending, so this includes the first evaluation.
  pending: "Aguardando avaliação",
  stale: "Aguardando nova avaliação",
  failed: "Falharam",
  archived: "Arquivadas",
  not_evaluated: "Sem avaliação",
};

export function evaluationLines(counts: EvaluationCounts): Array<{ state: EvaluationState; label: string; count: number }> {
  return EVALUATION_ORDER.filter((state) => counts[state] > 0).map((state) => ({
    state,
    label: EVALUATION_STATE_LABELS[state],
    count: counts[state],
  }));
}

export const ERROR_CATEGORY_LABELS: Record<SourceErrorCategory, string> = {
  network: "Falha de rede ou tempo esgotado",
  http_status: "Resposta de erro da fonte",
  access_rejected: "Acesso recusado pela política de coleta",
  invalid_response: "Resposta inválida ou fora dos limites",
  configuration: "Configuração da fonte inválida",
  internal: "Falha interna da coleta",
  unknown: "Erro não classificado",
};

/** Most recent successful remote collection across the registered sources. */
export function latestSuccess(sources: readonly SourceStatus[]): string | null {
  let latest: string | null = null;
  for (const source of sources) {
    const value = source.last_remote_success_at;
    if (value && (latest === null || new Date(value).getTime() > new Date(latest).getTime())) latest = value;
  }
  return latest;
}

export function failingSources(sources: readonly SourceStatus[]): number {
  return sources.filter((source) => source.consecutive_failures > 0).length;
}

export type CountedView = "opportunities" | "recommended" | "saved" | "interested" | "applications";

/** The real count for a list, or null while unknown (never a presumed zero). */
export function navCount(view: string, overview: Overview | null): number | null {
  if (!overview) return null;
  const counts = overview.opportunities;
  switch (view) {
    case "opportunities":
      return counts.total;
    case "recommended":
      return counts.recommended;
    case "saved":
      return counts.saved;
    case "interested":
      return counts.interested;
    case "applications":
      return counts.applied;
    default:
      return null;
  }
}

export function newSinceText(overview: Overview, knownPreviousVisit: boolean): string | null {
  const count = overview.opportunities.new_since;
  if (!knownPreviousVisit || count === null || count === undefined) return null;
  if (count === 0) return "Nenhuma vaga nova desde sua última visita";
  return count === 1 ? "1 vaga nova desde sua última visita" : `${count} vagas novas desde sua última visita`;
}

/** Policy groups by label; stored ids the policy no longer has stay selected. */
export function locationGroupOptions(
  catalog: LocationGroupCatalog,
  selected: readonly string[],
): { options: Array<{ value: string; label: string }>; outside: string[] } {
  const known = new Set(catalog.items.map((item) => item.id));
  return {
    options: catalog.items.map((item) => ({ value: item.id, label: item.label })),
    outside: selected.filter((id) => !known.has(id)),
  };
}
