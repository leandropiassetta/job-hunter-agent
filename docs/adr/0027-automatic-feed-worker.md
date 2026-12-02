# ADR-0027: Feed automatico e worker continuo (10C)

- Status: Aceito
- Data: 2026-12-02
- Complementa: ADR-0012 (invalidacao), ADR-0021 e ADR-0023 (10C)

## Contexto

A sincronizacao de fontes (fila, scheduler e worker one-shot) e a reavaliacao
de matches existentes ja existem, mas cada passo exige um comando manual e o
matching inicial de uma oportunidade nova so ocorre por
`POST /api/v1/opportunities/{id}/evaluate` ou `local-match`. A reavaliacao
exige avaliacao anterior (`previous_evaluation_id` obrigatorio). Uma
publicacao que some da listagem da fonte continua `open` indefinidamente, e a
disponibilidade da publicacao nao entra nas dependencias do match.

## Decisao

1. **Worker continuo por composicao.** Um comando `run-feed-worker` executa
   ciclos ate receber `SIGTERM` ou `SIGINT` (ou ate `--max-cycles`), sem criar
   fila, evento ou servico novo. Cada ciclo compoe os casos de uso existentes:
   (a) para cada fonte Greenhouse listada na configuracao do feed: expurgo de
   cache expirado, um tick do scheduler e uma execucao do worker one-shot;
   (b) para cada usuario com curriculo e preferencias ativos, paginado:
   agendamento do matching inicial (decisao 2), um passo de varredura da
   reavaliacao existente e execucao de jobs de matching do proprio usuario.
   O sinal e observado entre passos; o passo em andamento termina e nenhum
   lease fica retido alem do existente. A espera entre ciclos e interrompivel.
2. **Matching inicial pela fila existente.** O job de matching passa a aceitar
   `previous_evaluation_id` nulo somente com a causa unica `not_evaluated`
   (nova em `MatchInvalidationCause`). O agendamento cria, se faltar, o
   `UserJobMatch` em `pending` (estado ja valido) e o job com a chave de
   idempotencia existente (usuario, oportunidade, hash de dependencias). O
   worker existente, para esse job, reconstroi as dependencias desejadas,
   conclui como `already_current` se uma avaliacao corrente ja as satisfaz
   (por exemplo, avaliacao manual concorrente) e, caso contrario, avalia com
   `expected_dependency_sha256` e request id deterministico, como na
   reavaliacao. Retries, backoff, leases, tentativas e falha terminal sao os
   existentes.
3. **Candidatos ao matching inicial.** Consulta tipada (query service, sem
   regra de negocio): oportunidades visiveis ao usuario (escopo compartilhado
   ou privado do proprio usuario), sem avaliacao corrente, com ao menos uma
   publicacao fora de `closed` e `unavailable` e sem job ativo para o par,
   ordenadas pela mudanca mais recente e paginadas por cursor. A decisao de
   reagendar fica no caso de uso: para cada candidato ele reconstroi o
   snapshot desejado (curriculo, preferencias, observacoes, politica,
   algoritmo e faixa de frescor) e agenda com a chave de idempotencia
   existente, derivada do hash de dependencias. Um job `failed` com o mesmo
   hash coalesce e nao e repetido; qualquer mudanca de dependencia gera hash
   e job novos. Para que candidatos com falha terminal nao bloqueiem os
   demais, a varredura usa a mesma posicao em rodizio da decisao 5, e a cota
   conta somente jobs criados.
4. **Ausencia em listagem completa.** A evidencia de ausencia e sempre uma
   listagem remota completa: `len(records) + len(errors) == total_reported` e
   todo erro de coleta identificado por `original_id`. As identidades
   presentes sao a uniao dos `original_id` de `records` e `errors`; um registro
   que falhou na normalizacao continua presente. Para cada publicacao
   compartilhada da mesma fonte em `open` ou `unknown` cuja identidade esta
   fora dessa uniao, o catalogo
   grava uma nova observacao imutavel com o conteudo corrente,
   `availability = possibly_closed`, `payload_sha256` igual ao hash da
   resposta da listagem e `artifact_sha256` nulo, atualiza a publicacao
   (`availability`, `current_observation_id`, `last_observed_at`) e a
   oportunidade (`updated_at`), sem alterar `last_confirmed_open_at`. Cada
   publicacao e uma transacao independente; o horario registrado e sempre o
   `retrieved_at` original da listagem, e publicacao com `last_observed_at`
   igual ou posterior a ele e ignorada. Cada job de sincronizacao retem, como
   estado operacional (`source_sync_retained_batches`), o lote usado pela
   tentativa, vindo da fonte ou do cache, sempre com a proveniencia remota
   original (horario e hash), independentemente do TTL e do expurgo do cache.
   A gravacao segue o protocolo de lease da conclusao: bloqueia o job e exige
   que ele continue `running` com a mesma tentativa, o mesmo worker e lease
   vigente; assim, recuperacao ou conclusao, que descartam o lote na
   transacao que torna o job terminal, nunca sao seguidas por uma gravacao
   tardia de worker vencido. O retry reaplica primeiro
   esse lote, depois o cache, e so entao consulta a fonte; o replay reaplica a
   mesma evidencia de forma idempotente, sem registrar nova consulta remota
   nem nova confirmacao de abertura. Falha ao gravar ausencia entra nos erros do lote
   e, se transitoria, agenda retry pelo mecanismo existente; o job nao conclui
   com sucesso antes de a ausencia ser gravada ou de a publicacao deixar de
   ser elegivel. Ausencia nunca vira `closed`
   automaticamente; a projecao do scorer ja trata `possibly_closed` como
   desconhecido e pede revisao. Se a publicacao reaparecer, o fluxo existente
   cria nova observacao `open` e confirma a abertura. Assim a disponibilidade
   distingue confirmacao remota (`last_confirmed_open_at`), leitura de cache
   (nao confirma abertura nem cria evidencia nova; apenas reaplica a da
   listagem remota original) e ausencia em listagem completa (nova
   observacao), e a mudanca entra nas dependencias pela evidencia de
   observacoes existente, sem alterar o hash de dependencias.
5. **Cotas e limites por usuario.** Configuracao versionada
   `config/feed_worker.example.toml`: intervalo do ciclo, tamanho da pagina
   de usuarios, maximo de matchings iniciais agendados e de jobs de matching
   executados por usuario e por ciclo; a varredura de reavaliacao usa o
   `scan_batch_size` existente. As posicoes das varreduras de matching
   inicial e de reavaliacao sao mantidas em memoria por usuario, em rodizio: e apenas uma posicao de
   percurso, nao checkpoint nem decisao; perde-la reinicia o percurso, e cada
   agendamento e idempotente.
6. **Isolamento de falhas.** Falha ao carregar ou executar uma fonte e
   registrada como evento operacional e nao impede as demais fontes nem os
   usuarios; falha de um usuario nao impede os demais. Erros por oportunidade
   continuam registrados pelos casos de uso existentes.
7. **Rede e fontes.** O comando so coleta de fontes Greenhouse habilitadas e
   aprovadas, listadas por caminho dentro da raiz permitida; a regra de rede
   do `AGENTS.md` passa a citar `run-feed-worker`. Testes usam transporte
   falso, sem rede.
8. **Feed ranqueado.** O feed e a lista do dashboard ja ordenada por score;
   oportunidades com matching inicial pendente aparecem com analise `pending`
   ate a avaliacao. Nao ha mudanca de API nem de frontend.

## Alternativas consideradas

- Avaliar diretamente no ciclo, sem job: perderia retries, backoff, falha
  terminal e auditoria por tentativa, e uma oportunidade que sempre falha
  consumiria a cota a cada ciclo.
- Tabela nova para matching inicial: duplicaria a fila e os leases existentes.
- Marcar `closed` na primeira ausencia: uma listagem incompleta ou instavel
  fecharia vagas abertas; `possibly_closed` preserva a duvida.
- Alterar so a publicacao, sem observacao: a mudanca nao entraria nas
  dependencias do match nem no historico imutavel.
- Persistir a posicao da varredura: estado operacional novo sem ganho de
  correcao, pois a varredura e idempotente.
- Excluir na consulta jobs `failed` por comparacao de horarios: ignoraria
  mudancas de politica, algoritmo e faixa de frescor, que nao tem horario na
  oportunidade nem no perfil.
- Nunca inferir ausencia a partir do cache: o retry de uma falha ao gravar
  ausencia terminaria com sucesso sem grava-la.
- Evento de dominio ou fila por usuario: sem consumidor novo que o exija.

## Consequencias

- Uma migration cria `source_sync_retained_batches` (por job, com cascade na
  exclusao do job); o rollback recusa-se a executar enquanto houver lote
  retido, sem alterar dados.
- Uma migration torna `previous_evaluation_id` anulavel nos jobs de matching,
  amplia as causas permitidas em jobs e tentativas e exige a coerencia entre
  causa `not_evaluated` e avaliacao anterior nula; o rollback recusa-se a
  executar se existir job ou tentativa com essa causa, sem alterar dados.
- A varredura de reavaliacao ignora matches sem avaliacao corrente (contados
  a parte), que pertencem ao matching inicial.
- Publicacoes ausentes passam a pedir revisao humana e geram reavaliacao.
