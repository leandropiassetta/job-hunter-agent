// API types come from the contracts generated from FastAPI (ADR-0024); only
// frontend-only types are declared here.
import type { components } from "./generated/api-types";

type Schemas = components["schemas"];

export type AuthMode = Schemas["AuthenticationMode"];
export type WorkMode = Schemas["WorkMode"];
export type ContractType = Schemas["ContractType"];
export type Seniority = Schemas["Seniority"];
export type EvidenceType = Schemas["EvidenceType"];
export type PriorityLevel = Schemas["PriorityLevel"];
export type Availability = Schemas["JobAvailability"];
export type Recommendation = Schemas["MatchRecommendation"];
export type Decision = Schemas["OpportunityDecision"];

// Responses (serialization schemas: every field present).
export type Session = Schemas["DashboardSession"];
export type ProfileResponse = Schemas["DashboardProfileResponse"];
export type ResumeContent = Schemas["ResumeContent-Output"];
export type PreferenceContent = Schemas["PreferenceContent-Output"];
export type ProfileSaveResponse = Schemas["ProfileImportResponse"];
export type JobImportResponse = Schemas["JobImportResponse"];
export type OpportunityPage = Schemas["OpportunityPage"];
export type OpportunitySummary = Schemas["OpportunitySummary"];
export type OpportunityDetail = Schemas["OpportunityDetail"];
export type ResumeTextResponse = Schemas["ResumeTextResponse"];

// Requests (validation schemas: defaults may be omitted).
export type ProfileRequest = Schemas["DashboardProfileRequest"];
export type ResumeContentInput = Schemas["ResumeContent-Input"];
export type PreferenceContentInput = Schemas["PreferenceContent-Input"];
export type JobRequest = Schemas["DashboardJobRequest"];
export type JobContent = Schemas["SourcePostingContent"];
export type ResumeTextRequest = Schemas["ResumeTextRequest"];
export type ResumeMediaType = ResumeTextRequest["media_type"];

export interface Filters {
  search: string;
  decision: Decision | "";
  availability: Availability | "";
}
