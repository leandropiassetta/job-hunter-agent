import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { explainEvaluation } from "../explanations";
import { EvaluationExplanation } from "./EvaluationExplanation";

const detail = {
  evaluation_summary: "Avaliacao deterministica concluida com prioridade 61.50/100.",
  strengths: ["backend", "technology:python"],
  transferable_skills: ["technology:kotlin (study)", "apis"],
  gaps: ["No validated professional evidence for primary technology: Go.", "A text the dictionary does not know."],
  risks: ["The job explicitly requires relocation."],
  review_reasons: ["The job availability has not been confirmed."],
  critical_questions: ["Pergunta ficticia?"],
  human_review_required: true,
  recommended_despite_stack_difference: true,
  score_reasons: [
    { rule_id: "direct.role.backend", category: "direct_fit", impact: 30, explanation: "x", evidence: [] },
    { rule_id: "direct.technology.matches", category: "direct_fit", impact: 10, explanation: "x", evidence: [] },
    { rule_id: "transferability.fundamental.apis", category: "transferability", impact: 5, explanation: "x", evidence: [] },
  ],
};

function items(html: string): string[] {
  return [...html.matchAll(/<li[^>]*>(.*?)<\/li>/g)].map((match) => match[1]!.replace(/&quot;/g, '"').replace(/&#x27;/g, "'"));
}

describe("EvaluationExplanation", () => {
  const html = renderToStaticMarkup(<EvaluationExplanation detail={detail} />);
  const explained = explainEvaluation(detail);

  it("shows only items that come from the evaluation, in order", () => {
    const expected = [
      ...explained.review,
      ...explained.strengths,
      ...explained.transferable,
      ...explained.gaps,
      ...explained.risks,
    ].map((item) => item.text);
    expect(items(html)).toEqual([...expected, "Pergunta ficticia?"]);
  });

  it("keeps an unknown text exactly as received", () => {
    expect(items(html)).toContain("A text the dictionary does not know.");
  });

  it("names the stack flag without a composed causal sentence", () => {
    expect(html).toContain("Recomendada mesmo com stack diferente");
    expect(html).not.toMatch(/sustenta/);
  });

  it("translates the summary keeping the score as evaluated", () => {
    expect(html).toContain("Avaliação determinística concluída com prioridade 61.50/100.");
  });

  it("shows nothing for an evaluation without texts", () => {
    const empty = renderToStaticMarkup(
      <EvaluationExplanation
        detail={{
          ...detail,
          evaluation_summary: null,
          strengths: [],
          transferable_skills: [],
          gaps: [],
          risks: [],
          review_reasons: [],
          critical_questions: [],
          human_review_required: false,
          recommended_despite_stack_difference: false,
          score_reasons: [],
        }}
      />,
    );
    expect(empty).toBe("");
  });
});
