import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import type { ApiClient } from "../api";
import type { Notify } from "../App";
import { Field } from "./Field";
import { AVAILABILITIES, DECISIONS, dateText, label, locationText } from "../labels";
import type { Filters, OpportunitySummary } from "../types";
import { OpportunityDetailPane } from "./OpportunityDetail";
import { currentVisit, isNewSince } from "../lastVisit";

interface Props {
  client: ApiClient;
  title: string;
  /** Filters fixed by this list (Recomendadas, Salvas, Tenho interesse, Candidaturas). */
  fixed: FixedFilters;
  emptyHint: string | null;
  selected: string | null;
  onSelect: (id: string | null) => void;
  notify: Notify;
  onError: (error: unknown) => void;
  /** A change that may alter the real counts (decision, evaluation, refresh). */
  onChanged?: () => void;
  /** Shown above the filters, only on the main list. */
  summary?: ReactNode;
}

export type FixedFilters = Partial<Pick<Filters, "decision" | "recommendation" | "applied">>;

function initialFilters(fixed: FixedFilters): Filters {
  return {
    search: "",
    decision: fixed.decision ?? "",
    availability: "",
    recommendation: fixed.recommendation ?? "",
    applied: fixed.applied ?? null,
  };
}

function recommendationClass(value: OpportunitySummary["recommendation"]): string {
  if (value === "recommended") return "tag tag-recommended";
  if (value === "review_required") return "tag tag-review";
  return "tag";
}

export function Opportunities({
  client,
  title,
  fixed,
  emptyHint,
  selected,
  onSelect,
  notify,
  onError,
  onChanged,
  summary,
}: Props) {
  const [filters, setFilters] = useState<Filters>(() => initialFilters(fixed));
  const [applied, setApplied] = useState<Filters>(() => initialFilters(fixed));
  const [items, setItems] = useState<OpportunitySummary[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [revision, setRevision] = useState(0);
  const request = useRef(0);

  const load = useCallback(
    async (append: boolean, from: string | null) => {
      const current = ++request.current;
      setLoading(true);
      setError(null);
      try {
        const page = await client.opportunities(applied, from);
        if (current !== request.current) return;
        setItems((previous) => (append ? [...previous, ...page.items] : page.items));
        setCursor(page.next_cursor);
        // The first successful load of the page records this visit, once.
        currentVisit().loaded();
      } catch (loadError) {
        if (current !== request.current) return;
        setError(loadError instanceof Error ? loadError.message : "Falha ao carregar.");
        onError(loadError);
      } finally {
        if (current === request.current) setLoading(false);
      }
    },
    [client, applied, onError],
  );

  useEffect(() => {
    void load(false, null);
  }, [load, revision]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    setApplied(filters);
  };

  const previousVisit = currentVisit().previous();
  const evaluated = items.filter((item) => item.evaluation_id).length;
  const appliedCount = items.filter((item) => item.applied).length;

  return (
    <div className="opportunities">
      <header className="page-header">
        <div>
          <h1 id="list-title">{title}</h1>
          <p>Ordenadas pela aderência ao seu perfil e pela atualização mais recente.</p>
        </div>
        <button
          type="button"
          className="button button-secondary"
          onClick={() => {
            setRevision((value) => value + 1);
            onChanged?.();
          }}
        >
          Atualizar lista
        </button>
      </header>

      {summary}

      <form className="toolbar" role="search" onSubmit={submit} aria-label="Filtrar oportunidades">
        <label className="field search-field">
          <span>Buscar</span>
          <input
            type="search"
            placeholder="Cargo, empresa ou descrição"
            maxLength={200}
            value={filters.search}
            onChange={(event) => setFilters({ ...filters, search: event.target.value })}
          />
        </label>
        {fixed.decision === undefined ? (
          <Field label="Minha decisão">
            <select
              value={filters.decision}
              onChange={(event) =>
                setFilters({ ...filters, decision: event.target.value as Filters["decision"] })
              }
            >
              <option value="">Todas</option>
              {DECISIONS.map((value) => (
                <option key={value} value={value}>
                  {label(value)}
                </option>
              ))}
            </select>
          </Field>
        ) : (
          <span aria-hidden="true" />
        )}
        <Field label="Disponibilidade">
          <select
            value={filters.availability}
            onChange={(event) =>
              setFilters({
                ...filters,
                availability: event.target.value as Filters["availability"],
              })
            }
          >
            <option value="">Todas</option>
            {AVAILABILITIES.map((value) => (
              <option key={value} value={value}>
                {label(value)}
              </option>
            ))}
          </select>
        </Field>
        <button type="submit" className="button button-primary">
          Aplicar filtros
        </button>
      </form>

      <section className="summary-band" aria-label="Resumo das vagas carregadas">
        <span>
          Nesta lista: <strong>{items.length}</strong> {items.length === 1 ? "vaga" : "vagas"}
        </span>
        <span>
          <strong>{evaluated}</strong> {evaluated === 1 ? "avaliada" : "avaliadas"}
        </span>
        <span>
          <strong>{appliedCount}</strong> com candidatura registrada
        </span>
      </section>

      <div className="workspace">
        <section className="opportunity-list" aria-labelledby="list-title">
          <div className="rows" aria-busy={loading} aria-live="polite">
            {error && (
              <div className="empty-list" role="alert">
                <p className="empty-title">Não foi possível carregar as vagas</p>
                <p>{error}</p>
                <button
                  type="button"
                  className="button button-secondary"
                  onClick={() => setRevision((value) => value + 1)}
                >
                  Tentar novamente
                </button>
              </div>
            )}
            {!error &&
              loading &&
              items.length === 0 &&
              [0, 1, 2].map((index) => (
                <div className="skeleton-row" key={index} aria-hidden="true">
                  <div className="skeleton" style={{ width: "60%" }} />
                  <div className="skeleton" style={{ width: "40%" }} />
                  <div className="skeleton" style={{ width: "80%" }} />
                </div>
              ))}
            {!error && loading && items.length === 0 && (
              <p className="muted">Carregando vagas…</p>
            )}
            {!error && !loading && items.length === 0 && (
              <div className="empty-list">
                <p className="empty-title">Nenhuma vaga encontrada</p>
                <p>{emptyHint ?? "Ajuste os filtros ou importe uma vaga."}</p>
              </div>
            )}
            {items.map((item) => (
              <button
                key={item.opportunity_id}
                type="button"
                className="opportunity-row"
                aria-current={selected === item.opportunity_id ? "true" : undefined}
                onClick={() => onSelect(item.opportunity_id)}
              >
                <div>
                  <div className="row-title">{item.title}</div>
                  <div className="row-company">{item.company}</div>
                  <div className="row-meta">
                    <span>{locationText(item)}</span>
                    {item.work_mode !== "unknown" && <span>{label(item.work_mode)}</span>}
                    {item.seniority !== "unknown" && <span>{label(item.seniority)}</span>}
                  </div>
                  <div className="row-dates">
                    {item.source_published_at && (
                      <span>Publicada em {dateText(item.source_published_at)}</span>
                    )}
                    <span>Descoberta em {dateText(item.first_discovered_at)}</span>
                  </div>
                  <div className="row-tags">
                    {isNewSince(item.first_discovered_at, previousVisit) && (
                      <span className="tag tag-new">Nova desde sua última visita</span>
                    )}
                    {item.recommendation && item.recommendation !== "unassessed" && (
                      <span className={recommendationClass(item.recommendation)}>
                        {label(item.recommendation)}
                      </span>
                    )}
                    {item.decision !== "new" && <span className="tag">{label(item.decision)}</span>}
                    {item.applied && <span className="tag tag-applied">Candidatura registrada</span>}
                    {item.human_review_required && (
                      <span className="tag tag-review">Pede revisão humana</span>
                    )}
                    {(item.availability === "closed" || item.availability === "possibly_closed") && (
                      <span className="tag tag-closed">{label(item.availability)}</span>
                    )}
                  </div>
                </div>
                <div className="score">
                  <strong>{item.overall_score === null ? "–" : Math.round(item.overall_score)}</strong>
                  <span>{item.overall_score === null ? "não avaliada" : "aderência"}</span>
                </div>
              </button>
            ))}
          </div>
          {cursor && (
            <button
              type="button"
              className="button load-more"
              disabled={loading}
              onClick={() => void load(true, cursor)}
            >
              {loading ? "Carregando…" : "Carregar mais vagas"}
            </button>
          )}
        </section>

        <aside className="detail-pane" aria-label="Detalhes da vaga">
          {selected ? (
            <OpportunityDetailPane
              key={selected}
              client={client}
              opportunityId={selected}
              notify={notify}
              onError={onError}
              onChanged={() => {
                setRevision((value) => value + 1);
                onChanged?.();
              }}
              onClose={() => onSelect(null)}
            />
          ) : (
            <div className="empty-detail">
              <p className="empty-title">Selecione uma vaga</p>
              <p>A análise, os pontos de atenção e o histórico aparecem aqui.</p>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
