# ADR-0028: Lever, Ashby e lista curada de fontes (10D)

- Status: Proposto
- Data: 2026-12-02
- Complementa: ADR-0021 (fontes do MVP), ADR-0023 (10D) e ADR-0027 (feed)

## Contexto

O catalogo tem um unico conector real (Greenhouse). O ADR-0021 define as vagas
do MVP a partir de Greenhouse, Lever e Ashby com uma lista curada e revisada de
empresas. O feed (ADR-0027) recebe caminhos de arquivos Greenhouse; cada
publicacao vira uma oportunidade propria, sem agrupamento entre fontes.

## Decisao

1. **Conectores oficiais somente leitura.** Lever usa a Postings API publica
   (`GET https://api.lever.co/v0/postings/{site}` ou o host europeu
   `api.eu.lever.co`, por configuracao, com `mode=json`); Ashby usa a Public
   Job Posting API (`GET https://api.ashbyhq.com/posting-api/job-board/{board}`).
   Ambos seguem o contrato de conector existente (`PublicSourceConnector`,
   `PublicCollectionBatch`), sem credenciais, sem seguir redirects, com host
   fixo, tipo JSON, tamanho e quantidade de vagas limitados, e sao testados
   sem rede. A leitura HTTP limitada do Greenhouse passa a ser um auxiliar
   comum dos conectores, sem mudar o comportamento nem a versao do adaptador
   Greenhouse.
2. **Completude declarada, nunca deduzida da contagem.** O lote ganha
   `complete_listing` (padrao falso). O conector so o declara verdadeiro
   quando o contrato oficial garante que uma unica resposta e a listagem
   publicada inteira: Greenhouse (lista de vagas do quadro) e Ashby ("all
   currently published Job Postings"). A inferencia de ausencia (ADR-0027,
   decisao 4) passa a exigir `complete_listing` alem da contagem. A Lever
   documenta apenas listagem paginada (`skip`, `limit`) sem prova de
   exaustao: o conector pagina (`limit` = tamanho da pagina configurado,
   `skip` acumulado) ate uma pagina menor que o limite, recusa o lote acima
   de `max_jobs` ou com paginas que se sobrepoem (identificador repetido) e
   nunca declara completude; vagas da Lever nao sao inferidas como ausentes.
   Lotes antigos em cache ou retidos, sem o campo, valem como incompletos.
   Na Ashby, vagas com `isListed = false` (somente link direto) nao entram no
   lote nem no total.
3. **Normalizacao conservadora e documentada.** Somente campos documentados:
   Lever `id`, `text`, `categories.location`, `country` (ISO alfa-2),
   `workplaceType`, `description`, `lists`, `additional` e `hostedUrl`; Ashby
   `title`, `location`, `address.postalAddress`, `workplaceType`,
   `employmentType`, `descriptionHtml`, `publishedAt` e `jobUrl`. A Ashby nao
   documenta identificador; a identidade da publicacao e o caminho de
   `jobUrl` no host `jobs.ashbyhq.com`. Modalidade vem do campo estruturado
   quando informado; senioridade do titulo pela mesma regra do Greenhouse;
   contrato somente quando o valor documentado tem equivalente direto
   (`PartTime`, `Intern`, `Contract`, `Temporary`, `FullTime`), senao
   desconhecido; `commitment` da Lever nao tem valores documentados e fica
   desconhecido. Salario anunciado nao e importado nesta etapa.
4. **Lista curada de fontes, isolada por entrada.** Um arquivo local revisado
   (`config/local/curated_sources.toml`, exemplo ficticio em `config/`) lista
   as fontes por empresa com `connector` (`greenhouse`, `lever` ou `ashby`),
   identificador do quadro, empresa, aprovacao de acesso, URL oficial da
   politica e data de revisao. O envelope (versao, revisao e lista) e validado
   separadamente; cada entrada vira uma fonte do feed que valida a propria
   configuracao ao carregar e falha sozinha, sem rede (configuracao invalida,
   conector desconhecido, nao habilitada ou nao aprovada); entradas com
   `source_id` repetido falham todas, e somente elas. Envelope invalido gera
   um unico erro de fonte e nao impede o processamento dos usuarios.
   Entradas desabilitadas permanecem como registro da curadoria.
   `sync-greenhouse` e `run-greenhouse-worker` continuam com o arquivo
   Greenhouse individual.
5. **Configuracao do feed versionada.** `FeedWorkerConfig` passa a
   `schema_version = 2` com `curated_sources`; a versao 1, com
   `greenhouse_sources`, continua aceita deliberadamente com o significado
   atual; cada versao aceita somente os seus campos, e outras versoes sao
   recusadas.
6. **Possiveis duplicidades preservam canais.** Cada publicacao guarda uma
   chave de duplicidade (`duplicate_key`): hash de empresa e titulo da
   observacao corrente apos `normalize_text`, produzido por uma unica funcao
   da aplicacao e atualizado a cada observacao (publicacoes existentes
   recebem a chave na proxima confirmacao ou mudanca). O repositorio apenas
   compara a chave por igualdade. Todo caminho que grava publicacao
   compartilhada (criacao, nova observacao, confirmacao e ausencia) bloqueia,
   depois da identidade da publicacao e antes de buscar ou gravar, as chaves
   afetadas (a gravada e a nova) por escopo, em ordem fixa. Ao criar uma
   publicacao compartilhada, o catalogo, sob esse lock, procura as
   oportunidades com publicacao da mesma chave e de outra fonte e descarta as
   que ja tenham publicacao da mesma fonte da nova. Havendo exatamente uma, a
   nova publicacao entra nessa oportunidade (append-only),
   com confianca de deduplicacao baixa, motivo registrado e revisao humana;
   havendo zero ou mais de uma, cria-se oportunidade propria. Nenhuma
   publicacao, URL ou observacao e removida ou sobrescrita; a projecao do
   matching ja consolida os campos entre publicacoes e sinaliza conflitos
   (ADR-0026). Publicacoes da mesma fonte nunca sao agrupadas. Toda escrita
   numa oportunidade compartilhada (nova observacao, ausencia ou agrupamento)
   bloqueia antes a linha da oportunidade e a rele, para que escritas
   concorrentes de publicacoes diferentes nao se percam.
7. **Matching inalterado.** Nenhuma regra, politica ou versao do scorer muda;
   os conectores produzem `SourcePostingContent` como o Greenhouse.

## Alternativas consideradas

- Uma unica chamada da Lever com `limit` alto: o servidor pode aplicar teto
  menor sem aviso, e a contagem da propria resposta nao prova exaustao.
- Comparar empresa e titulo no SQL com `lower`: semantica diferente de
  `normalize_text` e regra de negocio no repositorio.
- Usar `id` da Ashby: nao documentado; a identidade ficaria dependente de um
  campo que pode mudar sem aviso.
- Incluir vagas nao listadas da Ashby: contraria a intencao do anunciante.
- Mapear `FullTime` para CLT ou `Contract` para PJ: categorias de outro
  regime juridico; seria valor fabricado.
- Deduplicacao por similaridade de texto: falsos positivos sem evidencia
  explicavel; a regra exata e deterministica, com revisao humana.
- Um arquivo por fonte no feed: dispersa a curadoria; a lista unica torna a
  cobertura revisavel.

## Consequencias

- O feed coleta das tres plataformas a partir de uma lista revisada.
- Uma migration acrescenta `duplicate_key` (anulavel, com indice por escopo)
  a `catalog_source_postings`; o rollback remove a coluna, que e derivada.
- Vagas ausentes da Lever nao viram `possibly_closed`; o fechamento depende de
  informacao explicita da fonte.
- Uma oportunidade pode reunir publicacoes de fontes diferentes, com revisao
  humana; a avaliacao existente fica obsoleta pela nova evidencia e e
  reavaliada pelo mecanismo de invalidacao.
- A regra de rede do `AGENTS.md` passa a citar as fontes Lever e Ashby
  aprovadas na lista curada.
