import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import type { Overview, SourceStatus } from "../types";
import { LocationGroupsField } from "./LocationGroupsField";
import { OverviewPanel } from "./OverviewPanel";

const overview: Overview = {
  generated_at: "2026-12-04T12:00:00Z",
  opportunities: { total: 5, open: 4, recommended: 1, saved: 0, interested: 0, applied: 1, new_since: 2 },
  evaluations: { completed: 2, pending: 1, stale: 0, failed: 0, archived: 0, not_evaluated: 2 },
};

const failing: SourceStatus = {
  source_id: "fonte-ficticia-b",
  last_attempt_at: "2026-12-03T18:25:00Z",
  last_remote_success_at: "2026-12-03T12:00:00Z",
  last_data_change_at: null,
  next_allowed_at: "2026-12-03T19:25:00Z",
  consecutive_failures: 2,
  last_error_category: "network",
};

function text(html: string): string {
  return html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
}

describe("OverviewPanel", () => {
  it("shows real counts, the evaluation states and the registered collections", () => {
    const html = renderToStaticMarkup(
      <OverviewPanel overview={overview} overviewFailed={false} sources={[failing]} sourcesFailed={false} knownPreviousVisit />,
    );
    const content = text(html);
    expect(content).toContain("2 vagas novas desde sua última visita");
    expect(content).toContain("2 Avaliadas");
    expect(content).toContain("1 Aguardando avaliação");
    expect(content).toContain("2 Sem avaliação");
    expect(content).not.toContain("Falharam");
    expect(content).toContain("Coletas registradas por fonte");
    expect(content).toContain("1 fonte com falha na última tentativa");
    expect(content).toContain("Falha de rede ou tempo esgotado");
    expect(content).toContain("Próxima coleta permitida a partir de");
    // Source ids are technical: only inside the technical details.
    expect(html.indexOf("fonte-ficticia-b")).toBeGreaterThan(html.indexOf("Detalhes técnicos das coletas"));
    expect(content).not.toMatch(/monitorada agora|progresso|%/i);
  });

  it("says nothing about new jobs without a known previous visit", () => {
    const html = renderToStaticMarkup(
      <OverviewPanel overview={overview} overviewFailed={false} sources={[]} sourcesFailed={false} knownPreviousVisit={false} />,
    );
    expect(text(html)).not.toContain("desde sua última visita");
    expect(text(html)).toContain("Nenhuma coleta registrada neste ambiente.");
  });

  it("never shows a presumed zero while loading or after a failure", () => {
    const loading = text(
      renderToStaticMarkup(
        <OverviewPanel overview={null} overviewFailed={false} sources={null} sourcesFailed={false} knownPreviousVisit />,
      ),
    );
    const failed = text(
      renderToStaticMarkup(
        <OverviewPanel overview={null} overviewFailed sources={null} sourcesFailed knownPreviousVisit />,
      ),
    );
    expect(loading).toContain("Carregando o resumo");
    expect(loading).not.toMatch(/\b0\b/);
    expect(failed).toContain("Não foi possível carregar o resumo das vagas.");
    expect(failed).toContain("Não foi possível carregar as coletas.");
    expect(failed).not.toMatch(/\b0\b/);
  });
});

describe("LocationGroupsField", () => {
  const catalog = {
    policy_id: "politica-ficticia",
    revision: 1,
    items: [
      { id: "grupo-a", label: "Grupo A Ficticio", country_code: "BR", state_code: "SC" },
      { id: "grupo-b", label: "Grupo B Ficticio", country_code: "BR", state_code: "SP" },
    ],
  };

  it("offers the groups by name and keeps a stored id outside the policy", () => {
    const html = renderToStaticMarkup(
      <LocationGroupsField catalog={catalog} failed={false} selected={["grupo-b", "grupo-antigo"]} onChange={() => undefined} />,
    );
    const content = text(html);
    expect(content).toContain("Grupo A Ficticio");
    expect(content).toContain("Grupo B Ficticio");
    expect(content).toContain("Região fora da política atual");
    expect((html.match(/checked=""/g) ?? []).length).toBe(2);
    expect(html.indexOf("grupo-antigo")).toBeGreaterThan(html.indexOf("Detalhes técnicos"));
    expect(content).not.toContain("grupo-a ");
  });

  it("keeps the current choices when the policy cannot be read", () => {
    const content = text(
      renderToStaticMarkup(<LocationGroupsField catalog={null} failed selected={["grupo-a"]} onChange={() => undefined} />),
    );
    expect(content).toContain("suas escolhas atuais são mantidas");
    expect(content).not.toContain("Região fora da política atual");
  });
});
