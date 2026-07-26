# Job Hunter Agent

Fundacao de um sistema auditavel para descobrir, organizar e priorizar vagas profissionais. O produto deve ampliar a quantidade de oportunidades relevantes analisadas sem transformar diferencas de linguagem, stack ou idioma em filtros eliminatorios automaticos.

## Estado do projeto

A Fase 2, os Incrementos 3.1 e 3.2 e a Etapa 2 entregam uma base deterministica local e em memoria:

- pipeline ficticio de vagas, consolidacao, scoring e relatorios Markdown e CSV;
- registro tipado e configuravel de fontes e estrategias de descoberta;
- modelos auditaveis de evidencias, candidatos, propostas e decisoes;
- estrategias ficticias independentes e isoladas contra falhas;
- consolidacao conservadora de fontes por dominio e evidencia;
- propostas que sempre exigem revisao e nunca habilitam uma fonte;
- relatorio Markdown e comando CLI para a descoberta ficticia;
- catalogo central com publicacoes e observacoes versionadas;
- oportunidades nao destrutivas, matches e candidaturas isolados por usuario;
- estado de sincronizacao e repositorios tipados em memoria;
- `User`, `ResumeVersion` e `PreferenceVersion` isolados por usuario;
- importacao TOML tipada e importacao textual `.txt` restritas a um diretorio local permitido;
- hashes distintos para o artefato bruto e para o conteudo estruturado;
- historicos imutaveis e ponteiros explicitos para as versoes atuais;
- testes unitarios, de integracao e de contrato.

A revisao arquitetural tambem esta registrada em ADRs. O produto segue como monolito modular por fluxos verticais, usando PostgreSQL desde o primeiro fluxo persistente e mantendo adaptadores em memoria para testes.

Todo comportamento executavel continua sem rede e usa somente dados ficticios.

Ainda nao estao implementados persistencia, deduplicacao heuristica de vagas, FastAPI, fontes reais, cache, scheduler, Playwright, navegacao por IA ou automacao de candidatura.

## Proximo incremento

O proximo incremento implementara PostgreSQL, migrations e Unit of Work:

1. PostgreSQL local por Docker Compose;
2. adaptadores SQLAlchemy 2;
3. schema versionado com Alembic;
4. transacoes coordenadas por Unit of Work;
5. testes de integracao contra PostgreSQL real.

Fontes reais, IA e FastAPI continuam nas etapas seguintes, conforme o roadmap aprovado.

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
- [Registros de decisoes arquiteturais](docs/adr/README.md)
- [Regras permanentes do repositorio](AGENTS.md)

## Configuracao

O repositorio fornece somente exemplos sem informacoes pessoais:

- `config/candidate_profile.example.toml`: perfil legado usado pelo pipeline ficticio de scoring.
- `config/profile_import.example.toml`: documento versionado de Profile para importacao local.
- `config/business_rules.example.toml`: regras e prioridades iniciais configuraveis.
- `config/sources.example.toml`: registro tipado e politicas das fontes permitidas.
- `config/navigation.example.toml`: limites conceituais da navegacao adaptativa.
- `config/retention.example.toml`: ciclo de vida e expurgo auditavel por classe de dado.
- `.env.example`: caminhos e valores nao sensiveis.

Arquivos reais devem ficar em `config/local/`. Todo o conteudo desse diretorio, exceto o marcador `.gitkeep`, e ignorado pelo Git. O adaptador local aceita o TOML estruturado ou um curriculo textual UTF-8 em `.txt`, exige uma raiz permitida e rejeita arquivo ausente, vazio, grande demais, com formato nao suportado ou fora dessa raiz. Quando a persistencia for introduzida, as versoes estruturadas poderao ser importadas para o PostgreSQL local; o artefato original continuara fora do repositorio e somente sua referencia relativa e hash serao registrados.

O arquivo de exemplo de regras registra como proposta inicial:

- remoto Brasil com prioridade propria;
- grupo configuravel de cidades da Grande Florianopolis;
- preferencia leve por vagas em portugues, sem excluir outros idiomas;
- reducao gradual da prioridade conforme a idade da vaga;
- preservacao historica de vagas encerradas;
- explicacoes obrigatorias para scores futuros;
- separacao das tres referencias salariais.

O exemplo de fontes alimenta a descoberta ficticia e define proveniencia, confianca por evidencia, consolidacao, allowlist de estrategias e propostas sujeitas a revisao. Agenda, cache e conectores externos permanecem desabilitados.

O exemplo de navegacao define estrategia de acesso, acoes permitidas, condicoes de parada, orcamento, confianca, memoria, tratamento de falhas, replay e criterios de promocao de conectores. A navegacao permanece desabilitada.

O exemplo de retencao separa memoria ativa, arquivo e expurgo. Seus prazos sao ilustrativos, a politica permanece desabilitada e deve ser revisada antes do uso operacional.

Os pesos de `business_rules.example.toml` alimentam o scoring atual. O registro de fontes alimenta a descoberta ficticia; navegacao, monitoramento, cache e retencao continuam desabilitados.

## Execucao local

Requisitos: Python 3.12 ou superior.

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

Esse argumento ainda usa o formato legado do pipeline ficticio. O novo `profile_import.example.toml` ja possui loader, casos de uso granulares e repositorio em memoria, mas nao ganhou um comando que descartaria os dados ao encerrar o processo. Ele sera conectado ao fluxo local depois da persistencia PostgreSQL.

No Profile versionado, repetir a versao ativa com o mesmo conteudo, fonte e ator e idempotente. Voltar de A para B e depois importar A cria uma terceira versao, pois representa restauracao historica. O mesmo conteudo vindo de outra fonte ou ator tambem cria uma versao para preservar proveniencia. Tentativas idempotentes sem mudanca ainda nao possuem recibo proprio de importacao.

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
  adr/                     Decisoes arquiteturais e suas consequencias
scripts/                   Operacoes locais futuras
src/job_hunter/
  api/                     FastAPI futuro
  application/             Casos de uso e orquestracao em memoria
  collectors/              Contrato e adaptadores ficticios
  config/                  Carregamento e validacao TOML
  discovery/               Descoberta ficticia e propostas de fontes
  domain/                  Modelos e invariantes Pydantic
  infrastructure/          Repositorios em memoria; banco futuro
  navigation/              Navegacao adaptativa e memoria futuras
  reports/                 Renderizadores Markdown e CSV
  scoring/                 Regras deterministicas atuais
tests/
  contract/                Contratos dos coletores ficticios
  integration/             Testes do pipeline, relatorios e CLI
  replay/                  Reproducao de navegacoes futuras
  unit/                    Dominio, repositorios, configuracao e scoring
```

## Ferramentas

O projeto usa Python 3.12, Pydantic, Typer, Pytest, Ruff e MyPy. FastAPI, SQLAlchemy, Alembic, HTTPX, Playwright e dependencias de IA so serao adicionadas quando houver uso concreto e permitido.
