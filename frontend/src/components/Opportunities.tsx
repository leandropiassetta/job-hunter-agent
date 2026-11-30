import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import type { ApiClient } from "../api";
import type { Notify } from "../App";
import { Field } from "./Field";
import { AVAILABILITIES, DECISIONS, dateText, label, locationText } from "../labels";
import type { Filters, OpportunitySummary } from "../types";
import { OpportunityDetailPane } from "./OpportunityDetail";

interface Props {
  client: ApiClient;
  selected: string | null;
  onSelect: (id: string | null) => void;
  notify: Notify;
  onError: (error: unknown) => void;
}

const NO_FILTERS: Filters = { search: "", decision: "", availability: "" };

export function Opportunities({ client, selected, onSelect, notify, onError }: Props) {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [applied, setApplied] = useState<Filters>(NO_FILTERS);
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

  const evaluated = items.filter((item) => item.evaluation_id).length;
  const appliedCount = items.filter((item) => item.applied).length;

  return (
    <div className="opportunities">
      <form className="toolbar" role="search" onSubmit={submit} aria-label="Filtrar oportunidades">
        <label className="field search-field">
<span>Buscar</span>
          <input
            type="search"
            placeholder="Cargo, empresa ou descricao"
            maxLength={200}
            value={filters.search}
            onChange={(event) => setFilters({ ...filters, search: event.target.value })}
          />
        </label>
        <Field label="Decisao">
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
          Filtrar
        </button>
      </form>

      <section className="summary-band" aria-label="Resumo da lista">
        <div>
          <strong>{items.length}</strong>
          <span>exibidas</span>
        </div>
        <div>
          <strong>{evaluated}</strong>
          <span>avaliadas</span>
        </div>
        <div>
          <strong>{appliedCount}</strong>
          <span>com candidatura</span>
        </div>
      </section>

      <div className="workspace">
        <section className="opportunity-list" aria-labelledby="list-title">
          <div className="section-heading">
            <div>
              <h1 id="list-title">Oportunidades</h1>
              <p>Ordenadas por aderencia e atualizacao</p>
            </div>
            <button
              type="button"
              className="button button-quiet"
              onClick={() => setRevision((value) => value + 1)}
            >
              Atualizar
            </button>
          </div>
          <div className="rows" aria-busy={loading} aria-live="polite">
            {error && (
              <div className="empty-list" role="alert">
                <p className="empty-title">Nao foi possivel carregar</p>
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
            {!error && loading && items.length === 0 && <p className="muted">Carregando...</p>}
            {!error && !loading && items.length === 0 && (
              <div className="empty-list">
                <p className="empty-title">Nenhuma oportunidade encontrada</p>
                <p>Importe uma vaga ou ajuste os filtros.</p>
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
                    <span>{label(item.work_mode)}</span>
                    <span>{label(item.seniority)}</span>
                    <span>
                      {item.source_published_at
                        ? `Publicada em ${dateText(item.source_published_at)}`
                        : `Encontrada em ${dateText(item.first_discovered_at)}`}
                    </span>
                  </div>
                  <div className="row-tags">
                    <span className="tag">{label(item.decision)}</span>
                    {item.applied && <span className="tag tag-applied">Candidatura registrada</span>}
                    {item.recommendation && (
                      <span className="tag">{label(item.recommendation)}</span>
                    )}
                    {item.human_review_required && (
                      <span className="tag tag-review">Revisao humana</span>
                    )}
                  </div>
                </div>
                <div className="score">
                  <strong>{item.overall_score === null ? "--" : Math.round(item.overall_score)}</strong>
                  <span>{item.overall_score === null ? "nao avaliada" : "aderencia"}</span>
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
              {loading ? "Carregando..." : "Carregar mais"}
            </button>
          )}
        </section>

        <aside className="detail-pane" aria-label="Detalhes da oportunidade">
          {selected ? (
            <OpportunityDetailPane
              key={selected}
              client={client}
              opportunityId={selected}
              notify={notify}
              onError={onError}
              onChanged={() => setRevision((value) => value + 1)}
              onClose={() => onSelect(null)}
            />
          ) : (
            <div className="empty-detail">
              <p className="empty-title">Selecione uma oportunidade</p>
              <p>A analise, as lacunas e o historico aparecem aqui.</p>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
