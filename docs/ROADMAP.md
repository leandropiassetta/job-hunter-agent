# Roadmap

## Principios de evolucao

- O MVP e o primeiro fluxo habilitado do produto final, nao um projeto separado.
- O sistema evolui como monolito modular por fluxos verticais verificaveis.
- Cada etapa implementa somente o necessario para seu resultado observavel, com invariantes e caminho de migracao compativeis com producao.
- Dominio e casos de uso nao dependem de ORM, HTTP, filas, navegador ou provedor de IA.
- Abstracoes protegem fronteiras e riscos identificados; possibilidades imaginadas nao justificam novas camadas.
- Regras permanecem deterministicas, configuraveis, versionadas e explicaveis.
- Nenhuma fase pode inventar ou completar dados profissionais por inferencia.
- Conectores dependem de acesso permitido e revisao dos termos da fonte.
- Envio de candidatura permanece fora do MVP.

Antes de iniciar uma etapa, sua revisao deve responder:

1. Esta implementacao continuara valida em producao?
2. Existe acoplamento desnecessario?
3. Alguma simplificacao obrigara reescrita ou migracao insegura?
4. Existe uma abstracao sem necessidade atual ou previsivel demonstravel?

Isolamento por `user_id`, idempotencia, proveniencia, auditoria, privacidade, retencao e expurgo sao requisitos transversais. Nao serao adiados para uma fase final de robustez.

## Execucao atual

Este e o unico lugar que registra a etapa vigente e a proxima acao. O protocolo
de execucao e revisao esta em [ENGINEERING_WORKFLOW.md](ENGINEERING_WORKFLOW.md).

- Etapa de produto vigente: Etapa 10 (MVP SaaS, ADR-0021). A 10A, a 10B, a
  10B2, a 10B3, a 10C e a 10D estao concluidas; a 10E esta em andamento
  (piloto local desde 2026-12-02, Missao 21) e pausada por uma intervencao
  pontual de UI/UX decorrente do uso real. A intervencao nao muda a sequencia
  do produto; a 10E e retomada em seguida (ver Etapa 10E).
- Registro ativo:
  [work/2026-12-04-ux-22c-dashboard-reads.md](work/2026-12-04-ux-22c-dashboard-reads.md)
  (22C); contexto da intervencao e ponto de interrupcao da 10E em
  [work/2026-12-03-ux-onboarding-intervention.md](work/2026-12-03-ux-onboarding-intervention.md); ultimo
  incremento concluido:
  [work/2026-12-03-ux-22b-onboarding-explanations.md](work/2026-12-03-ux-22b-onboarding-explanations.md)
  (22B).
- Lote vigente (secao 14 do workflow), autorizado pelo Product Owner em
  2026-11-30 (Missao 20), com push e CI autorizados para cada incremento
  aprovado, ate 4 chamadas por incremento e 24 no total (ampliado pelo Product
  Owner em 2026-11-30 para 10 chamadas na 20B e 30 no total e em 2026-12-02
  para 11 na 20B e 31 no total, para 5 na 20C e 32 no total e para 8 na 20D
  e 36 no total e para 5 na 20E e 37 no total e para 7 na 20F e 40 no total), em ordem: 20A
  reconciliacao normativa; 20B API JSON e SPA (10B); 20C upload de curriculo;
  20D calibracao do matching; 20E feed automatico (10C); 20F Lever, Ashby e
  registro curado (10D). Termina no gate humano da 10E. Nao autoriza merge,
  deploy, cobranca, infraestrutura, IA externa com dados pessoais nem envio real
  de candidaturas.
- Proxima acao: 22C em revisao do delta pelo Codex (chamada 4 de 5, depois das 14:16 locais; a chamada 3 falhou por limite de uso da conta do Codex; candidato revisado na chamada 2; contrato
  novo da API, somente leitura). A 22A e a 22B estao concluidas (aprovadas,
  publicadas, CI verde; a 22B aprovada na chamada 5 de 6). A 22A e a 22B
  ([plano](superpowers/plans/2026-12-03-ux-onboarding-dashboard.md)),
  autorizadas pelo Product Owner em 2026-12-03 (Missao 22) com rascunho somente
  em memoria, ate 3 chamadas ao Codex na 22A e ate 4 na 22B (ampliado pelo
  Product Owner em 2026-12-03 para 5, repondo a chamada perdida, e para 6
  depois da falha por limite de uso), push e CI apos
  `APPROVED`. Em 2026-12-03, depois da 22A, o Product Owner autorizou uma
  consulta unica ao IBGE para o catalogo local de UFs e municipios e a 22C
  depois da 22B aprovada e com CI verde, com o orcamento do plano (ate 4
  chamadas, ampliado pelo Product Owner em 2026-12-04 para 5 depois da falha
  por limite de uso). Depois da 22C aprovada, publicada e com CI verde, retomar a 10E
  pelo roteiro
  "Retomada apos a intervencao de UI/UX". O lote da Missao 20 terminou; a
  Missao 21 nao autoriza incrementos funcionais novos nem ultrapassa o gate
  humano da 10E.
- Pendencia menor: F20D-008 (`DEFERRED`) do incremento
  [work/2026-12-02-matching-calibration.md](work/2026-12-02-matching-calibration.md):
  separar score absoluto e ajuste em `ScoreReason.impact` na proxima revisao
  do contrato de motivos do scorer, com nova revisao da politica.
- Pendencia menor: DOC-001 (`DEFERRED`) do incremento
  [work/2026-11-30-codex-review-integration.md](work/2026-11-30-codex-review-integration.md),
  a corrigir no proximo incremento que alterar `src/codex_review/` ou seu
  plano, com revisao propria.

Proximas acoes planejadas de engenharia. Elas nao alteram a sequencia do
produto e cada uma inicia por autorizacao do Product Owner:

1. revisao retrospectiva do scoring da 10A pelo Codex, com alvo principal
   `6aeb6f6..7eae9f1` (concluida: SCORE-001 e SCORE-002);
2. correcao dos problemas confirmados (concluida: analisador estrutural unico,
   `deterministic-scorer-4`, publicado com CI verde);
3. validacao funcional do matching (concluida no lote da Missao 19, 19A, com dados ficticios; validacao com dados reais pendente da 10E);
4. reconciliacao formal (preparacao no lote da Missao 19, 19B) de
   [JOB_HUNTER_ARCHITECTURE_V2_PLAN.md](JOB_HUNTER_ARCHITECTURE_V2_PLAN.md) com
   ADRs e roadmap. Ate essa reconciliacao, o plano V2 e uma proposta e nao
   altera a sequencia aprovada.
5. execucao autonoma prolongada da engenharia multiagente (evolucao
   obrigatoria, requisito do Product Owner de 2026-11-30): protecao contra
   suspensao durante todo o ciclo da missao e liberada ao fim, prazo e duracao
   das chamadas tambem por relogio de parede, registro de PIDs, deteccao de
   interrupcoes e retomada sem duplicar chamadas; avaliar infraestrutura remota
   persistente para operar com o Mac suspenso, fechado ou desligado, sem
   provisionar recurso externo antes de ADR e aprovacao humana (ADR-0020).
   Ate la, a regra operacional de `AGENTS.md` e a secao 15 do workflow valem
   para cada missao; as evolucoes da ferramenta ficam para o incremento que a
   alterar, junto com DOC-001.

## Fundacao concluida

### Fase 1 - Definicao e estrutura

**Status:** concluida.

- requisitos e limites de seguranca documentados;
- configuracoes ficticias e protecao de arquivos locais definidas;
- arquitetura modular e contratos conceituais registrados;
- nenhum acesso real ou automacao de candidatura.

### Fase 2 - Nucleo deterministico em memoria

**Status:** concluida.

- dominio tipado, scoring explicavel e regras configuraveis;
- coletores ficticios e consolidacao de evidencias;
- relatorios Markdown e CSV;
- testes unitarios, de integracao e de contrato.

### Incrementos 3.1 e 3.2 - Descoberta e catalogo central

**Status:** concluidos em memoria, com dados ficticios.

- descoberta deterministica de fontes e propostas sujeitas a revisao;
- `SourceRegistry`, publicacoes, observacoes e oportunidades;
- catalogo compartilhado e relacoes isoladas por usuario;
- repositorios tipados em memoria e estado de sincronizacao separado de cache.

Esses incrementos permanecem validos como fundacao e testes. Sua ativacao operacional ocorrera somente nas etapas que introduzirem persistencia, fontes permitidas e workers.

## Sequencia aprovada

### Etapa 1 - Revisao arquitetural e ADRs

**Status:** concluida.

- adotar evolucao por fluxos verticais em monolito modular;
- definir PostgreSQL como estado operacional desde o primeiro fluxo persistente;
- tornar importacao manual uma funcionalidade permanente;
- limitar o estado pessoal inicial e adiar a maquina completa de candidatura;
- reorganizar o roadmap para entregar primeiro o fluxo testavel com curriculo real.

**Criterio de aceite:** `AGENTS.md`, especificacao, arquitetura, roadmap, README e ADRs nao apresentam ordens conflitantes.

### Etapa 2 - Profile

**Status:** concluida.

Escopo:

- modelar `User` como proprietario dos dados privados;
- separar artefato original do curriculo e `ResumeVersion` estruturada;
- modelar `PreferenceVersion` imutavel e contextual;
- registrar origem, instante, autor e versao de cada alteracao;
- criar casos de uso e portas estritamente necessarios para criar, consultar e substituir a versao ativa;
- distinguir nome da conta de nome declarado no curriculo;
- manter adaptadores em memoria para testes;
- oferecer importacao local segura de TOML estruturado e curriculo textual `.txt`;
- importar dados reais somente de arquivos locais ignorados pelo Git;
- nunca promover extracao inferida a fato validado sem revisao humana.

Fora do escopo:

- PostgreSQL e migrations;
- autenticacao HTTP;
- parsing por IA;
- fontes reais e dashboard.

Criterios de aceite:

- uma alteracao cria nova versao e nao sobrescreve a anterior;
- repeticao da versao ativa e idempotente, enquanto restauracao historica e nova proveniencia criam nova versao;
- perfil e preferencias exigem `user_id`;
- erros de conflito, concorrencia e referencia possuem taxonomia propria;
- uma futura avaliacao consegue referenciar versoes exatas;
- fixtures e exemplos permanecem inteiramente ficticios;
- Ruff, MyPy e Pytest passam.

### Etapa 3 - PostgreSQL, migrations e Unit of Work

**Status:** concluida.

Escopo:

- adicionar PostgreSQL local por Docker Compose;
- implementar adaptadores SQLAlchemy 2;
- versionar schema com Alembic;
- coordenar escritas transacionais por Unit of Work;
- proteger `(user_id, version_number)` por restricao unica e bloqueio do usuario sem usar o numero como identidade;
- persistir somente os agregados canonicos de Profile;
- proteger no banco que versoes ativas pertencam ao mesmo usuario;
- traduzir falhas do banco para a taxonomia da aplicacao;
- adicionar testes de integracao contra PostgreSQL real;
- manter mapas em memoria nos testes unitarios.

Criterios de aceite:

- reiniciar o processo nao perde dados;
- migrations sobem e descem de forma testada quando a reversao for segura;
- isolamento e unicidade sao protegidos no banco;
- teste com falha forcada entre etapas comprova rollback total da importacao de Profile;
- falha durante uma operacao atomica nao deixa estado parcial;
- nenhum segredo ou dado pessoal entra no Git ou nos logs.

### Etapa 4 - Catalogo canonico e importacao manual privada

**Status:** concluida.

Escopo:

- definir `SourcePostingObservation`, `SourcePosting` e `Opportunity` como modelos
  canonicos persistentes;
- modelar visibilidade e ownership antes das migrations do catalogo;
- iniciar com uma relacao `1 SourcePosting -> 1 Opportunity`, sem agrupamento
  heuristico;
- implementar importacao permanente de conteudo de vaga informado pelo usuario,
  com URL opcional preservada como proveniencia;
- manter toda importacao manual privada por padrao e isolada por `user_id`;
- preservar texto original, hash, origem e datas sem criar uma tabela para a
  projecao `JobPosting`;
- adiar leitura remota da URL e conectores para a Etapa 7.

Criterios de aceite:

- uma vaga real fornecida localmente atravessa o pipeline canonico sem entrar no
  Git;
- repetir a mesma operacao e idempotente;
- um usuario nao consegue consultar uma importacao privada de outro usuario;
- cada publicacao possui uma oportunidade, sem apagar a identidade da fonte;
- nenhuma operacao desta etapa acessa a rede;
- falhas sao explicitas e nao apagam observacoes anteriores.

### Etapa 5 - Matching deterministico e auditavel

**Status:** concluida.

#### Etapa 5A - Contratos reproduziveis

**Status:** concluida.

Entregue:

- acesso explicito a oportunidades privadas e compartilhadas;
- `MatchEvaluationInput` com versoes exatas, instante e hash;
- evidencias multi-fonte sem limitar a avaliacao a uma unica observacao;
- `ScoringPolicyVersion` com snapshot canonico e SHA-256;
- conversao pura de `ScoreEvaluation` para `MatchEvaluation`;
- retry identificado separadamente de reavaliacao;
- historico reconstruido pelas avaliacoes, sem lista duplicada em
  `UserJobMatch`;
- consistencia entre a projecao atual de `SourcePosting` e sua observacao.

#### Etapa 5B - Matching persistente e fluxo local

**Status:** concluida.

Escopo:

- gerar candidatos por filtros amplos e nao eliminatorios;
- processar uma oportunidade explicita ou lotes paginados, sem varrer o produto
  cartesiano de usuarios e vagas;
- aplicar o scoring deterministico existente ao perfil e preferencias versionados;
- persistir avaliacao, motivos, lacunas, competencias transferiveis e riscos;
- persistir `ScoringPolicyVersion` uma vez e referencia-la nas avaliacoes;
- referenciar `ResumeVersion`, `PreferenceVersion` e todas as observacoes usadas;
- proteger o escopo da oportunidade por referencias no banco;
- tornar retry idempotente e reavaliacao append-only;
- manter o indicador de entrevista identificado como heuristica;
- oferecer um comando local que execute o fluxo com Profile e vagas privadas
  persistidos;

Criterios de aceite:

- stack ou idioma diferente nao elimina isoladamente uma vaga;
- reavaliacao cria historico e nao sobrescreve o score anterior;
- retry da mesma requisicao nao duplica a avaliacao;
- toda recomendacao pode ser reconstruida pelas versoes e evidencias;
- o fluxo local usa dados reais ignorados pelo Git e produz resultado auditavel.

### Etapa 6 - FastAPI e dashboard local

**Status:** concluida.

Escopo:

- expor casos de uso por schemas HTTP independentes do dominio e ORM;
- exigir contexto de usuario em toda operacao privada;
- usar query services e projecoes para as telas de leitura;
- permitir importar curriculo e preferencias versionadas e importar conteudo de vaga;
- exibir prioridades, motivos, fontes, lacunas, riscos e dados desconhecidos;
- introduzir `UserOpportunityState` minimo;
- criar `Application` minima somente ao registrar candidatura manual;
- permitir `SAVE`, `INTERESTED`, `IGNORE` e registro de candidatura manual;
- manter uma identidade local segura para desenvolvimento sem transformar esse adaptador na autenticacao final do SaaS.

Entregue:

- API autenticada por identidade local configurada, sempre limitada ao loopback;
- imports TOML por bytes limitados, sem expor caminhos locais ao servidor;
- read model PostgreSQL com isolamento, filtros e paginacao por cursor;
- dashboard responsivo sem dependencias ou ativos remotos;
- decisoes pessoais revisionadas, idempotentes e auditaveis;
- recibos imutaveis de candidatura por canal, com `APPLIED` derivado;
- testes do fluxo completo com reinicio real da aplicacao e PostgreSQL.

Limitacao conhecida: preferencias sao alteradas no TOML privado e versionadas
por uma nova importacao. Um editor visual dedicado ainda nao foi implementado.

Criterios de aceite do MVP pessoal do analisador e beta privado do motor:

- um usuario importa seu curriculo real sem coloca-lo no Git;
- configura e versiona preferencias;
- importa vagas reais de forma privada;
- executa matching e consulta justificativas no dashboard;
- organiza oportunidades e registra candidatura manual;
- `APPLIED` e derivado da candidatura e nao possui segunda fonte de verdade;
- reinicia o sistema sem perder historico;
- consegue reconstruir a origem e as versoes de cada recomendacao.

### Etapa 7 - Primeira fonte permitida

**Status:** concluida.

Escopo:

- revisar e registrar a politica de acesso de uma fonte publica permitida;
- implementar um conector somente leitura acionado manualmente;
- validar URL, redirecionamentos, destino, tamanho e tipo de conteudo;
- preservar payload permitido ou hash, proveniencia, versao do conector e datas;
- produzir o mesmo envelope canonico usado pela importacao manual;
- inserir publicacoes compartilhadas sem deduplicacao destrutiva.

Criterios de aceite:

- ao menos uma vaga real permitida e obtida remotamente pelo conector;
- repetir a sincronizacao e idempotente;
- nenhuma leitura acessa destino privado, autenticacao nao aprovada ou CAPTCHA;
- falhas sao explicitas e nao apagam observacoes anteriores.

Entregue:

- ADR da politica de acesso e conector generico para a Job Board API publica
  oficial do Greenhouse;
- configuracao local tipada por board, com aprovacao explicita e destino HTTP
  fixo;
- comando manual `sync-greenhouse`, sem scheduler, cache, login ou endpoint de
  candidatura;
- envelope versionado independente do schema HTTP do provedor;
- validacao de host, redirecionamento, status, tipo, tamanho, timeout e
  quantidade de vagas;
- normalizacao conservadora, idioma declarado, hashes remoto e normalizado e
  proveniencia completa;
- importacao por registro no catalogo compartilhado, com identidade original,
  observacoes append-only e sem deduplicacao entre fontes;
- bloqueio concorrente por identidade no PostgreSQL e idempotencia validada;
- teste real em 2026-07-28 com tres vagas publicas, seguido de sincronizacao
  inalterada, sem persistir o payload remoto no Git.

Limitacoes conhecidas:

- ausencia em uma resposta nao encerra a vaga automaticamente;
- sincronizacoes sem mudanca nao criam uma observacao artificial;
- tentativa, sucesso remoto, checkpoint, retry e cache ainda nao possuem estado
  operacional persistente e pertencem a Etapa 8.

### Etapa 8 - Scheduler e workers

**Status:** concluida.

Escopo:

- executar coleta e reavaliacao fora do processo HTTP;
- definir jobs idempotentes, retries, backoff, jitter, leases e recuperacao;
- persistir cursores e checkpoints no estado operacional;
- introduzir cache somente para dados recriaveis e conforme a politica da fonte;
- registrar tentativa, sucesso remoto, uso de cache, mudanca e erro separadamente;
- selecionar a tecnologia de fila por ADR com base nos requisitos observados.

Criterios de aceite:

- uma fonte falha sem interromper as demais;
- jobs repetidos nao duplicam efeitos;
- cache hit nao simula nova consulta remota;
- workers concorrentes nao processam o mesmo lease indevidamente;
- operacao possui metricas e logs estruturados sem segredos.

#### Etapa 8A - Sincronizacao operacional por fonte

**Status:** concluida.

Entregue:

- ADR que seleciona uma fila transacional no PostgreSQL sem introduzir um
  broker antes de haver necessidade operacional;
- jobs de sincronizacao idempotentes por fonte e janela de agendamento;
- coalescencia que mantem no maximo um job nao terminal por fonte;
- claim concorrente com `FOR UPDATE SKIP LOCKED`, lease persistente e
  recuperacao auditavel de execucoes abandonadas;
- tentativas persistentes, retries limitados, backoff exponencial e jitter
  deterministico;
- estado por fonte que distingue tentativa, sucesso remoto, cache, mudanca de
  dados e falha;
- cache PostgreSQL de lotes normalizados e recriaveis, com TTL e expurgo
  independentes do estado operacional;
- comandos one-shot `schedule-greenhouse` e `run-greenhouse-worker`, adequados
  para invocacao por cron ou `CronJob`;
- configuracao local de frequencia, cache, retry e lease, fora do Git;
- testes unitarios e concorrentes contra PostgreSQL real.

Limitacoes conhecidas:

- o scheduler e o worker nao sao daemons; a repeticao e responsabilidade do
  ambiente de execucao;
- ainda nao ha heartbeat de lease; a configuracao exige lease maior que o
  timeout HTTP e deve considerar o tempo total do lote;
- a Job Board API usada nao fornece cursor, `ETag` ou `Last-Modified` ao
  adaptador atual;
- o cache usa TTL configurado e nao implementa revalidacao HTTP;
- logs operacionais existem como eventos JSON da CLI, mas metricas e alertas
  pertencem a Etapa 9.

#### Etapa 8B - Reavaliacao assincrona de matching

**Status:** concluida.

Escopo:

- definir quais alteracoes de vaga, curriculo, preferencias ou politica
  invalidam uma avaliacao;
- selecionar matches por demanda e paginacao, sem produto cartesiano entre
  usuarios e oportunidades;
- adicionar um tipo de job independente de `source_sync`;
- reutilizar os contratos de lease e retry sem acoplar Matching ao conector;
- preservar idempotencia de retry e historico append-only de reavaliacao.

Entregue:

- ADR de invalidacao por snapshot canonico de dependencias;
- causas explicitas para mudanca de curriculo, preferencias, evidencias,
  politica, algoritmo e faixa configurada de frescor;
- hash que exclui o instante bruto e evita reavaliacao enquanto a faixa de
  frescor nao mudar;
- selecao paginada somente sobre `UserJobMatch` existentes de um usuario
  informado, sem produto cartesiano ou varredura global;
- jobs e tentativas de reavaliacao independentes de `source_sync`;
- coalescencia de um job ativo por usuario-oportunidade, claim concorrente,
  lease, recuperacao, retry, backoff e jitter;
- `evaluation_request_id` deterministico por usuario, oportunidade e snapshot;
- revalidacao do snapshot sob o lock de identidade e locks compartilhados das
  dependencias durante o scoring;
- comandos one-shot `schedule-matching-reevaluation` e
  `run-matching-worker`;
- testes unitarios e concorrentes contra PostgreSQL real.

Limitacoes conhecidas:

- novas oportunidades nao criam matches iniciais automaticamente;
- alteracoes sao detectadas por varredura paginada sob demanda, nao por outbox;
- scheduler e worker dependem de cron, `CronJob` ou supervisor externo;
- ainda nao ha heartbeat, metricas ou alertas;
- o comando exige `user_id` explicito e nao executa varredura global.

### Etapa 9 - Preparacao para beta publico

**Status:** concluida parcialmente. Os itens restantes (observabilidade,
retencao, exportacao e liberacao externa) passam para a Etapa 10 (ADR-0021).

Escopo:

- implementar autenticacao e autorizacao multi-tenant;
- definir deploy reproduzivel, backup, restauracao e recuperacao;
- adicionar logs estruturados, metricas, alertas e redacao de dados sensiveis;
- operacionalizar politicas de retencao, expurgo e exportacao de dados;
- revisar seguranca, privacidade, termos da fonte integrada e limites de uso.

Criterios de aceite do MVP publico Job Hunter:

- isolamento entre usuarios e protegido e testado em todas as operacoes privadas;
- backup e restauracao sao exercitados;
- incidentes e falhas da fonte sao observaveis sem expor dados pessoais;
- retencao e expurgo preservam dependencias e trilha minima auditavel;
- o fluxo das Etapas 4 a 8 funciona no ambiente publicado.

#### Etapa 9A - Fronteira de identidade e autorizacao

**Status:** concluida.

Entregue:

- principal autenticado tipado com usuario interno, subject e ator auditavel;
- porta de autenticacao substituivel no composition root da API;
- adaptador bearer local mantido exclusivamente para desenvolvimento e testes;
- ownership derivado da identidade autenticada, nunca de parametros do cliente;
- autoria das mutacoes derivada do principal, sem registrar credenciais;
- resposta indistinguivel para tentativa de enumerar recurso privado alheio;
- testes do mesmo processo com dois tenants e oportunidades privadas isoladas;
- ADR que adia senhas, RBAC e schema de identidades ate existir uma estrategia
  real de autenticacao.

Limitacoes conhecidas:

- o bearer local continua sendo de usuario unico por configuracao;
- ainda nao existem login publico, sessao, revogacao ou onboarding;
- identidade externa ainda nao possui vinculo persistente com o usuario interno;
- `TrustedHost` e o comando `serve` continuam deliberadamente limitados a
  loopback.

#### Etapa 9B - Identidade publica e sessao

**Status:** em andamento.

Escopo:

- selecionar por ADR um mecanismo de identidade adequado ao dashboard web;
- verificar credenciais no backend com issuer, audience, expiracao e assinatura;
- persistir o vinculo unico e revogavel entre identidade externa e `User`;
- definir onboarding e recuperacao sem armazenar senhas no produto;
- proteger sessao de navegador, logout e expiracao;
- testar dois usuarios no mesmo deploy e revogacao efetiva de acesso.

Esta etapa nao deve ser iniciada escolhendo tabelas ou bibliotecas antes da
decisao do mecanismo e do ambiente de deploy.

##### Etapa 9B1 - Lifecycle de identidade e sessao

**Status:** concluida.

Entregue:

- ADR que seleciona OIDC Authorization Code com PKCE e sessao opaca server-side;
- vinculo unico e revisionado de `(issuer, subject)` ao `User` interno;
- vinculo manual para usuario existente e registro automatico somente por
  politica explicita;
- proibicao de vinculo automatico por e-mail;
- Unit of Work atomica com Profile em memoria e PostgreSQL;
- sessoes com expiracao absoluta, revogacao e hashes independentes de token e
  CSRF;
- revogacao de identidade que invalida todas as sessoes;
- bloqueios concorrentes que impedem login de sobrescrever revogacao;
- autenticador HTTP de sessao e verificacao anti-CSRF para mutacoes;
- migration reversivel e testes de persistencia, concorrencia e isolamento.

Limitacoes conhecidas:

- ainda nao ha redirect, callback, logout HTTP ou integracao com IdP;
- cookies seguros ainda nao sao emitidos pelo dashboard;
- registro publico permanecera desabilitado ate configuracao explicita;
- expirados ainda nao possuem rotina de expurgo;
- o dashboard local continua usando bearer em `sessionStorage`.

##### Etapa 9B2 - Fluxo OIDC no navegador

**Status:** implementacao concluida; smoke test com IdP real pendente.

Escopo:

- integrar Authorization Code e PKCE por um cliente OIDC mantido;
- validar assinatura, issuer, audience, expiracao, state e nonce;
- usar base URL e hosts explicitos sem confiar em cabecalhos arbitrarios;
- emitir cookies `HttpOnly`, `Secure`, `SameSite` e `__Host-` sem tokens OIDC;
- implementar login, callback, logout e tratamento seguro de falhas;
- remover o token do `sessionStorage` no modo publico;
- testar o fluxo com provedor falso local e realizar smoke test com um IdP
  configurado fora do Git.

Entregue:

- cliente Authlib com Authorization Code e PKCE S256;
- discovery e JWKS limitados por HTTPS, allowlist de hosts, tamanho e ausencia
  de redirecionamentos;
- validacao de assinatura, issuer, audience, expiracao, `iat`, `state`, `nonce`,
  `azp` e `at_hash` quando presente;
- tentativa server-side de uso unico com hash do `state` e segredos efemeros
  criptografados no PostgreSQL;
- base URL publica e `TrustedHost` explicitos, sem confiar em cabecalhos de proxy;
- login, callback e logout local com cookies `__Host-`, `Secure`, `SameSite=Lax`
  e sessao `HttpOnly`;
- verificacao de origem e double-submit CSRF ligado ao hash da sessao;
- dashboard sem `sessionStorage`, bearer ou tokens OIDC no modo publico;
- provedor falso e testes de issuer, allowlist, PKCE, replay, cookies e logout.

Limitacoes conhecidas:

- o smoke test com IdP real depende de credenciais e callback fora do Git;
- logout local nao encerra a sessao global do IdP;
- rotacao da chave de protecao invalida apenas tentativas OIDC ainda pendentes;
- tentativas e sessoes expiradas aguardam a politica de retencao e expurgo;
- cadastro automatico continua fechado por padrao e ainda nao ha comando
  administrativo para vincular uma identidade antes do primeiro login.

##### Etapa 9C - Deploy privado reproduzivel

**Status:** em andamento.

###### Etapa 9C1 - Imagem e contrato de runtime

**Status:** concluida.

Entregue:

- ADR do runtime privado, independente de provedor e sem antecipar Kubernetes;
- imagem OCI unica para aplicacao e operacoes, com base por digest e
  dependencias de producao em versoes exatas;
- runtime numerico nao-root, filesystem somente leitura, sem capabilities e
  com limites explicitos no template Compose;
- segredos montados por arquivos, com conflito entre valor direto e `_FILE`
  rejeitado na inicializacao;
- URL do banco protegida contra representacao acidental na configuracao;
- migration com a mesma imagem, executada separadamente e antes da API;
- liveness independente e readiness validando PostgreSQL;
- build da imagem e contrato de usuario nao-root verificados no CI;
- runbook de build, configuracao, migration, verificacao, rotacao e rollback.

Limitacoes conhecidas:

- o lock exato ainda nao inclui hashes, SBOM ou assinatura da imagem;
- o Compose e referencia de uma instancia, sem rollout ou alta disponibilidade;
- TLS, PostgreSQL e secret manager sao dependencias externas do ambiente;
- este incremento isolado nao autoriza trafego publico.

###### Etapa 9C2 - Backup e restauracao

**Status:** concluida.

Entregue:

- ADR de backup logico criptografado e restore isolado;
- baseline explicito de RPO, RTO, frequencia, retencao e ownership;
- imagem operacional separada, nao-root e fixada em PostgreSQL 17.11;
- `pg_dump` custom enviado diretamente ao `age`, sem dump em claro no storage;
- manifesto sem payload com hash, versoes, schema e fingerprints da origem;
- chave privada ausente do processo de backup e recipients multiplos permitidos;
- restore protegido por credencial separada, sufixo `_restore_verify`,
  confirmacao explicita e fingerprint diferente da origem;
- descriptografia em `tmpfs`, restore transacional e verificacao de schema,
  tabelas, constraints e inventario;
- templates Compose separados para backup e restore;
- drill completo com dados ficticios executado pelo CI.

Limitacoes conhecidas:

- agendamento, copia off-site, lifecycle imutavel e alertas pertencem ao
  ambiente de deploy;
- o dump logico nao inclui roles e tablespaces globais;
- RPO inferior a 24 horas exigira snapshot ou PITR do provedor;
- bases maiores que o `tmpfs` exigirao volume temporario criptografado;
- perder todas as identidades `age` torna os artefatos irrecuperaveis.

###### Etapa 9C3 - Smoke OIDC real e liberacao privada

**Status:** em andamento.

Etapa 9C3a concluida no repositorio:

- ADR separando preflight automatizado de evidencia real do ambiente;
- importacao administrativa de Profile sem criar vaga ou matching artificial;
- vinculo idempotente de `subject` OIDC conhecido para usuario existente;
- leitura do `subject` por arquivo privado limitado, sem valor no argv ou log;
- preflight HTTPS limitado e sem redirects, cookies, codes ou tokens;
- verificacao de health, readiness, headers, modo OIDC, sessao anonima,
  authorization host, callback, `state`, `nonce` e PKCE `S256`;
- runbook de bootstrap, smoke humano, graceful shutdown e evidencia minima.

Etapa 9C3b1 concluida como avaliacao tecnica, sem decisao vigente:

- comparacao inicial de Render Virginia, Google Cloud Run e host Docker
  autogerenciado;
- template de Blueprint image-backed com web service pago, PostgreSQL 17
  privado e configuracao OIDC;
- publicacao por tag deliberada no GHCR com digest, SBOM e proveniencia;
- migration bloqueante antes do deploy, readiness e encerramento gracioso;
- compatibilidade explicita com URLs PostgreSQL sem DBAPI fornecidas pelo
  provedor;
- runbook de provisionamento, bootstrap, smoke e limites operacionais;
- gatilhos mensuraveis para reavaliar regiao, provedor e capacidade.

O ADR-0020 substituiu a selecao antecipada do ADR-0019. A Etapa 9C3b2 esta
suspensa e nenhum ambiente externo foi provisionado.

Concluido:

- candidata `private-v0.1.0-rc.3` publicada no GHCR com SBOM, proveniencia e
  digest verificado pelo proprio runtime;
- template experimental preservado sem manifesto provisionavel;
- gate remoto executado antes da publicacao e novamente dentro do workflow de
  release.

Gate obrigatorio antes de retomar qualquer liberacao externa:

- executar o roteiro de `docs/LOCAL_MVP_ACCEPTANCE.md` com dados reais locais;
- registrar problemas de utilidade, scoring, fluxo e usabilidade;
- obter aceite explicito do usuario sobre o MVP local;
- comparar em conjunto alternativas de compute, banco, identidade, regiao,
  seguranca, operacao e custo;
- comparar modelos de IA e politicas de envio de dados somente se a validacao
  demonstrar necessidade;
- registrar a escolha futura em nova ADR antes de autenticar ou provisionar.

### Etapa 10 - MVP SaaS

**Status:** em andamento (ADR-0021, complementado pelo ADR-0023).

Transforma o MVP pessoal em um MVP SaaS publico para vagas de engenharia de
software no Brasil, com cadastro aberto, custo alvo de ate US$ 15 por mes e
as Etapas 10E e 10G como gates humanos. Nenhuma conta externa e criada antes da
aprovacao da 10G.

Sequencia (ADR-0023, D1): 10A, 10B, 10B2, 10B3, 10C, 10D, 10E, acompanhamento
manual (D5), 10F, 10G; validacao manual autorizada pode ser antecipada. A descoberta real de fontes (D11) segue 10D e depende de
ADR propria.

Entregas de valor (ADR-0023): rotulos sobre estas etapas, cada uma em um unico
rotulo, sem criar etapas novas.

| Rotulo | Etapas |
|---|---|
| Discovery | 10B, 10B2, 10B3, 10C, 10D, 10E, 10F, 10G, descoberta real de fontes, acompanhamento manual |
| Intelligence | Etapa 11, estimativa de mercado salarial |
| Agent | Etapa 12, navegador remoto, Etapa 13, Etapa 14 |
| Pro | Live View, monetizacao |

Beta e lancamento (ADR-0023): beta experimental local apos 10E, somente em
loopback e sem cobranca; beta hospedado com convidados somente apos 10F e ADR de
infraestrutura com aprovacao especifica de alternativa, provedor e custos, sem
cobranca;
lancamento comercial amplo apos 10G, acompanhamento manual, decisao de preco
apoiada na pesquisa comercial (D10) e aprovacao especifica de pagamentos.

#### Etapa 10A - Scoring v2

**Status:** concluida (ADR-0022).

Escopo: evoluir o matching deterministico para uma versao 2 mais util e
auditavel, mantendo reproducibilidade e justificativas por evidencia.

Criterios de aceite:

- o scoring v2 e versionado e reproduzivel;
- cada match preserva justificativas e evidencias;
- a invalidacao versionada reavalia matches antigos.

Entregue:

- politica de scoring revisao 3 e algoritmo `deterministic-scorer-3`, depois substituido pelo `deterministic-scorer-4` (correcao de SCORE-001 e SCORE-002);
- grupos de localidade como catalogo versionado (14 regioes), escolhidos por
  usuario, com UF e pais ausentes tratados como desconhecidos;
- aliases de tecnologia sensiveis a caixa e tratamento de negacoes e opcionais
  em formatos reconhecidos;
- titulos de cargo em portugues, sinais `title_only` e `excluded_terms`;
- preferencias de cargo, tecnologia, senioridade, contrato e salario comparavel,
  nao eliminatorias; cargos desejados ficam separados da evidencia curricular;
- data de publicacao desconhecida com nota neutra configuravel;
- interpretacao conservadora da localidade do Greenhouse.

Limitacoes conhecidas:

- "go" em minuscula nao e detectado como tecnologia; requisitos em texto livre
  fora dos formatos reconhecidos precisam de revisao;
- `default_country_code` por fonte esta adiado, por falta de proveniencia por campo;
- a lista de cidades cobre regioes selecionadas, nao todo o Brasil;
- (algoritmo 4) cabecalhos da descricao nao se propagam entre linhas, porque a
  conversao HTML do Greenhouse separa cada elemento, inclusive negrito inline;
  um cabecalho desconhecido sem `:` em requisitos estruturados mantem o modo
  anterior; um qualificador positivo separado da lista fica ambiguo e nao gera
  requisito.

#### Etapa 10B - API JSON e SPA

**Status:** concluida (20B, publicada com CI verde em `ac9dc6d`).

Escopo: API JSON autenticada e SPA React + TypeScript + Vite servida pelo
FastAPI na mesma origem, com formulario de perfil por texto de curriculo colado
(sem IA) e fluxo "colar vaga".

Criterios de aceite:

- o usuario cadastra o perfil e cola vagas pela SPA;
- toda operacao privada deriva `user_id` do principal autenticado;
- nao ha servidor Node em producao.

Backlog do dashboard (limitacoes conhecidas da 10B, fora do escopo atual e
sem etapa propria ate priorizacao do Product Owner):

- edicao de formacao, de criterios obrigatorios, preferidos e de exclusao e da
  pretensao salarial pelo formulario (hoje preservados como carregados);
- visualizacao do historico de avaliacoes de uma oportunidade (hoje somente a
  avaliacao vigente);
- validacao do fluxo OIDC no navegador com IdP real (depende da 9C3b).

#### Etapa 10B2 - Upload de curriculo

**Status:** concluida (20C, ADR-0025, publicada com CI verde em `76ec342`).

Escopo: upload PDF e DOCX com extracao local, sem IA externa, e confirmacao e
correcao pelo usuario antes de criar uma `ResumeVersion`; exige ADR propria
(biblioteca e licenca, limites de tamanho, tipo e recursos, privacidade e
retencao) antes da implementacao.

Criterios de aceite:

- documentos invalidos, protegidos, maliciosos ou sem texto sao recusados com
  seguranca;
- nenhuma informacao profissional e inventada;
- isolamento por `user_id`, retencao e versionamento preservados.

#### Etapa 10B3 - Calibracao do matching

**Status:** concluida (20D, ADR-0026, publicada com CI verde em `987a9bc`).

Escopo: F19A-001 (estudo e interesse versus experiencia profissional), F19A-002
(modalidade e localidade) e o restante de V2-01 da
[proposta](superpowers/plans/2026-11-30-v2-reconciliation-proposal.md), com nova
revisao da politica.

Criterios de aceite:

- aderencia direta distingue evidencia profissional, estudo e interesse;
- campos da projecao somente com valor confirmado e consolidados por evidencia
  entre publicacoes;
- o score nao e apresentado como probabilidade de entrevista;
- testes de sensibilidade e regressao; avaliacoes historicas preservadas.

#### Etapa 10C - Feed automatico e worker continuo

**Status:** concluida (20E, ADR-0027, publicada com CI verde em `925723a`).

Escopo: worker continuo que sincroniza as fontes e gera o feed ranqueado por
usuario, com matching inicial automatico para novas oportunidades.

Criterios de aceite:

- novas vagas aparecem no feed sem comando manual;
- disponibilidade distingue confirmacao remota, cache e ausencia em listagem
  completa e ordenada por fonte;
- falha de uma fonte nao interrompe as demais;
- o worker respeita cotas e limites por usuario.

#### Etapa 10D - Lever, Ashby e registro curado de fontes

**Status:** concluida (20F, ADR-0028, publicada com CI verde em `f8f18f6`).

Escopo: conectores Lever e Ashby e registro de fontes com lista curada e revisada
de empresas, validando que o contrato nao depende da primeira plataforma e
preservando todas as publicacoes quando representarem a mesma oportunidade.
Gupy, LinkedIn e Indeed ficam fora.

Criterios de aceite:

- os novos conectores nao exigem mudanca nas regras de matching;
- testes de contrato protegem todos os conectores;
- possiveis duplicidades preservam canais e URLs;
- falha ou mudanca de uma fonte nao quebra as demais.

#### Etapa 10E - Aceite local

**Status:** em andamento (gate humano). Piloto local iniciado em 2026-12-02
(Missao 21) com 15 fontes aprovadas pelo Product Owner e feed continuo;
pausado em 2026-12-03 antes do onboarding do perfil real por uma intervencao
pontual de UI/UX (registro
[work/2026-12-03-ux-onboarding-intervention.md](work/2026-12-03-ux-onboarding-intervention.md)).
Banco, fontes, configuracoes, feed e metricas iniciais do piloto ficam
preservados fora do Git.

Escopo: o usuario valida o fluxo completo localmente com curriculo e vagas
reais fora do Git, conforme `docs/LOCAL_MVP_ACCEPTANCE.md`.

Criterios de aceite:

- aceite explicito do usuario sobre o MVP local, incluindo comparacao da
  descoberta automatica com a busca habitual;
- historico preservado apos reinicio;
- sem aceite, nao ha escolha de hospedagem, IdP ou modelos de IA.

Retomada apos a intervencao de UI/UX (somente depois da implementacao
aprovada, revisao pelo Codex, publicacao e CI verde):

1. retomar a 10E no ponto registrado no registro ativo;
2. validar o onboarding com o perfil real do usuario;
3. confirmar o matching automatico das vagas pelo feed;
4. executar o benchmark de relevancia do piloto;
5. medir a descoberta continua de novas oportunidades;
6. comparar os resultados com a busca habitual;
7. identificar falsos positivos, falsos negativos e fontes ausentes;
8. registrar feedback de relevancia como insumo para os futuros mecanismos de
   aprendizado continuo (sem uso automatico);
9. cumprir os criterios de aceite da 10E;
10. retomar a sequencia normativa deste roadmap somente apos o aceite humano.

Coleta periodica (10C) e reavaliacao deterministica (ADR-0012) nao sao
aprendizado continuo: nao alteram regras, pesos nem estrategias a partir do
uso.

#### Acompanhamento manual de processos

**Status:** planejada (ADR-0023, D5), apos 10E e antes do lancamento comercial
amplo.

Escopo: acompanhamento manual simplificado, com registro de retornos e
entrevistas pelo usuario, sem inferencia automatica e sem maquina detalhada de
etapas seletivas; entregue antes do lancamento comercial amplo.

#### Etapa 10F - Endurecimento para cadastro aberto

**Status:** planejada.

Escopo: teto configuravel de contas, cotas por usuario, limites de uso,
observabilidade sem dados pessoais, retencao, expurgo e exportacao, e revisao de
seguranca e privacidade.

Criterios de aceite:

- isolamento entre usuarios protegido e testado;
- incidentes e falhas de fonte observaveis sem expor dados pessoais;
- retencao e expurgo preservam dependencias e trilha minima auditavel.

#### Etapa 10G - Infraestrutura e lancamento

**Status:** planejada (gate humano).

Escopo: escolha conjunta de hospedagem, banco, identidade e regiao dentro do
custo alvo, registrada em nova ADR, e lancamento publico.

Criterios de aceite:

- aprovacao humana explicita da alternativa e de seus custos;
- backup e restauracao exercitados no ambiente publicado;
- o fluxo completo funciona no ambiente publicado.

#### Descoberta real de fontes

**Status:** planejada (ADR-0023, D11), apos 10D.

Escopo: descoberta permitida de novas fontes com propostas persistidas e
revisadas; o provedor de busca e escolhido por cobertura, permissoes, licenca,
qualidade e custo em ADR propria; descoberta nunca aprova fonte.

### Etapa 11 - Porta de IA em shadow mode

Modelo e provedor escolhidos por benchmarks de qualidade, privacidade,
orcamento e custo, somente apos 10E; a ADR desta etapa define orcamento, cache
versionado e consentimento antes de enviar dados pessoais (ADR-0023, D7).

Escopo:

- definir uma porta de analise semantica orientada ao caso de uso;
- implementar o primeiro provedor como adaptador substituivel;
- validar saida estruturada e tratar texto do curriculo e da vaga como dados nao confiaveis;
- registrar modelo, versao de prompt, hash das entradas, custo, latencia, confianca e resultado;
- comparar resultado com scoring deterministico e revisao humana;
- exigir politica e consentimento antes de enviar dados pessoais a um provedor externo.

Criterios de aceite:

- a IA nao altera ranking, estado ou candidatura;
- indisponibilidade do provedor nao interrompe o matching deterministico;
- resultados podem ser reprocessados e comparados;
- nenhuma afirmacao nova sobre o candidato e promovida automaticamente.

### Etapa 12 - Playwright publico e somente leitura

Escopo:

- executar navegador somente em dominios e acoes aprovados;
- separar planejamento por IA de execucao permitida por politica deterministica;
- registrar observacoes, alternativas, decisoes, confianca e resultados;
- implementar memoria operacional de sucessos e falhas;
- validar adaptacoes por replay, fixtures, shadow mode ou ambiente de teste;
- interromper em CAPTCHA, login, escrita, dominio inesperado ou baixa confianca.

Criterios de aceite:

- pagina nao consegue alterar politica ou instrucoes do agente;
- adaptacao insegura nao e promovida;
- memoria relevante influencia decisoes futuras de forma rastreavel;
- retencao e expurgo respeitam dependencias e geram tombstones sem payload.

### Navegador remoto

**Status:** planejada (ADR-0023, D3), apos as medicoes da Etapa 12.

Escopo: ADR com alternativa, custo e isolamento por usuario de um navegador
remoto no backend; nenhum provedor antes da aprovacao especifica.

### Etapa 13 - Preparacao assistida de candidaturas

Escopo:

- classificar campos automaticos e perguntas criticas;
- preparar respostas apenas com fatos validados;
- adaptar curriculo sem inventar informacoes;
- pausar quando faltar regra aprovada ou contexto equivalente;
- mostrar uma pre-visualizacao completa para revisao humana;
- registrar decisao, contexto e aprovacao.

Esta etapa nao envia formularios.

### Etapa 14 - Envio controlado futuro

So sera considerado depois de evidencias operacionais, revisao de seguranca e autorizacao explicita, vinculada ao payload exato e revalidada antes do envio; envio incerto nunca e repetido, e CAPTCHA, MFA ou login nunca sao contornados (ADR-0023, D8 e D9). Devera respeitar termos, exigir confirmacao humana quando aplicavel, impedir respostas criticas nao validadas e manter trilha completa de cada acao.

### Estimativa de mercado salarial

**Status:** planejada (ADR-0023, D12), sem bloquear o MVP.

Escopo: estimativas de fontes permitidas com proveniencia, moeda, periodo,
regime, localidade, data, confianca e incerteza; independentes da pretensao e
do salario anunciado; nunca coleta protegida.

### Live View

**Status:** evolucao posterior ao MVP (ADR-0023, D4), dependente do navegador
remoto.

### Monetizacao

**Status:** planejada (ADR-0023, D10), apos evidencia de valor. A pesquisa
comercial esta autorizada desde ja, sem cobranca e sem contato externo nao
autorizado; pagamentos, contratacao e cobranca exigem aprovacao especifica.

## Objetivos estrategicos preservados

Objetivos de longo prazo do produto, mantidos durante o MVP e a intervencao de
UI/UX. Cada um entra somente pela etapa indicada, com ADR, plano e aprovacao
proprios; nenhum e antecipado.

| Objetivo | Onde entra |
|---|---|
| Descoberta autonoma de fontes | Descoberta real de fontes (ADR-0023, D11); descoberta nunca aprova fonte |
| Aprendizado operacional de estrategias de busca | Etapa 12 (memoria operacional versionada, validada por replay ou shadow mode) |
| Aprendizado de relevancia profissional | Evolucao posterior (calibracao com dados reais), a partir do feedback registrado no piloto e de um feedback explicito por vaga (relevante, parcialmente relevante ou irrelevante, com motivos), separado de interesse e de resultado de candidatura; requisito futuro, sem aprendizado automatico |
| Aprendizado com resultados de candidaturas | Acompanhamento manual de processos (D5) e Evolucao posterior |
| Inteligencia semantica | Etapa 11 (porta de IA em shadow mode) |
| Personalizacao de curriculos | Etapa 13, somente com fatos validados |
| Navegacao inteligente | Etapa 12 e Navegador remoto |
| Candidaturas assistidas | Etapas 13 e 14, com autorizacao especifica |

Aprendizado continuo exige validacao e versionamento antes de influenciar
decisoes e nunca altera regras persistentes sozinho (`AGENTS.md`, Fontes e
automacao).

## Evolucao posterior

- registrar retornos, entrevistas e resultados;
- calibrar pesos com dados reais sem apagar versoes anteriores;
- avaliar probabilidade estatistica somente com amostra suficiente;
- ampliar fontes com base em cobertura, qualidade, custo e confiabilidade;
- extrair modulos para servicos apenas quando limites operacionais medidos justificarem.
