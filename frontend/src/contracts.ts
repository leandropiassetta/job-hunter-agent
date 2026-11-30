// Response contracts of the API operations used by the SPA. A success is
// recognized only when the status and the structure of the body match the
// operation contract; the guards check the fields the dashboard relies on.
import type {
  AuthMode,
  JobImportResponse,
  OpportunityDetail,
  OpportunityPage,
  OpportunitySummary,
  ProfileResponse,
  ProfileSaveResponse,
  Session,
} from "./types";

export type Guard<T> = (value: unknown) => value is T;

export interface Contract<T> {
  /** The only success status of the operation. */
  status: 200 | 204;
  /** Structure required in the body; `null` means the success has no body. */
  body: Guard<T> | null;
}

/**
 * HTTP statuses the API emits to refuse a request without writing anything:
 * they are raised before the Unit of Work commits, by the request limit or
 * host middleware, or by a commit that failed and was rolled back
 * (integrity or serialization conflicts). Any other non-success status to a
 * mutation (5xx, including 502 and 504 from intermediaries, or a status the
 * API does not emit) leaves the outcome unknown.
 */
export const REFUSAL_STATUSES: ReadonlySet<number> = new Set([400, 401, 403, 404, 409, 413, 422]);

type Fields = Record<string, unknown>;

const isObject = (value: unknown): value is Fields =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isString = (value: unknown): value is string => typeof value === "string";
const isNumber = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);
const isBoolean = (value: unknown): value is boolean => typeof value === "boolean";
const nullable =
  (check: (value: unknown) => boolean) =>
  (value: unknown): boolean =>
    value === null || value === undefined || check(value);
const arrayOf =
  (check: (value: unknown) => boolean) =>
  (value: unknown): boolean =>
    Array.isArray(value) && value.every(check);

function shape<T>(fields: Record<string, (value: unknown) => boolean>): Guard<T> {
  return (value: unknown): value is T =>
    isObject(value) && Object.entries(fields).every(([name, check]) => check(value[name]));
}

const summary = shape<OpportunitySummary>({
  opportunity_id: isString,
  source_posting_id: isString,
  title: isString,
  company: isString,
  work_mode: isString,
  seniority: isString,
  availability: isString,
  first_discovered_at: isString,
  overall_score: nullable(isNumber),
  decision: isString,
  decision_revision: isNumber,
  applied: isBoolean,
  human_review_required: isBoolean,
});

export const contracts = {
  authConfig: {
    status: 200,
    body: shape<{ mode: AuthMode }>({
      mode: (value) => value === "local" || value === "oidc",
    }),
  } satisfies Contract<{ mode: AuthMode }>,
  session: {
    status: 200,
    body: shape<Session>({
      user_id: isString,
      display_name: isString,
      active_resume_version: nullable(isNumber),
      active_preference_version: nullable(isNumber),
    }),
  } satisfies Contract<Session>,
  profile: {
    status: 200,
    body: shape<ProfileResponse>({
      user_id: isString,
      display_name: isString,
      resume_version: isNumber,
      preference_version: isNumber,
      resume: shape({
        candidate_name: isString,
        location: isObject,
        experiences: arrayOf(isObject),
        education: Array.isArray,
        skills: arrayOf(isObject),
        languages: arrayOf(isObject),
      }),
      preferences: shape({
        remote_brazil: isBoolean,
        hybrid_enabled: isBoolean,
        onsite_enabled: isBoolean,
        accepted_location_group_ids: arrayOf(isString),
        other_locations_require_review: isBoolean,
        preferred_job_languages: arrayOf(isString),
        role_targets: arrayOf(isObject),
        technology_targets: arrayOf(isObject),
        accepted_seniorities: arrayOf(isString),
        accepted_contract_types: arrayOf(isString),
      }),
    }),
  } satisfies Contract<ProfileResponse>,
  profileSave: {
    status: 200,
    body: shape<ProfileSaveResponse>({
      user_id: isString,
      resume_version: isNumber,
      preference_version: isNumber,
      resume_created: isBoolean,
      preference_created: isBoolean,
    }),
  } satisfies Contract<ProfileSaveResponse>,
  jobImport: {
    status: 200,
    body: shape<JobImportResponse>({
      opportunity_id: isString,
      source_posting_id: isString,
      created: isBoolean,
    }),
  } satisfies Contract<JobImportResponse>,
  opportunityPage: {
    status: 200,
    body: shape<OpportunityPage>({ items: arrayOf(summary), next_cursor: nullable(isString) }),
  } satisfies Contract<OpportunityPage>,
  opportunityDetail: {
    status: 200,
    body: shape<OpportunityDetail>({
      opportunity: summary,
      description: isString,
      requirements: arrayOf(isString),
      score_reasons: arrayOf(isObject),
      strengths: arrayOf(isString),
      transferable_skills: arrayOf(isString),
      gaps: arrayOf(isString),
      risks: arrayOf(isString),
      critical_questions: arrayOf(isString),
      review_reasons: arrayOf(isString),
      recommended_despite_stack_difference: isBoolean,
      applications: arrayOf(isObject),
    }),
  } satisfies Contract<OpportunityDetail>,
  evaluation: {
    status: 200,
    body: shape<{ evaluation_id: string; created: boolean }>({
      evaluation_id: isString,
      score: isNumber,
      created: isBoolean,
    }),
  } satisfies Contract<{ evaluation_id: string; created: boolean }>,
  decision: {
    status: 200,
    body: shape<{ decision: string; revision: number; created: boolean }>({
      decision: isString,
      revision: isNumber,
      created: isBoolean,
    }),
  } satisfies Contract<{ decision: string; revision: number; created: boolean }>,
  application: {
    status: 200,
    body: shape<{ application_id: string; created: boolean }>({
      application_id: isString,
      created: isBoolean,
    }),
  } satisfies Contract<{ application_id: string; created: boolean }>,
  logout: { status: 204, body: null } satisfies Contract<null>,
} as const;
