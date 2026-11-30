// Types mirror the FastAPI schemas and read models (job_hunter.api.schemas,
// job_hunter.application.dashboard and job_hunter.domain.profile).

export type AuthMode = "local" | "oidc";
export type WorkMode = "remote" | "hybrid" | "onsite" | "unknown";
export type ContractType =
  | "clt"
  | "pj"
  | "contract"
  | "full_time"
  | "part_time"
  | "internship"
  | "temporary"
  | "unknown";
export type Seniority = "junior" | "mid" | "senior" | "specialist" | "tech_lead" | "unknown";
export type EvidenceType =
  | "professional"
  | "project"
  | "education"
  | "study"
  | "validated_statement";
export type PriorityLevel = "very_high" | "high" | "medium" | "low" | "very_low";
export type Availability = "open" | "closed" | "unknown" | "unavailable" | "possibly_closed";
export type Recommendation =
  | "unassessed"
  | "recommended"
  | "review_required"
  | "low_priority"
  | "not_recommended";
export type Decision = "new" | "saved" | "interested" | "ignored";

export interface YearMonth {
  year: number;
  month?: number | null;
}

export interface Location {
  country_code?: string | null;
  state_code?: string | null;
  city?: string | null;
  region?: string | null;
}

export interface ResumeExperience {
  experience_id: string;
  employer: string;
  role: string;
  started_at: YearMonth;
  ended_at?: YearMonth | null;
  current: boolean;
  summary?: string | null;
  achievements: string[];
  skills: string[];
}

export interface ResumeSkill {
  skill: string;
  evidence_type: EvidenceType;
  professionally_validated: boolean;
  years_of_experience?: number | null;
}

export interface LanguageCapability {
  language: string;
  proficiency: string;
  validated: boolean;
}

export interface ResumeContent {
  candidate_name: string;
  location: Location;
  normalized_text?: string | null;
  professional_summary?: string | null;
  experiences: ResumeExperience[];
  education: unknown[];
  skills: ResumeSkill[];
  languages: LanguageCapability[];
}

export interface RoleTarget {
  role: string;
  priority: PriorityLevel;
}

export interface TechnologyTarget {
  technology: string;
  priority: PriorityLevel;
}

export interface PreferenceContent {
  remote_brazil: boolean;
  hybrid_enabled: boolean;
  onsite_enabled: boolean;
  accepted_location_group_ids: string[];
  other_locations_require_review: boolean;
  preferred_job_languages: string[];
  other_job_languages_auto_exclude: boolean;
  role_targets: RoleTarget[];
  technology_targets: TechnologyTarget[];
  accepted_seniorities: Seniority[];
  accepted_contract_types: ContractType[];
  // Criteria and salary expectation are preserved as loaded; this form does
  // not edit them yet.
  [preserved: string]: unknown;
}

export interface ProfileResponse {
  user_id: string;
  display_name: string;
  resume_version: number;
  preference_version: number;
  resume: ResumeContent;
  preferences: PreferenceContent;
}

export interface ProfileSaveResponse {
  user_id: string;
  resume_version: number;
  preference_version: number;
  resume_created: boolean;
  preference_created: boolean;
}

export interface Session {
  user_id: string;
  display_name: string;
  active_resume_version: number | null;
  active_preference_version: number | null;
}

export interface JobContent {
  availability: Availability;
  title: string;
  company: string;
  country_code?: string | null;
  city?: string | null;
  state_code?: string | null;
  region?: string | null;
  work_mode: WorkMode;
  contract_type: ContractType;
  seniority: Seniority;
  job_language?: string | null;
  description: string;
  requirements: string[];
}

export interface JobImportResponse {
  opportunity_id: string;
  source_posting_id: string;
  created: boolean;
}

export interface OpportunitySummary {
  opportunity_id: string;
  source_posting_id: string;
  source_id: string;
  source_count: number;
  title: string;
  company: string;
  country_code: string | null;
  city: string | null;
  region: string | null;
  work_mode: WorkMode;
  contract_type: ContractType;
  seniority: Seniority;
  job_language: string | null;
  availability: Availability;
  original_url: string | null;
  source_published_at: string | null;
  first_discovered_at: string;
  last_observed_at: string;
  overall_score: number | null;
  priority: PriorityLevel | null;
  recommendation: Recommendation | null;
  analysis_status: string | null;
  confidence: string | null;
  evaluation_id: string | null;
  evaluated_at: string | null;
  human_review_required: boolean;
  decision: Decision;
  decision_revision: number;
  application_count: number;
  applied: boolean;
}

export interface ScoreReason {
  rule_id: string;
  category: string;
  impact: number;
  explanation: string;
  evidence: string[];
}

export interface ManualApplication {
  application_id: string;
  source_posting_id: string;
  source_id: string;
  applied_at: string;
  recorded_at: string;
  note: string | null;
}

export interface OpportunityDetail {
  opportunity: OpportunitySummary;
  description: string;
  requirements: string[];
  evaluation_summary: string | null;
  score_reasons: ScoreReason[];
  strengths: string[];
  transferable_skills: string[];
  gaps: string[];
  risks: string[];
  critical_questions: string[];
  review_reasons: string[];
  recommended_despite_stack_difference: boolean;
  applications: ManualApplication[];
}

export interface OpportunityPage {
  items: OpportunitySummary[];
  next_cursor: string | null;
}

export interface Filters {
  search: string;
  decision: Decision | "";
  availability: Availability | "";
}
