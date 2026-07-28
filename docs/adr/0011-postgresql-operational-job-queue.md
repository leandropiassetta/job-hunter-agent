# ADR-0011: Fila operacional e leases no PostgreSQL

- Status: Aceito
- Data: 2026-07-28

## Contexto

A sincronizacao manual da Etapa 7 prova o conector, mas nao oferece cadencia,
recuperacao de falhas ou coordenacao entre processos. A Etapa 8 precisa executar
coleta fora do processo HTTP, registrar tentativas e impedir que workers
concorrentes executem o mesmo job.

Celery, Redis, RabbitMQ ou Kafka adicionariam um segundo estado distribuido
antes de existir volume, latencia ou topologia que justifique sua operacao. O
PostgreSQL ja e a fonte operacional do produto e oferece bloqueio de linhas com
`FOR UPDATE SKIP LOCKED`, mecanismo documentado para consumidores de tabelas
semelhantes a filas.

## Decisao

Usar inicialmente uma fila transacional no PostgreSQL, acessada por uma porta
de aplicacao. A implementacao nao e exposta ao dominio nem aos handlers de
fontes.

O scheduler sera um comando one-shot. Ele calcula um slot deterministico por
fonte e intervalo, e insere no maximo um job por chave idempotente. A agenda e
serializada por fonte, e novas janelas sao coalescidas enquanto existir um job
nao terminal da mesma fonte. Um indice parcial unico protege essa regra no
banco. Cron, systemd timer ou Kubernetes CronJob podera executar esse comando
sem manter um segundo scheduler interno.

O worker tambem sera um processo separado e one-shot nesta etapa. Um loop
externo pode invoca-lo continuamente. O claim:

- seleciona somente jobs disponiveis;
- usa `FOR UPDATE SKIP LOCKED`;
- incrementa a tentativa;
- cria um registro de tentativa;
- grava owner e expiracao do lease;
- confirma a transacao antes de qualquer chamada de rede.

Conclusao e retry ocorrem em nova transacao. Se o processo cair, outro worker
recupera o lease expirado, encerra a tentativa como `lease_expired` e reagenda
ou encerra o job conforme o limite de tentativas.

Backoff e exponencial, limitado e acrescido de jitter deterministico derivado do
job e do numero da tentativa. Isso distribui retries sem introduzir estado
aleatorio irreproduzivel.

## Estado e auditoria

Tres conceitos permanecem separados:

- `SourceSyncJob`: intencao idempotente, disponibilidade, lease e resultado
  final;
- `SourceSyncAttempt`: inicio, fim, worker, origem remota ou cache, resultado,
  contadores e erro classificado;
- `SourceSyncState`: checkpoint atual por fonte, incluindo ultima tentativa,
  sucesso remoto, cache hit, mudanca, erro e proxima execucao permitida.

Uma resposta de cache nunca atualiza `last_remote_success_at`. Um sucesso remoto
e registrado mesmo quando a persistencia parcial exige retry posterior.

## Cache

O cache armazena somente `PublicCollectionBatch` normalizado e validado. A
resposta HTTP bruta nao e retida. Cada entrada possui chave versionada, instante
de armazenamento e expiracao. Entradas expiradas podem ser apagadas sem
tombstone porque nao sustentam decisoes nem auditoria; observacoes canonicas e
tentativas continuam preservadas.

O cache e compartilhado no PostgreSQL para que workers distintos observem o
mesmo resultado. Essa escolha reduz componentes agora, mas a porta permite
substituir o backend por Redis ou armazenamento de objetos sem alterar
scheduler, worker ou dominio.

## Fronteira deste incremento

A fila nasce com o tipo `source_sync`. A reavaliacao de matching nao sera
enfileirada automaticamente ate existir uma regra versionada para selecionar
usuarios, oportunidades e causas de invalidacao. A futura tarefa de matching
usara a mesma infraestrutura de jobs, sem acoplar coleta ao produto cartesiano
de usuarios e vagas.

O registro de fontes continua em configuracao local aprovada nesta etapa. O job
preserva o hash dessa configuracao e o worker recusa silenciosamente nenhuma
divergencia: uma revisao diferente gera falha classificada e exige novo job.

## Consequencias

### Positivas

- nenhuma nova infraestrutura operacional;
- enqueue, claim e transicoes protegidos por transacao;
- recuperacao de processo interrompido por lease;
- idempotencia protegida por chave unica;
- cache, estado e auditoria possuem ciclos de vida distintos;
- backend da fila continua substituivel pela porta.

### Negativas

- polling adiciona latencia e consultas ao PostgreSQL;
- payloads de cache aumentam temporariamente o banco;
- throughput extremo exigira particionamento ou outro broker;
- configuracoes locais precisam estar disponiveis de forma consistente aos
  processos de scheduler e worker;
- nao existe heartbeat de lease nesta primeira versao; o lease deve exceder o
  timeout maximo do conector.

## Gatilhos para reavaliacao

A tecnologia da fila devera ser revista quando medicoes mostrarem pelo menos um
destes fatores:

- contencao relevante na tabela de jobs;
- backlog ou latencia incompativel com o produto;
- necessidade de roteamento por muitas classes de worker;
- fan-out elevado;
- retencao ou volume que exija particionamento complexo;
- indisponibilidade do PostgreSQL causada pela carga operacional.

## Alternativas consideradas

### Celery com Redis ou RabbitMQ

Adiada. E madura, mas introduz operacao e semantica de entrega adicionais antes
de haver necessidade medida.

### Scheduler dentro da FastAPI

Rejeitado. Multiplicas replicas agendariam trabalho duplicado e reinicios do
servidor afetariam a cadencia.

### Loop em memoria

Rejeitado. Perde jobs, tentativas e leases em reinicios.

### Advisory lock durante toda a coleta

Rejeitado. Manteria uma conexao e uma transacao abertas durante rede e parsing.
O lease persistido permite recuperacao sem transacao longa.
