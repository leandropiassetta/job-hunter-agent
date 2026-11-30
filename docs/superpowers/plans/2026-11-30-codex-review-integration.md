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
| `review_contract.schema.json` | contrato JSON versao 1.0, identico ao validado |
| `contract.py` | parse estrito e validacao deterministica do parecer |
| `policy.py` | politica de execucao e ledger de chamadas |
| `git_context.py` | verificacao de commits, contexto, clone isolado e snapshot |
| `runner.py` | prompt, argv, subprocess, timeout, logs e resultado |
| `__main__.py` | CLI `python -m codex_review` |

Testes em `tests/unit/codex_review/`, com Codex ficticio (script local) e
repositorios Git temporarios; nenhuma chamada real ao modelo. Instrucoes de uso
em `docs/CODEX_REVIEW.md`.

## Decisoes

1. **Isolamento da revisao.** O Codex roda em um clone local descartavel do
   candidato, dentro de um diretorio temporario exclusivo por execucao, sem
   remote configurado. Arquivos ignorados e locais do executor (por exemplo
   `config/local/`, `reports/`, `.env`) nao existem nesse clone. A worktree do
   executor nunca e o diretorio de trabalho do Codex.
2. **Configuracao do Codex.** Sempre `--ask-for-approval never`, `exec`,
   `--sandbox read-only`, `--ignore-user-config`, `--ignore-rules`,
   `--output-schema` e `--output-last-message`; `--ephemeral` por padrao.
   `--ignore-user-config` descarta as entradas de confianca do
   `~/.codex/config.toml` (inclusive a raiz `/`), de modo que camadas `.codex/`
   de projeto, hooks, regras e servidores MCP de projeto nao sao carregados.
   Modelo e esforco de raciocinio sao informados pelo operador (`--model`,
   `--reasoning-effort`). Nunca `workspace-write`, `danger-full-access` ou
   bypass.
3. **Fail-closed de configuracao de projeto.** Candidato que contenha `.codex/`
   na raiz e recusado antes da chamada.
4. **Ambiente minimo.** O subprocesso recebe somente variaveis necessarias
   (`PATH`, `HOME`, `USER`, `LOGNAME`, `SHELL`, `LANG`, `LC_ALL`, `TMPDIR`,
   `CODEX_HOME` e variaveis de proxy/certificados quando presentes).
5. **Contexto.** SHAs completos de 40 caracteres; ambos os commits existem;
   base e ancestral estrito do candidato; `HEAD` do executor igual ao
   candidato; worktree sem mudancas rastreadas ou arquivos nao rastreados; o
   handoff existe no candidato.
6. **Resposta fresca.** O arquivo de resposta fica no diretorio novo da
   execucao, nao pode existir antes da chamada e precisa ter sido escrito depois
   do inicio do processo.
7. **Timeout.** Padrao de 180 s, configuravel. O processo roda em sessao propria
   e, no timeout, o grupo inteiro recebe `SIGTERM` e, apos tolerancia,
   `SIGKILL`.
8. **Integridade.** Snapshot da worktree do executor (`HEAD`, `git status
   --porcelain --ignored`, refs) antes e depois; divergencia interrompe. O
   clone tambem precisa continuar limpo e no candidato.
9. **Limites.** Ledger JSONL informado pelo operador registra cada chamada real.
   A ferramenta recusa: mais de 4 chamadas no ledger; nova chamada depois de
   resultado nao aceito (timeout, falha, resposta invalida); mais de 2 rodadas de
   correcao (3 pareceres `CHANGES_REQUESTED`); reavaliar o mesmo candidato apos
   `CHANGES_REQUESTED`. Ela nunca repete chamadas. Nao existe limite rigido de
   tokens ou custo: o CLI nao oferece esse mecanismo; tokens e duracao sao
   registrados quando o CLI os informa.
10. **Validacao.** Contrato 1.0 com as regras aprovadas pelo Product Owner em
    2026-11-30: `APPROVED` sem `BLOCKING`/`IMPORTANT`; `CHANGES_REQUESTED` com
    ao menos um; `BLOCKED` com ao menos uma limitacao nao vazia. Tambem: chaves
    JSON duplicadas, `NaN`/`Infinity`, campos inesperados, tipos, SHAs exatos,
    ids unicos e `line` inteiro positivo ou nulo. Resposta valida nao comprova a
    correcao tecnica do parecer.

## Criterios de aceite

1. O schema preserva campos, tipos, enums e `additionalProperties: false` do
   contrato 1.0 validado.
2. O validador rejeita: JSON invalido, chave duplicada, `NaN`, campo ausente ou
   inesperado (raiz e finding), tipo incorreto, booleano como inteiro, SHA
   incorreto ou abreviado, veredito ou severidade desconhecidos, id duplicado,
   `line` menor que 1, e as tres regras de coerencia.
3. O argv nao usa shell e contem as opcoes da decisao 2; nunca contem
   `workspace-write`, `danger-full-access` ou opcoes `--dangerously-*`.
4. A ferramenta recusa contexto invalido (decisao 5) e `.codex/` no candidato
   sem iniciar o Codex.
5. O Codex ficticio executa no clone isolado, sem remote, sem arquivos ignorados
   do executor e com ambiente minimo.
6. Resposta ausente, preexistente ou anterior ao inicio da execucao e rejeitada.
7. Timeout encerra o processo e seus subprocessos; exit code diferente de zero e
   falha sem nova tentativa.
8. Alteracao da worktree do executor ou do clone durante a chamada interrompe o
   fluxo.
9. Os limites da decisao 9 sao aplicados pelo ledger.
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
Limite da missao: 4 chamadas reais ao Codex.
