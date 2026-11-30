# Integracao de revisao Claude Code + Codex - Plano

**Objetivo:** transformar o mecanismo validado nos smoke tests de 2026-11-30 em
uma ferramenta de engenharia pequena, versionada e testada que submete um
intervalo `base..candidato` ao Codex CLI e valida deterministicamente o parecer
estruturado.

**Fora de escopo:** dominio e runtime do Job Hunter, CI, migrations, banco,
dependencias novas, orquestrador de rodadas, correcao automatica, push, PR,
merge e deploy. A sequencia do produto no `ROADMAP.md` nao muda.

## Estrutura

Pacote `src/codex_review/`, independente de `job_hunter`. Fica sob `src/` para
ser coberto pelos gates existentes (`ruff check src tests`, `mypy src tests`,
`pytest`) sem alterar o CI. Nao entra na wheel (`packages = ["src/job_hunter"]`)
e e excluido da imagem por `.dockerignore`.

| Modulo | Responsabilidade |
|---|---|
| `review_contract.schema.json` | contrato JSON 1.0 (apendice A) |
| `contract.py` | parse estrito e validacao deterministica (apendice B) |
| `policy.py` | politica de execucao e ledger de chamadas |
| `git_context.py` | verificacao de commits, contexto, clone isolado e snapshot |
| `sandbox.py` | perfil de permissoes, ambiente dos comandos e preflight |
| `runner.py` | prompt, argv, subprocess, timeout, logs e resultado |
| `__main__.py` | CLI `python -m codex_review` |

Testes em `tests/unit/codex_review/`, com Codex ficticio (script local) e
repositorios Git temporarios; nenhuma chamada real ao modelo. Instrucoes de uso
em `docs/CODEX_REVIEW.md`.

## Decisoes

1. **Clone isolado.** Cada execucao cria um diretorio temporario exclusivo com
   um clone local descartavel do candidato, sem remote. Arquivos ignorados e
   locais do executor nao existem nesse clone, e a worktree do executor nunca e
   o diretorio de trabalho do Codex.
2. **Fronteira de leitura imposta pelo sandbox.** Os comandos executados pelo
   Codex rodam sob o perfil de permissoes `codex-review`, aplicado por
   `-c default_permissions="codex-review"` e definido por `-c` na linha de
   comando:
   `":minimal" = "read"` (runtime do sistema), `":workspace_roots" = "read"`
   (o clone), `"/Library/Developer/CommandLineTools" = "read"` (Git do macOS),
   o `HOME` dedicado da execucao em `read`, e `":tmpdir"` e `"/private/tmp"` em
   `deny`. Nao ha entrada `write` nem rede: o perfil e somente leitura e mais
   restritivo que `--sandbox read-only`, que no macOS permite leitura de todo o
   disco. `--sandbox` nao e combinado com o perfil porque, segundo a
   documentacao do Codex, ele faz o CLI usar as configuracoes antigas no lugar
   de `default_permissions`.
3. **Preflight do sandbox sem modelo.** Antes de cada chamada, a ferramenta
   executa `codex sandbox --permission-profile codex-review` com o mesmo perfil
   e exige: leitura de um arquivo do clone permitida; leitura de um sentinela
   fora do clone, dentro do diretorio da execucao, negada; escrita no clone
   negada. Qualquer divergencia recusa a chamada. Verificado manualmente em
   2026-11-30 com `codex-cli 0.172.0`: arquivos do repositorio do executor
   (`config/local/`), `~/.codex/config.toml`, `~/.zshrc` e sentinelas
   temporarios negados; clone legivel; escrita e rede negadas.
4. **Ambiente.** O processo do Codex recebe somente `PATH`, `HOME`, `USER`,
   `LOGNAME`, `LANG`, `LC_ALL`, `TMPDIR` e `CODEX_HOME` quando presentes, para
   autenticar. Os comandos do agente recebem
   `shell_environment_policy.inherit = "none"` e somente `PATH` do sistema,
   `HOME` dedicado, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`,
   `GIT_TERMINAL_PROMPT=0`, `PAGER=cat` e `GIT_PAGER=cat`. Variaveis de proxy e
   credenciais nao sao repassadas.
5. **Configuracao do Codex.** Sempre `--ask-for-approval never`, `exec`,
   `--ignore-user-config`, `--ignore-rules`, `--ephemeral`, `--output-schema` e
   `--output-last-message`. `--ignore-user-config` descarta as entradas de
   confianca do `~/.codex/config.toml` (inclusive a raiz `/`), de modo que
   camadas `.codex/` de projeto, hooks, regras e servidores MCP de projeto nao
   sao carregados. Modelo e esforco de raciocinio sao informados pelo operador.
   Nunca `workspace-write`, `danger-full-access` ou opcoes `--dangerously-*`.
6. **Fail-closed de configuracao de projeto.** Candidato com `.codex/` na raiz e
   recusado antes da chamada.
7. **Contexto.** SHAs completos de 40 caracteres; ambos os commits existem;
   base e ancestral estrito do candidato; `HEAD` do executor igual ao
   candidato; worktree sem mudancas rastreadas ou arquivos nao rastreados; o
   handoff existe no candidato.
8. **Resposta fresca.** O arquivo de resposta fica no diretorio novo da
   execucao e nao pode existir antes da chamada. O Codex o cria vazio ao
   iniciar; ele so e aceito se nao estiver vazio e tiver sido modificado depois
   do inicio do processo.
9. **Timeout.** Padrao de 180 s, configuravel; revisoes reais medidas levaram
   cerca de 4 minutos, e o operador informa o valor adequado. O processo roda
   em sessao propria e, no timeout, o grupo inteiro recebe `SIGTERM` e, apos
   tolerancia, `SIGKILL`.
10. **Integridade.** Snapshot da worktree do executor (`HEAD`, `git status
    --porcelain --ignored`, refs, stash) antes e depois; divergencia
    interrompe. O clone tambem precisa continuar limpo e no candidato.
11. **Ledger.** Arquivo JSONL append-only por missao, informado pelo operador
    e fora do repositorio. A primeira linha registra a missao e a politica; uma
    invocacao com missao ou politica diferentes e recusada. Toda linha e
    validada; ledger malformado ou truncado recusa a chamada. A ferramenta
    obtem `flock` exclusivo nao bloqueante sobre o ledger e o mantem ate o fim
    da invocacao; uma segunda invocacao concorrente e recusada. Antes do
    subprocesso, uma reserva e gravada com `fsync`; o resultado e gravado ao
    final. Reserva sem resultado conta como chamada e bloqueia novas chamadas.
    A ferramenta recusa: reservas no limite (padrao 4, configuravel); nova
    chamada depois de resultado nao aceito ou reserva incompleta; mais de 2
    rodadas de correcao (3 pareceres `CHANGES_REQUESTED`); reavaliar o mesmo
    candidato apos `CHANGES_REQUESTED`. Ela nunca repete chamadas.
    Retomada depois de uma recusa exige decisao humana e novo ledger.
    Nao existe limite rigido de tokens ou custo: o CLI nao oferece esse
    mecanismo; tokens e duracao sao registrados quando o CLI os informa.
12. **Validacao.** Apendice B. Resposta valida nao comprova a correcao tecnica
    do parecer.

## Criterios de aceite

1. O schema versionado e identico ao apendice A.
2. O validador aplica todas as regras do apendice B e cada regra tem ao menos um
   caso positivo e um negativo.
3. O argv nao usa shell, contem as opcoes das decisoes 2 e 5 e nunca contem
   `--sandbox`, `workspace-write`, `danger-full-access` ou `--dangerously-*`.
4. Contexto invalido (decisao 7), `.codex/` no candidato e preflight do sandbox
   divergente sao recusados sem iniciar `codex exec`.
5. O Codex ficticio executa no clone isolado, sem remote, sem arquivos
   ignorados do executor e com o ambiente da decisao 4.
6. Resposta ausente, vazia, preexistente ou anterior ao inicio e rejeitada.
7. Timeout encerra o processo e seus subprocessos; exit code diferente de zero e
   falha sem nova tentativa.
8. Alteracao da worktree do executor ou do clone durante a chamada interrompe o
   fluxo.
9. Ledger: a 4a chamada e aceita e a 5a recusada com o limite padrao; invocacao
   concorrente recusada; ledger malformado, truncado ou de outra missao
   recusado; reserva sem resultado bloqueia; resultado nao aceito bloqueia;
   rodadas de correcao e reavaliacao do mesmo candidato limitadas.
10. Duracao, exit code e tokens (quando presentes no log) sao registrados.
11. `codex_review` nao importa `job_hunter` e `job_hunter` nao importa
    `codex_review`.
12. Gates: `ruff check`, `ruff format --check`, `mypy` e `pytest` completo com
    PostgreSQL, sem chamada real ao modelo.

## Revisao

O plano passa pelo Codex antes da implementacao (gatilhos da secao 5 do
workflow: efeito externo - envio de conteudo do repositorio a um provedor de IA
- e tratamento de dados pessoais). A primeira revisao do candidato usa o
mecanismo validado nos smoke tests, nao a ferramenta nova. Revisoes de delta
podem usar a ferramenta nova, com validacao cruzada pelo validador anterior.
Limite da missao: 6 chamadas reais ao Codex (ampliado pelo Product Owner em
2026-11-30).

## Apendice A - JSON Schema 1.0

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CodexReviewResponse",
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "base_sha", "candidate_sha", "verdict",
               "summary", "findings", "limitations"],
  "properties": {
    "schema_version": {"type": "string", "enum": ["1.0"]},
    "base_sha": {"type": "string"},
    "candidate_sha": {"type": "string"},
    "verdict": {"type": "string",
                "enum": ["APPROVED", "CHANGES_REQUESTED", "BLOCKED"]},
    "summary": {"type": "string"},
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["id", "severity", "file", "line", "description",
                     "evidence", "recommended_fix"],
        "properties": {
          "id": {"type": "string"},
          "severity": {"type": "string",
                       "enum": ["BLOCKING", "IMPORTANT", "MINOR"]},
          "file": {"type": "string"},
          "line": {"type": ["integer", "null"]},
          "description": {"type": "string"},
          "evidence": {"type": "string"},
          "recommended_fix": {"type": "string"}
        }
      }
    },
    "limitations": {"type": "array", "items": {"type": "string"}}
  }
}
```

## Apendice B - Regras de validacao

| Regra | Positivo | Negativo |
|---|---|---|
| JSON sintaticamente valido, sem chaves duplicadas em nenhum nivel e sem `NaN`/`Infinity` | resposta canonica | texto truncado; chave `verdict` repetida; `NaN` |
| Campos obrigatorios presentes e nenhum campo extra (raiz e finding) | resposta canonica | campo ausente; campo extra |
| Tipos do apendice A; booleano nao e inteiro | `line` inteiro ou `null` | `line` texto ou booleano |
| `line`, quando inteiro, e maior ou igual a 1 | `line = 1` | `line = 0` |
| `schema_version`, `verdict` e `severity` dentro dos enums | valores do apendice A | `2.0`, `LGTM`, `CRITICAL` |
| `base_sha` e `candidate_sha` com 40 hexadecimais minusculos e iguais aos esperados | SHAs exatos | SHA abreviado ou diferente |
| `id` nao vazio e unico entre findings | `F-1`, `F-2` | `F-1` repetido; `id` vazio |
| `APPROVED` se e somente se nenhum finding `BLOCKING` ou `IMPORTANT` | findings vazios ou somente `MINOR` | `APPROVED` com `BLOCKING` ou `IMPORTANT` |
| `CHANGES_REQUESTED` se e somente se ao menos um finding `BLOCKING` ou `IMPORTANT` | um `IMPORTANT`; `BLOCKING` com `MINOR` | findings vazios; somente `MINOR` |
| `BLOCKED` exige ao menos uma limitacao nao vazia; findings sao livres | uma limitacao com texto | limitacoes vazias ou so com espacos |
| Processo com exit code 0, sem timeout, resposta fresca e nao vazia | execucao normal | timeout; exit code 1; arquivo ausente, vazio ou antigo |
