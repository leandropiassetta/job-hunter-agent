# ADR-0009: API local, read model paginado e interacoes minimas

- Status: Aceito
- Data: 2026-07-28

## Contexto

A Etapa 6 precisa habilitar o primeiro fluxo utilizavel sem acoplar casos de uso
ao FastAPI, expor registros ORM ou antecipar autenticacao multi-tenant. O
dashboard deve continuar valido quando o catalogo crescer, preservar vagas sem
avaliacao e distinguir disponibilidade, decisao pessoal e candidatura.

O estado pessoal aprovado possui apenas `NEW`, `SAVED`, `INTERESTED` e
`IGNORED`. Uma candidatura pode ocorrer em mais de um canal da mesma
oportunidade. Persistir tambem `APPLIED` criaria uma segunda fonte de verdade.

## Decisao

FastAPI e Uvicorn formam um adaptador de entrada. Endpoints chamam os mesmos
casos de uso transacionais usados pela CLI e nunca recebem `user_id` como
autoridade do cliente.

Para o ambiente local:

- o processo exige `JOB_HUNTER_LOCAL_USER_ID` e um bearer token com pelo menos
  24 caracteres;
- o servidor e iniciado somente em `127.0.0.1`;
- `TrustedHost`, CSP, `no-store` e cabecalhos defensivos limitam a superficie;
- o navegador mantem o token apenas em `sessionStorage`;
- esse mecanismo e substituivel e nao representa autenticacao de producao.

Imports HTTP recebem bytes TOML com limite de 2 MiB. O cliente nao envia um
caminho local para leitura pelo servidor; somente um nome de origem sanitizado e
preservado. O `user_id` do documento deve coincidir com a identidade configurada.

O dashboard usa uma porta de consulta separada e um read model PostgreSQL:

- escopo privado ou compartilhado e aplicado na consulta;
- a ordenacao usa score atual, atualizacao e UUID;
- oportunidades sem avaliacao recebem chave de ordenacao inferior, mas
  permanecem visiveis;
- paginacao e por cursor opaco, sem carregar o catalogo completo;
- detalhes preservam motivos, competencias transferiveis, lacunas, riscos,
  fontes e recibos de candidatura.

`UserOpportunityState` guarda a decisao atual e sua revisao. Cada alteracao gera
um registro auditavel e usa request idempotente e controle otimista de revisao.
Uma candidatura manual gera um recibo imutavel por
`(user_id, opportunity_id, source_posting_id)`. Canais distintos permanecem
independentes. `APPLIED` e calculado pela existencia de um ou mais recibos.

## Consequencias

- o MVP local sobrevive ao reinicio sem depender de estado em memoria;
- a API nao conhece tabelas e o dominio nao importa FastAPI;
- listagens podem crescer por paginas, sem varredura integral;
- tentativas repetidas nao duplicam decisoes ou candidaturas;
- o mesmo usuario pode registrar candidaturas em plataformas diferentes sem
  perder a origem;
- substituir a identidade local por autenticacao real nao altera os casos de
  uso;
- preferencias sao atualizadas pelo TOML privado versionado; um editor visual
  dedicado permanece uma melhoria de usabilidade.

O bearer local protege exposicao acidental no computador, mas nao oferece
gestao de sessao, rotacao, revogacao, recuperacao ou isolamento de um SaaS. O
servidor nao deve ser publicado fora do loopback.

## Alternativas consideradas

### Listar agregados pelos repositorios de escrita

Rejeitada porque causaria consultas em cascata, carregaria todos os registros e
misturaria necessidades de tela com contratos de escrita.

### Usar paginacao por offset

Rejeitada porque o custo cresce com paginas profundas e insercoes entre
requisicoes podem deslocar resultados.

### Aceitar `user_id` enviado pelo frontend

Rejeitada porque o identificador nao e prova de identidade e facilitaria acesso
horizontal indevido.

### Persistir `APPLIED` em `UserOpportunityState`

Rejeitada porque o recibo da candidatura ja e o fato canonico e uma
oportunidade pode ter mais de um canal.

### Implementar agora autenticacao SaaS

Rejeitada porque ainda nao existe deploy multiusuario. A fronteira de identidade
foi preservada sem antecipar provedor, cookies, recuperacao ou administracao.
