# Job Hunter Agent

Fundacao de um sistema auditavel para descobrir, organizar e priorizar vagas profissionais. O produto deve ampliar a quantidade de oportunidades relevantes analisadas sem transformar diferencas de linguagem, stack ou idioma em filtros eliminatorios automaticos.

## Estado do projeto

A Fase 2 entrega um pipeline deterministico inteiramente local e em memoria:

- modelos Pydantic para perfil, vagas, fontes, evidencias, confianca e scoring;
- carregamento validado de perfil e regras TOML;
- contrato comum e dois coletores ficticios;
- consolidacao por chave explicita com preservacao de conflitos;
- scoring configuravel e explicado regra por regra;
- relatorios Markdown e CSV;
- CLI Typer;
- testes unitarios, de integracao e de contrato.

Ainda nao estao implementados persistencia, deduplicacao heuristica, FastAPI, fontes reais, cache, descoberta de plataformas, navegacao por IA ou automacao de candidatura.

## Proximo incremento

A Fase 3 priorizara o primeiro resultado util com fontes reais permitidas:

1. descoberta continua e propostas de novas plataformas;
2. selecao de APIs, feeds, conectores reutilizaveis ou navegacao Playwright/IA;
3. cache, scheduler e monitoramento por fonte;
4. persistencia minima de evidencias e decisoes;
5. coleta, scoring e relatorio ponta a ponta.

FastAPI fica para depois da estabilizacao desses casos de uso.

## Principios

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
- Revisao humana para respostas criticas e informacao ambigua.

## Documentacao

- [Especificacao do produto](docs/PRODUCT_SPEC.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Regras permanentes do repositorio](AGENTS.md)

## Configuracao

O repositorio fornece somente exemplos sem informacoes pessoais:

- `config/candidate_profile.example.toml`: formato conceitual do perfil local.
- `config/business_rules.example.toml`: regras e prioridades iniciais configuraveis.
- `config/sources.example.toml`: registro e politicas conceituais das fontes permitidas.
- `config/navigation.example.toml`: limites conceituais da navegacao adaptativa.
- `config/retention.example.toml`: ciclo de vida e expurgo auditavel por classe de dado.
- `.env.example`: caminhos e valores nao sensiveis.

Arquivos reais devem ficar em `config/local/`. Todo o conteudo desse diretorio, exceto o marcador `.gitkeep`, e ignorado pelo Git.

O arquivo de exemplo de regras registra como proposta inicial:

- remoto Brasil com prioridade propria;
- grupo configuravel de cidades da Grande Florianopolis;
- preferencia leve por vagas em portugues, sem excluir outros idiomas;
- reducao gradual da prioridade conforme a idade da vaga;
- preservacao historica de vagas encerradas;
- explicacoes obrigatorias para scores futuros;
- separacao das tres referencias salariais.

O exemplo de fontes define proveniencia obrigatoria, avaliacao de confianca por evidencia, consolidacao por campo, descoberta, agenda, cache, isolamento de falhas e conectores externos desabilitados ate revisao de permissao.

O exemplo de navegacao define estrategia de acesso, acoes permitidas, condicoes de parada, orcamento, confianca, memoria, tratamento de falhas, replay e criterios de promocao de conectores. A navegacao permanece desabilitada.

O exemplo de retencao separa memoria ativa, arquivo e expurgo. Seus prazos sao ilustrativos, a politica permanece desabilitada e deve ser revisada antes do uso operacional.

Os pesos de `business_rules.example.toml` alimentam o scoring atual. Os arquivos de fontes, navegacao e retencao continuam apenas declarativos e desabilitados.

## Execucao local

Requisitos: Python 3.12 ou superior.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/job-hunter mock-report
```

O comando usa um perfil, empresas e vagas ficticios e gera:

- `reports/generated/mock_jobs.md`;
- `reports/generated/mock_jobs.csv`.

Um perfil local validado pode ser informado com `--profile config/local/candidate_profile.toml`. O arquivo permanece ignorado pelo Git.

## Qualidade

```bash
.venv/bin/pytest
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/mypy src tests
```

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
scripts/                   Operacoes locais futuras
src/job_hunter/
  api/                     FastAPI futuro
  application/             Consolidacao e pipeline em memoria
  collectors/              Contrato e adaptadores ficticios
  config/                  Carregamento e validacao TOML
  discovery/               Descoberta e propostas de fontes futuras
  domain/                  Modelos e invariantes Pydantic
  infrastructure/          Banco, HTTP e logging futuros
  navigation/              Navegacao adaptativa e memoria futuras
  reports/                 Renderizadores Markdown e CSV
  scoring/                 Regras deterministicas atuais
tests/
  contract/                Contratos dos coletores ficticios
  integration/             Testes do pipeline, relatorios e CLI
  replay/                  Reproducao de navegacoes futuras
  unit/                    Testes de dominio, configuracao e scoring
```

## Ferramentas

O projeto usa Python 3.12, Pydantic, Typer, Pytest, Ruff e MyPy. FastAPI, SQLAlchemy, Alembic, HTTPX, Playwright e dependencias de IA so serao adicionadas quando houver uso concreto e permitido.
