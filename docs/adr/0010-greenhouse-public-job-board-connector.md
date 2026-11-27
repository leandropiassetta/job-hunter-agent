# ADR-0010: Primeira fonte por API publica oficial do Greenhouse

- Status: Aceito
- Data: 2026-07-28

## Contexto

A Etapa 7 precisa provar a ingestao de vagas reais sem introduzir scheduler,
navegacao, autenticacao de terceiros ou automacao de candidatura. A primeira
fonte tambem deve continuar util quando o catalogo atender muitos usuarios.

O Greenhouse publica uma Job Board API de leitura para exportar vagas publicas.
O contrato `GET /v1/boards/{board_token}/jobs?content=true` nao exige
autenticacao. Varias empresas usam o mesmo contrato, portanto um adaptador de
ATS oferece mais reutilizacao que um scraper ou um conector exclusivo por
empresa.

## Decisao

Implementar um conector generico para a Job Board API publica do Greenhouse,
acionado somente por comando manual nesta etapa.

Cada empresa configurada representa uma fonte distinta e aprovada. O
`source_id`, o `board_token`, a empresa, a data da revisao e a referencia da
politica ficam em um arquivo TOML local. O host da API e o metodo HTTP nao sao
configuraveis.

O conector:

- executa somente `GET` no host fixo `boards-api.greenhouse.io`;
- solicita o conteudo publico das vagas sem credenciais;
- nao segue redirecionamentos;
- valida status, tipo e tamanho da resposta;
- limita quantidade de vagas e tempo de resposta;
- trata HTML da descricao como dado nao confiavel e extrai apenas texto;
- preserva URL original, identificador da fonte, idioma declarado, hash do
  registro remoto, versao do adaptador e instante da consulta;
- nao interpreta `updated_at` como data de publicacao;
- nao inventa requisitos, idioma, contrato, cidade ou salario ausentes;
- retorna erros de registros individuais sem invalidar os demais registros
  validos da mesma resposta.

O envelope produzido pelo conector pertence a camada de aplicacao. Modelos da
resposta Greenhouse pertencem ao adaptador e nao se tornam modelos canonicos.

As publicacoes sao inseridas no escopo compartilhado e identificadas por
`(shared, source_id, original_id)`. Cada publicacao cria inicialmente sua
propria `Opportunity`; nao ha agrupamento heuristico entre fontes. Cada registro
e importado em uma transacao independente para que uma falha nao desfaca vagas
validas do mesmo lote.

O hash do artefato identifica o registro JSON remoto e o hash do payload
identifica sua representacao normalizada. Uma repeticao com os mesmos hashes e
versao do adaptador e idempotente. Alteracao remota ou reprocessamento por uma
nova versao cria `SourcePostingObservation` imutavel. O conteudo bruto nao e
persistido; apenas o objeto normalizado, os hashes e a proveniencia permitida
sao mantidos.

## Limites deliberados

- A ausencia de uma vaga em uma resposta nao a marca como encerrada. Essa
  decisao exige checkpoints, politica de confirmacao e tolerancia a falhas da
  Etapa 8.
- Uma repeticao sem mudanca nao cria observacao apenas para atualizar horario.
  Tentativas e sucessos remotos duraveis pertencem a `SourceSyncState`, que sera
  persistido com scheduler e workers.
- Nao ha cache nesta etapa. Quando introduzido, cache continuara sendo
  recriavel e nao substituira estado operacional.
- Nao sao usados endpoints de candidatura, `POST`, login, CAPTCHA, Playwright
  ou IA.

## Consequencias

### Positivas

- uma unica integracao pode atender diversas empresas;
- coleta e matching continuam separados por uma fronteira estavel;
- o catalogo central evita repetir a mesma consulta para cada usuario;
- a identidade original preserva publicacoes equivalentes em plataformas
  diferentes;
- controles de rede permanecem pequenos e auditaveis.

### Negativas

- cada board ainda precisa de revisao e configuracao explicita;
- alguns campos permanecem desconhecidos porque a API nao os fornece;
- nao detectar desaparecimentos adia o encerramento automatico de vagas;
- o comando manual nao oferece cadencia nem recuperacao automatica.

## Alternativas consideradas

### Scraping de pagina publica

Rejeitado como primeira fonte. E menos estavel e adicionaria interpretacao de
interface sem necessidade quando existe API publica oficial.

### Conector exclusivo por empresa

Rejeitado. Duplicaria o contrato comum do ATS e dificultaria manutencao.

### Navegacao por IA antes da API

Rejeitada nesta etapa. IA sera usada quando a interface exigir interpretacao e
quando os limites de seguranca e replay estiverem implementados. Para um
contrato JSON oficial, aumentaria custo e variabilidade sem melhorar cobertura.

### Persistir a resposta bruta completa

Rejeitado por minimizacao de dados e porque o requisito de auditoria e atendido
por conteudo canonico, hash e proveniencia. Uma fonte futura podera exigir outra
politica de retencao.
