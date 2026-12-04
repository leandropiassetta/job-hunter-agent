"""Render an auditable Markdown report without recalculating scores."""

from datetime import datetime
from decimal import Decimal

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import RuleCategory
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    SalaryReference,
    ScoreEvaluation,
)


def render_markdown_report(
    jobs: list[JobPosting],
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    *,
    generated_at: datetime,
) -> str:
    lines = [
        "# Job Hunter Agent - Relatorio ficticio",
        "",
        "> Este relatorio usa somente empresas, vagas e perfil ficticios.",
        "",
        f"- Gerado em: `{generated_at.isoformat()}`",
        f"- Perfil: `{candidate.profile_id}` versao `{candidate.profile_version}`",
        f"- Regras: `{rules.policy_id}` revisao `{rules.revision}`",
        f"- Vagas consolidadas: `{len(jobs)}`",
        "",
        "## Prioridades",
        "",
        "| Vaga | Empresa | Prioridade | Aderencia | Transferibilidade | Urgencia | Recomendacao |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for job in jobs:
        score = _required_score(job)
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(job.title),
                    _cell(job.company),
                    f"{score.priority_score:.2f}",
                    f"{score.direct_fit_score:.2f}",
                    f"{score.transferability_score:.2f}",
                    f"{score.freshness_score:.2f}",
                    score.recommendation.value,
                ]
            )
            + " |"
        )

    for index, job in enumerate(jobs, start=1):
        score = _required_score(job)
        lines.extend(
            [
                "",
                f"## {index}. {job.title}",
                "",
                f"- Empresa: **{job.company}**",
                (
                    f"- Localidade: {job.location.city}/{job.location.state_code or '-'} "
                    f"({job.work_mode.value})"
                ),
                f"- Senioridade: {job.seniority.value}",
                f"- Status: {job.status.value}",
                (
                    "- Publicacao: "
                    f"{job.published_at.isoformat() if job.published_at else 'desconhecida'}"
                ),
                f"- Prioridade: **{score.priority_score:.2f}/100**",
                "- Potencial de entrevista: " + _interview_indicator(score),
                f"- Recomendacao: **{score.recommendation.value}**",
                (
                    "- Recomendada apesar de stack diferente: "
                    f"{'sim' if score.recommended_despite_stack_difference else 'nao'}"
                ),
                "",
                "### Fontes",
                "",
            ]
        )
        for observation in job.observations:
            lines.append(
                f"- [{observation.source_name}]({observation.original_url}) - "
                f"observada em `{observation.observed_at.isoformat()}`, "
                f"confianca `{observation.source_confidence.value}`"
            )

        lines.extend(["", "### Aderencia direta", ""])
        lines.extend(_bullets(score.direct_matches, "Nenhuma aderencia direta identificada."))
        lines.extend(["", "### Competencias transferiveis", ""])
        lines.extend(
            _bullets(score.transferable_skills, "Nenhuma competencia transferivel identificada.")
        )
        lines.extend(["", "### Lacunas tecnicas", ""])
        lines.extend(_bullets(score.technical_gaps, "Nenhuma lacuna tecnica identificada."))
        lines.extend(["", "### Riscos", ""])
        lines.extend(_bullets(score.risks, "Nenhum risco adicional identificado."))
        lines.extend(["", "### Revisao humana", ""])
        lines.extend(_bullets(score.review_reasons, "Nao exigida pelas regras atuais."))

        lines.extend(
            [
                "",
                "### Motivos da pontuacao",
                "",
                "| Regra | Categoria | Impacto | Explicacao |",
                "| --- | --- | ---: | --- |",
            ]
        )
        for reason in score.reasons:
            lines.append(
                f"| `{_cell(reason.rule_id)}` | {reason.category.value} | "
                f"{reason.impact:.2f} | {_cell(reason.explanation)} |"
            )

        conflicts = [fact for fact in job.consolidated_facts.values() if fact.conflicting_claim_ids]
        lines.extend(["", "### Consolidacao e conflitos", ""])
        if conflicts:
            for fact in conflicts:
                lines.append(
                    f"- `{fact.field_name}`: valor consolidado `{fact.value}`; "
                    f"{len(fact.conflicting_claim_ids)} evidencia(s) conflitante(s); "
                    f"confianca `{fact.confidence.level.value}`."
                )
        else:
            lines.append("- Nenhum conflito entre fontes para os campos consolidados.")

        lines.extend(["", "### Referencias salariais", ""])
        if job.salary_references:
            lines.extend(f"- {_salary_text(reference)}" for reference in job.salary_references)
        else:
            lines.append("- Nenhuma referencia salarial publica encontrada.")

        direct_reasons = [
            reason for reason in score.reasons if reason.category is RuleCategory.DIRECT_FIT
        ]
        if not direct_reasons:
            lines.extend(["", "- Observacao: a aderencia direta nao teve regra positiva."])

    return "\n".join(lines) + "\n"


def _required_score(job: JobPosting) -> ScoreEvaluation:
    if job.score is None:
        raise ValueError(f"job {job.job_id} has not been scored")
    return job.score


def _bullets(values: list[str], empty_message: str) -> list[str]:
    return [f"- {value}" for value in values] if values else [f"- {empty_message}"]


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def _money(value: Decimal) -> str:
    return f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _salary_text(reference: SalaryReference) -> str:
    salary = reference.salary_range
    context = [salary.currency, salary.period.value, salary.contract_type.value]
    if reference.source_id:
        context.append(f"fonte={reference.source_id}")
    return (
        f"`{reference.reference_type.value}`: {_money(salary.minimum)} a "
        f"{_money(salary.maximum)} ({', '.join(context)})"
    )


def _interview_indicator(score: ScoreEvaluation) -> str:
    # ADR-0026: the score is never presented as an interview probability.
    if score.interview_potential_heuristic is None:
        return "nao estimado"
    return f"**{score.interview_potential_heuristic:.2f}/100 (heuristica)**"
