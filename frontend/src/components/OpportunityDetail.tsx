import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type ApiClient } from "../api";
import type { Notify } from "../App";
import { DECISIONS, dateText, label, locationText } from "../labels";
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
        notify("A oportunidade mudou em outra aba; os dados foram recarregados.", "error");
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
        <p className="empty-title">Nao foi possivel carregar a oportunidade</p>
        <p>{error}</p>
      </div>
    );
  }
  if (!detail) {
    return (
      <div className="empty-detail" aria-busy="true">
        <p className="muted">Carregando analise...</p>
      </div>
    );
  }

  const item = detail.opportunity;
  const evaluated = item.overall_score !== null;
  const setDecision = (decision: Decision) =>
    run(
      () => client.setDecision(item.opportunity_id, decision, item.decision_revision),
      `Decisao registrada: ${label(decision)}.`,
    );
  const recordApplication = (event: FormEvent) => {
    event.preventDefault();
    const when = new Date(appliedAt);
    if (Number.isNaN(when.getTime()) || when.getTime() > Date.now()) {
      notify("Informe uma data e hora no passado.", "error");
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
          <span>{label(item.contract_type)}</span>
          <span>{label(item.seniority)}</span>
          <span>{label(item.availability)}</span>
          {item.job_language && <span>Idioma {item.job_language}</span>}
        </div>
        <div className="detail-score">
          <strong>{evaluated ? Math.round(item.overall_score ?? 0) : "--"}</strong>
          <div>
            {evaluated ? (
              <>
                <p className="recommendation">{label(item.recommendation)}</p>
                <p>
                  Prioridade {label(item.priority)} | confianca {label(item.confidence)} | avaliada
                  em {dateText(item.evaluated_at)}
                </p>
              </>
            ) : (
              <p>Esta oportunidade ainda nao foi avaliada.</p>
            )}
            <p className="score-note">
              A aderencia ordena prioridades a partir do seu perfil; nao e probabilidade de
              entrevista.
            </p>
          </div>
        </div>
        <div className="detail-actions">
          <button
            type="button"
            className="button button-primary"
            disabled={busy}
            onClick={() =>
              void run(() => client.evaluate(item.opportunity_id), "Avaliacao concluida.")
            }
          >
            {evaluated ? "Reavaliar" : "Avaliar agora"}
          </button>
          {item.original_url && (
            <a
              className="button button-secondary"
              href={item.original_url}
              target="_blank"
              rel="noopener noreferrer"
            >
              Abrir vaga original
            </a>
          )}
        </div>
      </header>

      {item.human_review_required && (
        <section className="detail-section risk-section">
          <h3>Revisao humana necessaria</h3>
          <ul>
            {detail.review_reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </section>
      )}
      {detail.recommended_despite_stack_difference && (
        <p className="notice">
          Recomendada apesar de stack diferente: os fundamentos transferiveis sustentam a
          candidatura.
        </p>
      )}

      <section className="detail-section">
        <h3>Minha decisao</h3>
        <div className="decision-actions" role="group" aria-label="Decisao pessoal">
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
        <p className="muted">Revisao da decisao: {item.decision_revision}</p>
      </section>

      {detail.evaluation_summary && (
        <section className="detail-section">
          <h3>Resumo da avaliacao</h3>
          <p>{detail.evaluation_summary}</p>
        </section>
      )}

      <ListSection title="Pontos fortes" values={detail.strengths} />
      <ListSection title="Competencias transferiveis" values={detail.transferable_skills} />
      <ListSection title="Lacunas" values={detail.gaps} />
      <ListSection title="Riscos" values={detail.risks} className="risk-section" />
      <ListSection title="Perguntas criticas" values={detail.critical_questions} />

      {detail.score_reasons.length > 0 && (
        <section className="detail-section">
          <h3>Regras aplicadas</h3>
          <ul className="reasons">
            {detail.score_reasons.map((reason, index) => (
              <li key={`${reason.rule_id}-${index}`} className="reason">
                <strong>{reason.explanation}</strong>
                <span>
                  {reason.rule_id} | {reason.category} | impacto{" "}
                  {reason.impact > 0 ? `+${reason.impact}` : reason.impact}
                </span>
                {reason.evidence.length > 0 && (
                  <span className="evidence">Evidencias: {reason.evidence.join("; ")}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="detail-section">
        <h3>Candidatura manual</h3>
        <p className="muted">
          Registre uma candidatura feita fora do Job Hunter; nada e enviado automaticamente.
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
            <span>Observacao (opcional)</span>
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

      <ListSection title="Requisitos informados" values={detail.requirements} />
      <section className="detail-section">
        <h3>Descricao original</h3>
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
