import { describe, expect, it } from "vitest";
import { explainEvaluation } from "./explanations";

type Input = Parameters<typeof explainEvaluation>[0];

const BASE: Input = {
  evaluation_summary: null,
  strengths: [],
  transferable_skills: [],
  gaps: [],
  risks: [],
  review_reasons: [],
  score_reasons: [],
};

function reason(rule_id: string) {
  return { rule_id, category: "direct_fit", impact: 0, explanation: "x", evidence: [] };
}

describe("explainEvaluation", () => {
  it("translates the summary keeping the score exactly as evaluated", () => {
    const out = explainEvaluation({
      ...BASE,
      evaluation_summary: "Avaliacao deterministica concluida com prioridade 75.00/100.",
    });
    expect(out.summary).toEqual({
      text: "Avaliação determinística concluída com prioridade 75.00/100.",
      original: "Avaliacao deterministica concluida com prioridade 75.00/100.",
    });
  });

  it("labels strengths only from rules present in the same evaluation", () => {
    const out = explainEvaluation({
      ...BASE,
      strengths: ["backend", "technology:python", "unexplained"],
      score_reasons: [reason("direct.role.backend"), reason("direct.technology.matches")],
    });
    expect(out.strengths.map((item) => item.text)).toEqual([
      "Cargo-alvo identificado na vaga: backend",
      "python: tecnologia da vaga com evidência profissional validada no seu perfil",
      "unexplained",
    ]);
  });

  it("keeps a role id untranslated when its rule is not in the evaluation", () => {
    const out = explainEvaluation({ ...BASE, strengths: ["backend"] });
    expect(out.strengths[0]).toEqual({ text: "backend", original: "backend" });
  });

  it("names the evidence origins of transferable technologies and fundamentals", () => {
    const out = explainEvaluation({
      ...BASE,
      transferable_skills: ["technology:kotlin (study)", "technology:go (project, study)", "apis"],
      score_reasons: [reason("transferability.fundamental.apis")],
    });
    expect(out.transferable.map((item) => item.text)).toEqual([
      "kotlin: tecnologia da vaga com evidência de estudo, sem validação profissional",
      "go: tecnologia da vaga com evidência de projeto e estudo, sem validação profissional",
      "Fundamento de engenharia encontrado no seu perfil: apis",
    ]);
  });

  it("translates the known gap sentences copying the technology", () => {
    const out = explainEvaluation({
      ...BASE,
      gaps: [
        "No validated professional evidence for primary technology: Go.",
        "No validated professional evidence for required technology: rust.",
        "No validated professional evidence for detected technology: java.",
        "Missing fundamental: distributed-systems.",
      ],
    });
    expect(out.gaps.map((item) => item.text)).toEqual([
      "Sem evidência profissional validada da tecnologia principal da vaga: Go.",
      "Sem evidência profissional validada de tecnologia exigida pela vaga: rust.",
      "Sem evidência profissional validada de tecnologia identificada na vaga: java.",
      "Fundamento pedido pela vaga sem evidência no seu perfil: distributed-systems.",
    ]);
  });

  it("translates known risks and review reasons, with enum values by label", () => {
    const out = explainEvaluation({
      ...BASE,
      risks: [
        "Work mode outside preferences: hybrid.",
        "Job seniority 'senior' is outside the accepted seniorities.",
        "The job explicitly requires relocation.",
      ],
      review_reasons: [
        "The job availability has not been confirmed.",
        "Sources report divergent values for city, work_mode; the fields stay unknown until a human review.",
      ],
    });
    expect(out.risks.map((item) => item.text)).toEqual([
      "Modalidade fora das suas preferências: Híbrido.",
      "Senioridade da vaga (Sênior) fora das senioridades que você aceita.",
      "A vaga exige mudança de cidade.",
    ]);
    expect(out.review.map((item) => item.text)).toEqual([
      "A disponibilidade da vaga não foi confirmada.",
      "As fontes informam valores diferentes para city, work_mode; esses campos ficam desconhecidos até uma revisão humana.",
    ]);
  });

  it("shows an unknown text exactly as received and marks it untranslated", () => {
    const text = "A brand new scorer sentence.";
    const out = explainEvaluation({ ...BASE, risks: [text] });
    expect(out.risks).toEqual([{ text, original: text }]);
  });

  it("never invents an item: each output comes from one input, in order", () => {
    const input: Input = {
      ...BASE,
      strengths: ["a", "technology:b"],
      transferable_skills: ["c"],
      gaps: ["d"],
      risks: ["e"],
      review_reasons: ["f"],
    };
    const out = explainEvaluation(input);
    expect(out.strengths.map((item) => item.original)).toEqual(input.strengths);
    expect(out.transferable.map((item) => item.original)).toEqual(input.transferable_skills);
    expect(out.gaps.map((item) => item.original)).toEqual(input.gaps);
    expect(out.risks.map((item) => item.original)).toEqual(input.risks);
    expect(out.review.map((item) => item.original)).toEqual(input.review_reasons);
  });
});
