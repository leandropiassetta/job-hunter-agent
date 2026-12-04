# Proposta de reconciliacao da arquitetura V2 (19B)

- Status: `DONE` (publicado com CI verde); `APPROVED` na Missao 19D, chamada 5;
  decisoes D1 a D12 aprovadas pelo Product Owner na Missao 20
- Branch: `agent/saas-mvp`
- Base: `4cfe97943ac0d1c964863bc9670cb8102dd0a14b` (19A publicado com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `9fe0d2a95f9011c4536dd055c6a7a335a79b9cc4` (Codex, chamada 5)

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
| 2 | `feaad736a1e5940656fb6d63c68b141c974d416f..603c1538a0b71135781fe732bdde9ae0d9c273fc` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: F19B-001 a F19B-007 resolvidos; F19B-008 `IMPORTANT` novo; 90 s; 48.236 tokens; 6 comandos; runner PID 38779; resposta revalidada |
| 5 (Missao 19D) | `e3a4d44718394a99595ec8854e7fbd392737c04c..9fe0d2a95f9011c4536dd055c6a7a335a79b9cc4` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: F19B-008 resolvido; 18 itens e 7 colunas; dependencias, decisoes citadas e pre-condicoes consistentes; registro fiel; 115 s; 28.760 tokens; 4 comandos; runner PID 55835; resposta revalidada |
| 4 (Missao 19C) | `f51079e2119ad7fe4435d1ae890b5d5edd87d485..e3a4d44718394a99595ec8854e7fbd392737c04c` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: F19B-009 resolvido; itens 6, 12 e 14 corrigidos; F19B-008 aberto (item 8 citava D3 no criterio sem a pre-condicao, e o registro afirmava validacao que cobria somente a coluna do titulo); 68 s; 46.158 tokens; 3 comandos; runner PID 52385; resposta revalidada |
| 3 | `603c1538a0b71135781fe732bdde9ae0d9c273fc..f51079e2119ad7fe4435d1ae890b5d5edd87d485` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: dependencias numericas corretas; F19B-008 aberto (item 6 sem a pre-condicao D10; item 12 exigia a propria ADR); F19B-009 `MINOR` novo; 113 s; 41.649 tokens; 5 comandos; runner PID 39754; resposta revalidada |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F19B-001 | `IMPORTANT` | Pendencias de V2-01 incompletas (campos da projecao e consolidacao entre publicacoes) | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (linha de V2-01 e criterio do item 2); encerrado pelo Codex na chamada 2 |
| F19B-002 | `IMPORTANT` | Recipes e Knowledge Registry classificados como parciais sem codigo | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (memoria operacional `R`, recipes e Knowledge Registry `V2`); encerrado pelo Codex na chamada 2 |
| F19B-003 | `IMPORTANT` | Acompanhamento de processos como somente V2 e atribuido a V2-12 | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (registro manual `R` (evolucao posterior), maquina detalhada `V2`; D5 reformulada); encerrado pelo Codex na chamada 2 |
| F19B-004 | `IMPORTANT` | D10 sem fonte para o adiamento da pesquisa comercial; criterios comerciais ausentes | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (coluna vigente, criterios no item 6 e item 18 de monetizacao); encerrado pelo Codex na chamada 2 |
| F19B-005 | `IMPORTANT` | Estimativa de mercado salarial ausente da reconciliacao | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (capacidade `P`, decisao D12 e item 17; a inteligencia economica de custo ganhou mapeamento explicito (secao 5)); encerrado pelo Codex na chamada 2 |
| F19B-006 | `IMPORTANT` | Decisao do navegador remoto em 10G antes das medicoes da Etapa 12 | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (10G registra a nao escolha; ADR do navegador no item 12, apos as medicoes); encerrado pelo Codex na chamada 2 |
| F19B-007 | `MINOR` | Evidencia da candidatura manual apontava a maquina exploratoria | `FIXED 603c1538a0b71135781fe732bdde9ae0d9c273fc` (`ManualApplication` em `domain/user_opportunities.py`); encerrado pelo Codex na chamada 2 |
| F19B-008 | `IMPORTANT` | A coluna "Depende de" ainda misturava gates (ADR, revisao de seguranca, fontes permitidas, pesquisa comercial) com numeros de ordem | corrigido: coluna "Depende de" somente com numeros ou `-` e nova coluna "Pre-condicao" em `f51079e2119ad7fe4435d1ae890b5d5edd87d485`. Chamada 3: item 6 sem a pre-condicao D10 e item 12 circular; confirmado; corrigido no commit que registra este bloqueio (D10 restrita a pesquisa em paralelo, D3 como decisao para elaborar a proposta, D9 explicitada no item 14), validado por script sobre a coluna do titulo; aceito para os itens 6, 12 e 14 na chamada 4. Chamada 4: o item 8 citava D3 no criterio de aceite sem a pre-condicao, nao coberto porque a validacao examinava somente o titulo; confirmado; corrigido no commit que registra este bloqueio (citacao removida do criterio do item 8, requisito textual preservado) e revalidado por script em todas as colunas: 18 itens, 7 colunas, dependencias numericas e anteriores, toda decisao citada em qualquer coluna aparece na pre-condicao, nenhuma pre-condicao circular; `FIXED 9fe0d2a95f9011c4536dd055c6a7a335a79b9cc4`, encerrado pelo Codex na chamada 5 |
| F19B-009 | `MINOR` | Linha em branco tirava F19B-008 da tabela de findings | `FIXED e3a4d44718394a99595ec8854e7fbd392737c04c`; encerrado pelo Codex na chamada 4 |

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | candidato | `high` | 112.049 | 356 s | 16 | 7 |
| 2 | delta | `medium` | 48.236 | 90 s | 6 | 1 |
| 3 | delta | `medium` | 41.649 | 113 s | 5 | 2 |
| 4 | delta (Missao 19C) | `medium` | 46.158 | 68 s | 3 | 1 (ocorrencia restante de F19B-008) |
| 5 | delta (Missao 19D) | `medium` | 28.760 | 115 s | 4 | 0 |
| Total 19B | 5 chamadas | | 276.852 | 743 s | 34 | 11 |

Lote da Missao 19 com as Missoes 19C e 19D: 7 chamadas, 383.431 tokens (19A
106.579; 19B 276.852), 929 s medidos. Intervencoes do Product Owner: a
autorizacao do lote e duas autorizacoes de chamada adicional. Intervencoes do Product Owner: a autorizacao do lote. Metricas do
Claude: indisponiveis no ambiente.

## Retrospectiva

- Os findings de 19B foram de exatidao de classificacao e de consistencia
  interna da tabela, nao de estrategia; a conferencia cruzada feita antes da
  revisao corrigiu tres pontos, mas nao cobriu classificacao por evidencia de
  codigo nem a consistencia de colunas. Uma validacao por script da tabela de
  backlog (dependencias, decisoes citadas e pre-condicoes) e da legenda de
  classificacao contra o codigo, executada antes da primeira chamada, teria
  evitado as chamadas 2 e 3. Destino: secao 12 do workflow (validacao
  deterministica antes de IA), aplicada a documentos estruturados, como
  recomendacao.
- Afirmacoes do proprio executor sobre o resultado de uma correcao ("a coluna
  usa somente numeros", "toda decisao citada aparece na pre-condicao") precisam
  ser verificadas por script que cubra exatamente o que a afirmacao diz; na
  chamada 4 a validacao cobria somente o titulo e a afirmacao valia para a
  linha inteira. Destino: mesma recomendacao.

## Publicacao e CI

- `P = 7650084cce9c5bd68bb982b6550bfba14fbf8337` (`git ls-remote` codigo 0;
  `FETCH_HEAD` igual a `P`); `C = 9fe0d2a95f9011c4536dd055c6a7a335a79b9cc4`
  ancestral estrito de `P` com 1 commit somente deste registro;
- CI `Quality`, execucao `46509384453`, tentativa 1, `completed`/`success`.

## Proxima acao

Nenhuma. Incremento concluido e encerrado como `DONE`.
