# Job Hunter Agent

Fundacao de um sistema auditavel para descobrir, organizar e priorizar vagas profissionais. O produto deve ampliar a quantidade de oportunidades relevantes analisadas sem transformar diferencas de linguagem, stack ou idioma em filtros eliminatorios automaticos.

## Estado do projeto

A Fase 2, os Incrementos 3.1 e 3.2, as Etapas 1 a 8, a Etapa 9A, a Etapa 9B1
e a implementacao da Etapa 9B2 entregam uma base deterministica local:

- pipeline ficticio de vagas, consolidacao, scoring e relatorios Markdown e CSV;
- registro tipado e configuravel de fontes e estrategias de descoberta;
- modelos auditaveis de evidencias, candidatos, propostas e decisoes;
- estrategias ficticias independentes e isoladas contra falhas;
- consolidacao conservadora de fontes por dominio e evidencia;
- propostas que sempre exigem revisao e nunca habilitam uma fonte;
- relatorio Markdown e comando CLI para a descoberta ficticia;
- catalogo canonico com publicacoes, observacoes imutaveis e oportunidades;
- escopos privados e compartilhados protegidos no dominio, repositorio e banco;
- importacao manual privada, idempotente e sem acesso de rede;
- oportunidades inicialmente individuais, preparadas para agrupamento futuro
  auditavel;
- contratos canonicos de matching isolados por usuario e escopo da oportunidade;
- entradas reproduziveis com evidencias multi-fonte, versoes exatas e hash;
- snapshots canonicos e enderecados por conteudo das regras de scoring;
- projecoes reconstruiveis de Profile e Catalog para o scorer;
- matching transacional, append-only e idempotente em memoria e PostgreSQL;
- referencias protegidas para curriculo, preferencias, politica e evidencias;
- relatorio auditavel e comando `local-match` para dados privados fora do Git;
- FastAPI autenticada por identidade local configurada e limitada ao loopback;
- read model PostgreSQL com filtros e paginacao por cursor;
- dashboard responsivo para importar, avaliar e organizar oportunidades;
- decisoes pessoais revisionadas com historico append-only;
- recibos de candidatura manual por canal, com `APPLIED` derivado;
- modelo detalhado de candidatura mantido apenas como exploracao sem persistencia;
- estado de sincronizacao e repositorios tipados em memoria;
- `User`, `ResumeVersion` e `PreferenceVersion` isolados por usuario;
- importacao TOML tipada e importacao textual `.txt` restritas a um diretorio local permitido;
- hashes distintos para o artefato bruto e para o conteudo estruturado;
- historicos imutaveis e ponteiros explicitos para as versoes atuais;
- PostgreSQL local por Docker Compose, schema versionado por Alembic e adaptador
  SQLAlchemy 2 para Profile e Catalog;
- Unit of Work transacional com rollback total, bloqueio concorrente por usuario e
  erros de persistencia traduzidos para a aplicacao;
- restricoes de banco para ownership, referencias ativas e numeros sequenciais;
- ADR que separa modelos canonicos de projecoes reconstruiveis do scorer;
- ADR que define visibilidade, ownership e importacao privada no Catalog;
- ADR que define matching reproduzivel, multi-evidencia e idempotencia de retries;
- conector generico somente leitura para a Job Board API publica oficial do
  Greenhouse;
- sincronizacao manual de boards revisados para o catalogo compartilhado;
- host fixo, sem redirecionamentos ou credenciais, com limites de tempo,
  resposta e quantidade;
- hash e proveniencia por registro, falhas isoladas e idempotencia concorrente;
- fila transacional de sincronizacao no PostgreSQL;
- scheduler e worker one-shot com jobs idempotentes, leases recuperaveis,
  retries, backoff e jitter;
- coalescencia de agenda para impedir jobs sobrepostos da mesma fonte;
- tentativas e estado operacional por fonte persistidos separadamente;
- cache recriavel de lotes normalizados, com TTL e expurgo configuraveis;
- eventos operacionais JSON sem segredos ou payloads;
- snapshots de dependencias que invalidam matching por curriculo, preferencias,
  evidencias, regras, algoritmo ou faixa de frescor;
- selecao paginada somente sobre matches existentes de um usuario explicito;
- fila independente de reavaliacao, com jobs, tentativas, leases, retries e
  idempotencia persistidos;
- revalidacao do snapshot sob o lock do match e locks compartilhados das
  dependencias antes de pontuar;
- scheduler e worker one-shot de reavaliacao com comandos operacionais proprios;
- fronteira de autenticacao substituivel com principal tipado e ownership
  derivado exclusivamente da identidade verificada;
- adaptador bearer local isolado do contrato de autenticacao de producao;
- testes multi-tenant que impedem enumeracao e alteracao de oportunidades
  privadas entre usuarios;
- vinculos OIDC persistentes sem usar e-mail como identidade;
- sessoes opacas com expiracao, revogacao e somente hashes de token e CSRF no
  PostgreSQL;
- Authorization Code com PKCE, discovery restrito e validacao local de ID token;
- tentativas OIDC curtas, de uso unico e persistidas com `state` em hash;
- `nonce` e verificador PKCE criptografados fora do navegador;
- login, callback e logout com sessao opaca e cookies `__Host-` seguros;
- dashboard sem bearer ou tokens OIDC no JavaScript no modo publico;
- imagem OCI unica, nao-root e com base fixada por digest;
- segredos montaveis por arquivo e URL do banco protegida na configuracao;
- migration separada do startup, liveness e readiness com PostgreSQL;
- template endurecido de deploy privado e runbook operacional;
- backup PostgreSQL custom criptografado em streaming com `age`;
- manifesto auditavel e restore transacional restrito a banco isolado;
- drill de recuperacao com verificacao de schema, constraints e inventario;
- importacao administrativa de Profile e vinculo OIDC deliberado sem abrir
  cadastro automatico;
- preflight HTTPS/OIDC limitado, auditavel e sem seguir redirects;
- pipeline de imagem por digest e artefatos experimentais para comparar uma
  futura liberacao privada sem selecionar provedor antecipadamente;
- testes unitarios, de integracao e de contrato.

A revisao arquitetural tambem esta registrada em ADRs. O produto segue como monolito modular por fluxos verticais, usando PostgreSQL desde o primeiro fluxo persistente e mantendo adaptadores em memoria para testes.

Testes e comandos ficticios continuam sem acesso externo. Coleta de rede exige
`sync-greenhouse` ou `run-greenhouse-worker` e uma configuracao local habilitada
e aprovada. O preflight de deploy acessa somente a origem HTTPS informada pelo
operador e nao segue o redirect OIDC.

Ainda nao estao implementados deduplicacao heuristica entre fontes, fontes
adicionais, matching inicial automatico para novas oportunidades, heartbeat de
jobs, revalidacao HTTP do cache, Playwright, navegacao por IA ou automacao de
candidatura.

## Proximo incremento

A Etapa 10 (MVP SaaS, ADR-0021) esta em andamento. A 10A (ADR-0022) esta concluida
e o scoring foi atualizado para a politica revisao 3, algoritmo
`deterministic-scorer-3`. Para uma politica local, incorpore as mudancas do exemplo
mantendo os ajustes privados e use uma revisao ainda nao persistida para esse
`policy_id`. Preserve as avaliacoes anteriores para auditoria. O aceite local
(10E) continua obrigatorio antes de escolher hospedagem, IdP ou modelos de IA.
O aceite prova o MVP localmente com o curriculo e as preferencias reais mantidos
fora do Git e cobre Profile, importacao de vagas,
matching, justificativas, estados pessoais e persistencia apos reinicio. Consulte
[LOCAL_MVP_ACCEPTANCE.md](docs/LOCAL_MVP_ACCEPTANCE.md).

Somente depois do aceite local serao comparados e escolhidos em conjunto o
provedor de hospedagem, banco, identidade e modelos de IA. Nao existe manifesto
de cloud ativo nem autorizacao para provisionar recursos pagos.

## Principios

- MVP como primeiro fluxo habilitado do produto final, sem projeto paralelo.
- Implementacao por fluxos verticais com qualidade de producao no dominio e nos casos de uso.
- Abstracoes somente para fronteiras, riscos e variacoes identificados.
- Regras e pesos configuraveis e versionados.
- Vagas remotas no Brasil sempre consideradas.
- Grupos de cidades configuraveis e expansivos.
- Vagas em stacks ou idiomas diferentes permanecem elegiveis.
- Pontuacoes acompanhadas por motivos e evidencias.
- Informacoes publicas consolidadas a partir de varias fontes permitidas.
- Fonte, URL, datas e confianca preservadas por evidencia.
- Conflitos entre fontes visiveis, sem sobrescrita silenciosa.
- Descoberta de novas plataformas gera propostas para revisao, nao acesso automatico.
- Monitoramento e cache configurados separadamente por fonte.
- Navegacao por IA e Playwright limitada por politica deterministica e registro de decisoes.
- Adaptacoes persistentes validadas por replay antes da promocao.
- Memoria operacional usa tentativas, estrategias, sucessos e falhas em decisoes futuras.
- Retencao e expurgo configuraveis, auditaveis e protegidos por referencias ativas.
- Toda decisao automatica registra motivo, evidencias, regras, confianca e origem.
- Pretensao, estimativa de mercado e salario anunciado preservados separadamente.
- Dados pessoais somente em arquivos locais fora do Git.
- Coleta limitada a mecanismos permitidos pelas fontes.
- Importacao manual por URL ou conteudo como funcionalidade permanente do produto.
- Revisao humana para respostas criticas e informacao ambigua.
- Estado pessoal inicial limitado a `NEW`, `SAVED`, `INTERESTED` e `IGNORED`.
- `APPLIED` derivado de uma candidatura manual registrada, sem segunda fonte de verdade.

## Documentacao

- [Especificacao do produto](docs/PRODUCT_SPEC.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Deploy privado](docs/DEPLOYMENT.md)
- [Backup e restauracao](docs/BACKUP_RESTORE.md)
- [Liberacao privada](docs/PRIVATE_RELEASE.md)
- [Registros de decisoes arquiteturais](docs/adr/README.md)
- [Regras permanentes do repositorio](AGENTS.md)

## Configuracao

O repositorio fornece somente exemplos sem informacoes pessoais:

- `config/candidate_profile.example.toml`: perfil legado usado pelo pipeline ficticio de scoring.
- `config/profile_import.example.toml`: documento versionado de Profile para importacao local.
- `config/manual_job_import.example.toml`: vaga ficticia para importacao manual privada.
- `config/greenhouse_source.example.toml`: board Greenhouse ficticio, revisado
  e desabilitado por padrao.
- `config/matching_operations.example.toml`: lote, retries, backoff, jitter e
  lease da reavaliacao de matching.
- `config/business_rules.example.toml`: regras e prioridades iniciais configuraveis.
- `config/sources.example.toml`: registro tipado e politicas das fontes permitidas.
- `config/navigation.example.toml`: limites conceituais da navegacao adaptativa.
- `config/retention.example.toml`: ciclo de vida e expurgo auditavel por classe de dado.
- `.env.example`: caminhos e valores nao sensiveis.

Arquivos reais devem ficar em `config/local/`. Todo o conteudo desse diretorio,
exceto o marcador `.gitkeep`, e ignorado pelo Git. O adaptador local aceita o
TOML estruturado, uma vaga manual em TOML ou um curriculo textual UTF-8 em
`.txt`, exige uma raiz
permitida e rejeita arquivo ausente, vazio, grande demais, com formato nao
suportado ou fora dessa raiz. As versoes estruturadas podem ser persistidas no
PostgreSQL pelos adaptadores de Profile e Catalog; o artefato original continua
fora do banco e do repositorio, com apenas sua referencia relativa e hash no
snapshot.

O arquivo de exemplo de regras registra como proposta inicial:

- remoto Brasil com prioridade propria;
- grupo configuravel de cidades da Grande Florianopolis;
- preferencia leve por vagas em portugues, sem excluir outros idiomas;
- reducao gradual da prioridade conforme a idade da vaga;
- preservacao historica de vagas encerradas;
- explicacoes obrigatorias para scores futuros;
- separacao das tres referencias salariais.

O exemplo de fontes alimenta a descoberta ficticia e define proveniencia, confianca por evidencia, consolidacao, allowlist de estrategias e propostas sujeitas a revisao. O conector Greenhouse possui configuracao operacional propria; as demais fontes continuam desabilitadas.

O exemplo de navegacao define estrategia de acesso, acoes permitidas, condicoes de parada, orcamento, confianca, memoria, tratamento de falhas, replay e criterios de promocao de conectores. A navegacao permanece desabilitada.

O exemplo de retencao separa memoria ativa, arquivo e expurgo. Seus prazos sao ilustrativos, a politica permanece desabilitada e deve ser revisada antes do uso operacional.

Os pesos de `business_rules.example.toml` alimentam o scoring atual. O registro de fontes alimenta a descoberta ficticia; navegacao e retencao continuam desabilitadas. Monitoramento e cache estao habilitados somente para uma instancia Greenhouse local, revisada e aprovada.

### Fonte publica Greenhouse

Crie a configuracao real em `config/local/greenhouse.toml`, usando
`config/greenhouse_source.example.toml` como referencia. Revise a
[documentacao oficial da Job Board API](https://developers.greenhouse.io/job-board.html)
e informe um `source_id` estavel, o `board_token`, a empresa e a data da
revisao. Habilite `enabled` e `access_approved` somente depois dessa revisao.

Com o PostgreSQL migrado e `JOB_HUNTER_DATABASE_URL` definido:

```bash
.venv/bin/job-hunter sync-greenhouse
```

O comando executa somente a leitura publica oficial, importa cada vaga em uma
transacao independente e imprime totais, erros e o hash da resposta. Uma leitura
remota confirma novamente uma vaga aberta de conteudo identico sem criar uma
observacao. Uma leitura de cache nao renova essa confirmacao. A configuracao
real fica ignorada pelo Git. Tratar vagas ausentes da listagem exige verificar
um snapshot completo e ordenar confirmacoes por fonte; esse fluxo segue pendente.

Para a execucao operacional, use comandos one-shot. O primeiro avalia a agenda
e cria no maximo um job; o segundo recupera leases expirados, reivindica e
processa no maximo um job:

```bash
.venv/bin/job-hunter schedule-greenhouse
.venv/bin/job-hunter run-greenhouse-worker
```

Um cron, `CronJob` ou supervisor externo deve repetir esses comandos. O cache
armazena apenas o lote normalizado e recriavel. Uso de cache nao e registrado
como novo sucesso remoto. Ainda nao ha heartbeat de lease, revalidacao por
`ETag`/`Last-Modified`, metricas ou alertas.

### Reavaliacao de matching

Quando curriculo, preferencias, observacoes da vaga, regras, algoritmo ou faixa
de frescor mudarem, execute o scheduler para um usuario explicito. Cada chamada
processa uma pagina de matches existentes e retorna `next_cursor` no evento
JSON quando houver outra pagina:

```bash
.venv/bin/job-hunter schedule-matching-reevaluation \
  --user-id 00000000-0000-4000-8000-000000000001
.venv/bin/job-hunter run-matching-worker \
  --user-id 00000000-0000-4000-8000-000000000001
```

O primeiro comando apenas agenda avaliacoes obsoletas; o segundo recupera
leases expirados e processa no maximo um job. O worker reconstroi as
dependencias mais recentes e confirma seu hash sob o lock do match, mantendo
locks compartilhados no perfil e na vaga ate o commit.
Retries reutilizam um `evaluation_request_id` deterministico, evitando duplicar
o historico quando uma avaliacao foi persistida antes de uma falha operacional.

Esse fluxo nao cria matches para vagas nunca avaliadas e nao lista usuarios
globalmente. Matching inicial continua sendo iniciado pelo usuario no dashboard
ou pelo comando `local-match`. Um executor externo deve repetir os comandos e
percorrer os cursores; ainda nao existe daemon interno ou heartbeat de lease.

## Execucao local

Requisitos: Python 3.12 ou superior. Docker e necessario somente para executar o
adaptador PostgreSQL e seus testes de integracao.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/job-hunter mock-report
.venv/bin/job-hunter mock-discovery-report
```

Os comandos usam somente dados ficticios e geram:

- `reports/generated/mock_jobs.md`;
- `reports/generated/mock_jobs.csv`.
- `reports/generated/mock_source_discovery.md`.

Um perfil local validado pode ser informado com `--profile config/local/candidate_profile.toml`. O arquivo permanece ignorado pelo Git.

Esse argumento ainda usa o formato legado do pipeline ficticio.
`profile_import.example.toml` e `manual_job_import.example.toml` alimentam o
fluxo persistente do comando `local-match`.

Para preparar o PostgreSQL local:

```bash
docker compose up -d --wait postgres
export JOB_HUNTER_DATABASE_URL='postgresql+psycopg://job_hunter:local-development-only@127.0.0.1:55432/job_hunter'
.venv/bin/alembic upgrade head
```

Para validar o fluxo completo com os exemplos ficticios:

```bash
.venv/bin/job-hunter local-match \
  --profile config/profile_import.example.toml \
  --job config/manual_job_import.example.toml \
  --allowed-root config
```

Para dados reais, mantenha os arquivos em `config/local/` e execute o comando
sem argumentos. O resultado local fica em
`reports/generated/local_match.md`, tambem ignorado pelo Git. O comando imprime
o `Request ID`; reutilize-o com `--request-id` para repetir a mesma avaliacao
sem criar historico duplicado.

### Dashboard local

O dashboard reutiliza os mesmos casos de uso persistentes. O `user_id` do
perfil e das vagas TOML deve ser igual a `JOB_HUNTER_LOCAL_USER_ID`.

```bash
export JOB_HUNTER_LOCAL_USER_ID='00000000-0000-4000-8000-000000000001'
export JOB_HUNTER_LOCAL_API_TOKEN="$(openssl rand -hex 32)"
.venv/bin/job-hunter serve
```

Abra `http://127.0.0.1:8000` e informe o token gerado. O dashboard permite:

- importar perfil e preferencias de um TOML privado;
- importar vagas TOML privadas;
- executar matching deterministico;
- consultar motivos, competencias transferiveis, lacunas e riscos;
- salvar, marcar interesse ou ignorar uma oportunidade;
- registrar uma candidatura manual no canal original.

O servidor aceita somente loopback por padrao. O token fica apenas na memoria
da pagina e precisa ser informado novamente apos recarregar; ele nao deve ser
commitado e nao substitui autenticacao de producao. Internamente ele resolve
um principal pela mesma porta que recebera o adaptador de identidade publica,
mas nao possui sessao, revogacao ou onboarding. Preferencias ainda sao editadas
no TOML local e ganham nova versao ao reimportar o documento; nao existe editor
visual dedicado nesta etapa.

### Dashboard com OIDC

O modo publico exige PostgreSQL migrado, HTTPS na URL publica e um cliente OIDC
confidencial configurado fora do Git. Copie apenas os nomes das variaveis da
secao OIDC de `.env.example` para uma configuracao privada. A URL de callback a
registrar no IdP e `${JOB_HUNTER_PUBLIC_BASE_URL}/auth/callback`.

`JOB_HUNTER_OIDC_ALLOWED_HOSTS` e uma allowlist explicita para discovery,
authorization, token e JWKS. O sistema nao deriva a origem publica de `Host` ou
cabecalhos de proxy e nao segue redirecionamentos nesses documentos. O IdP deve
publicar Authorization Code, PKCE S256, `client_secret_basic` e um algoritmo de
assinatura assimetrico aceito.

O cadastro permanece fechado por padrao. `JOB_HUNTER_OIDC_ALLOW_REGISTRATION=true`
deve ser usado somente para um primeiro acesso deliberado em ambiente privado e
controlado; depois, retorne para `false`. O sistema nunca vincula contas por
e-mail. Um comando administrativo de vinculo previo ainda nao foi exposto.

O navegador recebe apenas um identificador opaco de sessao `HttpOnly` e um
segredo anti-CSRF separado. Tokens do IdP nao sao persistidos nem enviados ao
dashboard. Logout encerra a sessao local, mas nao a sessao global no IdP.

As credenciais acima sao apenas defaults locais ficticios e podem ser
substituidas por variaveis fora do Git. Migrations seguem roll-forward como
estrategia principal; downgrade existe somente quando a reversao e segura e
util.

No Profile versionado, repetir a versao ativa com o mesmo conteudo, fonte e ator e idempotente. Voltar de A para B e depois importar A cria uma terceira versao, pois representa restauracao historica. O mesmo conteudo vindo de outra fonte ou ator tambem cria uma versao para preservar proveniencia. Tentativas idempotentes sem mudanca ainda nao possuem recibo proprio de importacao.

## Qualidade

```bash
.venv/bin/pytest
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src tests
```

Os testes PostgreSQL sao ignorados quando a URL de teste nao e informada. Para
executa-los contra a instancia do Compose:

```bash
export JOB_HUNTER_TEST_DATABASE_URL='postgresql+psycopg://job_hunter:local-development-only@127.0.0.1:55432/job_hunter_test'
.venv/bin/pytest tests/integration/postgresql
```

O workflow `Quality` configura PostgreSQL e define
`JOB_HUNTER_REQUIRE_POSTGRES_TESTS=1`; nesse ambiente, banco ausente ou
inacessivel falha a verificacao em vez de ignorar os testes.

## Privacidade

Nao inclua no repositorio:

- nome, e-mail, telefone ou endereco reais;
- historico profissional identificavel;
- pretensoes salariais individuais;
- respostas de formularios;
- curriculos;
- tokens, cookies ou credenciais;
- exportacoes ou relatorios com dados reais.

O `.gitignore` reduz o risco de commit acidental, mas nao protege arquivos contra acesso local. Permissoes, backups e criptografia deverao ser avaliados antes de armazenar dados sensiveis.

## Estrutura

```text
config/                    Exemplos e configuracoes locais ignoradas
docs/                      Produto, arquitetura e roadmap
  adr/                     Decisoes arquiteturais e suas consequencias
scripts/                   Operacoes locais futuras
src/job_hunter/
  api/                     FastAPI, schemas e dashboard local
  application/             Casos de uso e portas de repositorio e Unit of Work
  collectors/              Contrato e adaptadores ficticios
  config/                  Carregamento e validacao TOML
  discovery/               Descoberta ficticia e propostas de fontes
  domain/                  Modelos e invariantes Pydantic
  infrastructure/          Adaptadores em memoria e PostgreSQL
  navigation/              Navegacao adaptativa e memoria futuras
  reports/                 Renderizadores Markdown e CSV
  scoring/                 Regras deterministicas atuais
tests/
  contract/                Contratos dos coletores ficticios
  integration/             Testes do pipeline, relatorios e CLI
    postgresql/             Migrations, transacoes e concorrencia reais
  replay/                  Reproducao de navegacoes futuras
  unit/                    Dominio, repositorios, configuracao e scoring
```

## Ferramentas

O projeto usa Python 3.12, Pydantic, Typer, SQLAlchemy 2, Alembic, Psycopg,
PostgreSQL, FastAPI, Uvicorn, HTTPX para testes, Pytest, Ruff e MyPy. Playwright
e dependencias de IA so serao adicionadas quando houver uso concreto e
permitido.
