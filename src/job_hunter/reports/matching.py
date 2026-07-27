"""Markdown rendering for one persisted, auditable matching evaluation."""

from __future__ import annotations

from job_hunter.domain.catalog import SourcePostingObservation
from job_hunter.domain.matching import MatchEvaluation


def render_matching_markdown(
    evaluation: MatchEvaluation,
    observation: SourcePostingObservation,
) -> str:
    content = observation.content
    lines = [
        "# Resultado do matching",
        "",
        f"- Vaga: {content.title}",
        f"- Empresa: {content.company}",
        f"- Avaliacao: `{evaluation.evaluation_id}`",
        f"- Requisicao idempotente: `{evaluation.evaluation_request_id}`",
        f"- Score: {evaluation.overall_score:.2f}/100",
        f"- Prioridade: {evaluation.priority.value}",
        f"- Recomendacao: {evaluation.recommendation.value}",
        f"- Revisao humana: {'sim' if evaluation.human_review_required else 'nao'}",
        f"- Avaliada em: {evaluation.evaluated_at.isoformat()}",
        "",
        "## Componentes",
        "",
    ]
    lines.extend(
        f"- {component.component_id}: {component.score:.2f}/100"
        for component in evaluation.score_components
    )
    lines.extend(["", "## Motivos da pontuacao", ""])
    lines.extend(
        (
            f"- `{reason.rule_id}` ({reason.category.value}, {reason.impact:+.2f}): "
            f"{reason.explanation}"
        )
        for reason in evaluation.score_reasons
    )
    _append_section(lines, "Pontos fortes", evaluation.strengths)
    _append_section(lines, "Competencias transferiveis", evaluation.transferable_skills)
    _append_section(lines, "Lacunas", evaluation.gaps)
    _append_section(lines, "Riscos", evaluation.risks)
    _append_section(lines, "Razoes para revisao humana", evaluation.review_reasons)

    matching_input = evaluation.matching_input
    lines.extend(
        [
            "",
            "## Rastreabilidade",
            "",
            f"- Usuario: `{evaluation.user_id}`",
            f"- Oportunidade: `{evaluation.opportunity_id}`",
            f"- Escopo: `{evaluation.opportunity_scope.key}`",
            f"- ResumeVersion: `{matching_input.resume_version_id}`",
            f"- PreferenceVersion: `{matching_input.preference_version_id}`",
            f"- ScoringPolicyVersion: `{matching_input.scoring_policy_version_id}`",
            f"- Algoritmo: `{matching_input.algorithm_version}`",
            f"- Hash da entrada: `{matching_input.input_sha256}`",
            "",
            "### Evidencias",
            "",
        ]
    )
    lines.extend(
        (
            f"- posting `{item.source_posting_id}` / observacao "
            f"`{item.source_posting_observation_id}` / payload `{item.payload_sha256}`"
        )
        for item in matching_input.evidence
    )
    return "\n".join(lines) + "\n"


def _append_section(lines: list[str], title: str, values: tuple[str, ...]) -> None:
    lines.extend(["", f"## {title}", ""])
    if values:
        lines.extend(f"- {value}" for value in values)
    else:
        lines.append("- Nenhum item registrado.")
