import { ERROR_CATEGORY_LABELS, evaluationLines, failingSources, latestSuccess, newSinceText } from "../overview";
import type { Overview, SourceStatus } from "../types";

interface Props {
  /** null while loading or after a failure: never a presumed zero. */
  overview: Overview | null;
  overviewFailed: boolean;
  sources: readonly SourceStatus[] | null;
  sourcesFailed: boolean;
  knownPreviousVisit: boolean;
}

function moment(value: string | null | undefined): string {
  if (!value) return "nenhuma registrada";
  return new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(new Date(value));
}

/**
 * Real counts and the registered collection state (22C). Sources are the ones
 * with a registered collection in this environment, not a list of enabled
 * sources; dates only, no progress or estimate.
 */
export function OverviewPanel({ overview, overviewFailed, sources, sourcesFailed, knownPreviousVisit }: Props) {
  const lines = overview ? evaluationLines(overview.evaluations) : [];
  const fresh = overview ? newSinceText(overview, knownPreviousVisit) : null;
  const failing = sources ? failingSources(sources) : 0;

  return (
    <section className="overview-panel" aria-labelledby="overview-title">
      <h2 id="overview-title" className="visually-hidden">
        Resumo das vagas e das coletas
      </h2>
      <div className="overview-block">
        {overview === null && !overviewFailed && <p className="muted">Carregando o resumo…</p>}
        {overview === null && overviewFailed && <p className="muted">Não foi possível carregar o resumo das vagas.</p>}
        {fresh && <p className="overview-new">{fresh}</p>}
        {overview && (
          <>
            <h3>Avaliações</h3>
            {lines.length === 0 ? (
              <p className="muted">Nenhuma vaga para avaliar.</p>
            ) : (
              <ul className="overview-counts">
                {lines.map((line) => (
                  <li key={line.state}>
                    <strong>{line.count}</strong> {line.label}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
      <div className="overview-block">
        <h3>Coletas registradas por fonte</h3>
        {sources === null && !sourcesFailed && <p className="muted">Carregando as coletas…</p>}
        {sources === null && sourcesFailed && <p className="muted">Não foi possível carregar as coletas.</p>}
        {sources && sources.length === 0 && <p className="muted">Nenhuma coleta registrada neste ambiente.</p>}
        {sources && sources.length > 0 && (
          <>
            <p>Última coleta bem-sucedida: {moment(latestSuccess(sources))}</p>
            {failing > 0 && (
              <p className="overview-warning">
                {failing === 1 ? "1 fonte com falha na última tentativa" : `${failing} fontes com falha na última tentativa`}
              </p>
            )}
            <details className="tech-details">
              <summary>Detalhes técnicos das coletas</summary>
              <ul className="source-states">
                {sources.map((source) => (
                  <li key={source.source_id}>
                    <p className="source-id">{source.source_id}</p>
                    <dl>
                      <dt>Última tentativa</dt>
                      <dd>{moment(source.last_attempt_at)}</dd>
                      <dt>Última coleta bem-sucedida</dt>
                      <dd>{moment(source.last_remote_success_at)}</dd>
                      <dt>Última mudança nos dados</dt>
                      <dd>{moment(source.last_data_change_at)}</dd>
                      <dt>Próxima coleta permitida a partir de</dt>
                      <dd>{moment(source.next_allowed_at)}</dd>
                      <dt>Falhas consecutivas</dt>
                      <dd>{source.consecutive_failures}</dd>
                      {source.last_error_category && (
                        <>
                          <dt>Último erro</dt>
                          <dd>{ERROR_CATEGORY_LABELS[source.last_error_category]}</dd>
                        </>
                      )}
                    </dl>
                  </li>
                ))}
              </ul>
            </details>
          </>
        )}
      </div>
    </section>
  );
}
