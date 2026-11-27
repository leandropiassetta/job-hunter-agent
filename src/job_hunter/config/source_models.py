"""Validated source-registry and discovery configuration."""

from __future__ import annotations

from pydantic import Field, field_validator, model_validator

from job_hunter.config.models import ConfigModel
from job_hunter.domain.enums import ConfidenceLevel, SourceLifecycleStatus


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip()
        folded = value.casefold()
        if value and folded not in seen:
            seen.add(folded)
            result.append(value)
    return result


class ProposalLifecycleConfig(ConfigModel):
    allowed_states: list[SourceLifecycleStatus] = Field(min_length=1)
    auto_approve: bool
    auto_enable: bool
    preserve_rejected_proposals: bool
    require_new_evidence_to_resuggest: bool

    @model_validator(mode="after")
    def automatic_activation_is_forbidden(self) -> ProposalLifecycleConfig:
        if self.auto_approve or self.auto_enable:
            raise ValueError("discovered sources cannot be automatically approved or enabled")
        if len(self.allowed_states) != len(set(self.allowed_states)):
            raise ValueError("proposal lifecycle states must be unique")
        return self


class DiscoveryConfig(ConfigModel):
    enabled: bool
    interval_hours: int = Field(ge=1)
    strategies: list[str] = Field(min_length=1)
    require_evidence_urls: bool
    deduplicate_by_domain: bool
    deduplicate_by_connector_type: bool
    human_review_required: bool

    @field_validator("strategies")
    @classmethod
    def unique_strategies(cls, values: list[str]) -> list[str]:
        return _unique(values)

    @model_validator(mode="after")
    def safe_discovery_invariants(self) -> DiscoveryConfig:
        if not self.require_evidence_urls:
            raise ValueError("source discovery requires traceable evidence URLs")
        if not self.deduplicate_by_domain:
            raise ValueError("source discovery requires domain deduplication")
        if self.deduplicate_by_connector_type:
            raise ValueError("connector type cannot identify a unique source")
        if not self.human_review_required:
            raise ValueError("source discovery requires human review")
        return self


class MonitoringConfig(ConfigModel):
    enabled: bool
    scheduler_timezone: str = Field(min_length=1)
    default_interval_seconds: int = Field(ge=1)
    default_timeout_seconds: int = Field(ge=1)
    default_max_attempts: int = Field(ge=1)
    default_backoff_seconds: int = Field(ge=0)
    default_jitter_seconds: int = Field(ge=0)
    record_last_attempt: bool
    record_last_remote_success: bool
    record_last_not_modified: bool
    record_last_data_change: bool
    record_last_cache_hit: bool
    record_next_allowed_at: bool
    record_last_error: bool
    cache_hit_counts_as_remote_success: bool


class CacheConfig(ConfigModel):
    enabled: bool
    backend: str = Field(min_length=1)
    default_ttl_seconds: int = Field(ge=0)
    respect_cache_control: bool
    use_etag: bool
    use_last_modified: bool
    allow_stale_if_error: bool
    include_secrets_in_key: bool
    store_auth_headers: bool
    store_cookies: bool
    source_retention_policy_wins: bool
    record_cache_age: bool


class SourceContractConfig(ConfigModel):
    envelope_schema_version: str = Field(min_length=1)
    require_connector_version: bool
    isolate_connector_failures: bool
    preserve_successful_results_on_partial_failure: bool
    require_contract_tests: bool


class ProvenanceConfig(ConfigModel):
    require_source_id: bool
    require_original_url: bool
    require_original_id_when_available: bool
    require_observed_at: bool
    require_retrieved_at: bool
    preserve_source_published_at_separately: bool
    preserve_original_value: bool
    preserve_normalized_value: bool
    require_connector_version: bool


class SourceConfidenceConfig(ConfigModel):
    default_level: ConfidenceLevel
    allowed_levels: list[ConfidenceLevel] = Field(min_length=1)
    assess_per_evidence: bool
    require_reasons: bool
    require_rule_revision: bool
    source_default_is_not_final: bool
    independent_agreement_may_increase_confidence: bool
    copied_content_does_not_count_as_independent_agreement: bool

    @field_validator("allowed_levels")
    @classmethod
    def unique_levels(cls, values: list[ConfidenceLevel]) -> list[ConfidenceLevel]:
        return list(dict.fromkeys(values))


class ConsolidationConfig(ConfigModel):
    resolve_per_field: bool
    preserve_supporting_evidence: bool
    preserve_conflicting_evidence: bool
    preserve_previous_projections: bool
    critical_unresolved_conflict_requires_review: bool
    never_invent_missing_values: bool
    newer_value_does_not_delete_older_evidence: bool


class SourceDefinitionConfig(ConfigModel):
    id: str = Field(min_length=1)
    display_name: str = Field(min_length=1)
    domains: list[str] = Field(default_factory=list)
    connector_id: str = Field(min_length=1)
    enabled: bool
    access_method: str = Field(min_length=1)
    permission_status: str = Field(min_length=1)
    capabilities: list[str] = Field(min_length=1)
    initial_confidence: ConfidenceLevel
    retain_raw_content: bool
    retain_content_hash: bool
    timeout_seconds: int = Field(ge=0)
    polling_enabled: bool
    poll_interval_seconds: int = Field(ge=0)
    cache_ttl_seconds: int = Field(ge=0)

    @field_validator("domains")
    @classmethod
    def valid_unique_domains(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in _unique(values):
            domain = value.casefold().removeprefix("www.").rstrip(".")
            if "://" in domain or "/" in domain or not domain:
                raise ValueError("source domains must be hostnames without scheme or path")
            normalized.append(domain)
        return normalized

    @field_validator("capabilities")
    @classmethod
    def unique_capabilities(cls, values: list[str]) -> list[str]:
        return _unique(values)


class SourceRegistryConfig(ConfigModel):
    schema_version: int = Field(ge=1)
    registry_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    proposal_lifecycle: ProposalLifecycleConfig
    discovery: DiscoveryConfig
    monitoring: MonitoringConfig
    cache: CacheConfig
    source_contract: SourceContractConfig
    provenance: ProvenanceConfig
    confidence: SourceConfidenceConfig
    consolidation: ConsolidationConfig
    sources: list[SourceDefinitionConfig] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_source_ids_and_domains(self) -> SourceRegistryConfig:
        source_ids = [source.id for source in self.sources]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("source ids must be unique")

        domain_owners: dict[str, str] = {}
        for source in self.sources:
            for domain in source.domains:
                owner = domain_owners.get(domain)
                if owner is not None:
                    raise ValueError(
                        f"source domain {domain!r} is assigned to both {owner!r} and {source.id!r}"
                    )
                domain_owners[domain] = source.id
        return self
