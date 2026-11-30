# Workflow de engenharia

Protocolo operacional entre Claude Code, Codex e Product Owner. As regras
permanentes do produto ficam em [AGENTS.md](../AGENTS.md); este documento nao as
repete.

## 1. Papeis

Claude Code (executor):

- planeja o incremento e seus criterios de aceite;
- implementa, executa testes e corrige findings confirmados;
- atualiza a documentacao e registra evidencias e aprendizados;
- integra e publica alteracoes aprovadas.

Codex (revisor independente):

- revisa sem receber a conclusao do executor como premissa;
- questiona premissas e verifica criterios de aceite;
- reproduz comportamentos relevantes;
- identifica regressoes, riscos e complexidade desnecessaria;
- emite parecer vinculado ao SHA candidato;
- nao escreve na worktree do executor.

Product Owner:

- aprova mudancas estrategicas e autoriza operacoes externas;
- resolve conflitos de escopo e arbitra divergencias persistentes.

## 2. Fontes de verdade

| Conteudo | Fonte |
|---|---|
| Instrucoes permanentes | `AGENTS.md` |
| Estado, sequencia e execucao atual | `docs/ROADMAP.md` |
| Protocolo operacional | este documento |
| Decisoes arquiteturais | `docs/adr/` |
| Especificacoes e planos | `docs/superpowers/` |
| Registro curto por incremento | `docs/work/` |

`.superpowers/sdd/`, memorias de agentes, conversas anteriores e arquivos fora
do repositorio sao apoio local de execucao, nunca fonte normativa. Uma
especificacao que exista somente nesses locais deve ser versionada antes de
orientar um incremento.

Aprendizado duradouro vai, conforme sua natureza, para codigo e testes, ADR,
regra em `AGENTS.md` ou limitacao conhecida da etapa no `ROADMAP.md`. O
registro do incremento apenas aponta o destino.

## 3. Recuperacao de contexto

Em uma sessao nova, sem memoria de conversas anteriores:

1. `git status`, `git branch --show-current` e `git log --oneline -10`.
2. Instrucoes permanentes: `AGENTS.md`.
3. Etapa vigente, registro ativo e proxima acao autorizada: secao "Execucao
   atual" do `docs/ROADMAP.md`.
4. No registro ativo em `docs/work/`: especificacao ativa, ultimo SHA aprovado,
   candidato em revisao, findings pendentes e status.
5. Se o registro estiver `APPROVED` ou `PUBLISHED` sem `DONE`, derivar o estado
   efetivo pela secao 11, sem depender de um incremento futuro.
6. Ler da especificacao, dos ADRs e do codigo somente o necessario para a
   proxima acao.

Se o registro divergir do Git, prevalece o Git; corrigir o registro antes de
continuar.

## 4. Ciclo do incremento

1. Recuperar contexto (secao 3).
2. Selecionar o incremento autorizado no `ROADMAP.md`.
3. Elaborar plano e criterios de aceite em `docs/superpowers/` e abrir o
   registro com o SHA base.
4. Submeter o plano ao Codex quando houver gatilho obrigatorio (secao 5).
5. Implementar e testar. O Superpowers continua disponivel para as tarefas
   internas do Claude, incluindo TDD e revisoes por tarefa.
6. Criar commits locais.
7. Registrar evidencias e preparar o handoff (secao 6).
8. Submeter o candidato ao Codex.
9. Corrigir findings confirmados.
10. Submeter o delta a revisao.
11. Publicar (push) apos parecer `APPROVED`.
12. Verificar o CI no GitHub Actions para o SHA publicado (secao 11).
13. Consolidar o aprendizado nos destinos da secao 2.
14. Avancar para a proxima acao autorizada.

O Codex revisa incrementos integrados e nao repete as revisoes internas de cada
tarefa do Superpowers.

## 5. Gatilhos obrigatorios de revisao do plano

O plano passa pelo Codex antes da implementacao quando houver:

- criacao ou substituicao de ADR;
- alteracao da sequencia aprovada do roadmap;
- mudanca de schema persistido ou migration;
- alteracao da politica de scoring;
- autenticacao, identidade, sessao ou isolamento entre usuarios;
- introducao de dependencias;
- novos conectores ou efeitos externos;
- tratamento de segredos ou dados pessoais;
- desvio material do plano aprovado;
- criterios de aceite materialmente ambiguos.

Sem gatilho, o plano segue direto para implementacao e o Codex o avalia junto
com o candidato.

## 6. Handoff e parecer

O handoff para o Codex informa:

- SHA completo da base e do candidato;
- especificacao e criterios de aceite;
- foco da revisao e riscos conhecidos;
- gates executados com resultados e gates nao executados com justificativa;
- findings pendentes de rodadas anteriores.

O parecer do Codex declara o intervalo `base..candidato` revisado e um veredito:
`APPROVED` ou `CHANGES_REQUESTED`.

Validade do parecer:

- um commit posterior somente de registro de evidencias em `docs/work/` nao
  invalida o parecer, desde que seu diff confirme esse escopo;
- alteracoes de codigo, configuracao, especificacao, criterios de aceite ou
  gates exigem revisao do delta `candidato..novo-candidato`;
- o registro nunca precisa conter o SHA do commit que o introduz: o SHA do
  candidato vai no handoff e entra no registro no commit de evidencias
  seguinte;
- o resultado do CI fica no GitHub Actions; nao criar commits apenas para
  registra-lo.

## 7. Findings

| Severidade | Uso |
|---|---|
| `BLOCKING` | violacao de invariante critica, falha em gate obrigatorio ou ausencia de evidencia indispensavel |
| `IMPORTANT` | comportamento incorreto, regressao material ou criterio de aceite descumprido |
| `MINOR` | clareza, manutencao ou cobertura complementar |

Cada finding tem identificador, evidencia, referencia (`arquivo:linha` ou
comando), impacto e disposicao: `FIXED <sha>`, `DISPUTED` com evidencia,
`DEFERRED` com destino no roadmap ou `PENDING`.

O executor verifica cada finding antes de corrigir. Depois de duas rodadas de
correcao sobre o mesmo finding sem acordo, a divergencia vai ao Product Owner.
Nao ha ciclos ilimitados de revisao ou refatoracao. `BLOCKING` e `IMPORTANT`
pendentes impedem `APPROVED`.

## 8. Git

- Trabalhar sequencialmente na branch atual.
- Usar worktrees isoladas quando houver concorrencia ou necessidade de checkout
  independente; dois agentes nunca escrevem na mesma worktree.
- Registrar SHAs completos.
- Push somente apos `APPROVED` do Codex; publicacao antecipada exige
  autorizacao especifica do Product Owner.
- Pull request, merge e deploy exigem solicitacao especifica.

## 9. Quality gates

Incrementos comportamentais, conforme `.github/workflows/quality.yml`:

- `ruff check src tests`, `ruff format --check src tests` e `mypy src tests`;
- `pytest` com `JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1`, registrando aprovados e
  pulados;
- `alembic upgrade head` e `alembic check` quando houver migration ou mudanca
  de modelo persistido;
- `sh -n` nos scripts operacionais alterados;
- CI verde no SHA publicado, que tambem cobre imagens e drill de backup.

Testes PostgreSQL concorrentes exigem bancos descartaveis isolados ou execucao
serializada; nunca apontar testes para o banco `job_hunter`.

Incrementos somente documentais:

- `git diff --check`;
- lista de arquivos alterados restrita ao escopo autorizado;
- links e referencias validos;
- preservacao das regras de `AGENTS.md` quando ele for alterado;
- consistencia entre os documentos afetados.

Todo gate nao executado e registrado com sua justificativa.

## 10. Registro do incremento

Arquivo `docs/work/AAAA-MM-DD-<slug>.md`, com o mesmo slug do plano quando
houver. Deve ser curto e conter:

- status: `PLANNING`, `PLAN_REVIEW`, `IMPLEMENTING`, `READY_FOR_REVIEW`,
  `CHANGES_REQUESTED`, `APPROVED`, `PUBLISHED`, `DONE` ou `BLOCKED` com motivo;
- objetivo, escopo autorizado e autorizacoes do Product Owner com data;
- especificacao e criterios de aceite, por referencia;
- SHA base, candidatos e pareceres com intervalo e veredito;
- gates executados e nao executados;
- findings e disposicoes;
- aprendizados com o destino de cada um;
- proxima acao.

O parecer `APPROVED` entra no registro em commit somente de evidencias, antes
do push. A conclusao efetiva e derivada pela secao 11; o `DONE` formal entra no
proximo commit previsto que altere o registro ou o roadmap, normalmente o
primeiro do incremento seguinte, junto com a atualizacao da "Execucao atual".

## 11. Publicacao, CI e conclusao

O CI obrigatorio e o workflow `Quality` (`.github/workflows/quality.yml`). Ele
deve estar verde no SHA publicado para concluir qualquer incremento, inclusive
documental.

Para derivar o estado efetivo, inclusive em sessao nova:

1. Identificar o SHA publicado com `git fetch origin` e
   `git rev-parse origin/<branch>`.
2. Confirmar que ele e o candidato aprovado ou que
   `git diff --name-only <candidato>..<publicado>` lista somente o registro em
   `docs/work/`.
3. Consultar o CI desse SHA com `gh run list --commit <sha> --workflow Quality`.

| Situacao | Estado efetivo | Proxima acao |
|---|---|---|
| `APPROVED`, ainda nao publicado | aprovado | registrar o parecer, se faltar, e publicar |
| Publicado, CI pendente | aberto | aguardar o CI |
| Publicado, CI verde | concluido | aguardar autorizacao do Product Owner para o proximo incremento |
| Publicado, CI vermelho | aberto e bloqueado | investigar a falha |
| CI impossivel de consultar | nao verificado | nao presumir sucesso; informar o Product Owner |
| Publicado difere do aprovado alem do registro | nao verificado | parar e informar o Product Owner |

Regras:

- CI verde conclui o incremento sem exigir commit; o `DONE` formal segue a
  secao 10.
- CI vermelho impede a conclusao e exige investigacao da causa antes de
  qualquer correcao.
- Falha transitoria de infraestrutura, sem relacao com o diff, pode justificar
  nova execucao no mesmo SHA (`gh run rerun <run-id>`), com evidencia: run
  original, passo que falhou, motivo da classificacao e run da nova execucao.
- Correcao material exige novo commit, gates locais aplicaveis e revisao do
  delta pelo Codex antes de novo push.
- Evidencias de falha ou nova execucao entram no registro no proximo commit que
  o altere, sem commit criado somente para isso.
- Enquanto o CI de um incremento publicado estiver pendente, vermelho ou nao
  verificado, nenhum incremento posterior inicia sem autorizacao especifica do
  Product Owner.
