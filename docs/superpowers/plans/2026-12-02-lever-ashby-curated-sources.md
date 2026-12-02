# Lever, Ashby e lista curada de fontes (20F, Etapa 10D) - Plano

Implementa o [ADR-0028](../../adr/0028-lever-ashby-curated-sources.md). Cria
ADR e novos conectores com efeito externo (coleta), logo passa pelo Codex
antes da implementacao (secao 5). Nao ha migration.

## Contratos, regras duplicadas e responsabilidades transversais

- Contratos compartilhados: `PublicSourceConnector` e `PublicCollectionBatch`
  (inalterados), `SourcePostingContent`, a configuracao do feed
  (`FeedWorkerConfig.curated_sources` substitui `greenhouse_sources`) e o
  novo modelo da lista curada. API, OpenAPI, frontend e scorer nao mudam.
- Regras que nao podem ser duplicadas: leitura HTTP limitada (host fixo, sem
  redirect, status, tipo, tamanho) num auxiliar unico de `collectors/`;
  normalizacao de texto HTML, senioridade, hash canonico e mensagens de erro
  limitadas compartilhadas pelos tres conectores; localidade em
  `location_text`; deduplicacao somente no `CatalogService`.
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
   validos. `CuratedSourceList` (`schema_version`, `revision`,
   `reviewed_at`, `sources` como uniao discriminada por `connector`, ate 500,
   `source_id` unico).
3. **Lever** (`collectors/lever.py`, `LEVER_ADAPTER_VERSION = "lever-postings-1"`):
   `GET https://{host}/v0/postings/{site}?mode=json&skip=0&limit={max_jobs+1}`;
   resposta deve ser lista JSON; mais de `max_jobs` itens recusa o lote
   (`job_limit_exceeded`). Por vaga: `id` (texto ate 200), `text`,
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
   cache e o hash de configuracao do Greenhouse, generalizados);
   `load_local_curated_sources(path, allowed_root)` com o mesmo limite de
   tamanho e raiz do carregador Greenhouse; `curated_feed_sources(list,
   transport)` gera um `FeedSource` por entrada habilitada e aprovada (uma
   entrada nao aprovada vira resultado `source_not_approved` sem rede).
   `FeedWorkerConfig.curated_sources: Path | None`.
6. **Duplicidade** (`application/catalog.py`, repositorios):
   `JobCatalogRepository.list_current_observations_for_company(scope,
   company)` (comparacao por `casefold`/`lower`, memoria e SQL) e, em
   `_create_public_job`, a regra da decisao 5 do ADR com igualdade por
   `normalize_text` de empresa e titulo, exigindo exatamente uma oportunidade
   candidata e nenhuma publicacao da mesma fonte nela; a oportunidade
   recebe a publicacao, `deduplication_confidence = low`, motivo
   "Same company and title published by another source." e revisao humana.
7. **Documentacao**: ADR-0028 e indice; `AGENTS.md` (regra de rede e
   invariante dos conectores); README; ROADMAP (10D); registro.

## Testes

- Contrato sem rede para os tres conectores (mesma bateria parametrizada):
  endpoint fixo e somente GET sem credenciais, redirect recusado, host
  inesperado, status 4xx/5xx (retry somente 429 e 5xx), tipo nao JSON,
  tamanho declarado e real acima do limite, JSON invalido, envelope
  invalido, limite de vagas, registro invalido identificado, duplicado na
  resposta, normalizacao do HTML sem script e estilo.
- Lever: `limit` e `skip` enviados; `country` prevalece; `workplaceType` e
  host do `hostedUrl` por regiao; `lists` e `additional` na descricao.
- Ashby: `isListed` falso omitido do lote e do total; identidade por
  `jobUrl`; `employmentType` e `workplaceType` mapeados; `publishedAt`.
- Greenhouse: testes de contrato existentes passam sem alteracao.
- Lista curada: exemplo valido; `source_id` duplicado, conector
  desconhecido, politica fora do host oficial, entrada habilitada sem
  aprovacao, arquivo fora da raiz ou grande demais recusados.
- Feed: ciclo PostgreSQL com Greenhouse, Lever e Ashby falsos
  (`httpx.MockTransport`) coloca as vagas das tres no dashboard avaliadas;
  falha de um conector nao afeta os outros; entrada nao aprovada nao acessa
  a rede.
- Duplicidade (memoria e PostgreSQL): mesma empresa e titulo em duas fontes
  formam uma oportunidade com as duas publicacoes, URLs e observacoes, com
  revisao humana; mesma fonte nunca agrupa; duas candidatas nao agrupam;
  titulo diferente nao agrupa; o match existente fica obsoleto e e
  reavaliado; ausencia de uma publicacao nao altera a outra.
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
