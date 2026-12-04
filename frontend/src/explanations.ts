// Brazilian Portuguese for the texts the deterministic scorer writes in
// English (correction 2 of the 22B plan). Only exact, known sentences are
// translated; variable parts (technology, fundamental, field, number) are
// copied from the original text, never inferred. Role and fundamental ids are
// labeled only when the same evaluation carries their rule. Unknown texts are
// shown as received. The sign of a rule impact is never used (F20D-008).
import { label } from "./labels";

export interface Explained {
  text: string;
  original: string;
}

interface ReasonLike {
  rule_id: string;
}

export interface EvaluationTexts {
  evaluation_summary: string | null;
  strengths: string[];
  transferable_skills: string[];
  gaps: string[];
  risks: string[];
  review_reasons: string[];
  score_reasons: ReasonLike[];
}

type Rule = [RegExp, (...groups: string[]) => string];

const ORIGINS: Record<string, string> = {
  professional: "trabalho",
  project: "projeto",
  education: "formação",
  study: "estudo",
  validated_statement: "declaração validada",
};

function origins(list: string): string | null {
  const parts = list.split(", ").map((item) => ORIGINS[item]);
  if (parts.some((item) => item === undefined)) return null;
  return parts.length === 1 ? parts[0]! : `${parts.slice(0, -1).join(", ")} e ${parts.at(-1)}`;
}

const SENTENCES: Rule[] = [
  [/^Avaliacao deterministica concluida com prioridade (\d+(?:\.\d+)?)\/100\.$/, (n) =>
    `Avaliação determinística concluída com prioridade ${n}/100.`],
  [/^No validated professional evidence for primary technology: (.+)\.$/, (t) =>
    `Sem evidência profissional validada da tecnologia principal da vaga: ${t}.`],
  [/^No validated professional evidence for required technology: (.+)\.$/, (t) =>
    `Sem evidência profissional validada de tecnologia exigida pela vaga: ${t}.`],
  [/^No validated professional evidence for detected technology: (.+)\.$/, (t) =>
    `Sem evidência profissional validada de tecnologia identificada na vaga: ${t}.`],
  [/^Missing fundamental: (.+)\.$/, (f) => `Fundamento pedido pela vaga sem evidência no seu perfil: ${f}.`],
  [/^No validated evidence matched the engineering fundamentals identified in the job\.$/, () =>
    "Nenhuma evidência validada do seu perfil corresponde aos fundamentos de engenharia identificados na vaga."],
  [/^The job is remote, but remote availability for Brazil is not confirmed\.$/, () =>
    "A vaga é remota, mas a disponibilidade para quem está no Brasil não foi confirmada."],
  [/^Remote work in Brazil is deprioritized by the candidate or policy\.$/, () =>
    "Trabalho remoto no Brasil está com prioridade reduzida pelas suas preferências ou pela política."],
  [/^Work mode outside preferences: (\w+)\.$/, (m) => `Modalidade fora das suas preferências: ${label(m)}.`],
  [/^The work mode (\w+) is disabled in the candidate's preferences and requires human review\.$/, (m) =>
    `A modalidade ${label(m)} está desativada nas suas preferências e pede revisão humana.`],
  [/^The job location is not informed; the job remains eligible\.$/, () =>
    "A localização da vaga não foi informada; a vaga continua elegível."],
  [/^The reported location does not match the candidate's accepted groups\.$/, () =>
    "A localização informada não corresponde às regiões que você aceita."],
  [/^The reported location does not match the candidate's accepted groups\. The job remains eligible\.$/, () =>
    "A localização informada não corresponde às regiões que você aceita. A vaga continua elegível."],
  [/^Publication date is unknown and requires review\.$/, () =>
    "A data de publicação é desconhecida e pede revisão."],
  [/^Job seniority '(\w+)' is outside the accepted seniorities\.$/, (s) =>
    `Senioridade da vaga (${label(s)}) fora das senioridades que você aceita.`],
  [/^Job contract '(\w+)' is outside the accepted types\.$/, (c) =>
    `Contratação da vaga (${label(c)}) fora dos tipos que você aceita.`],
  [/^Comparable advertised salary is below the candidate's minimum\.$/, () =>
    "O salário anunciado comparável está abaixo do seu mínimo."],
  [/^Advanced English is required, but the validated candidate level is unknown\.$/, () =>
    "A vaga exige inglês avançado, mas o seu nível validado é desconhecido."],
  [/^The job explicitly requires relocation\.$/, () => "A vaga exige mudança de cidade."],
  [/^Critical source fields conflict and require human review\.$/, () =>
    "Campos importantes divergem entre as fontes e pedem revisão humana."],
  [/^Sources report divergent values for (.+); the fields stay unknown until a human review\.$/, (f) =>
    `As fontes informam valores diferentes para ${f}; esses campos ficam desconhecidos até uma revisão humana.`],
  [/^The job availability has not been confirmed\.$/, () => "A disponibilidade da vaga não foi confirmada."],
];

function sentence(text: string): Explained {
  for (const [pattern, render] of SENTENCES) {
    const match = pattern.exec(text);
    if (match) return { text: render(...match.slice(1)), original: text };
  }
  return { text, original: text };
}

function strength(text: string, rules: Set<string>): Explained {
  const technology = /^technology:(.+)$/.exec(text);
  if (technology && rules.has("direct.technology.matches")) {
    return {
      text: `${technology[1]}: tecnologia da vaga com evidência profissional validada no seu perfil`,
      original: text,
    };
  }
  if (rules.has(`direct.role.${text}`)) return { text: `Cargo-alvo identificado na vaga: ${text}`, original: text };
  return { text, original: text };
}

function transferable(text: string, rules: Set<string>): Explained {
  const technology = /^technology:(.+) \(([a-z_, ]+)\)$/.exec(text);
  const named = technology ? origins(technology[2]!) : null;
  if (technology && named) {
    return { text: `${technology[1]}: tecnologia da vaga com evidência de ${named}, sem validação profissional`, original: text };
  }
  if (rules.has(`transferability.fundamental.${text}`)) {
    return { text: `Fundamento de engenharia encontrado no seu perfil: ${text}`, original: text };
  }
  return { text, original: text };
}

export function explainEvaluation(input: EvaluationTexts) {
  const rules = new Set(input.score_reasons.map((reason) => reason.rule_id));
  return {
    summary: input.evaluation_summary === null ? null : sentence(input.evaluation_summary),
    strengths: input.strengths.map((item) => strength(item, rules)),
    transferable: input.transferable_skills.map((item) => transferable(item, rules)),
    gaps: input.gaps.map(sentence),
    risks: input.risks.map(sentence),
    review: input.review_reasons.map(sentence),
  };
}
