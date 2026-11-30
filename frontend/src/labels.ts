const LABELS: Record<string, string> = {
  remote: "Remoto",
  hybrid: "Hibrido",
  onsite: "Presencial",
  unknown: "Desconhecido",
  junior: "Junior",
  mid: "Pleno",
  senior: "Senior",
  specialist: "Especialista",
  tech_lead: "Tech Lead",
  clt: "CLT",
  pj: "PJ",
  contract: "Contrato",
  full_time: "Tempo integral",
  part_time: "Meio periodo",
  internship: "Estagio",
  temporary: "Temporario",
  new: "Nova",
  saved: "Salva",
  interested: "Tenho interesse",
  ignored: "Ignorada",
  open: "Aberta",
  closed: "Encerrada",
  possibly_closed: "Possivelmente encerrada",
  unavailable: "Indisponivel",
  very_high: "Muito alta",
  high: "Alta",
  medium: "Media",
  low: "Baixa",
  very_low: "Muito baixa",
  unassessed: "Nao avaliada",
  recommended: "Candidatura recomendada",
  review_required: "Revisao humana necessaria",
  low_priority: "Baixa prioridade",
  not_recommended: "Nao recomendada",
  professional: "Experiencia profissional",
  project: "Projeto",
  education: "Formacao",
  study: "Estudo",
  validated_statement: "Declaracao validada",
  HIGH: "alta",
  MEDIUM: "media",
  LOW: "baixa",
  UNKNOWN: "desconhecida",
};

export function label(value: string | null | undefined): string {
  if (!value) return "Nao informado";
  return LABELS[value] ?? value;
}

export const WORK_MODES = ["remote", "hybrid", "onsite", "unknown"] as const;
export const CONTRACT_TYPES = [
  "clt",
  "pj",
  "contract",
  "full_time",
  "part_time",
  "internship",
  "temporary",
  "unknown",
] as const;
export const SENIORITIES = ["junior", "mid", "senior", "specialist", "tech_lead", "unknown"] as const;
export const EVIDENCE_TYPES = [
  "professional",
  "project",
  "education",
  "study",
  "validated_statement",
] as const;
export const PRIORITIES = ["very_high", "high", "medium", "low", "very_low"] as const;
export const AVAILABILITIES = ["open", "unknown", "possibly_closed", "closed", "unavailable"] as const;
export const DECISIONS = ["new", "saved", "interested", "ignored"] as const;

export function dateText(value: string | null | undefined): string {
  if (!value) return "Data nao informada";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

export function locationText(item: {
  city?: string | null;
  region?: string | null;
  country_code?: string | null;
}): string {
  const parts = [item.city, item.region, item.country_code].filter(Boolean);
  return parts.length ? parts.join(", ") : "Local nao informado";
}

export function splitList(value: string): string[] {
  return value
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

export function splitLines(value: string): string[] {
  return value
    .split("\n")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function blankToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed ? trimmed : null;
}
