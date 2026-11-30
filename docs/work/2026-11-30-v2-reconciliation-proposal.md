# Proposta de reconciliacao da arquitetura V2 (19B)

- Status: `READY_FOR_REVIEW` (Missao 19, lote 19A e 19B; delta da chamada 1)
- Branch: `agent/saas-mvp`
- Base: `4cfe97943ac0d1c964863bc9670cb8102dd0a14b` (19A publicado com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Preparar a proposta de reconciliacao de `docs/JOB_HUNTER_ARCHITECTURE_V2_PLAN.md`
com a arquitetura vigente, o backlog ordenado e as decisoes estrategicas que
exigem o Product Owner, incorporando os requisitos de navegacao remota,
candidaturas, inteligencia economica e experiencia comercial da Missao 19.
Incremento somente documental; nao substitui ADRs nem altera a sequencia
normativa.

- 2026-11-30 (Missao 19): o Product Owner autorizou um lote (secao 14 do
  workflow), em ordem:
  1. 19A: validacao funcional do `deterministic-scorer-4` com dados ficticios,
     ate 2 chamadas (concluido: [registro](2026-11-30-matching-functional-validation.md));
  2. 19B, este incremento, somente apos 19A concluido com CI verde: proposta de
     reconciliacao, roadmap consolidado proposto e decisoes pendentes, sem
     substituir ADRs nem alterar a sequencia normativa, ate 3 chamadas.
  Orcamento total do lote: 5 chamadas (19A usou 2). Push e verificacao do CI
  autorizados para cada incremento aprovado. O lote nao autoriza merge, deploy,
  servicos, despesas, candidaturas reais nem funcionalidades da V2 nao
  aprovadas, e termina aguardando a aprovacao estrategica do Product Owner.

## Especificacao e criterios de aceite

Sem plano separado (somente documental; propor ADRs e sequencia nao aciona a
secao 5, que se aplica ao incremento que as criar).

1. [Proposta](../superpowers/plans/2026-11-30-v2-reconciliation-proposal.md)
   compara codigo, ADRs, especificacoes e roadmap com o plano V2 e com os
   requisitos da Missao 19.
2. Capacidades classificadas em implementado, parcial, planejado e somente V2,
   com evidencia.
3. Conflitos e decisoes pendentes explicitos, com a regra vigente e uma
   recomendacao; nenhuma decisao tomada.
4. Backlog ordenado por dependencia, valor e risco, com criterios de aceite
   observaveis; Live View como evolucao, nao dependencia do MVP comercial.
5. Nada do que funciona e reescrito; `AGENTS.md`, ADRs e a sequencia normativa
   do roadmap nao sao alterados.

## Gates

Somente documental: `git diff --check`, ASCII, links relativos, SHAs completos,
arquivos alterados somente em `docs/`, e conferencia deterministica das
afirmacoes normativas da proposta contra as fontes (ordem de estrategia em
`AGENTS.md` e `PRODUCT_SPEC` 3.5, regra de entrevistas em `AGENTS.md`, perfil
no ADR-0021, ADR-0019 substituido pelo ADR-0020, 9C3 em andamento), e
conferencia cruzada de cada requisito da Missao 19 contra o backlog. Resultados:
todos conferidos; a conferencia corrigiu, antes da revisao, tres pontos da
minuta (referencia da ordem de estrategia, estado parcial de V2-01 e ausencia da
descoberta real e da interpretacao de formularios no backlog).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 | `4cfe97943ac0d1c964863bc9670cb8102dd0a14b..feaad736a1e5940656fb6d63c68b141c974d416f` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: escopo, gates, sequencia normativa e Live View preservados; F19B-001 a F19B-006 `IMPORTANT` e F19B-007 `MINOR`; 356 s; 112.049 tokens; 16 comandos; runner PID 36856; resposta revalidada |
| 2 | `feaad736a1e5940656fb6d63c68b141c974d416f..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F19B-001 | `IMPORTANT` | Pendencias de V2-01 incompletas (campos da projecao e consolidacao entre publicacoes) | corrigido: linha de V2-01 e criterio do item 2 |
| F19B-002 | `IMPORTANT` | Recipes e Knowledge Registry classificados como parciais sem codigo | corrigido: memoria operacional `R`, recipes e Knowledge Registry `V2` |
| F19B-003 | `IMPORTANT` | Acompanhamento de processos como somente V2 e atribuido a V2-12 | corrigido: registro manual `R` (evolucao posterior), maquina detalhada `V2`; D5 reformulada |
| F19B-004 | `IMPORTANT` | D10 sem fonte para o adiamento da pesquisa comercial; criterios comerciais ausentes | corrigido: coluna vigente, criterios no item 6 e item 18 de monetizacao |
| F19B-005 | `IMPORTANT` | Estimativa de mercado salarial ausente da reconciliacao | corrigido: capacidade `P`, decisao D12 e item 17; a inteligencia economica de custo ganhou mapeamento explicito (secao 5) |
| F19B-006 | `IMPORTANT` | Decisao do navegador remoto em 10G antes das medicoes da Etapa 12 | corrigido: 10G registra a nao escolha; ADR do navegador no item 12, apos as medicoes |
| F19B-007 | `MINOR` | Evidencia da candidatura manual apontava a maquina exploratoria | corrigido: `ManualApplication` em `domain/user_opportunities.py` |

Alem dos findings, a coluna de dependencias do backlog passou a usar somente os
numeros da coluna de ordem.

## Proxima acao

Chamada 2: revisao do delta (esforco `medium`: correcao de findings
confirmados apos revisao `high`, secao 13). Com `APPROVED`, publicar, verificar
o CI e encerrar o lote aguardando a aprovacao estrategica do Product Owner.
