\set ON_ERROR_STOP on

SELECT version_num = :'expected_schema_revision' AS schema_revision_matches
FROM alembic_version;
\gset
\if :schema_revision_matches
\else
    \echo 'restored schema revision does not match the backup manifest'
    \quit 3
\endif

WITH required_table(name) AS (
    VALUES
        ('catalog_opportunities'),
        ('catalog_opportunity_postings'),
        ('catalog_source_posting_observations'),
        ('catalog_source_postings'),
        ('identity_external_bindings'),
        ('identity_oidc_authorization_attempts'),
        ('identity_web_sessions'),
        ('manual_applications'),
        ('matching_evaluation_evidence'),
        ('matching_evaluations'),
        ('matching_reevaluation_attempts'),
        ('matching_reevaluation_jobs'),
        ('matching_scoring_policy_versions'),
        ('matching_user_job_matches'),
        ('profile_preference_versions'),
        ('profile_resume_versions'),
        ('profile_users'),
        ('public_source_batch_cache'),
        ('source_sync_attempts'),
        ('source_sync_jobs'),
        ('source_sync_states'),
        ('user_opportunity_state_changes'),
        ('user_opportunity_states')
)
SELECT bool_and(to_regclass('public.' || name) IS NOT NULL) AS required_tables_present
FROM required_table;
\gset
\if :required_tables_present
\else
    \echo 'restored database is missing required tables'
    \quit 3
\endif

SELECT count(*) = 0 AS constraints_validated
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
  AND contype IN ('c', 'f')
  AND NOT convalidated;
\gset
\if :constraints_validated
\else
    \echo 'restored database contains unvalidated constraints'
    \quit 3
\endif
