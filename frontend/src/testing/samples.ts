// Complete, fictitious success bodies for every SPA operation. They are typed
// with the generated schemas, so the compiler rejects a missing field, and the
// contract tests check them against the generated runtime validators.
import type { components } from "../generated/api-types";
import type { OperationId } from "../generated/operations";

type Schemas = components["schemas"];

const ID = "00000000-0000-4000-8000-000000000001";
const OTHER_ID = "00000000-0000-4000-8000-000000000002";
const AT = "2026-11-30T12:00:00Z";

const salaryRange: Schemas["SalaryRange-Output"] = {
  contract_type: "clt",
  currency: "BRL",
  maximum: "12000",
  minimum: "9000",
  period: "monthly",
  value_basis: "gross",
};

export const summary: Schemas["OpportunitySummary"] = {
  analysis_status: "completed",
  application_count: 1,
  applied: true,
  availability: "open",
  city: null,
  company: "Empresa Ficticia",
  confidence: "MEDIUM",
  contract_type: "clt",
  country_code: "BR",
  decision: "interested",
  decision_revision: 1,
  evaluated_at: AT,
  evaluation_id: OTHER_ID,
  first_discovered_at: AT,
  human_review_required: false,
  job_language: "pt-BR",
  last_observed_at: AT,
  opportunity_id: ID,
  original_url: "https://jobs.example.test/vaga-ficticia",
  overall_score: 77,
  priority: "high",
  recommendation: "recommended",
  region: null,
  scope_key: `user:${ID}`,
  seniority: "mid",
  source_count: 1,
  source_id: "manual-entry",
  source_posting_id: OTHER_ID,
  source_published_at: null,
  title: "Vaga Ficticia",
  work_mode: "remote",
};

const resume: Schemas["ResumeContent-Output"] = {
  candidate_name: "Pessoa Ficticia",
  location: { city: "Cidade Exemplo", country_code: "BR", region: null, state_code: "SP" },
  normalized_text: "Curriculo ficticio.",
  professional_summary: null,
  experiences: [
    {
      achievements: ["Resultado ficticio"],
      current: true,
      employer: "Empresa Ficticia",
      ended_at: null,
      experience_id: "fictional-1",
      role: "Backend Engineer",
      skills: ["Python"],
      started_at: { month: 3, year: 2021 },
      summary: null,
    },
  ],
  education: [
    {
      completed: true,
      education_id: "fictional-education",
      ended_at: { month: null, year: 2020 },
      institution: "Instituicao Ficticia",
      program: "Curso Ficticio",
      started_at: null,
    },
  ],
  skills: [
    { evidence_type: "professional", professionally_validated: true, skill: "Python", years_of_experience: 4 },
    { evidence_type: "study", professionally_validated: false, skill: "Kotlin", years_of_experience: null },
  ],
  languages: [{ language: "Ingles", proficiency: "intermediate", validated: false }],
};

const preferences: Schemas["PreferenceContent-Output"] = {
  accepted_contract_types: ["clt"],
  accepted_location_group_ids: ["example-region"],
  accepted_seniorities: ["mid", "senior"],
  exclusion_criteria: [],
  hybrid_enabled: true,
  onsite_enabled: false,
  other_job_languages_auto_exclude: false,
  other_locations_require_review: true,
  preferred_criteria: [{ criterion_id: "fictional", description: "Criterio ficticio" }],
  preferred_job_languages: ["pt-BR"],
  remote_brazil: true,
  required_criteria: [],
  role_targets: [{ priority: "high", role: "Backend Engineer" }],
  salary_expectation: { configured: true, ranges: [salaryRange] },
  technology_targets: [{ priority: "medium", technology: "Python" }],
};

export const samples: Record<OperationId, unknown> = {
  authentication_configuration: { mode: "local" } satisfies Schemas["AuthenticationConfigurationResponse"],
  session: {
    active_preference_version: 1,
    active_resume_version: null,
    display_name: "Pessoa Ficticia",
    user_id: ID,
  } satisfies Schemas["DashboardSession"],
  get_profile: {
    display_name: "Pessoa Ficticia",
    preference_version: 1,
    preferences,
    resume,
    resume_version: 1,
    user_id: ID,
  } satisfies Schemas["DashboardProfileResponse"],
  save_profile: {
    preference_created: true,
    preference_version: 1,
    resume_created: false,
    resume_version: 1,
    user_id: ID,
  } satisfies Schemas["ProfileImportResponse"],
  import_pasted_opportunity: {
    created: true,
    opportunity_id: ID,
    source_posting_id: OTHER_ID,
  } satisfies Schemas["JobImportResponse"],
  extract_resume_text: {
    media_type: "application/pdf",
    page_count: 1,
    text: "Pessoa Ficticia\nBackend Engineer",
  } satisfies Schemas["ResumeTextResponse"],
  list_opportunities: { items: [summary], next_cursor: null } satisfies Schemas["OpportunityPage"],
  get_overview: {
    generated_at: AT,
    opportunities: { total: 3, open: 2, recommended: 1, saved: 1, interested: 0, applied: 1, new_since: null },
    evaluations: { completed: 1, pending: 1, stale: 0, failed: 0, archived: 0, not_evaluated: 1 },
  } satisfies Schemas["DashboardOverview"],
  list_source_states: {
    items: [
      {
        source_id: "fonte-ficticia",
        last_attempt_at: AT,
        last_remote_success_at: AT,
        last_data_change_at: null,
        next_allowed_at: AT,
        consecutive_failures: 1,
        last_error_category: "network",
      },
    ],
  } satisfies Schemas["SourceStatusList"],
  list_location_groups: {
    policy_id: "politica-ficticia",
    revision: 1,
    items: [{ id: "grupo-ficticio", label: "Grupo Ficticio", country_code: "BR", state_code: "SC" }],
  } satisfies Schemas["LocationGroupCatalog"],
  get_opportunity: {
    applications: [
      {
        application_id: OTHER_ID,
        applied_at: AT,
        note: null,
        recorded_at: AT,
        source_id: "manual-entry",
        source_posting_id: OTHER_ID,
      },
    ],
    critical_questions: [],
    description: "Descricao ficticia.",
    evaluation_summary: null,
    gaps: ["Go"],
    interview_potential_heuristic: null,
    opportunity: summary,
    recommended_despite_stack_difference: false,
    requirements: ["Python"],
    review_reasons: [],
    risks: [],
    salary_references: [
      {
        company: null,
        disclaimer: null,
        location: null,
        observed_at: null,
        reference_type: "JOB_ADVERTISED",
        role: null,
        salary_range: salaryRange,
        seniority: "mid",
        source_id: null,
        source_url: null,
      },
    ],
    score_reasons: [
      {
        category: "direct_fit",
        evidence: ["python"],
        explanation: "Validated candidate technologies match technologies in the job.",
        impact: 38,
        rule_id: "direct.technology.matches",
      },
    ],
    strengths: ["technology:python"],
    transferable_skills: ["apis"],
  } satisfies Schemas["OpportunityDetail"],
  evaluate_opportunity: {
    created: true,
    evaluation_id: OTHER_ID,
    priority: "high",
    recommendation: "recommended",
    score: 77,
  } satisfies Schemas["EvaluateOpportunityResponse"],
  set_decision: { created: true, decision: "saved", revision: 1 } satisfies Schemas["SetDecisionResponse"],
  record_manual_application: {
    application_id: OTHER_ID,
    created: true,
  } satisfies Schemas["RecordManualApplicationResponse"],
  logout: null,
};
