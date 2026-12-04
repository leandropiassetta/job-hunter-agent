// Pure mapping between the profile API contract and the form draft.
//
// F22B-003: a field the person did not edit is serialized from the loaded
// version exactly as it came, never through its editable representation;
// only edited fields are normalized. Inside collections this holds per item
// and per field: an edited row starts from its loaded item (unknown keys
// included) and replaces only the fields that changed. Fields the form does
// not show always go back as loaded. Saving without edits therefore sends the
// loaded content and the server keeps the active version.
import { blankToNull } from "./labels";
import type {
  ContractType,
  EvidenceType,
  PreferenceContent,
  PreferenceContentInput,
  PriorityLevel,
  ResumeContent,
  ResumeContentInput,
  Seniority,
} from "./types";

export interface SkillDraft {
  key: string;
  skill: string;
  /** "" until the person answers "Onde você usou?" (correction 1). */
  evidence_type: EvidenceType | "";
  professionally_validated: boolean;
  years: string;
}

export interface ExperienceDraft {
  key: string;
  experience_id: string;
  employer: string;
  role: string;
  startYear: string;
  startMonth: string;
  endYear: string;
  endMonth: string;
  current: boolean;
  summary: string;
  skills: string[];
  achievements: string[];
}

export interface LanguageDraft {
  key: string;
  language: string;
  proficiency: string;
  validated: boolean;
}

export interface TargetDraft {
  key: string;
  value: string;
  priority: PriorityLevel;
}

export interface Draft {
  displayName: string;
  candidateName: string;
  countryCode: string;
  stateCode: string;
  city: string;
  region: string;
  summary: string;
  resumeText: string;
  skills: SkillDraft[];
  experiences: ExperienceDraft[];
  languages: LanguageDraft[];
  remoteBrazil: boolean;
  hybrid: boolean;
  onsite: boolean;
  otherLocationsReview: boolean;
  jobLanguages: string[];
  /** Policy location group ids, kept as stored (22C: chosen by name). */
  locationGroups: string[];
  roles: TargetDraft[];
  technologies: TargetDraft[];
  seniorities: Seniority[];
  contracts: ContractType[];
  preserved: PreferenceContent | null;
  preservedResume: ResumeContent | null;
}

export const PROFICIENCIES = ["unknown", "basic", "intermediate", "advanced", "fluent", "native"];
export const PROFICIENCY_LABELS: Record<string, string> = {
  unknown: "Desconhecido",
  basic: "Básico",
  intermediate: "Intermediário",
  advanced: "Avançado",
  fluent: "Fluente",
  native: "Nativo",
};

let sequence = 0;
export const key = () => `row-${++sequence}`;

export function newSkill(): SkillDraft {
  return { key: key(), skill: "", evidence_type: "", professionally_validated: false, years: "" };
}

/** Changing where the skill was used clears a professional confirmation. */
export function setEvidenceType(skill: SkillDraft, type: EvidenceType | ""): SkillDraft {
  if (type === skill.evidence_type) return skill;
  return { ...skill, evidence_type: type, professionally_validated: false };
}

/** Only "Trabalho" (professional) can be confirmed as professionally validated. */
export function confirmProfessional(skill: SkillDraft, confirmed: boolean): SkillDraft {
  return { ...skill, professionally_validated: skill.evidence_type === "professional" && confirmed };
}

export function emptyDraft(displayName: string): Draft {
  return {
    displayName,
    candidateName: "",
    countryCode: "BR",
    stateCode: "",
    city: "",
    region: "",
    summary: "",
    resumeText: "",
    skills: [],
    experiences: [],
    languages: [],
    remoteBrazil: true,
    hybrid: true,
    onsite: true,
    otherLocationsReview: true,
    jobLanguages: ["pt-BR"],
    locationGroups: [],
    roles: [],
    technologies: [],
    seniorities: [],
    contracts: [],
    preserved: null,
    preservedResume: null,
  };
}

export function toDraft(displayName: string, resume: ResumeContent, prefs: PreferenceContent): Draft {
  return {
    displayName,
    candidateName: resume.candidate_name,
    countryCode: resume.location.country_code ?? "",
    stateCode: resume.location.state_code ?? "",
    city: resume.location.city ?? "",
    region: resume.location.region ?? "",
    summary: resume.professional_summary ?? "",
    resumeText: resume.normalized_text ?? "",
    skills: resume.skills.map((skill) => ({
      key: key(),
      skill: skill.skill,
      evidence_type: skill.evidence_type,
      professionally_validated: skill.professionally_validated,
      years: skill.years_of_experience == null ? "" : String(skill.years_of_experience),
    })),
    experiences: resume.experiences.map((experience) => ({
      key: key(),
      experience_id: experience.experience_id,
      employer: experience.employer,
      role: experience.role,
      startYear: String(experience.started_at.year),
      startMonth: experience.started_at.month ? String(experience.started_at.month) : "",
      endYear: experience.ended_at ? String(experience.ended_at.year) : "",
      endMonth: experience.ended_at?.month ? String(experience.ended_at.month) : "",
      current: experience.current,
      summary: experience.summary ?? "",
      skills: [...experience.skills],
      achievements: experience.achievements,
    })),
    languages: resume.languages.map((language) => ({ key: key(), ...language })),
    remoteBrazil: prefs.remote_brazil,
    hybrid: prefs.hybrid_enabled,
    onsite: prefs.onsite_enabled,
    otherLocationsReview: prefs.other_locations_require_review,
    jobLanguages: [...prefs.preferred_job_languages],
    locationGroups: [...prefs.accepted_location_group_ids],
    roles: prefs.role_targets.map((target) => ({
      key: key(),
      value: target.role,
      priority: target.priority,
    })),
    technologies: prefs.technology_targets.map((target) => ({
      key: key(),
      value: target.technology,
      priority: target.priority,
    })),
    seniorities: [...prefs.accepted_seniorities],
    contracts: [...prefs.accepted_contract_types],
    preserved: prefs,
    preservedResume: resume,
  };
}

function yearMonth(year: string, month: string) {
  return { year: Number(year), month: month ? Number(month) : null };
}

/** Row keys are UI identity, not content. */
function content(value: unknown): string {
  return JSON.stringify(value, (name, item: unknown) => (name === "key" ? undefined : item));
}

function trimmedList(values: string[]): string[] {
  return values.map((value) => value.trim()).filter(Boolean);
}

type Fields<R, T> = { [K in keyof T]-?: (row: R) => T[K] };

/**
 * Serializes the rows of one collection. A row that came from the loaded
 * version (same key as a baseline row) goes back exactly as loaded while it is
 * unchanged; once edited, it keeps the loaded item and replaces only the fields
 * whose normalized value differs from the baseline row. New rows are built
 * from their normalized fields. `keep` drops rows edited or added blank.
 */
function rowsOf<R extends { key: string }, T extends object>(
  rows: readonly R[],
  baseRows: readonly R[] | null,
  loaded: readonly T[] | null | undefined,
  keep: (row: R) => boolean,
  fields: Fields<R, T>,
): T[] {
  const names = Object.keys(fields) as (keyof T)[];
  const linked = baseRows !== null && loaded != null && baseRows.length === loaded.length;
  const result: T[] = [];
  for (const row of rows) {
    const index = linked ? baseRows.findIndex((base) => base.key === row.key) : -1;
    if (index >= 0) {
      const base = baseRows![index]!;
      const item = loaded![index]!;
      if (content(row) === content(base)) {
        result.push(item);
        continue;
      }
      if (!keep(row)) continue;
      const merged = { ...item };
      for (const name of names) {
        const value = fields[name](row);
        if (content(value) !== content(fields[name](base))) merged[name] = value;
      }
      result.push(merged);
      continue;
    }
    if (!keep(row)) continue;
    const built = {} as T;
    for (const name of names) built[name] = fields[name](row);
    result.push(built);
  }
  return result;
}

type SkillInput = NonNullable<ResumeContentInput["skills"]>[number];
type ExperienceInput = NonNullable<ResumeContentInput["experiences"]>[number];
type LanguageInput = NonNullable<ResumeContentInput["languages"]>[number];
type RoleTargetInput = NonNullable<PreferenceContentInput["role_targets"]>[number];
type TechnologyTargetInput = NonNullable<PreferenceContentInput["technology_targets"]>[number];

const skillFields: Fields<SkillDraft, SkillInput> = {
  skill: (row) => row.skill.trim(),
  evidence_type: (row) => {
    if (row.evidence_type === "") {
      throw new Error(`Onde você usou "${row.skill.trim()}"? Escolha uma opção antes de salvar.`);
    }
    return row.evidence_type;
  },
  professionally_validated: (row) => row.professionally_validated,
  years_of_experience: (row) => (row.years.trim() ? Number(row.years) : null),
};

const experienceFields: Fields<ExperienceDraft, ExperienceInput> = {
  experience_id: (row) => row.experience_id,
  employer: (row) => row.employer.trim(),
  role: (row) => row.role.trim(),
  started_at: (row) => yearMonth(row.startYear, row.startMonth),
  ended_at: (row) => (row.current || !row.endYear ? null : yearMonth(row.endYear, row.endMonth)),
  current: (row) => row.current,
  summary: (row) => blankToNull(row.summary),
  achievements: (row) => row.achievements,
  skills: (row) => trimmedList(row.skills),
};

const languageFields: Fields<LanguageDraft, LanguageInput> = {
  language: (row) => row.language.trim(),
  proficiency: (row) => row.proficiency,
  validated: (row) => row.validated,
};

const roleTargetFields: Fields<TargetDraft, RoleTargetInput> = {
  role: (row) => row.value.trim(),
  priority: (row) => row.priority,
};

const technologyTargetFields: Fields<TargetDraft, TechnologyTargetInput> = {
  technology: (row) => row.value.trim(),
  priority: (row) => row.priority,
};

const named = (row: { skill: string }) => Boolean(row.skill.trim());
const hasEmployerOrRole = (row: ExperienceDraft) => Boolean(row.employer.trim() || row.role.trim());
const hasLanguage = (row: LanguageDraft) => Boolean(row.language.trim());
const hasValue = (row: TargetDraft) => Boolean(row.value.trim());

export function toPayload(
  draft: Draft,
  baseline: Draft | null = null,
): {
  resume: ResumeContentInput;
  preferences: PreferenceContentInput;
} {
  // Loaded values travel with the draft; the baseline (the draft as loaded)
  // only tells whether a field changed. A field whose normalized value equals
  // the normalized baseline value goes back exactly as loaded.
  const r = draft.preservedResume;
  const p = draft.preserved;
  // Collection rows are linked to the loaded items through the baseline rows.
  const br = baseline?.preservedResume ?? null;
  const bp = baseline?.preserved ?? null;
  const choose = <T,>(edited: (from: Draft) => T, loaded: (() => T) | null): T => {
    const value = edited(draft);
    if (baseline !== null && loaded !== null && content(value) === content(edited(baseline))) return loaded();
    return value;
  };
  const resume: ResumeContentInput = {
    ...(r ?? {}),
    candidate_name: choose((d) => d.candidateName.trim(), r && (() => r.candidate_name)),
    location: {
      ...(r?.location ?? {}),
      country_code: choose((d) => blankToNull(d.countryCode), r && (() => r.location.country_code)),
      state_code: choose((d) => blankToNull(d.stateCode), r && (() => r.location.state_code)),
      city: choose((d) => blankToNull(d.city), r && (() => r.location.city)),
      region: choose((d) => blankToNull(d.region), r && (() => r.location.region)),
    },
    professional_summary: choose((d) => blankToNull(d.summary), r && (() => r.professional_summary)),
    normalized_text: choose((d) => blankToNull(d.resumeText), r && (() => r.normalized_text)),
    skills: rowsOf(draft.skills, baseline?.skills ?? null, br?.skills, named, skillFields),
    experiences: rowsOf(
      draft.experiences,
      baseline?.experiences ?? null,
      br?.experiences,
      hasEmployerOrRole,
      experienceFields,
    ),
    languages: rowsOf(draft.languages, baseline?.languages ?? null, br?.languages, hasLanguage, languageFields),
    // Not shown: always as loaded.
    education: r?.education ?? [],
  };
  const preferences: PreferenceContentInput = {
    ...(p ?? {}),
    remote_brazil: draft.remoteBrazil,
    hybrid_enabled: draft.hybrid,
    onsite_enabled: draft.onsite,
    // Chosen by name since 22C; ids go back exactly as stored or chosen.
    accepted_location_group_ids: choose((d) => [...d.locationGroups], p && (() => p.accepted_location_group_ids)),
    other_locations_require_review: draft.otherLocationsReview,
    preferred_job_languages: choose((d) => trimmedList(d.jobLanguages), p && (() => p.preferred_job_languages)),
    other_job_languages_auto_exclude: p?.other_job_languages_auto_exclude ?? false,
    role_targets: rowsOf(draft.roles, baseline?.roles ?? null, bp?.role_targets, hasValue, roleTargetFields),
    technology_targets: rowsOf(
      draft.technologies,
      baseline?.technologies ?? null,
      bp?.technology_targets,
      hasValue,
      technologyTargetFields,
    ),
    accepted_seniorities: draft.seniorities,
    accepted_contract_types: draft.contracts,
  };
  return { resume, preferences };
}

/** "Alterações não salvas" whenever the payload differs from the loaded one. */
export function isDirty(draft: Draft, baseline: Draft | null): boolean {
  if (baseline === null) return true;
  if (draft.displayName !== baseline.displayName) return true;
  try {
    return content(toPayload(draft, baseline)) !== content(toPayload(baseline, baseline));
  } catch {
    // A named skill without an answer is an unsaved change.
    return true;
  }
}
