# Revisao independente pelo Codex CLI

Ferramenta de engenharia em `src/codex_review/` que submete um intervalo
`base..candidato` ao Codex CLI e valida deterministicamente o parecer. Ela
apoia a secao 6 de [ENGINEERING_WORKFLOW.md](ENGINEERING_WORKFLOW.md) e nao
substitui o julgamento do executor nem do Product Owner: uma resposta valida nao
comprova a correcao tecnica do parecer. Especificacao e decisoes:
[plano](superpowers/plans/2026-11-30-codex-review-integration.md).

A ferramenta nao pertence ao produto: nao importa `job_hunter`, nao entra na
wheel nem na imagem e nao e usada pelo CI.

## Requisitos

- macOS com Codex CLI autenticado (validado com `codex-cli 0.172.0`);
- modelo aprovado: `gpt-5.6-sol`, usado em todas as revisoes da ferramenta
  desde a Missao 13B (evidencia: linha `model:` do `stderr.log` de cada
  `run_dir`). Trocar de modelo exige registrar a troca e o motivo no registro
  do incremento, autorizacao do Product Owner e primeira revisao com esforco
  `high`, com a resposta submetida as mesmas validacoes; o isolamento nao
  depende do modelo, e sim do perfil imposto pelo CLI;
- ambiente de desenvolvimento do repositorio (`.venv`);
- worktree limpa com `HEAD` no candidato e o handoff versionado no candidato.

## Uso

1. Criar o ledger da missao, fora do repositorio, uma unica vez:

```text
.venv/bin/python -m codex_review init \
  --ledger <arquivo-fora-do-repositorio>.jsonl \
  --mission <id-da-missao> \
  --work-record docs/work/<registro>.md \
  --base <sha-base-do-incremento> \
  --authorization "<referencia a autorizacao do Product Owner>" \
  --prior-calls <chamadas-reais-ja-feitas-na-missao> \
  --max-calls <limite-autorizado> --timeout <segundos>
```

2. Executar uma revisao (uma chamada real ao modelo):

```text
.venv/bin/python -m codex_review review \
  --ledger <mesmo-arquivo>.jsonl --mission <id-da-missao> \
  --base <sha-base> --candidate <sha-candidato> \
  --handoff docs/work/<registro>.md \
  --max-calls <mesmo-limite> --timeout <mesmos-segundos> \
  --model <modelo> --reasoning-effort <esforco> [--focus "<foco>"]
```

As opcoes de politica (`--max-calls`, `--max-correction-rounds`, `--timeout`,
`--kill-grace`) precisam ser iguais as do `init`. O padrao de timeout e 180 s;
revisoes reais medidas levaram cerca de 4 minutos, portanto informe um valor
maior. O resultado e um JSON em stdout:

| `status` | Exit code | Significado |
|---|---|---|
| `ACCEPTED` | 0 | parecer valido; ler `verdict`, `response` e `run_dir` |
| `RESPONSE_REJECTED` | 1 | resposta ausente, vazia, antiga, invalida ou incoerente |
| `TIMEOUT` | 3 | processo e subprocessos encerrados no limite |
| `PROCESS_FAILED` | 4 | exit code diferente de zero (por exemplo, autenticacao) |
| `LEDGER_REFUSED`, `CONTEXT_REFUSED`, `SANDBOX_REFUSED`, `REQUEST_REFUSED` | 5 | recusa antes da chamada ao modelo |
| `WORKTREE_CHANGED`, `CLONE_CHANGED` | 6 | integridade violada durante a chamada |

Somente `ACCEPTED` permite seguir. Qualquer outro status interrompe o fluxo e
nunca equivale a aprovacao. A ferramenta nunca repete chamadas: depois de um
resultado nao aceito, de uma reserva sem resultado, do limite de chamadas ou de
3 pareceres `CHANGES_REQUESTED`, ela recusa novas chamadas; a retomada exige
decisao humana registrada e um novo `init`.

## Garantias

- Clone local descartavel do candidato, sem remote e sem arquivos ignorados,
  em diretorio temporario exclusivo por execucao (`run_dir`).
- Comandos do Codex sob o perfil de permissoes `codex-review`: leitura somente
  do runtime, do clone e de um `HOME` dedicado; sem escrita e sem rede; aprovacao
  `never`. O perfil e provado antes de cada chamada por um preflight com
  `codex sandbox`, sem modelo, usando sentinelas ficticios; qualquer divergencia
  recusa a chamada.
- `--ignore-user-config` e `--ignore-rules`: as entradas de confianca e regras
  do usuario nao sao carregadas; candidato com `.codex/` e recusado.
- Processo do Codex com ambiente minimo para autenticar; comandos do agente sem
  variaveis herdadas.
- Snapshot da worktree do executor e do clone (refs, remotes e config) antes
  e depois da chamada. Arquivos ignorados sao comparados somente por metadados
  (tamanho, mtime, ctime, inode e modo), sem ler conteudo privado: isso detecta
  escritas comuns, inclusive sobrescrita de mesmo tamanho com mtime restaurado,
  mas e uma protecao complementar, nao uma garantia absoluta de integridade.
- Numeros nao finitos (por exemplo `1e400`) sao rejeitados no parse estrito;
  `duration_s` do ledger deve ser finito, nao negativo e de no maximo 86400 s.
- Ledger JSONL append-only fora do repositorio (caminho ou symlink dentro dele
  e recusado), com lock exclusivo e reserva gravada com `fsync` antes da
  chamada; ledger malformado recusa a execucao.

## Evidencias de cada execucao

`run_dir` guarda `prompt.txt`, `stdout.log`, `stderr.log`, `response.json`,
`outcome.json`, o schema usado e os logs do preflight. Nada disso entra no
repositorio; o registro do incremento cita apenas status, veredito, duracao e
tokens.

## Testes

A suite normal usa Codex ficticio e repositorios Git temporarios, sem rede e
sem modelo. O teste do sandbox real e opcional e tambem nao chama o modelo:

```text
CODEX_REVIEW_SANDBOX_TESTS=1 .venv/bin/pytest tests/unit/codex_review/test_codex_review_sandbox_real.py
```

## Limitacoes

- Somente macOS: o perfil depende de caminhos e do sandbox do macOS.
- Nao ha limite rigido de tokens ou custo; o CLI nao oferece esse mecanismo.
  Tokens e duracao sao registrados quando o CLI os informa.
- O preflight prova o perfil com `codex sandbox` antes de cada chamada. A
  aplicacao no `codex exec` real foi comprovada em 2026-11-30 com
  `codex-cli 0.172.0` (sentinelas ficticios e log de violacoes do kernel); uma
  nova versao do CLI exige repetir essa verificacao.
- O cabecalho do `codex exec` exibe `sandbox: read-only` mesmo com o perfil
  ativo, e o log textual pode omitir comandos; a evidencia confiavel de negacao
  e o log de violacoes do sandbox do macOS (`log show`, remetente `Sandbox`).
- A confianca `/` em `~/.codex/config.toml` continua afetando o uso interativo
  do Codex fora desta ferramenta.
- Duracao e timeout usam o relogio monotonico, que no macOS nao avanca com o
  sistema em repouso: o timeout limita o tempo acordado, nao o de parede
  (diagnosticado na Missao 16D). Executar as missoes sob a regra de suspensao de
  `AGENTS.md`; esforco e metricas seguem a secao 13 de
  [ENGINEERING_WORKFLOW.md](ENGINEERING_WORKFLOW.md).
