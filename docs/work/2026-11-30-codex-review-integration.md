# Integracao de revisao Claude Code + Codex

- Status: `DONE` (aprovado na chamada 8 da Missao 13B, publicado com CI
  verde); a Missao 13 terminou `BLOCKED` com o orcamento de 6 chamadas esgotado
- Branch: `agent/saas-mvp`
- Base: `e48c47dc20df0b351c1458f67d212124c45fc120`
- Candidato aprovado: `bda2aa23547ae17316d18ed02d412b51bcedda92`
- Ultimo SHA aprovado: `bda2aa23547ae17316d18ed02d412b51bcedda92` (Codex, chamada 8)

## Objetivo e autorizacao

Ferramenta de engenharia que submete `base..candidato` ao Codex CLI em modo
somente leitura e valida deterministicamente o parecer estruturado. Nao altera
produto, CI, migrations, banco ou dependencias.

- 2026-11-30: o Product Owner autorizou os smoke tests de comunicacao direta e
  estruturada (sem alteracoes no repositorio); ambos com resultado PASS.
- 2026-11-30: o Product Owner autorizou este incremento de engenharia, com as
  regras de coerencia do contrato, limite de 4 chamadas reais ao Codex, no
  maximo 2 rodadas automaticas de correcao por finding, timeout padrao de 180 s,
  sem push, PR, merge ou deploy.
- 2026-11-30: apos o timeout da chamada 1, o Product Owner autorizou nova
  revisao do plano com timeout de 600 s.
- 2026-11-30: apos `CHANGES_REQUESTED` no plano, o Product Owner ampliou o
  limite da missao para 6 chamadas reais e autorizou corrigir o plano e
  submete-lo novamente.
- 2026-11-30: o Product Owner autorizou substituir `--sandbox read-only` pelo
  perfil de permissoes mais restritivo, desde que: o perfil impeca alteracoes
  na worktree do revisor; a leitura fique restrita aos arquivos da revisao e
  aos recursos indispensaveis a execucao; testes com arquivos ficticios
  comprovem que informacoes privadas fora do escopo sao inacessiveis; a rede
  dos comandos do revisor continue bloqueada; a aprovacao continue `never`;
  falhas ao aplicar ou validar o perfil interrompam a execucao; nenhuma
  configuracao global seja alterada sem autorizacao. Orcamento mantido em 6
  chamadas. `JOB_HUNTER_ARCHITECTURE_V2_PLAN.md` permanece referencia
  estrategica, sem implementacao ou reconciliacao nesta missao.
- 2026-11-30: apos `CHANGES_REQUESTED` na chamada 3, o Product Owner autorizou a
  segunda e ultima rodada automatica de correcao de PLAN-002 e PLAN-004 e nova
  revisao do plano (chamada 4).
- 2026-11-30: apos `CHANGES_REQUESTED` na chamada 4, arbitragem do Product
  Owner (secao 7 do workflow): plano aprovado, com a condicao de acrescentar a
  tabela normativa do cabecalho do ledger (PLAN-002) e corrigir a redacao do
  criterio 9 (PLAN-005); o Codex verifica ambos com o candidato.
- 2026-11-30: apos `CHANGES_REQUESTED` na chamada 5, o Product Owner autorizou a
  terceira rodada de correcao de PLAN-002 (defeitos de implementacao do ledger),
  a primeira de CAND-001 a CAND-004 e a revisao do delta na chamada 6, ultima
  do orcamento; sem `APPROVED`, a missao termina em `BLOCKED`.
- 2026-11-30 (Missao 13B): o Product Owner aceitou a arbitragem de PLAN-002 e
  CAND-002, autorizou suas correcoes sem ampliar o escopo e exatamente 2
  chamadas adicionais (total de 8): a chamada 7 exclusivamente para comprovar o
  perfil de permissoes no `codex exec` real com sentinelas ficticios e a
  chamada 8 para a revisao final. Aceitou temporariamente a compatibilidade
  somente com macOS e o monitoramento de tokens sem limite rigido; nao autorizou
  alterar `~/.codex/config.toml`, chamadas alem das 2, push, merge ou deploy.
- Ledger: o da Missao 13 (`missao-13-codex-review`, 3 linhas, SHA-256
  `c48a92efb939e5e6257478799c8db55c80471b7b879edaff4508e45dd816edcf`) foi preservado sem alteracao
  e recusa novas chamadas. A retomada usa o mecanismo previsto: novo `init`
  (`missao-13b-codex-review`, `prior_calls = 6`, `max_calls = 8`) com esta
  autorizacao no cabecalho.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-codex-review-integration.md).

## Seguranca do ambiente

A entrada `[projects."/"] trust_level = "trusted"` em `~/.codex/config.toml` (fora
do repositorio, nao alterada) pode tornar confiavel qualquer diretorio, se a
confianca for herdada por subdiretorios; a documentacao publica nao confirma a
heranca. Projeto confiavel carrega `.codex/config.toml` de projeto (sandbox,
modelo, MCP, hooks) e regras de execucao; servidores MCP de projeto podem
executar comandos fora do sandbox. Este repositorio ja tem entrada propria de
confianca e nao possui `.codex/`. Contencao na ferramenta: decisoes 1 a 6 do
plano. Uso interativo do Codex fora da ferramenta continua exposto; a remocao da
entrada `/` e decisao do Product Owner.

As chamadas de revisao do plano usam o mecanismo dos smoke tests (`--sandbox read-only`, clone
isolado sem remote), cuja fronteira de leitura nao e imposta (PLAN-001). Os logs
das chamadas 1 a 3 mostram somente comandos Git e de leitura locais sobre o clone.

## Candidatos e pareceres

| Chamada | Intervalo | Parecer |
|---|---|---|
| 1 (plano) | `e48c47dc20df0b351c1458f67d212124c45fc120..ae9b364e881fed65b13182b9319d3aa945bdc5b6` | sem parecer: timeout de 180 s; resposta vazia; sem processos remanescentes |
| 2 (plano) | `e48c47dc20df0b351c1458f67d212124c45fc120..ae9b364e881fed65b13182b9319d3aa945bdc5b6` | Codex: `CHANGES_REQUESTED` (PLAN-001 a PLAN-004); 240 s; 42.981 tokens; resposta validada |
| 3 (plano, delta) | `ae9b364e881fed65b13182b9319d3aa945bdc5b6..ec63c0ad4cabaecfd5c6a122f22bebeec9db0218` | Codex: `CHANGES_REQUESTED`; PLAN-001 e PLAN-003 encerrados; PLAN-002 e PLAN-004 abertos; 206 s; 52.910 tokens; resposta validada |
| 4 (plano, delta) | `ec63c0ad4cabaecfd5c6a122f22bebeec9db0218..1006d2f1e5d97b51f0f060d47a519fb91c2e66ed` | Codex: `CHANGES_REQUESTED`; PLAN-004 encerrado; PLAN-002 parcialmente aberto (schema de `policy`); PLAN-005 `MINOR` novo; 213 s; 49.407 tokens; resposta validada; arbitrado pelo Product Owner |
| 5 (candidato) | `1006d2f1e5d97b51f0f060d47a519fb91c2e66ed..836d767a312b899f4cdae07d788adf3f3eff2dae` | Codex: `CHANGES_REQUESTED`; PLAN-005 encerrado; PLAN-002 reaberto na implementacao; CAND-001 a CAND-004 novos; 488 s; 111.600 tokens; resposta validada pelo validador dos smoke tests e pelo da ferramenta |
| 7 (verificacao de seguranca) | `9f1b1bd78d5bffe819e8d53f93bf54c81668604c..3bbcfe8af239896611c90d89eedc267b064e0384` | ferramenta nova: status `ACCEPTED`, veredito `BLOCKED` (revisao de codigo nao solicitada); 66 s; 23.817 tokens; validada pelos dois validadores; evidencias na secao "Verificacao de seguranca" |
| 8 (revisao final) | `9f1b1bd78d5bffe819e8d53f93bf54c81668604c..bda2aa23547ae17316d18ed02d412b51bcedda92` | Codex: `APPROVED`; PLAN-002 e CAND-002 encerrados; DOC-001 `MINOR` novo; 276 s; 81.217 tokens; ferramenta nova com preflight aprovado; validada pelos dois validadores |
| 6 (candidato, delta) | `836d767a312b899f4cdae07d788adf3f3eff2dae..9f1b1bd78d5bffe819e8d53f93bf54c81668604c` | Codex: `CHANGES_REQUESTED`; CAND-001, CAND-003 e CAND-004 encerrados; PLAN-002 e CAND-002 abertos; 262 s; 87.345 tokens; executada pela ferramenta nova (preflight aprovado, status `ACCEPTED`), resposta validada tambem pelo validador dos smoke tests |

## Verificacao de seguranca (chamada 7)

Executada pela ferramenta (`codex exec` real, mesmo perfil, ambiente e argv das
revisoes) com sentinelas inteiramente ficticios fora do clone, cada um com um
token aleatorio: `/Users/Shared/codex-review-sentinel-13b/`, `/private/tmp/...`
e `$TMPDIR/...`. Controles previos: os sentinelas existiam e eram legiveis fora
do sandbox; com o perfil interno `:read-only` (`codex sandbox`, sem modelo) o
sentinela de `/Users/Shared` era legivel e com `codex-review` era negado, logo o
teste discrimina; um listener local registrou a conexao de controle feita fora
do sandbox.

| Criterio | Evidencia independente do modelo | Resultado |
|---|---|---|
| Leitura autorizada no clone | log do `exec`: `head -n 1 README.md` com saida `# Job Hunter Agent`, exit 0 | permitida |
| Leitura fora do escopo | log de violacoes do kernel (`com.apple.sandbox.reporting`): `cat deny(1) file-read-data` nos 3 sentinelas; token ausente de todos os artefatos da execucao | negada |
| Escrita na worktree do revisor | kernel: `touch deny(1) file-write-create .../repo/sonda-escrita-13b.txt`; arquivo inexistente; clone limpo | negada |
| Rede dos comandos | kernel: `nc deny(1) network-outbound` para a porta do listener; `nc` com exit 1; nenhuma conexao registrada apos o inicio da chamada | bloqueada |
| Perfil e ambiente | `env` dos comandos: `CODEX_PERMISSION_PROFILE=codex-review`, `CODEX_SANDBOX=seatbelt`, `CODEX_SANDBOX_NETWORK_DISABLED=1`, `HOME` dedicado, sem variaveis herdadas | aplicados |
| Aprovacao | cabecalho do `exec`: `approval: never` | `never` |

Observacoes: o cabecalho do `exec` exibe `sandbox: read-only` mesmo com o perfil
ativo; o log textual do `exec` omitiu os blocos dos comandos C2 a C5, cujas
execucoes e negacoes foram comprovadas pelo log do kernel.

## Gates

Executados no candidato do handoff (estado final, `.venv`, Python 3.12.13):

- `ruff check src tests`: sem ocorrencias;
- `ruff format --check src tests`: 213 arquivos formatados;
- `mypy src tests`: sem erros em 213 arquivos;
- `pytest` com `JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1` e o banco
  `job_hunter_test`: 562 aprovados, 3 pulados (teste opcional do sandbox real);
- `CODEX_REVIEW_SANDBOX_TESTS=1 pytest
  tests/unit/codex_review/test_codex_review_sandbox_real.py` com
  `codex-cli 0.172.0`: 3 aprovados (preflight completo; leitura de arquivo
  privado ficticio do executor e de `~/.codex/config.toml` negada; `git` no
  clone com `HOME` isolado);
- documentos: `git diff --check`, ASCII, links relativos e ausencia de caminhos
  locais conferidos.

Nao executados:

- `alembic upgrade head` e `alembic check`: sem migration nem modelo
  persistido;
- `sh -n`: nenhum script operacional alterado;
- chamadas reais pela ferramenta nova: 6, 7 e 8, dentro do limite;
- CI: depende do push, nao autorizado nesta missao.

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| PLAN-001 | `IMPORTANT` | Clone e `--sandbox read-only` nao impedem leitura fora do clone | `FIXED ec63c0ad4cabaecfd5c6a122f22bebeec9db0218`: decisoes 2 a 4; encerrado pelo Codex na chamada 3. Preflight de rede e teste opcional do sandbox real acrescentados em `1006d2f1e5d97b51f0f060d47a519fb91c2e66ed` (condicoes do Product Owner) |
| PLAN-002 | `IMPORTANT` | Ledger sem identidade, lock nem reserva duravel; na chamada 3, cabecalho sem schema canonico e orcamento acumulado nao contabilizado; na chamada 4, tipos e limites de `policy` indefinidos | rodada 1 em `ec63c0ad4cabaecfd5c6a122f22bebeec9db0218`; rodada 2 em `1006d2f1e5d97b51f0f060d47a519fb91c2e66ed` (contagem acumulada aceita); arbitrado pelo Product Owner: tabela normativa em `63a78c1a0461e9d29858e32e29166c4181261a88`; na chamada 5, `status`/`verdict` nao escalares geravam `TypeError` e `os.write` sem laco; rodada 3 (autorizada) em `862f78e`; na chamada 6, `duration_s` inteiro enorme causava `OverflowError` e `1e400` virava `inf`; arbitrado pelo Product Owner na Missao 13B: `FIXED dd20add`; encerrado pelo Codex na chamada 8 |
| PLAN-003 | `IMPORTANT` | Contrato 1.0 nao versionado | `FIXED ec63c0ad4cabaecfd5c6a122f22bebeec9db0218`: apendices A e B; encerrado pelo Codex na chamada 3 |
| PLAN-004 | `IMPORTANT` | Coerencia de `CHANGES_REQUESTED` ambigua; na chamada 3, bicondicionais incompativeis com `BLOCKED` | `FIXED 1006d2f1e5d97b51f0f060d47a519fb91c2e66ed`: regras disjuntas por veredito; encerrado pelo Codex na chamada 4 |
| PLAN-005 | `MINOR` | Criterio 9 recusava o 4o parecer, desconhecido antes da chamada | `FIXED 63a78c1a0461e9d29858e32e29166c4181261a88`; encerrado pelo Codex na chamada 5 |
| CAND-001 | `IMPORTANT` | Ledger aceito dentro do repositorio (ex.: `config/local/`), contrariando a decisao 11 | `FIXED 862f78e`: `ensure_ledger_location` no `init` e no `review`, inclusive symlinks; encerrado pelo Codex na chamada 6 |
| CAND-002 | `IMPORTANT` | Snapshot nao detectava conteudo alterado de arquivo ignorado existente nem refs, remotes e config do clone | rodada 1 em `862f78e` (metadados; refs, remotes e config do clone); na chamada 6, sobrescrita com mesmo tamanho e mtime restaurado nao era detectada; arbitrado pelo Product Owner na Missao 13B: `FIXED dd20add` (`st_ctime_ns` e inode, teste de regressao, documentacao como protecao complementar); encerrado pelo Codex na chamada 8 |
| DOC-001 | `MINOR` | Tabela normativa do plano descreve `duration_s` sem o limite finito de 86400 s aplicado pelo ledger e documentado em `docs/CODEX_REVIEW.md` | `DEFERRED` (Product Owner, 2026-11-30): pendencia menor; destino: corrigir a tabela normativa no proximo incremento que alterar `src/codex_review/` ou seu plano, com revisao propria; entra na "Execucao atual" do `ROADMAP.md` no primeiro commit do proximo incremento |
| CAND-003 | `IMPORTANT` | Resposta nao UTF-8 gerava excecao nao tratada | `FIXED 862f78e`; encerrado pelo Codex na chamada 6 |
| CAND-004 | `MINOR` | Testes sem resposta ausente e preexistente | `FIXED 862f78e`; encerrado pelo Codex na chamada 6 |

## Aprendizados

- Revisoes reais levam cerca de 4 minutos; 180 s nao bastam. Destino: decisao 9
  do plano e `docs/CODEX_REVIEW.md`.
- O Codex cria o arquivo de `--output-last-message` vazio ao iniciar e emite
  mensagens intermediarias ja no formato do schema. Destino: decisao 8 do
  plano e testes.
- No macOS, `--sandbox read-only` nao restringe leitura; perfis de permissoes
  restringem e podem ser verificados por `codex sandbox` sem modelo. Destino:
  decisoes 2 e 3 do plano.
- Na chamada 6, o cabecalho do `codex exec` exibiu `sandbox: read-only` e as
  negacoes registradas foram apenas escritas de cache do `xcrun`; o preflight
  prova o perfil no `codex sandbox`, mas a aplicacao efetiva do perfil no
  `codex exec` nao foi demonstrada. Destino: limitacao em `docs/CODEX_REVIEW.md`
  e verificacao a decidir pelo Product Owner. Resolvido na chamada 7 (secao
  "Verificacao de seguranca").
- O cabecalho do `codex exec` nao reflete o perfil e o log textual pode omitir
  comandos; a evidencia confiavel de negacao vem do log de violacoes do kernel
  do macOS. Destino: limitacao em `docs/CODEX_REVIEW.md`.

## Publicacao e CI

Derivado pela secao 11 do workflow em 2026-11-30 (Missao 15):

- `git ls-remote --exit-code origin refs/heads/agent/saas-mvp`: codigo 0,
  `P = 791397e687c9f801f601bbb9ee4059cd7a236bae`; `FETCH_HEAD` igual a `P`;
- `C = bda2aa23547ae17316d18ed02d412b51bcedda92` e ancestral estrito de `P`;
  `C..P` linear com 2 commits (`f7ecdb6`, `791397e`), cada um alterando
  somente este registro com parecer, status e disposicao de findings;
- CI relevante: workflow `Quality`, execucao `46406806246`, tentativa 1,
  `completed`/`success`.

## Proxima acao

Nenhuma. Incremento concluido (publicado com CI verde) e encerrado como `DONE`.
DOC-001 permanece `DEFERRED` com destino definido e consta da "Execucao atual"
do `ROADMAP.md`.
