# Registros de decisoes arquiteturais

Este diretorio contem Architecture Decision Records (ADRs). Cada ADR registra
contexto, decisao, consequencias e alternativas relevantes. Um ADR aceito nao e
reescrito para esconder uma mudanca: uma nova decisao deve substitui-lo
explicitamente.

Estados utilizados:

- `Proposto`: ainda depende de aprovacao;
- `Aceito`: orienta implementacoes futuras;
- `Substituido`: permanece no historico, mas aponta para a decisao sucessora;
- `Rejeitado`: foi avaliado e nao sera adotado.

## Indice

- [ADR-0001: Evolucao por fluxos verticais de producao](0001-production-vertical-slices.md)
- [ADR-0002: PostgreSQL como estado operacional persistente](0002-postgresql-operational-store.md)
- [ADR-0003: Importacao manual como entrada permanente](0003-manual-job-import.md)
- [ADR-0004: Estado minimo entre usuario e oportunidade](0004-minimal-user-opportunity-state.md)
- [ADR-0005: Modelos canonicos e projecoes reconstruiveis](0005-canonical-models-and-projections.md)
- [ADR-0006: Catalogo com escopo e importacoes privadas](0006-scoped-catalog-and-private-imports.md)
- [ADR-0007: Matching reproduzivel, isolado e multi-evidencia](0007-reproducible-scoped-matching.md)
- [ADR-0008: Persistencia transacional do matching por identidade](0008-transactional-matching-persistence.md)
- [ADR-0009: API local, read model paginado e interacoes minimas](0009-local-api-dashboard-and-interactions.md)
- [ADR-0010: Primeira fonte por API publica oficial do Greenhouse](0010-greenhouse-public-job-board-connector.md)
- [ADR-0011: Fila operacional e leases no PostgreSQL](0011-postgresql-operational-job-queue.md)
- [ADR-0012: Invalidacao versionada e reavaliacao orientada por matches](0012-versioned-matching-invalidation.md)
- [ADR-0013: Fronteira de autenticacao e autorizacao multi-tenant](0013-authentication-and-tenant-authorization-boundary.md)
- [ADR-0014: Identidade OIDC e sessoes server-side](0014-oidc-identity-and-server-side-sessions.md)
- [ADR-0015: Fluxo OIDC no navegador](0015-oidc-browser-flow.md)
- [ADR-0016: Runtime imutavel para deploy privado](0016-private-deployment-runtime.md)
- [ADR-0017: Backup PostgreSQL criptografado e restauracao isolada](0017-encrypted-postgresql-backup-and-restore.md)
- [ADR-0018: Preflight de release privada e bootstrap de identidade](0018-private-release-preflight-and-identity-bootstrap.md)
- [ADR-0019: Render e Google OIDC para a primeira liberacao privada (substituido)](0019-render-and-google-oidc-for-private-release.md)
- [ADR-0020: Aceite local antes da escolha de infraestrutura e IA](0020-local-acceptance-before-infrastructure.md)
- [ADR-0021: Escopo e sequencia do MVP SaaS](0021-saas-mvp-scope-and-sequence.md)
- [ADR-0022: Scoring v2 e preferencias por usuario](0022-scoring-v2-user-preferences.md)
- [ADR-0023: Reconciliacao V2, entregas de valor e sequencia](0023-v2-reconciliation-value-deliveries.md)
- [ADR-0024: Contratos da API gerados a partir do FastAPI](0024-generated-api-contracts.md)
- [ADR-0025: Extracao local do texto de curriculos PDF e DOCX](0025-resume-document-extraction.md)
- [ADR-0026: Calibracao do matching (politica 4, `deterministic-scorer-5`)](0026-matching-calibration.md)
- [ADR-0027: Feed automatico e worker continuo (10C)](0027-automatic-feed-worker.md)
- [ADR-0028: Lever, Ashby e lista curada de fontes (10D)](0028-lever-ashby-curated-sources.md)
