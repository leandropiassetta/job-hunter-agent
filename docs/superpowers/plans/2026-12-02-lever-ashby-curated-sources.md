# Lever, Ashby e lista curada de fontes (20F, Etapa 10D) - Plano

Implementa o [ADR-0028](../../adr/0028-lever-ashby-curated-sources.md). Cria
ADR, novos conectores com efeito externo (coleta) e uma migration, logo passa
pelo Codex antes da implementacao (secao 5).

## Contratos, regras duplicadas e responsabilidades transversais

- Contratos compartilhados: `PublicSourceConnector` (inalterado),
  `PublicCollectionBatch` (novo `complete_listing`, padrao falso),
  `SourcePosting` (novo `duplicate_key`), `SourcePostingContent`, a
  configuracao do feed (versao 2 com `curated_sources`; versao 1 mantida) e a
  lista curada. API, OpenAPI, frontend e scorer nao mudam.
- Regras que nao podem ser duplicadas: leitura HTTP limitada (host fixo, sem
  redirect, status, tipo, tamanho) num auxiliar unico de `collectors/`;
  normalizacao de texto HTML, senioridade, hash canonico e mensagens de erro
  limitadas compartilhadas pelos tres conectores; localidade em
  `location_text`; chave de duplicidade numa unica funcao da aplicacao e
  decisao de agrupamento somente no `CatalogService` (o repositorio compara
  igualdade e aplica locks).
- Responsabilidades transversais: aprovacao explicita por fonte, rede somente
  pelo feed e pelos comandos Greenhouse existentes, testes sem rede,
  idempotencia e append-only do catalogo, isolamento por escopo.

## Decisoes de implementacao

1. **Auxiliar comum** (`collectors/public_http.py`): `fetch_bounded_json(
   endpoint, *, expected_host, timeout_seconds, max_response_bytes,
   transport, error_type, label)` com o comportamento atual do Greenhouse;
   `collectors/normalization.py` com `canonical_sha256`, `description_text`,
   `seniority_from_title`, `bounded_error_message` e `raw_original_id`. O
   Greenhouse passa a usa-los sem mudar saida nem `GREENHOUSE_ADAPTER_VERSION`
   (testes de contrato existentes inalterados).
2. **Configuracao** (`config/public_source_models.py`): `LeverSourceConfig`
   (`connector = "lever"`, `site` com o mesmo padrao do `board_token`,
   `region` `global` ou `eu`, politica em `github.com/lever/postings-api` ou
   `help.lever.co`) e `AshbySourceConfig` (`connector = "ashby"`,
   `job_board_name`, politica em `developers.ashbyhq.com`), com os mesmos
   limites, monitoramento e validacoes do Greenhouse (habilitada exige
   aprovacao; lease maior que timeout). `GreenhouseSourceConfig` ganha
   `connector = "greenhouse"` com default, mantendo os arquivos existentes
   validos. `CuratedSourceEnvelope` (`schema_version`, `revision`,
   `reviewed_at`, `sources` como lista de ate 500 tabelas brutas, sem validar
   o conteudo de cada uma) e `CuratedSourceEntry` (uniao discriminada por
   `connector`, usada somente ao carregar cada entrada isoladamente; ver
   decisao 5). Nenhum modelo valida as entradas em conjunto; a repeticao de
   `source_id` e detectada sobre os valores extraiveis das tabelas brutas e
   afeta somente as entradas envolvidas.
3. **Completude** (`application/public_sources.py`): `PublicCollectionBatch.
   complete_listing: bool = False`; `_mark_absences` exige
   `complete_listing` alem da contagem e dos erros identificados. Greenhouse
   (sem mudar a versao do adaptador, pois o conteudo das publicacoes nao
   muda) e Ashby declaram verdadeiro; Lever, falso.
   **Lever** (`collectors/lever.py`, `LEVER_ADAPTER_VERSION = "lever-postings-1"`):
   paginas `GET https://{host}/v0/postings/{site}?mode=json&skip={n}&limit={page_size}`
   (`page_size` 1..1000, padrao 100) ate uma pagina com menos de `page_size`
   itens; cada pagina com o mesmo limite de bytes; resposta de cada pagina
   deve ser lista JSON; total acima de `max_jobs` recusa o lote
   (`job_limit_exceeded`); identificador repetido entre paginas recusa o lote
   (`unstable_pagination`); `response_sha256` e o hash da sequencia dos hashes
   das paginas. Por vaga: `id` (texto ate 200), `text`,
   `hostedUrl` no host `jobs.lever.co` ou `jobs.eu.lever.co` conforme a
   regiao, `categories.location`, `country` alfa-2 (prevalece sobre o texto
   da localidade quando informado), `workplaceType` (`remote`, `hybrid`,
   `on-site`; `unspecified` desconhecido), descricao de `description`,
   `lists` (titulo e itens) e `additional`; idioma desconhecido;
   `source_published_at` nulo; contrato desconhecido. Registro invalido vira
   erro identificado pelo `id` bruto, como no Greenhouse.
4. **Ashby** (`collectors/ashby.py`, `ASHBY_ADAPTER_VERSION = "ashby-job-board-1"`):
   `GET https://api.ashbyhq.com/posting-api/job-board/{job_board_name}`;
   envelope objeto com `jobs` lista; vagas com `isListed` falso sao omitidas
   e nao contam em `total_reported`. Por vaga: identidade e o caminho de
   `jobUrl` (host `jobs.ashbyhq.com`, sem query), `title`, `location`,
   `address.postalAddress.addressCountry` (via `COUNTRY_CODES`, prevalece
   sobre o texto), `workplaceType` (`OnSite`, `Remote`, `Hybrid`),
   `employmentType` (`FullTime` full_time, `PartTime` part_time, `Intern`
   internship, `Contract` contract, `Temporary` temporary), `descriptionHtml`
   e `publishedAt`. Registro invalido vira erro com o caminho de `jobUrl`
   quando extraivel; sem identidade, erro anonimo (lote incompleto para
   ausencia, ADR-0027).
5. **Runtime e feed** (`infrastructure/public_source_runtime.py`,
   `local_curated_sources.py`, `feed_runtime.py`): `build_public_source_runtime(
   config, transport=None)` por tipo de conector (reaproveita a chave de
   cache e o hash de configuracao do Greenhouse, generalizados; recusa fonte
   nao habilitada ou nao aprovada com `source_not_approved`);
   `load_local_curated_sources(path, allowed_root)` le o arquivo com o mesmo
   limite de tamanho e raiz e valida somente o envelope (`schema_version`,
   `revision`, `reviewed_at`, `sources` como lista de tabelas);
   `curated_feed_sources(path, allowed_root, transport)` gera um `FeedSource`
   por entrada, cujo `load` valida a entrada (uniao discriminada por
   `connector`) e falha sozinho com `invalid_source_config`,
   `duplicate_source_id` (todas as entradas com o mesmo `source_id`) ou
   `source_not_approved`, sem rede; envelope invalido vira um unico
   `FeedSource` que falha com `curated_sources_invalid`. A lista e lida na
   inicializacao do worker. `FeedWorkerConfig`: `schema_version` 1 exige
   `greenhouse_sources` e proibe `curated_sources`; 2 exige `curated_sources`
   e proibe `greenhouse_sources`; outras versoes recusadas; exemplo na versao
   2.
6. **Duplicidade** (`application/catalog.py`, `domain/catalog.py`,
   repositorios, migration `20261202_0012`): `catalog_duplicate_key(content)`
   (sha256 de `normalize_text(company)` e `normalize_text(title)`, ou nulo se
   algum ficar vazio) e a unica fonte da chave; `SourcePosting.duplicate_key`
   e definido somente para publicacoes do escopo compartilhado (as privadas
   nunca sao agrupadas e ficam com chave nula), na criacao, em toda nova
   observacao (inclusive ausencia) e na confirmacao sem mudanca quando ainda
   nulo; nenhum outro caminho grava a chave. Repositorio:
   `lock_duplicate_key(scope, key)` (advisory lock transacional, no-op em
   memoria), `list_postings_by_duplicate_key(scope, key)` (igualdade exata) e
   `get_opportunity_for_update(scope, opportunity_id)`. Protocolo de lock,
   aplicado por um unico auxiliar do `CatalogService` em todo caminho que
   grava publicacao compartilhada (`import_public_job`, criacao ou
   atualizacao, e `mark_public_job_absent`): (1) lock da identidade da
   publicacao (existente); (2) leitura da publicacao; (3) lock de todas as
   chaves afetadas, a chave atual gravada e a nova calculada do conteudo,
   sem nulos e sem repeticao, em ordem lexicografica; (4) somente entao busca
   de candidatas e escrita; (5) lock da linha de cada oportunidade alterada
   (`get_opportunity_for_update`, relida). A ordem fixa (identidade, chaves
   ordenadas, oportunidades) evita deadlock, porque nenhum caminho adquire
   identidade depois de chave nem chave depois de oportunidade. Para
   publicacao nova, a busca aplica a regra da decisao 6 do ADR (exatamente
   uma oportunidade candidata, sem publicacao da mesma fonte) e a anexacao
   usa `deduplication_confidence = low`, motivo "Same company and title
   published by another source." e revisao humana. Migration: coluna anulavel com check de hash
   e indice `(scope_key, duplicate_key)`; rollback remove a coluna (derivada).
7. **Documentacao**: ADR-0028 e indice; `AGENTS.md` (regra de rede e
   invariante dos conectores); README; ROADMAP (10D); registro.

## Esclarecimentos da implementacao

Sem desvio de decisao; registrados para revisao:

- O hash de configuracao das fontes omite `connector` quando ele e
  `greenhouse`; o hash do exemplo Greenhouse ficou identico ao anterior
  (`116f68d9...`, fixado em teste), para que jobs agendados e chaves de cache
  existentes continuem validos. As configuracoes compartilham
  `PublicSourceConfigBase` (mesmos campos, limites e validacoes, mensagens por
  conector); `GreenhouseMonitoringConfig` continua como nome do mesmo modelo.
- `FeedWorkerConfig` sem `schema_version` vale como versao 1 (compatibilidade
  deliberada); o exemplo declara a versao 2. A lista curada e lida na
  inicializacao do worker; mudar a lista exige reiniciar o processo.
- Lever: `page_size` configuravel; `source_reference` e o endpoint sem `skip`
  e `limit`; `response_sha256` e o hash da sequencia dos hashes das paginas.
  Pais documentado so e aceito no formato alfa-2; caso contrario, vale o texto
  da localidade ou desconhecido. Ashby: vagas nao listadas sao removidas antes
  do limite de quantidade.
- O lock das chaves inclui tambem a chave do conteudo da observacao corrente
  (superconjunto seguro), porque o replay de cache antigo e a confirmacao sem
  mudanca gravam a chave dela; a confirmacao sem mudanca grava a chave mesmo
  sem nova confirmacao remota quando ela falta ou difere.
- O agrupamento substitui o motivo "No cross-source grouping was performed."
  pelo motivo de duplicidade; `updated_at` da oportunidade passa a usar o
  maior horario (nunca regride) tambem na atualizacao de publicacao.
- F20F-006 a F20F-008 (chamada 5): `country` da Lever aceita texto limitado
  e so usa o valor se for alfa-2 (outro valor nao invalida a vaga); a
  detecao de `source_id` repetido usa o mesmo corte de espacos do schema; a
  paginacao da Lever tem prazo total de metade do lease
  (`collection_deadline_seconds`), com erro retryable
  `collection_deadline_exceeded`, e a configuracao exige lease maior que o
  dobro do timeout, de modo que a coleta termina antes do lease e nenhum outro
  worker recupera o job durante a paginacao.
- F20F-008 reaberto (chamada 6): o prazo da coleta passou para o worker, que
  conhece o lease reivindicado. `PublicSourceJobWorker` calcula o corte como
  metade do lease depois do claim (`leased_until - lease_seconds / 2`, pelo
  relogio do worker), falha na hora com `collection_deadline_exceeded`
  retryable e sem requisicao remota se o corte ja passou, e limita
  `connector.collect` ao tempo restante para os tres conectores. O prazo
  interno da Lever continua como defesa adicional. Testes no nivel do worker:
  consulta lenta entre claim e coleta impede a coleta; fonte lenta e cortada
  no orcamento restante; o mutante com prazo relativo ao inicio da coleta e
  detectado.
- Os testes concorrentes no PostgreSQL seguram o lock numa transacao externa,
  iniciam os escritores em ordem e exigem que todos esperem; mutantes sem o
  lock das chaves, sem o lock da ausencia ou sem a releitura bloqueada da
  oportunidade sao detectados.

## Testes

- Contrato sem rede para os tres conectores (mesma bateria parametrizada):
  endpoint fixo e somente GET sem credenciais, redirect recusado, host
  inesperado, status 4xx/5xx (retry somente 429 e 5xx), tipo nao JSON,
  tamanho declarado e real acima do limite, JSON invalido, envelope
  invalido, limite de vagas, registro invalido identificado, duplicado na
  resposta, normalizacao do HTML sem script e estilo.
- Lever: paginacao ate pagina curta com `skip` acumulado; limite total;
  identificador repetido entre paginas recusa o lote; `complete_listing`
  falso e nenhuma ausencia inferida; `country` prevalece; `workplaceType` e
  host do `hostedUrl` por regiao; `lists` e `additional` na descricao.
- Completude: lote com contagem fechada mas `complete_listing` falso nao
  infere ausencia; Greenhouse e Ashby declaram verdadeiro; lote antigo sem o
  campo (cache ou retido) vale como incompleto.
- Ashby: `isListed` falso omitido do lote e do total; identidade por
  `jobUrl`; `employmentType` e `workplaceType` mapeados; `publishedAt`.
- Greenhouse: testes de contrato existentes passam sem alteracao.
- Lista curada: exemplo valido; entradas malformadas, com conector
  desconhecido, politica fora do host oficial, nao habilitadas, nao
  aprovadas e com `source_id` repetido falham cada uma com seu codigo e sem
  rede, enquanto as validas da mesma lista coletam; envelope invalido, arquivo
  fora da raiz ou grande demais viram um unico erro de fonte e os usuarios
  continuam processados.
- Configuracao do feed: versao 1 com `greenhouse_sources` continua aceita;
  versao 2 com `curated_sources`; campos trocados entre versoes e versao 3
  recusados.
- Feed: ciclo PostgreSQL com Greenhouse, Lever e Ashby falsos
  (`httpx.MockTransport`) coloca as vagas das tres no dashboard avaliadas;
  falha de um conector nao afeta os outros; entrada nao aprovada nao acessa
  a rede.
- Duplicidade (memoria e PostgreSQL, mesma bateria): mesma empresa e titulo
  em duas fontes, inclusive com caixa, acentos e espacos diferentes, formam
  uma oportunidade com as duas publicacoes, URLs e observacoes, com revisao
  humana; mesma fonte nunca agrupa; duas candidatas nao agrupam; titulo
  diferente nao agrupa; publicacao antiga sem chave recebe a chave na
  confirmacao e passa a ser candidata; o match existente fica obsoleto e e
  reavaliado; ausencia de uma publicacao nao altera a outra.
- Concorrencia (PostgreSQL): duas fontes importam simultaneamente a mesma
  vaga e terminam com uma unica oportunidade com as duas publicacoes;
  atualizacao que troca o titulo de uma publicacao (chave antiga para a
  chave de uma vaga nova) concorrendo com a criacao dessa vaga em outra
  fonte serializa pelo lock e termina com resultado deterministico (a
  criacao ve a chave nova somente depois da atualizacao confirmada);
  agrupamento concorrente com nova observacao de outra publicacao da mesma
  oportunidade nao perde nenhuma das escritas; um teste verifica, com lock
  mantido por outra transacao, que atualizacao e ausencia esperam o lock da
  chave antes de gravar.
- Migration: upgrade, `alembic check`, downgrade e upgrade.
- Matching inalterado: politica e versao do algoritmo iguais; cenarios da
  19A inalterados.
- Gates completos, OpenAPI e frontend inalterados, E2E de regressao.

## Criterios de aceite

- os novos conectores nao exigem mudanca nas regras de matching;
- testes de contrato protegem todos os conectores;
- possiveis duplicidades preservam canais e URLs;
- falha ou mudanca de uma fonte nao quebra as demais.

## Orcamento

Ate 4 chamadas: plano e ADR (`high`), candidato (`high`), delta e reserva.
