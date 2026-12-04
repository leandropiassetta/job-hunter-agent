import { describe, expect, it } from "vitest";
import {
  ERROR_CATEGORY_LABELS,
  EVALUATION_STATE_LABELS,
  evaluationLines,
  failingSources,
  latestSuccess,
  locationGroupOptions,
  navCount,
  newSinceText,
} from "./overview";
import type { EvaluationCounts, Overview, SourceStatus } from "./types";

const evaluations: EvaluationCounts = {
  completed: 4,
  pending: 2,
  stale: 1,
  failed: 0,
  archived: 3,
  not_evaluated: 5,
};

const overview: Overview = {
  generated_at: "2026-12-04T12:00:00Z",
  opportunities: {
    total: 15,
    open: 12,
    recommended: 3,
    saved: 2,
    interested: 1,
    applied: 4,
    new_since: 6,
  },
  evaluations,
};

function source(patch: Partial<SourceStatus>): SourceStatus {
  return {
    source_id: "fonte-ficticia",
    last_attempt_at: null,
    last_remote_success_at: null,
    last_data_change_at: null,
    next_allowed_at: null,
    consecutive_failures: 0,
    last_error_category: null,
    ...patch,
  };
}

// F22C-001: one label per state, the first evaluation included in "pending".
describe("evaluation states", () => {
  it("labels each of the six states on its own", () => {
    expect(EVALUATION_STATE_LABELS).toEqual({
      completed: "Avaliadas",
      pending: "Aguardando avaliação",
      stale: "Aguardando nova avaliação",
      failed: "Falharam",
      archived: "Arquivadas",
      not_evaluated: "Sem avaliação",
    });
  });

  it("lists the states with a count, in a fixed order, and hides zeros", () => {
    expect(evaluationLines(evaluations)).toEqual([
      { state: "completed", label: "Avaliadas", count: 4 },
      { state: "pending", label: "Aguardando avaliação", count: 2 },
      { state: "stale", label: "Aguardando nova avaliação", count: 1 },
      { state: "archived", label: "Arquivadas", count: 3 },
      { state: "not_evaluated", label: "Sem avaliação", count: 5 },
    ]);
  });
});

describe("collection state", () => {
  it("names every public error category in Portuguese", () => {
    expect(Object.keys(ERROR_CATEGORY_LABELS).sort()).toEqual(
      ["access_rejected", "configuration", "http_status", "internal", "invalid_response", "network", "unknown"],
    );
    for (const text of Object.values(ERROR_CATEGORY_LABELS)) expect(text).toMatch(/^[A-ZÁÉÍÓÚ]/);
  });

  it("takes the most recent successful collection, or none", () => {
    expect(latestSuccess([source({}), source({})])).toBeNull();
    expect(
      latestSuccess([
        source({ last_remote_success_at: "2026-12-03T10:00:00Z" }),
        source({ last_remote_success_at: "2026-12-03T18:00:00Z" }),
        source({}),
      ]),
    ).toBe("2026-12-03T18:00:00Z");
  });

  it("counts sources whose last attempt failed", () => {
    expect(failingSources([source({ consecutive_failures: 2 }), source({}), source({ consecutive_failures: 1 })])).toBe(2);
  });
});

describe("counts from the overview", () => {
  it("gives each list its real count and nothing while unknown", () => {
    expect(navCount("opportunities", overview)).toBe(15);
    expect(navCount("recommended", overview)).toBe(3);
    expect(navCount("saved", overview)).toBe(2);
    expect(navCount("interested", overview)).toBe(1);
    expect(navCount("applications", overview)).toBe(4);
    expect(navCount("import", overview)).toBeNull();
    expect(navCount("recommended", null)).toBeNull();
  });

  it("speaks of new jobs only with a known previous visit", () => {
    expect(newSinceText(overview, false)).toBeNull();
    expect(newSinceText({ ...overview, opportunities: { ...overview.opportunities, new_since: null } }, true)).toBeNull();
    expect(newSinceText(overview, true)).toBe("6 vagas novas desde sua última visita");
    expect(newSinceText({ ...overview, opportunities: { ...overview.opportunities, new_since: 1 } }, true)).toBe(
      "1 vaga nova desde sua última visita",
    );
    expect(newSinceText({ ...overview, opportunities: { ...overview.opportunities, new_since: 0 } }, true)).toBe(
      "Nenhuma vaga nova desde sua última visita",
    );
  });
});

describe("location groups by name", () => {
  const catalog = {
    policy_id: "politica-ficticia",
    revision: 1,
    items: [
      { id: "grupo-a", label: "Grupo A Ficticio", country_code: "BR", state_code: "SC" },
      { id: "grupo-b", label: "Grupo B Ficticio", country_code: "BR", state_code: "SP" },
    ],
  };

  it("offers the policy groups by label and keeps stored ids outside the policy", () => {
    expect(locationGroupOptions(catalog, ["grupo-b", "grupo-antigo"])).toEqual({
      options: [
        { value: "grupo-a", label: "Grupo A Ficticio" },
        { value: "grupo-b", label: "Grupo B Ficticio" },
      ],
      outside: ["grupo-antigo"],
    });
  });
});
