"""Markdown rendering for deterministic source-discovery results."""

from uuid import UUID

from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.discovery import DiscoveryEvidence, DiscoveryRunResult


def render_discovery_markdown(
    result: DiscoveryRunResult,
    config: SourceRegistryConfig,
) -> str:
    evidence_by_id: dict[UUID, DiscoveryEvidence] = {
        evidence.evidence_id: evidence for evidence in result.evidence
    }
    error_count = sum(len(batch.errors) for batch in result.batches)
    lines = [
        "# Relatorio ficticio de descoberta de fontes",
        "",
        f"- Registro: {config.registry_id} (revisao {config.revision})",
        f"- Execucao automatica habilitada: {'sim' if config.discovery.enabled else 'nao'}",
        f"- Estrategias executadas: {len(result.batches)}",
        f"- Candidatos consolidados: {len(result.candidates)}",
        f"- Propostas para revisao: {len(result.proposals)}",
        f"- Falhas: {error_count}",
        "",
        "## Candidatos",
        "",
    ]

    if not result.candidates:
        lines.append("Nenhum candidato novo.")
    for candidate in result.candidates:
        lines.extend(
            [
                f"### {candidate.canonical_name}",
                "",
                f"- Dominio: {candidate.canonical_domain}",
                f"- Status: {candidate.status.value}",
                f"- Confianca: {candidate.confidence.level.value}",
                f"- Evidencias: {len(candidate.evidence_ids)}",
                f"- Estrategias: {', '.join(candidate.strategy_ids)}",
                (
                    "- Metodos de acesso sugeridos: "
                    + ", ".join(item.value for item in candidate.access_method_hints)
                ),
                f"- Capacidades: {', '.join(candidate.capabilities) or 'desconhecidas'}",
                "- Origens:",
            ]
        )
        for evidence_id in candidate.evidence_ids:
            evidence = evidence_by_id[evidence_id]
            lines.append(
                f"  - {evidence.evidence_type.value}: {evidence.evidence_url} "
                f"({evidence.observed_at.isoformat()})"
            )
        lines.append("")

    lines.extend(["## Propostas", ""])
    if not result.proposals:
        lines.append("Nenhuma proposta nova.")
    for proposal in result.proposals:
        lines.extend(
            [
                f"### {proposal.candidate_key}",
                "",
                f"- Status: {proposal.status.value}",
                f"- Metodo recomendado: {proposal.recommended_access_method.value}",
                (
                    f"- Conector sugerido: {proposal.recommended_connector_id}"
                    if proposal.recommended_connector_id
                    else "- Conector sugerido: nenhum"
                ),
                "- Revisao humana obrigatoria: sim",
                "- Aprovacao automatica: nao",
                "- Habilitacao automatica: nao",
                "- Motivos:",
                *[f"  - {reason}" for reason in proposal.reasons],
                "- Riscos:",
                *[f"  - {risk}" for risk in proposal.risks],
                "",
            ]
        )

    lines.extend(["## Decisoes da execucao", ""])
    for decision in result.decisions:
        origin_parts: list[str] = []
        if decision.strategy_id is not None:
            origin_parts.append(f"estrategia={decision.strategy_id}")
        if decision.evidence_ids:
            origin_parts.append(
                "evidencias=" + ",".join(str(item) for item in decision.evidence_ids)
            )
        if decision.candidate_key is not None:
            origin_parts.append(f"candidato={decision.candidate_key}")
        if decision.known_source_id is not None:
            origin_parts.append(f"fonte_conhecida={decision.known_source_id}")
        lines.append(
            f"- {decision.decision_type.value}: {decision.reason} "
            f"[regra={decision.rule_id}@{decision.rule_revision}; "
            f"confianca={decision.confidence.value}; origem={'; '.join(origin_parts)}]"
        )
    lines.append("")
    return "\n".join(lines)
