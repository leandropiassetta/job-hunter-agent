import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type ApiClient } from "../api";
import type { Notify } from "../App";
import { DECISIONS, dateText, label, locationText } from "../labels";
import { EvaluationExplanation } from "./EvaluationExplanation";
import { jobLanguageName } from "../options";
import type { Decision, OpportunityDetail } from "../types";

interface Props {
  client: ApiClient;
  opportunityId: string;
  notify: Notify;
  onError: (error: unknown) => void;
  onChanged: () => void;
  onClose: () => void;
}

function localNow(): string {
  const now = new Date(Date.now() - 60_000);
  const offset = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 16);
}

export function OpportunityDetailPane({
  client,
  opportunityId,
  notify,
  onError,
  onChanged,
  onClose,
}: Props) {
  const [detail, setDetail] = useState<OpportunityDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [appliedAt, setAppliedAt] = useState(localNow);
  const [note, setNote] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);

  const reload = useCallback(async () => {
    try {
      setDetail(await client.opportunity(opportunityId));
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Falha ao carregar.");
      onError(loadError);
    }
  }, [client, opportunityId, onError]);

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    if (detail) heading.current?.focus();
  }, [detail?.opportunity.opportunity_id]);

  const run = async (action: () => Promise<unknown>, success: string): Promise<boolean> => {
    setBusy(true);
    try {
      await action();
      notify(success);
      await reload();
      onChanged();
      return true;
    } catch (actionError) {
      if (actionError instanceof ApiError && actionError.status === 409) {
        notify("A vaga mudou em outra aba; os dados foram recarregados.", "error");
        await reload();
      } else {
        onError(actionError);
      }
      return false;
    } finally {
      setBusy(false);
    }
  };

  if (error) {
    return (
      <div className="empty-detail" role="alert">
        <p className="empty-title">Não foi possível carregar a vaga</p>
        <p>{error}</p>
      </div>
    );
  }
  if (!detail) {
    return (
      <div className="empty-detail" aria-busy="true">
        <p className="muted">Carregando análise…</p>
      </div>
    );
  }

  const item = detail.opportunity;
  const evaluated = item.overall_score !== null;
  const setDecision = (decision: Decision) =>
    run(
      () => client.setDecision(item.opportunity_id, decision, item.decision_revision),
      `Decisão registrada: ${label(decision)}.`,
    );
  const recordApplication = (event: FormEvent) => {
    event.preventDefault();
    const when = new Date(appliedAt);
    if (Number.isNaN(when.getTime()) || when.getTime() > Date.now()) {
      notify("Informe uma data e hora que já passaram.", "error");
      return;
    }
    void run(
      () =>
        client.recordApplication(
          item.opportunity_id,
          item.source_posting_id,
          when.toISOString(),
          note.trim() || null,
        ),
      "Candidatura manual registrada.",
    ).then((recorded) => {
      if (recorded) setNote("");
    });
  };

  return (
    <article className="detail" aria-busy={busy}>
      <header className="detail-header">
        <div className="detail-title-row">
          <h2 ref={heading} tabIndex={-1}>
            {item.title}
          </h2>
          <button type="button" className="button button-quiet close-detail" onClick={onClose}>
            Fechar
          </button>
        </div>
        <p className="detail-company">{item.company}</p>
        <div className="detail-meta">
          <span>{locationText(item)}</span>
          <span>{label(item.work_mode)}</span>
          <span>Contratação: {label(item.contract_type)}</span>
          <span>Senioridade: {label(item.seniority)}</span>
          <span>Disponibilidade: {label(item.availability)}</span>
          {item.job_language && <span>Idioma da vaga: {jobLanguageName(item.job_language)}</span>}
        </div>
        <div className="row-dates">
          {item.source_published_at && <span>Publicada em {dateText(item.source_published_at)}</span>}
          <span>Descoberta em {dateText(item.first_discovered_at)}</span>
        </div>
        <div className="detail-score">
          <strong>{evaluated ? Math.round(item.overall_score ?? 0) : "–"}</strong>
          <div>
            {evaluated ? (
              <>
                <p className="recommendation">{label(item.recommendation)}</p>
                <p>
                  Aderência de 0 a 100 · prioridade {label(item.priority).toLowerCase()} ·
                  confiança {label(item.confidence)} · avaliada em {dateText(item.evaluated_at)}
                </p>
              </>
            ) : (
              <p>Esta vaga ainda não foi avaliada.</p>
            )}
            <p className="score-note">
              A aderência ordena as vagas a partir do seu perfil; não é a chance de entrevista.
            </p>
          </div>
        </div>
        <div className="detail-actions">
          {item.original_url && (
            <a
              className="button button-primary"
              href={item.original_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Abrir vaga original
              <span className="visually-hidden"> (abre em nova aba)</span>
            </a>
          )}
          <button
            type="button"
            className="button button-secondary"
            disabled={busy}
            onClick={() =>
              void run(() => client.evaluate(item.opportunity_id), "Avaliação concluída.")
            }
          >
            {evaluated ? "Reavaliar" : "Avaliar agora"}
          </button>
        </div>
      </header>


      <section className="detail-section">
        <h3>Minha decisão</h3>
        <div className="decision-actions" role="group" aria-label="Minha decisão">
          {DECISIONS.map((decision) => (
            <button
              key={decision}
              type="button"
              className="button"
              aria-pressed={item.decision === decision}
              disabled={busy || item.decision === decision}
              onClick={() => void setDecision(decision)}
            >
              {label(decision)}
            </button>
          ))}
        </div>
      </section>

      <EvaluationExplanation
        detail={{ ...detail, human_review_required: item.human_review_required }}
      />

      {detail.score_reasons.length > 0 && (
        <details className="detail-section tech-details">
          <summary>Detalhes técnicos da avaliação</summary>
          <ul className="reasons">
            {detail.score_reasons.map((reason, index) => (
              <li key={`${reason.rule_id}-${index}`} className="reason">
                <strong>{reason.explanation}</strong>
                <span>
                  {reason.rule_id} | {reason.category} | impacto{" "}
                  {reason.impact > 0 ? `+${reason.impact}` : reason.impact}
                </span>
                {reason.evidence.length > 0 && (
                  <span className="evidence">Evidências: {reason.evidence.join("; ")}</span>
                )}
              </li>
            ))}
          </ul>
        </details>
      )}

      <section className="detail-section">
        <h3>Candidatura manual</h3>
        <p className="muted">
          Registre uma candidatura feita fora do Job Hunter; nada é enviado automaticamente.
        </p>
        {detail.applications.length > 0 && (
          <ul>
            {detail.applications.map((application) => (
              <li key={application.application_id}>
                {application.source_id} em {dateText(application.applied_at)}
                {application.note ? ` - ${application.note}` : ""}
              </li>
            ))}
          </ul>
        )}
        <form className="application-form" onSubmit={recordApplication}>
          <label className="field">
            <span>Data e hora da candidatura</span>
            <input
              type="datetime-local"
              required
              value={appliedAt}
              onChange={(event) => setAppliedAt(event.target.value)}
            />
          </label>
          <label className="field">
            <span>
              Observação <span className="optional">opcional</span>
            </span>
            <textarea
              rows={2}
              maxLength={4000}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </label>
          <button type="submit" className="button button-secondary" disabled={busy}>
            Registrar candidatura
          </button>
        </form>
      </section>

      <ListSection title="Requisitos informados pela vaga" values={detail.requirements} />
      <section className="detail-section">
        <h3>Descrição original</h3>
        <p className="description">{detail.description}</p>
      </section>
    </article>
  );
}

function ListSection({
  title,
  values,
  className = "",
}: {
  title: string;
  values: string[];
  className?: string;
}) {
  if (values.length === 0) return null;
  return (
    <section className={`detail-section ${className}`.trim()}>
      <h3>{title}</h3>
      <ul>
        {values.map((value) => (
          <li key={value}>{value}</li>
        ))}
      </ul>
    </section>
  );
}
