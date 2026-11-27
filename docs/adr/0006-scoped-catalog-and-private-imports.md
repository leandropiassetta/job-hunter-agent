# ADR-0006: Catalogo com escopo e importacoes privadas

- Status: Aceito
- Data: 2026-07-26

## Contexto

O catalogo futuro combinara publicacoes publicas compartilhadas com conteudo
informado por usuarios. Tratar ambos como globalmente visiveis permitiria que um
texto privado contaminasse dados compartilhados. Filtrar apenas no nivel HTTP
tambem deixaria repositorios e associacoes internas sujeitos a vazamento.

O modelo experimental mantinha todos os identificadores de observacao dentro de
`SourcePosting`. Persistir essa lista duplicaria a relacao existente no banco,
criaria atualizacoes crescentes e permitiria divergencia entre duas fontes de
verdade.

## Decisao

Toda `SourcePosting` e `Opportunity` possui um `CatalogScope` explicito:

- `PRIVATE` exige `owner_user_id`;
- `SHARED` proibe `owner_user_id`;
- consultas de repositorio exigem o escopo;
- associacoes entre oportunidade e publicacao devem pertencer ao mesmo escopo.

A identidade de uma publicacao e
`(scope, source_id, original_id)`. Assim, dois usuarios podem importar a mesma
chave sem compartilhar dados, enquanto repeticoes no mesmo escopo permanecem
idempotentes.

Importacoes manuais sao sempre privadas. A URL e apenas proveniencia nesta
etapa; nenhum acesso de rede ocorre. Tornar uma entrada compartilhada exigira um
caso de uso futuro explicito, com verificacao de natureza publica e politica da
fonte.

`SourcePostingObservation` e imutavel e preserva payload estruturado, URL,
referencia local, hashes, metodo de ingestao e versoes. `SourcePosting` guarda
somente o ponteiro atual. O historico e reconstruido pela relacao das
observacoes, sem uma lista duplicada no registro da publicacao.

Cada publicacao inicia ligada a uma `Opportunity` propria. Agrupamento
multi-fonte e merge de oportunidades ficam fora desta etapa e exigirao regras
versionadas e historico explicito.

## Consequencias

- ownership e visibilidade sao protegidos no dominio, repositorio e banco;
- a tabela de associacao impede vinculo entre escopos diferentes;
- uma publicacao pertence a uma oportunidade por vez;
- mudanca do conteudo manual cria nova observacao sem reescrever a anterior;
- uma chave de idempotencia deve permanecer estavel para a mesma vaga;
- `JobPosting` continua sendo projecao reconstruivel e nao recebe tabela;
- deduplicacao futura precisara de um caso de uso de merge auditavel.

## Alternativas consideradas

### Catalogo separado por usuario

Rejeitada porque duplicaria publicacoes publicas quando conectores forem
adicionados.

### Visibilidade apenas na API

Rejeitada porque nao protegeria consultas internas, jobs ou associacoes no
banco.

### Lista de observacoes dentro da publicacao

Rejeitada porque duplicaria a relacao canonica e faria cada nova observacao
reescrever uma colecao crescente.
