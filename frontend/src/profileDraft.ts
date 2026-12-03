// Pure mapping between the profile API contract and the form draft.
import { blankToNull, splitList } from "./labels";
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
  evidence_type: EvidenceType;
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
  skills: string;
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
  education: ResumeContent["education"];
  remoteBrazil: boolean;
  hybrid: boolean;
  onsite: boolean;
  locationGroups: string;
  otherLocationsReview: boolean;
  jobLanguages: string;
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
    education: [],
    remoteBrazil: true,
    hybrid: true,
    onsite: true,
    locationGroups: "",
    otherLocationsReview: true,
    jobLanguages: "pt-BR",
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
      skills: experience.skills.join(", "),
      achievements: experience.achievements,
    })),
    languages: resume.languages.map((language) => ({ key: key(), ...language })),
    education: resume.education,
    remoteBrazil: prefs.remote_brazil,
    hybrid: prefs.hybrid_enabled,
    onsite: prefs.onsite_enabled,
    locationGroups: prefs.accepted_location_group_ids.join(", "),
    otherLocationsReview: prefs.other_locations_require_review,
    jobLanguages: prefs.preferred_job_languages.join(", "),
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
    seniorities: prefs.accepted_seniorities,
    contracts: prefs.accepted_contract_types,
    preserved: prefs,
    preservedResume: resume,
  };
}

function yearMonth(year: string, month: string) {
  return { year: Number(year), month: month ? Number(month) : null };
}

export function toPayload(draft: Draft): {
  resume: ResumeContentInput;
  preferences: PreferenceContentInput;
} {
  // Fields this form does not edit are carried over from the loaded version.
  const loaded = draft.preservedResume;
  const resume: ResumeContentInput = {
    ...(loaded ?? {}),
    candidate_name: draft.candidateName.trim(),
    location: {
      ...(loaded?.location ?? {}),
      country_code: blankToNull(draft.countryCode),
      state_code: blankToNull(draft.stateCode),
      city: blankToNull(draft.city),
      region: blankToNull(draft.region),
    },
    professional_summary: blankToNull(draft.summary),
    normalized_text: blankToNull(draft.resumeText),
    skills: draft.skills
      .filter((skill) => skill.skill.trim())
      .map((skill) => ({
        skill: skill.skill.trim(),
        evidence_type: skill.evidence_type,
        professionally_validated: skill.professionally_validated,
        years_of_experience: skill.years.trim() ? Number(skill.years) : null,
      })),
    experiences: draft.experiences
      .filter((experience) => experience.employer.trim() || experience.role.trim())
      .map((experience) => ({
        experience_id: experience.experience_id,
        employer: experience.employer.trim(),
        role: experience.role.trim(),
        started_at: yearMonth(experience.startYear, experience.startMonth),
        ended_at:
          experience.current || !experience.endYear
            ? null
            : yearMonth(experience.endYear, experience.endMonth),
        current: experience.current,
        summary: blankToNull(experience.summary),
        achievements: experience.achievements,
        skills: splitList(experience.skills),
      })),
    languages: draft.languages
      .filter((language) => language.language.trim())
      .map(({ language, proficiency, validated }) => ({
        language: language.trim(),
        proficiency,
        validated,
      })),
    education: draft.education,
  };
  const preferences: PreferenceContentInput = {
    ...(draft.preserved ?? {}),
    remote_brazil: draft.remoteBrazil,
    hybrid_enabled: draft.hybrid,
    onsite_enabled: draft.onsite,
    accepted_location_group_ids: splitList(draft.locationGroups),
    other_locations_require_review: draft.otherLocationsReview,
    preferred_job_languages: splitList(draft.jobLanguages),
    other_job_languages_auto_exclude: draft.preserved?.other_job_languages_auto_exclude ?? false,
    role_targets: draft.roles
      .filter((target) => target.value.trim())
      .map((target) => ({ role: target.value.trim(), priority: target.priority })),
    technology_targets: draft.technologies
      .filter((target) => target.value.trim())
      .map((target) => ({ technology: target.value.trim(), priority: target.priority })),
    accepted_seniorities: draft.seniorities,
    accepted_contract_types: draft.contracts,
  };
  return { resume, preferences };
}
