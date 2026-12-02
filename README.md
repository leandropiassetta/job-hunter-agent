# Job Hunter Agent

Assistente de busca de emprego para engenharia de software no Brasil. Ele
reune vagas de fontes permitidas, compara cada vaga com o curriculo e as
preferencias do usuario e explica a recomendacao: aderencia direta,
competencias transferiveis, lacunas, riscos e urgencia. O objetivo e aumentar
entrevistas relevantes sem esconder vagas de outra stack ou idioma.

O estado de cada etapa fica somente no [roadmap](docs/ROADMAP.md).

## Funcionalidades atuais

- Perfil versionado: curriculo, experiencias e preferencias (cargos,
  tecnologias, senioridade, contrato, localidade, modalidade, idioma e
  salario), com historico auditavel.
- Catalogo de vagas com proveniencia por fonte, importacao manual privada e
  conectores publicos de Greenhouse, Lever e Ashby a partir de uma lista
  curada e revisada de empresas (ADR-0028); a mesma vaga publicada em fontes
  diferentes vira uma oportunidade com todos os canais e URLs, marcada para
  revisao humana.
- Matching deterministico e explicavel (`deterministic-scorer-5`, politica 4):
  requisitos obrigatorios, opcionais, negados e ambiguos; somente evidencia
  profissional validada soma aderencia direta (estudo e projeto entram como
  competencia transferivel rotulada); modalidade desabilitada pede revisao
  humana; publicacoes divergentes deixam o campo desconhecido e pedem revisao;
  stack ou idioma diferente nunca elimina a vaga; dados ausentes permanecem
  desconhecidos e nao ha indicador de entrevista estimado.
- Avaliacoes append-only e reproduziveis; mudancas de perfil, vaga, politica
  ou algoritmo invalidam a avaliacao.
- Feed automatico (`run-feed-worker`, ADR-0027): ciclos continuos que
  sincronizam as fontes aprovadas da lista curada, avaliam vagas novas para cada
  usuario sem comando manual, reavaliam as obsoletas e respeitam cotas por
  usuario; uma vaga ausente de uma listagem completa passa a "possivelmente
  encerrada" e pede revisao. Falha de uma fonte ou usuario nao interrompe os
  demais.
- Dashboard autenticado (SPA React servida pela propria API): perfil e
  preferencias por formulario, curriculo por texto colado ou extraido
  localmente de PDF ou DOCX (sem IA, revisado pela pessoa antes de salvar; o
  arquivo nao e guardado), vaga colada com
  avaliacao imediata, lista filtravel, detalhe com aderencia, regras aplicadas,
  pontos fortes, competencias transferiveis, lacunas, riscos e revisao humana,
  decisao pessoal (salva, interessado, ignorada) e registro de candidaturas
  manuais.
- Identidade OIDC com sessoes server-side e CSRF, isolamento por usuario,
  imagem OCI e backup PostgreSQL criptografado.

## Planejado

As entregas de valor do [ADR-0023](docs/adr/0023-v2-reconciliation-value-deliveries.md)
agrupam as etapas do roadmap:

- **Discovery**: Lever e Ashby, aceite local, endurecimento e lancamento,
  descoberta real de fontes e acompanhamento manual.
- **Intelligence**: IA em shadow mode e estimativa de mercado salarial.
- **Agent**: navegacao Playwright somente leitura, preparacao assistida de
  candidaturas e submissao com autorizacao especifica.
- **Pro**: Live View e monetizacao.

Nenhuma candidatura e enviada automaticamente, e CAPTCHA, MFA ou login nunca
sao contornados.

## Arquitetura

Monolito modular em Python: dominio e casos de uso independentes de HTTP, ORM
e fontes externas; adaptadores em memoria para testes e PostgreSQL com Unit of
Work para producao; fila operacional no proprio PostgreSQL. Detalhes em
[ARCHITECTURE](docs/ARCHITECTURE.md) e nos [ADRs](docs/adr/README.md).

```text
src/job_hunter/
  domain/          modelos e invariantes
  application/     casos de uso, portas e Unit of Work
  scoring/         matching deterministico
  collectors/      conectores de fontes
  infrastructure/  PostgreSQL, OIDC e adaptadores locais
  api/             FastAPI e bundle do dashboard (static/)
frontend/          codigo da SPA (React, TypeScript, Vite)
```

## Stack

Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, Psycopg, PostgreSQL,
Typer, HTTPX, Pytest, Ruff e MyPy. Dashboard em React, TypeScript e Vite; Node
e usado somente para gerar o bundle, nunca em producao.

## Quickstart

Requisitos: Python 3.12 ou superior e Docker.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install --requirement deploy/requirements.lock --editable '.[dev]'
docker compose up -d --wait postgres
export JOB_HUNTER_DATABASE_URL='postgresql+psycopg://job_hunter:local-development-only@127.0.0.1:55432/job_hunter'
.venv/bin/alembic upgrade head
```

Avaliar uma vaga ficticia de ponta a ponta:

```bash
.venv/bin/job-hunter local-match \
  --profile config/profile_import.example.toml \
  --job config/manual_job_import.example.toml \
  --allowed-root config
```

Abrir o dashboard local (somente loopback):

```bash
export JOB_HUNTER_LOCAL_USER_ID='00000000-0000-4000-8000-000000000001'
export JOB_HUNTER_LOCAL_API_TOKEN="$(openssl rand -hex 32)"
echo "$JOB_HUNTER_LOCAL_API_TOKEN"   # token a informar no navegador
.venv/bin/job-hunter serve
```

Acesse `http://127.0.0.1:8000` e informe o token (ele fica somente na memoria
da aba). Em "Perfil e preferencias", preencha o curriculo (ou envie um PDF ou
DOCX de ate 2 MiB e revise o texto extraido) e as competencias confirmadas;
em "Importar vaga", cole uma vaga para importa-la e avalia-la. Dados reais
ficam em `config/local/`, ignorado pelo Git. `.venv/bin/job-hunter --help`
lista os demais comandos.

Manter o feed atualizado: copie `config/feed_worker.example.toml` para
`config/local/feed_worker.toml` e `config/curated_sources.example.toml` para
`config/local/curated_sources.toml`, mantenha na lista somente empresas cujo
quadro publico (Greenhouse, Lever ou Ashby) foi revisado, habilite e aprove
cada uma e execute
`.venv/bin/job-hunter run-feed-worker` (`--max-cycles 1` para um ciclo; `Ctrl+C`
ou `SIGTERM` encerra apos o passo atual). Entradas desabilitadas ou nao
aprovadas nao acessam a rede; sem fontes aprovadas, o comando apenas avalia as
vagas ja importadas. A configuracao na versao 1 (`greenhouse_sources`) continua
aceita.

O bundle do dashboard (`src/job_hunter/api/static/`) e versionado. Os contratos
da API usados pela SPA sao gerados a partir do FastAPI
([ADR-0024](docs/adr/0024-generated-api-contracts.md)): depois de alterar um
modelo de requisicao ou resposta, exporte o OpenAPI e regenere os tipos e
validadores. Para alterar a SPA, com Node 22 ou superior:

```bash
.venv/bin/job-hunter export-openapi   # regrava frontend/openapi.json
cd frontend
npm ci
npm run generate   # regrava src/generated/ a partir de openapi.json
npm run typecheck
npm test
npm run build      # regrava src/job_hunter/api/static/
npm run check:generated
```

Durante o desenvolvimento, `npx vite` serve a SPA com proxy para a API em
`127.0.0.1:8000`.

## Qualidade

```bash
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src tests
.venv/bin/pytest
```

O ambiente local e o CI instalam as versoes de producao de
`deploy/requirements.lock`, as mesmas da imagem; o CI executa `pip check` e um
teste confere que as versoes instaladas e o fechamento de producao do
`pyproject.toml` correspondem ao lock. Mudar uma dependencia de producao exige
atualizar o lock.

O CI tambem confere que `frontend/openapi.json`, os contratos gerados e o bundle
estao atualizados, executa `npm run typecheck`, `npm test` e
`npm run check:generated`.

Os testes PostgreSQL usam `JOB_HUNTER_TEST_DATABASE_URL` apontando para um
banco de teste, nunca para `job_hunter`.

## Documentacao

- [Especificacao do produto](docs/PRODUCT_SPEC.md)
- [Arquitetura](docs/ARCHITECTURE.md) e [ADRs](docs/adr/README.md)
- [Roadmap e estado atual](docs/ROADMAP.md)
- [Aceite local](docs/LOCAL_MVP_ACCEPTANCE.md)
- [Deploy privado](docs/DEPLOYMENT.md), [backup e restauracao](docs/BACKUP_RESTORE.md)
  e [liberacao privada](docs/PRIVATE_RELEASE.md)
- [Workflow de engenharia](docs/ENGINEERING_WORKFLOW.md) e
  [revisao pelo Codex](docs/CODEX_REVIEW.md)
- [Regras permanentes](AGENTS.md)

## Privacidade

O repositorio contem somente dados ficticios. Curriculos, preferencias,
respostas, credenciais e relatorios reais ficam fora do Git, em `config/local/`
e `reports/generated/`.
