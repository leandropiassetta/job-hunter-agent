import { type EvaluationTexts, type Explained, explainEvaluation } from "../explanations";

interface Props {
  detail: EvaluationTexts & {
    critical_questions: string[];
    human_review_required: boolean;
    recommended_despite_stack_difference: boolean;
  };
}

/**
 * The evaluation in Brazilian Portuguese (correction 2): every item comes from
 * one entry of the evaluation, translated only when its sentence is known.
 * Nothing is composed from flags or impact signs; the stack flag is named, not
 * explained (F22B-004).
 */
export function EvaluationExplanation({ detail }: Props) {
  const explained = explainEvaluation(detail);
  return (
    <>
      {detail.recommended_despite_stack_difference && (
        <p className="row-tags">
          <span className="tag tag-recommended">Recomendada mesmo com stack diferente</span>
        </p>
      )}
      {detail.human_review_required && (
        <ExplainedList title="Pede revisão humana" items={explained.review} className="risk-section" />
      )}
      {explained.summary && (
        <section className="detail-section">
          <h3>Resumo da avaliação</h3>
          <p>{explained.summary.text}</p>
        </section>
      )}
      <ExplainedList title="Pontos fortes" items={explained.strengths} />
      <ExplainedList title="Competências transferíveis" items={explained.transferable} />
      <ExplainedList title="Lacunas" items={explained.gaps} />
      <ExplainedList title="Riscos" items={explained.risks} className="risk-section" />
      <ExplainedList
        title="Perguntas críticas"
        items={detail.critical_questions.map((text) => ({ text, original: text }))}
      />
    </>
  );
}

function ExplainedList({ title, items, className = "" }: { title: string; items: Explained[]; className?: string }) {
  if (items.length === 0) return null;
  return (
    <section className={`detail-section ${className}`.trim()}>
      <h3>{title}</h3>
      <ul>
        {items.map((item, index) => (
          <li key={`${index}-${item.original}`}>{item.text}</li>
        ))}
      </ul>
    </section>
  );
}
