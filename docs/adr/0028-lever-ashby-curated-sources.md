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
2. **Listagem completa e consistente.** A documentacao da Lever nao garante
   que uma chamada sem `limit` devolva todas as vagas; o conector faz uma
   unica chamada com `skip=0` e `limit = max_jobs + 1` e recusa a resposta se
   ela exceder `max_jobs`, de modo que o lote e sempre uma resposta unica e
   completa (ADR-0027, decisao 4). A Ashby devolve todas as vagas publicadas
   numa resposta; vagas com `isListed = false` (somente link direto) nao
   entram no lote nem no total.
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
4. **Lista curada de fontes.** Um arquivo local revisado
   (`config/local/curated_sources.toml`, exemplo ficticio em `config/`) lista
   as fontes por empresa com `connector` (`greenhouse`, `lever` ou `ashby`),
   identificador do quadro, empresa, aprovacao de acesso, URL oficial da
   politica e data de revisao. Somente entradas habilitadas e aprovadas sao
   coletadas; entradas desabilitadas permanecem como registro da curadoria.
   `source_id` e unico. O feed passa a ler essa lista (`curated_sources`) em
   vez de caminhos Greenhouse avulsos; `sync-greenhouse` e
   `run-greenhouse-worker` continuam com o arquivo Greenhouse individual.
5. **Possiveis duplicidades preservam canais.** Ao criar a primeira
   observacao de uma publicacao compartilhada, o catalogo procura outra
   oportunidade compartilhada com publicacao de outra fonte cuja observacao
   corrente tem a mesma empresa e o mesmo titulo apos normalizacao e que nao
   tenha nenhuma publicacao da mesma fonte da nova. Havendo exatamente uma, a
   nova publicacao entra nessa oportunidade (append-only),
   com confianca de deduplicacao baixa, motivo registrado e revisao humana;
   havendo zero ou mais de uma, cria-se oportunidade propria. Nenhuma
   publicacao, URL ou observacao e removida ou sobrescrita; a projecao do
   matching ja consolida os campos entre publicacoes e sinaliza conflitos
   (ADR-0026). Publicacoes da mesma fonte nunca sao agrupadas.
6. **Matching inalterado.** Nenhuma regra, politica ou versao do scorer muda;
   os conectores produzem `SourcePostingContent` como o Greenhouse.

## Alternativas consideradas

- Paginar a Lever com `skip` e `limit`: paginas podem se deslocar entre
  chamadas e uma vaga omitida seria inferida como ausente.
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
- Uma oportunidade pode reunir publicacoes de fontes diferentes, com revisao
  humana; a avaliacao existente fica obsoleta pela nova evidencia e e
  reavaliada pelo mecanismo de invalidacao.
- A regra de rede do `AGENTS.md` passa a citar as fontes Lever e Ashby
  aprovadas na lista curada.
