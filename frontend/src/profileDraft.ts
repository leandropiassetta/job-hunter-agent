// Pure mapping between the profile API contract and the form draft.
//
// F22B-003: a field the person did not edit is serialized from the loaded
// version exactly as it came, never through its editable representation;
// only edited fields are normalized. Fields the form does not show always go
// back as loaded. Saving without edits therefore sends the loaded content and
// the server keeps the active version.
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

function skillsOf(draft: Draft): ResumeContentInput["skills"] {
  return draft.skills
    .filter((skill) => skill.skill.trim())
    .map((skill) => {
      if (skill.evidence_type === "") {
        throw new Error(`Onde você usou "${skill.skill.trim()}"? Escolha uma opção antes de salvar.`);
      }
      return {
        skill: skill.skill.trim(),
        evidence_type: skill.evidence_type,
        professionally_validated: skill.professionally_validated,
        years_of_experience: skill.years.trim() ? Number(skill.years) : null,
      };
    });
}

function experiencesOf(draft: Draft): ResumeContentInput["experiences"] {
  return draft.experiences
    .filter((experience) => experience.employer.trim() || experience.role.trim())
    .map((experience) => ({
      experience_id: experience.experience_id,
      employer: experience.employer.trim(),
      role: experience.role.trim(),
      started_at: yearMonth(experience.startYear, experience.startMonth),
      ended_at:
        experience.current || !experience.endYear ? null : yearMonth(experience.endYear, experience.endMonth),
      current: experience.current,
      summary: blankToNull(experience.summary),
      achievements: experience.achievements,
      skills: trimmedList(experience.skills),
    }));
}

function languagesOf(draft: Draft): ResumeContentInput["languages"] {
  return draft.languages
    .filter((language) => language.language.trim())
    .map(({ language, proficiency, validated }) => ({ language: language.trim(), proficiency, validated }));
}

function targetsOf(items: TargetDraft[]) {
  return items
    .filter((target) => target.value.trim())
    .map((target) => ({ value: target.value.trim(), priority: target.priority }));
}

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
    skills: choose(skillsOf, r && (() => r.skills)),
    experiences: choose(experiencesOf, r && (() => r.experiences)),
    languages: choose(languagesOf, r && (() => r.languages)),
    // Not shown: always as loaded.
    education: r?.education ?? [],
  };
  const preferences: PreferenceContentInput = {
    ...(p ?? {}),
    remote_brazil: draft.remoteBrazil,
    hybrid_enabled: draft.hybrid,
    onsite_enabled: draft.onsite,
    // Not shown since 22B: always as loaded (location groups by name come with 22C).
    accepted_location_group_ids: p?.accepted_location_group_ids ?? [],
    other_locations_require_review: draft.otherLocationsReview,
    preferred_job_languages: choose((d) => trimmedList(d.jobLanguages), p && (() => p.preferred_job_languages)),
    other_job_languages_auto_exclude: p?.other_job_languages_auto_exclude ?? false,
    role_targets: choose(
      (d) => targetsOf(d.roles).map(({ value, priority }) => ({ role: value, priority })),
      p && (() => p.role_targets),
    ),
    technology_targets: choose(
      (d) => targetsOf(d.technologies).map(({ value, priority }) => ({ technology: value, priority })),
      p && (() => p.technology_targets),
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
