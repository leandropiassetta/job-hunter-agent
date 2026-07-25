"""Deterministic orchestration for discovery of potential job sources."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.discovery.base import DiscoveryStrategy, SourceDiscoveryStore
from job_hunter.discovery.normalization import (
    candidate_key,
    canonical_domain,
    evidence_fingerprint,
)
from job_hunter.domain.discovery import (
    ConnectorProposal,
    DiscoveryBatch,
    DiscoveryDecision,
    DiscoveryError,
    DiscoveryEvidence,
    DiscoveryRunResult,
    SourceCandidate,
)
from job_hunter.domain.enums import (
    ConfidenceLevel,
    DiscoveryDecisionType,
    DiscoveryEvidenceType,
    SourceAccessMethod,
    SourceLifecycleStatus,
)
from job_hunter.domain.models import ConfidenceAssessment, utc_now

_CONFIDENCE_RANK = {
    ConfidenceLevel.UNKNOWN: 0,
    ConfidenceLevel.LOW: 1,
    ConfidenceLevel.MEDIUM: 2,
    ConfidenceLevel.HIGH: 3,
}

_ACCESS_PRIORITY = (
    SourceAccessMethod.OFFICIAL_API,
    SourceAccessMethod.PUBLIC_FEED,
    SourceAccessMethod.PUBLIC_PAGE,
    SourceAccessMethod.GENERIC_CONNECTOR,
    SourceAccessMethod.MANUAL_IMPORT,
    SourceAccessMethod.PERMITTED_SEARCH,
    SourceAccessMethod.DEDICATED_CONNECTOR,
    SourceAccessMethod.UNKNOWN,
)


def _merge_unique[ValueT](current: Iterable[ValueT], new: Iterable[ValueT]) -> list[ValueT]:
    return list(dict.fromkeys((*current, *new)))


class SourceDiscoveryService:
    rule_id = "source-discovery.domain-and-evidence-v1"

    def __init__(
        self,
        store: SourceDiscoveryStore,
        config: SourceRegistryConfig,
    ) -> None:
        self._store = store
        self._config = config
        if not config.discovery.deduplicate_by_domain:
            raise ValueError("increment 3.1 requires domain deduplication")
        if not config.discovery.human_review_required:
            raise ValueError("source discovery requires human review")

    async def run(
        self,
        strategies: Sequence[DiscoveryStrategy],
        *,
        reference_time: datetime | None = None,
    ) -> DiscoveryRunResult:
        started_at = reference_time or utc_now()
        batches: list[DiscoveryBatch] = []
        decisions: list[DiscoveryDecision] = []

        for strategy in strategies:
            if strategy.strategy_id not in self._config.discovery.strategies:
                batches.append(
                    DiscoveryBatch(
                        strategy_id=strategy.strategy_id,
                        started_at=started_at,
                        completed_at=started_at,
                        errors=[
                            DiscoveryError(
                                code="discovery.strategy_not_configured",
                                message=(
                                    "Discovery strategy is not present in the configured allowlist."
                                ),
                                strategy_id=strategy.strategy_id,
                            )
                        ],
                    )
                )
                decisions.append(
                    self._decision(
                        DiscoveryDecisionType.STRATEGY_FAILED,
                        started_at,
                        reason="Discovery strategy was rejected by the allowlist.",
                        confidence=ConfidenceLevel.UNKNOWN,
                        strategy_id=strategy.strategy_id,
                    )
                )
                continue
            batch = await self._run_strategy(strategy, started_at)
            batches.append(batch)
            for error in batch.errors:
                decisions.append(
                    self._decision(
                        DiscoveryDecisionType.STRATEGY_FAILED,
                        started_at,
                        reason=error.message,
                        confidence=ConfidenceLevel.UNKNOWN,
                        strategy_id=error.strategy_id,
                    )
                )
            for evidence in batch.evidence:
                self._process_evidence(evidence, started_at, decisions)

        completed_at = reference_time or utc_now()
        return DiscoveryRunResult(
            started_at=started_at,
            completed_at=max(started_at, completed_at),
            batches=batches,
            evidence=self._store.list_evidence(),
            candidates=self._store.list_candidates(),
            proposals=self._store.list_proposals(),
            decisions=decisions,
        )

    async def _run_strategy(
        self,
        strategy: DiscoveryStrategy,
        timestamp: datetime,
    ) -> DiscoveryBatch:
        try:
            batch = await strategy.discover()
            if batch.strategy_id != strategy.strategy_id:
                raise ValueError("strategy returned a batch with a different strategy id")
            return batch
        except Exception as error:
            error_type = type(error).__name__
            message = f"{error_type} while executing discovery strategy {strategy.strategy_id}."
            return DiscoveryBatch(
                strategy_id=strategy.strategy_id,
                started_at=timestamp,
                completed_at=timestamp,
                errors=[
                    DiscoveryError(
                        code="discovery.strategy_failed",
                        message=message,
                        strategy_id=strategy.strategy_id,
                    )
                ],
            )

    def _process_evidence(
        self,
        evidence: DiscoveryEvidence,
        timestamp: datetime,
        decisions: list[DiscoveryDecision],
    ) -> None:
        domain = canonical_domain(evidence.homepage_url)
        key = candidate_key(domain)
        is_new, stored_evidence_id = self._store.add_evidence(
            evidence, evidence_fingerprint(evidence)
        )
        if not is_new:
            decisions.append(
                self._decision(
                    DiscoveryDecisionType.DUPLICATE_EVIDENCE,
                    timestamp,
                    reason=(f"Evidence for {domain} matches an observation already registered."),
                    confidence=evidence.confidence_level,
                    strategy_id=evidence.strategy_id,
                    evidence_ids=[stored_evidence_id],
                    candidate_key_value=key,
                )
            )
            return

        known_source = self._store.find_known_source(domain)
        if known_source is not None:
            decisions.append(
                self._decision(
                    DiscoveryDecisionType.MATCHED_KNOWN_SOURCE,
                    timestamp,
                    reason=(
                        f"Domain {domain} already belongs to registered source "
                        f"{known_source.source_id}."
                    ),
                    confidence=ConfidenceLevel.HIGH,
                    strategy_id=evidence.strategy_id,
                    evidence_ids=[evidence.evidence_id],
                    known_source_id=known_source.source_id,
                )
            )
            return

        existing_candidate = self._store.get_candidate(key)
        candidate = self._build_candidate(
            evidence,
            domain,
            key,
            existing_candidate,
            timestamp,
        )
        self._store.save_candidate(candidate)
        decisions.append(
            self._decision(
                (
                    DiscoveryDecisionType.CREATED_CANDIDATE
                    if existing_candidate is None
                    else DiscoveryDecisionType.UPDATED_CANDIDATE
                ),
                timestamp,
                reason=(
                    f"Registered {domain} as a new source candidate."
                    if existing_candidate is None
                    else f"Attached new evidence to source candidate {domain}."
                ),
                confidence=candidate.confidence.level,
                strategy_id=evidence.strategy_id,
                evidence_ids=[evidence.evidence_id],
                candidate_key_value=key,
                human_review_required=True,
            )
        )

        existing_proposal = self._store.get_proposal(key)
        proposal, decision_type = self._build_proposal(
            candidate,
            existing_proposal,
            timestamp,
        )
        self._store.save_proposal(proposal)
        decisions.append(
            self._decision(
                decision_type,
                timestamp,
                reason=proposal.reasons[0],
                confidence=proposal.confidence.level,
                strategy_id=evidence.strategy_id,
                evidence_ids=[evidence.evidence_id],
                candidate_key_value=key,
                human_review_required=True,
            )
        )

    def _build_candidate(
        self,
        evidence: DiscoveryEvidence,
        domain: str,
        key: str,
        existing: SourceCandidate | None,
        timestamp: datetime,
    ) -> SourceCandidate:
        evidence_ids = _merge_unique(
            existing.evidence_ids if existing else [],
            [evidence.evidence_id],
        )
        all_evidence = [self._store.get_evidence(item) for item in evidence_ids]
        confidence = self._assess_candidate_confidence(all_evidence, timestamp)
        return SourceCandidate(
            candidate_key=key,
            canonical_name=existing.canonical_name if existing else evidence.source_name,
            canonical_domain=domain,
            homepage_url=existing.homepage_url if existing else evidence.homepage_url,
            first_discovered_at=(
                existing.first_discovered_at if existing else evidence.observed_at
            ),
            last_observed_at=max(
                existing.last_observed_at if existing else evidence.observed_at,
                evidence.observed_at,
            ),
            evidence_ids=evidence_ids,
            strategy_ids=_merge_unique(
                existing.strategy_ids if existing else [],
                [evidence.strategy_id],
            ),
            access_method_hints=_merge_unique(
                existing.access_method_hints if existing else [],
                [evidence.access_method_hint],
            ),
            connector_id_hints=_merge_unique(
                existing.connector_id_hints if existing else [],
                [evidence.connector_id_hint] if evidence.connector_id_hint else [],
            ),
            capabilities=_merge_unique(
                existing.capabilities if existing else [],
                evidence.capabilities,
            ),
            confidence=confidence,
            status=existing.status if existing else SourceLifecycleStatus.DISCOVERED,
        )

    def _build_proposal(
        self,
        candidate: SourceCandidate,
        existing: ConnectorProposal | None,
        timestamp: datetime,
    ) -> tuple[ConnectorProposal, DiscoveryDecisionType]:
        access_method = min(
            candidate.access_method_hints,
            key=_ACCESS_PRIORITY.index,
        )
        connector_id = (
            candidate.connector_id_hints[0] if len(candidate.connector_id_hints) == 1 else None
        )
        reasons = [
            (
                f"Candidate {candidate.canonical_domain} has "
                f"{len(candidate.evidence_ids)} traceable evidence item(s)."
            ),
            f"Recommended access method: {access_method.value}.",
        ]
        if connector_id is not None:
            reasons.append(f"Existing connector hint: {connector_id}.")

        risks = ["Access permission and current terms require human review."]
        if all(
            item == SourceAccessMethod.PERMITTED_SEARCH for item in candidate.access_method_hints
        ):
            risks.append("Only indirect search evidence is currently available.")
        if len(candidate.connector_id_hints) > 1:
            risks.append("Connector hints conflict and require manual resolution.")

        status = existing.status if existing else SourceLifecycleStatus.PROPOSED
        decision_type = (
            DiscoveryDecisionType.CREATED_PROPOSAL
            if existing is None
            else DiscoveryDecisionType.UPDATED_PROPOSAL
        )
        if (
            existing is not None
            and existing.status in {SourceLifecycleStatus.REJECTED, SourceLifecycleStatus.PAUSED}
            and self._config.proposal_lifecycle.require_new_evidence_to_resuggest
        ):
            status = SourceLifecycleStatus.PROPOSED
            decision_type = DiscoveryDecisionType.RESUGGESTED_WITH_NEW_EVIDENCE

        proposal = ConnectorProposal(
            proposal_id=existing.proposal_id if existing else uuid4(),
            candidate_key=candidate.candidate_key,
            status=status,
            created_at=existing.created_at if existing else timestamp,
            updated_at=timestamp,
            recommended_access_method=access_method,
            recommended_connector_id=connector_id,
            reasons=reasons,
            risks=risks,
            evidence_ids=candidate.evidence_ids,
            confidence=candidate.confidence,
            human_review_required=True,
            automatically_approved=False,
            automatically_enabled=False,
        )
        return proposal, decision_type

    def _assess_candidate_confidence(
        self,
        evidence: list[DiscoveryEvidence],
        timestamp: datetime,
    ) -> ConfidenceAssessment:
        strongest = max(
            (item.confidence_level for item in evidence),
            key=_CONFIDENCE_RANK.__getitem__,
        )
        reasons = [
            f"Strongest evidence was classified as {strongest.value}.",
            f"Assessment used {len(evidence)} evidence item(s).",
        ]
        direct_types = {
            DiscoveryEvidenceType.OFFICIAL_API_DOCUMENTATION,
            DiscoveryEvidenceType.OFFICIAL_COMPANY_LINK,
        }
        if any(item.evidence_type in direct_types for item in evidence):
            strongest = ConfidenceLevel.HIGH
            reasons.append("At least one evidence item came from a direct official source.")
        elif len({item.strategy_id for item in evidence}) > 1:
            reasons.append(
                "Multiple strategies observed the candidate; confidence was preserved "
                "because independent origin was not inferred automatically."
            )

        return ConfidenceAssessment(
            level=strongest,
            reasons=reasons,
            rule_id="source-discovery.confidence-v1",
            rule_revision=self._config.revision,
            assessed_at=timestamp,
        )

    def _decision(
        self,
        decision_type: DiscoveryDecisionType,
        timestamp: datetime,
        *,
        reason: str,
        confidence: ConfidenceLevel,
        strategy_id: str,
        evidence_ids: list[UUID] | None = None,
        candidate_key_value: str | None = None,
        known_source_id: str | None = None,
        human_review_required: bool = False,
    ) -> DiscoveryDecision:
        return DiscoveryDecision(
            decision_type=decision_type,
            decided_at=timestamp,
            rule_id=self.rule_id,
            rule_revision=self._config.revision,
            reason=reason,
            confidence=confidence,
            strategy_id=strategy_id,
            evidence_ids=evidence_ids or [],
            candidate_key=candidate_key_value,
            known_source_id=known_source_id,
            human_review_required=human_review_required,
        )
