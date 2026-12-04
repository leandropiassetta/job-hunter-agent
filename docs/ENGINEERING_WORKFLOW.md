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
   registro com o SHA base. Quando a complexidade justificar (secao 12),
   validar prototipo e modelo de referencia antes de submeter o plano.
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
13. Consolidar o aprendizado nos destinos da secao 2 e registrar a
    retrospectiva (secao 16).
14. Avancar para a proxima acao autorizada, somente com o incremento concluido
    (secao 11.4); dentro de um lote autorizado, seguir a secao 14.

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

A submissao automatizada e a validacao deterministica do parecer usam a
ferramenta descrita em [CODEX_REVIEW.md](CODEX_REVIEW.md). Nela, o veredito
`BLOCKED` indica revisao nao concluida e nunca equivale a aprovacao.

Validade do parecer:

- um commit posterior somente de registro de evidencias em `docs/work/` nao
  invalida o parecer, desde que seu conteudo atenda a secao 11.2;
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
- consumo por chamada de revisao (secao 13);
- aprendizados com o destino de cada um e retrospectiva (secao 16);
- proxima acao.

O parecer `APPROVED` entra no registro em commit somente de evidencias, antes
do push. A conclusao efetiva e derivada pela secao 11; o `DONE` formal entra no
proximo commit previsto que altere o registro ou o roadmap, normalmente o
primeiro do incremento seguinte, junto com a atualizacao da "Execucao atual".

## 11. Publicacao, CI e conclusao

Um incremento, inclusive documental, so esta concluido quando o candidato
aprovado esta publicado na branch remota e a execucao relevante do workflow
`Quality` (`.github/workflows/quality.yml`) para o SHA publicado esta verde.
Sem evidencia suficiente, o estado e nao verificado; nunca presumir publicacao
ou conclusao.

### 11.1 Estado remoto

1. Consultar a referencia exata no remoto com
   `git ls-remote --exit-code origin refs/heads/<branch>`. A referencia local
   `origin/<branch>` pode estar obsoleta e nao e evidencia.
   - codigo 0: o SHA impresso e o SHA publicado `P`;
   - codigo 2: a branch nao existe no remoto;
   - qualquer outro codigo: consulta indisponivel.
2. Obter `P` com `git fetch origin refs/heads/<branch>` e confirmar que
   `FETCH_HEAD` e igual a `P`.
3. Comparar `P` com o candidato aprovado `C`:

| Evidencia | Estado remoto |
|---|---|
| Consulta ou fetch falhou, ou `FETCH_HEAD` difere de `P` | nao verificado |
| Branch inexistente no remoto | nao publicado |
| `P` e ancestral estrito de `C` (`git merge-base --is-ancestor P C`) | nao publicado |
| `P` igual a `C` | publicado |
| `C` e ancestral estrito de `P` e todos os commits de `C..P` sao somente de evidencias (secao 11.2) | publicado |
| `C` e ancestral estrito de `P` com qualquer outra mudanca | nao verificado; revisar o delta |
| Nenhum e ancestral do outro | divergente |

### 11.2 Commits somente de evidencias

Inspecionar o patch individual de cada commit de `C..P`, por exemplo com
`git log -p C..P` quando o historico for linear (`git rev-list --merges C..P`
vazio). O diff acumulado e a lista de arquivos nao bastam: um commit que altera
um criterio de aceite e outro que o restaura deixam o diff acumulado neutro e
ainda exigem revisao. Cada commit preserva o parecer somente se alterar
exclusivamente o registro do incremento, e apenas para registrar parecer,
status, resultados de gates e CI, disposicao de findings ou destino de
aprendizados. Mudanca em objetivo, escopo, criterios de aceite, especificacao,
regra, configuracao, codigo, teste ou gate, inclusive dentro do registro, exige
revisao do delta. Se o intervalo nao for linear ou nao for possivel comprovar
que cada commit contem exclusivamente evidencias, a excecao nao se aplica e o
delta exige revisao.

### 11.3 CI relevante

A execucao relevante e a mais recente, por `createdAt`, entre as execucoes do
workflow `Quality` com evento `push`, a branch publicada e `headSha` igual a
`P`, sem filtrar por resultado:

```text
gh run list --workflow Quality --branch <branch> --event push --commit <P> \
  --json databaseId,attempt,status,conclusion,createdAt
```

`status` e `conclusion` refletem a tentativa atual (`attempt`) dessa execucao.
Uma execucao verde anterior nao compensa uma execucao relevante mais recente
pendente ou com falha.

| Execucao relevante | CI |
|---|---|
| Consulta falhou ou nenhuma execucao encontrada | nao verificado |
| `status` diferente de `completed` | pendente |
| `completed` com `conclusion` igual a `success` | verde |
| `completed` com qualquer outra `conclusion` | vermelho |

### 11.4 Estado efetivo e proxima acao

| Situacao | Estado efetivo | Proxima acao |
|---|---|---|
| Aprovado e nao publicado | aprovado | registrar o parecer, se faltar, e publicar; se houver `origin/<branch>` local ou registro de publicacao anterior, a branch pode ter sido removida: consultar o Product Owner antes |
| Publicado, CI pendente | aberto | aguardar e consultar de novo |
| Publicado, CI verde | concluido | aguardar autorizacao do Product Owner para o proximo incremento |
| Publicado, CI vermelho | aberto e bloqueado | investigar a causa antes de qualquer correcao |
| Remoto ou CI nao verificado | nao verificado | nao presumir sucesso; informar o Product Owner |
| Divergente ou com mudanca nao revisada | nao verificado | parar e informar o Product Owner |

Regras:

- CI verde conclui o incremento sem exigir commit; o `DONE` formal segue a
  secao 10.
- Falha transitoria de infraestrutura, sem relacao com o diff, pode justificar
  `gh run rerun <databaseId>` no mesmo SHA, com evidencia: execucao, tentativa
  e passo que falhou, motivo da classificacao e resultado da nova tentativa. A
  nova tentativa passa a ser a atual da mesma execucao.
- Correcao material exige novo commit, gates locais aplicaveis e revisao do
  delta pelo Codex antes de novo push; o CI e avaliado de novo para o novo `P`.
- Evidencias de falha ou nova execucao entram no registro no proximo commit que
  o altere, sem commit criado somente para isso.
- O proximo incremento so inicia quando o anterior esta concluido, com CI
  verde, e existe autorizacao aplicavel do Product Owner. A autorizacao isolada
  nao substitui os quality gates.

## 12. Eficiencia e qualidade de engenharia

- Simplicidade antes de heuristica: preferir uma representacao estrutural unica
  do dado a combinacoes de regras locais; uma regra e uma unica definicao
  (Single Source of Truth), da qual derivam os mecanismos que a usam.
- Antes de planejar um incremento, identificar contratos compartilhados,
  regras duplicadas e responsabilidades transversais (transporte, falhas,
  idempotencia, limites) e eliminar classes inteiras de defeitos pela
  arquitetura, por exemplo gerando a partir de uma fonte unica, em vez de
  esperar que a revisao encontre cada manifestacao.
- Finding recorrente: na segunda reabertura do mesmo id, registrar a causa
  estrutural e investigar a classe inteira do defeito (eixos que o produzem,
  inclusive sintaticos) antes de corrigir; nao corrigir somente o exemplo.
- Prototipo e modelo de referencia independente, escrito a partir da
  especificacao e nunca do codigo, quando a regra for heuristica, combinatoria
  ou tiver fronteiras numericas; o modelo e os testes com sementes fixas sao
  versionados.
- Testes combinatorios, adversariais e de desempenho proporcionais ao risco;
  fronteiras com unidade, direcao e casos adjacentes (n e n+1).
- Especificacoes declaram resultados, invariantes e criterios observaveis
  (por exemplo, custo linear medido), nao detalhes de implementacao que
  envelhecem a cada correcao.
- Codigo e documentacao afetada mudam no mesmo commit; um commit que altere
  `ROADMAP.md` ou outra fonte normativa nunca e somente de evidencias.
- Validacao deterministica antes de usar IA: gates, testes, sondas e
  conferencias reproduziveis primeiro; a revisao pelo modelo julga o que eles
  nao cobrem.
- Context engineering: o handoff aponta os arquivos, decisoes e pareceres
  relevantes, sem impedir que o revisor investigue contexto adicional.
- Revisoes incrementais: cada revisao cobre o delta desde o ultimo parecer e
  nao repete analises encerradas sem evidencia concreta de regressao.

## 13. Esforco, modelo e metricas

O modelo de revisao aprovado e o procedimento para troca-lo estao em
[CODEX_REVIEW.md](CODEX_REVIEW.md) (Requisitos); trocar a versao do CLI exige
repetir a verificacao do perfil no `codex exec` real ali descrita. O esforco
segue o risco do delta, nunca o desejo de economia:

| Esforco | Uso |
|---|---|
| `high` | primeira revisao de plano ou candidato que altere scoring, schema, autenticacao, isolamento entre usuarios, segredos, seguranca, conectores, arquitetura ou regras de autorizacao, gates e revisao |
| `medium` | delta localizado depois de uma revisao `high` do mesmo tema; correcao de findings confirmados; documentacao normativa que nao altere regras de autorizacao, gates, revisao ou invariantes |
| `low` | delta somente documental que alinha texto a comportamento ja revisado, com codigo comprovadamente identico |

Um delta que toque seguranca, isolamento, segredos ou integridade de dados
nunca usa `low`. Na duvida entre dois niveis, usar o maior.

Metricas por chamada, registradas no registro do incremento quando
disponiveis: modelo, esforco, tokens informados pelo CLI (a ferramenta registra
o total; entrada e saida separadas nao estao disponiveis hoje), duracao medida
e de relogio de parede, comandos executados, veredito, findings validos
(confirmados pelo executor), contestados, rodadas por finding, intervencoes do
Product Owner (autorizacoes e arbitragens) e consumo total por incremento
aprovado. Metricas do Claude ficam separadas e sao registradas somente quando o
ambiente as expuser; metrica indisponivel e registrada como indisponivel, nunca
estimada. Reducao de tokens nao e reducao comprovada de custo financeiro.

## 14. Autonomia por lotes

O Product Owner pode autorizar antecipadamente um lote delimitado de
incrementos, registrado na "Execucao atual" do `ROADMAP.md` e no registro de
cada incremento, com: incrementos e ordem, escopo de cada um, orcamento de
chamadas por incremento e total, e autorizacao de push apos `APPROVED`.

Dentro do lote, os agentes executam em sequencia o ciclo da secao 4
(planejamento, implementacao, testes, revisao, correcao, aprovacao, push, CI) e
iniciam o incremento seguinte somente com o anterior concluido (secao 11.4).
Cada incremento continua sujeito aos gatilhos da secao 5 e aos quality gates.

A execucao para e informa o Product Owner diante de: orcamento esgotado,
impedimento tecnico relevante, falha de seguranca, mudanca estrategica ou de
escopo nao autorizada, CI vermelho nao resolvido ou finding `BLOCKING` ou
`IMPORTANT` sem resolucao no orcamento.

O lote nunca autoriza merge, deploy, contratacao de servicos, despesas
externas, mudancas estrategicas, alteracao da sequencia do roadmap nem a
remocao de restricoes de seguranca ou deste protocolo; esses itens exigem
autorizacao especifica. Sem lote vigente, cada incremento exige autorizacao
propria.

## 15. Continuidade operacional e recuperacao

Durante a missao vale a regra de suspensao de `AGENTS.md`; o log da missao
(inicio, fim, PIDs e eventos) e os ledgers ficam em
`~/.local/state/job-hunter-agent/`, fora do repositorio.

Recuperacao apos interrupcao da sessao, antes de qualquer nova acao:

1. Recuperar o contexto pela secao 3 (Git, registro ativo, `ROADMAP.md`).
2. Ler a ultima linha do ledger da missao. Reserva sem resultado significa
   chamada em estado desconhecido: consultar `outcome.json` e `response.json`
   no `run_dir`; a ferramenta recusa novas chamadas e a retomada exige decisao
   do Product Owner e novo `init`. Nunca repetir a chamada automaticamente.
   Todo novo `init` preserva o ledger anterior, usa `prior_calls` cumulativo
   (chamadas com resultado mais reservas sem resultado de todos os ledgers do
   mesmo incremento) e `max_calls` no limite total autorizado; repetir uma
   chamada ou ampliar o orcamento exige autorizacao explicita do Product Owner,
   registrada no `--authorization` e no registro do incremento.
3. Verificar processos vivos (`codex_review`, `codex exec`, `caffeinate`) e o
   log da missao; havendo execucao ativa, aguardar o seu termino em vez de
   iniciar outra.
4. Reconsultar resultados de tarefas em segundo plano; estado remoto e CI pela
   secao 11.
5. Restabelecer a protecao contra suspensao e registrar a retomada no log.

Nunca presumir que uma execucao interrompida terminou com sucesso.

Evolucoes registradas para o incremento que alterar a ferramenta, junto com
DOC-001: timeout e duracao tambem por relogio de parede (o relogio monotonico
do macOS nao avanca com o sistema em repouso), registro automatico de PIDs,
recuperacao operacional persistente, verificacao automatica de SHAs completos
e execucao remota independente do Mac (sujeita ao ADR-0020).

## 16. Aprendizado continuo

Ao final de cada incremento, o registro traz uma retrospectiva curta: o que
teria reduzido custo, complexidade e retrabalho, com evidencia. Aprendizado
comprovado vira recomendacao reutilizavel no destino da secao 2. Mudanca
material em regra normativa segue a revisao e a autorizacao aplicaveis; os
agentes nunca removem nem relaxam por conta propria as suas restricoes de
seguranca, os gatilhos da secao 5 ou os quality gates.
