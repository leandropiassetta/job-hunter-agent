const LABELS: Record<string, string> = {
  remote: "Remoto",
  hybrid: "Híbrido",
  onsite: "Presencial",
  unknown: "Não informado",
  junior: "Júnior",
  mid: "Pleno",
  senior: "Sênior",
  specialist: "Especialista",
  tech_lead: "Tech Lead",
  clt: "CLT",
  pj: "PJ",
  contract: "Contrato",
  full_time: "Tempo integral",
  part_time: "Meio período",
  internship: "Estágio",
  temporary: "Temporário",
  new: "Nova",
  saved: "Salva",
  interested: "Tenho interesse",
  ignored: "Ignorada",
  open: "Aberta",
  closed: "Encerrada",
  possibly_closed: "Possivelmente encerrada",
  unavailable: "Indisponível",
  very_high: "Muito alta",
  high: "Alta",
  medium: "Média",
  low: "Baixa",
  very_low: "Muito baixa",
  unassessed: "Não avaliada",
  recommended: "Candidatura recomendada",
  review_required: "Revisar antes de se candidatar",
  low_priority: "Baixa prioridade",
  not_recommended: "Não recomendada",
  professional: "Experiência profissional",
  project: "Projeto",
  education: "Formação",
  study: "Estudo",
  validated_statement: "Declaração validada",
  HIGH: "alta",
  MEDIUM: "média",
  LOW: "baixa",
  UNKNOWN: "desconhecida",
};

export function label(value: string | null | undefined): string {
  if (!value) return "Não informado";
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
  if (!value) return "Data não informada";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

const COUNTRY_NAMES = new Intl.DisplayNames(["pt-BR"], { type: "region" });

/** Country name in Portuguese from an ISO code, never the code itself when known. */
export function countryName(code: string | null | undefined): string | null {
  if (!code) return null;
  try {
    return COUNTRY_NAMES.of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

export function locationText(item: {
  city?: string | null;
  region?: string | null;
  country_code?: string | null;
}): string {
  const country = countryName(item.country_code);
  const parts = [item.city, item.region, country].filter(
    (part, index, all): part is string => Boolean(part) && all.indexOf(part) === index,
  );
  return parts.length ? parts.join(", ") : "Local não informado";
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
