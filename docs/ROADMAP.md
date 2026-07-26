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

**Status:** proxima.

Escopo:

- adicionar PostgreSQL local por Docker Compose;
- implementar adaptadores SQLAlchemy 2;
- versionar schema com Alembic;
- coordenar escritas transacionais por Unit of Work;
- proteger `(user_id, version_number)` por restricao unica e tratar conflito concorrente sem usar o numero como identidade;
- persistir inicialmente os agregados exigidos por Profile e pela proxima importacao de vagas;
- manter query services separados de repositorios de escrita quando necessario;
- adicionar testes de integracao contra PostgreSQL real;
- manter mapas em memoria nos testes unitarios.

Criterios de aceite:

- reiniciar o processo nao perde dados;
- migrations sobem e descem de forma testada quando a reversao for segura;
- isolamento e unicidade sao protegidos no banco;
- teste com falha forcada entre etapas comprova rollback total da importacao de Profile;
- falha durante uma operacao atomica nao deixa estado parcial;
- nenhum segredo ou dado pessoal entra no Git ou nos logs.

### Etapa 4 - Importacao manual e primeiro conector real

Escopo:

- implementar importacao permanente por URL ou conteudo informado pelo usuario;
- validar URL, redirecionamentos, destino, tamanho e tipo de conteudo;
- revisar e registrar a politica de acesso da primeira fonte publica permitida;
- implementar um conector somente leitura acionado manualmente;
- preservar payload permitido ou hash, proveniencia, versao do conector e datas;
- inserir os resultados no catalogo central sem deduplicacao destrutiva;
- manter entradas privadas ou personalizadas isoladas por usuario.

Criterios de aceite:

- ao menos uma vaga real permitida atravessa o pipeline canonico;
- importacao manual e conector produzem o mesmo envelope de coleta;
- repetir a mesma operacao e idempotente;
- nenhuma leitura acessa destino privado, autenticacao nao aprovada ou CAPTCHA;
- falhas sao explicitas e nao apagam observacoes anteriores.

### Etapa 5 - Matching deterministico e auditavel

Escopo:

- gerar candidatos por filtros amplos e nao eliminatorios;
- aplicar o scoring deterministico existente ao perfil e preferencias versionados;
- persistir avaliacao, motivos, lacunas, competencias transferiveis e riscos;
- referenciar `ResumeVersion`, `PreferenceVersion`, observacao da vaga e versao das regras;
- introduzir `UserOpportunityState` minimo;
- criar `Application` minima somente ao registrar candidatura manual;
- manter o indicador de entrevista identificado como heuristica.

Criterios de aceite:

- stack ou idioma diferente nao elimina isoladamente uma vaga;
- reavaliacao cria historico e nao sobrescreve o score anterior;
- toda recomendacao pode ser reconstruida pelas versoes e evidencias;
- `APPLIED` e derivado da candidatura e nao possui segunda fonte de verdade.

### Etapa 6 - Porta de IA em shadow mode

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

### Etapa 7 - FastAPI e dashboard

Escopo:

- expor casos de uso por schemas HTTP independentes do dominio e ORM;
- exigir contexto de usuario em toda operacao privada;
- usar query services e projecoes para as telas de leitura;
- permitir importar curriculo, editar preferencias e importar uma vaga;
- exibir prioridades, motivos, fontes, lacunas, riscos e dados desconhecidos;
- permitir `SAVE`, `INTERESTED`, `IGNORE` e registro de candidatura manual;
- manter uma identidade local segura para desenvolvimento sem transformar esse adaptador na autenticacao final do SaaS.

Criterios de aceite do MVP:

- um usuario importa seu curriculo real sem coloca-lo no Git;
- configura e versiona preferencias;
- importa ou coleta vagas reais permitidas;
- executa matching e consulta justificativas no dashboard;
- organiza oportunidades e registra candidatura manual;
- reinicia o sistema sem perder historico;
- consegue reconstruir a origem e as versoes de cada recomendacao.

### Etapa 8 - Scheduler e workers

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

### Etapa 9 - Segundo conector real

Escopo:

- integrar uma segunda fonte permitida com caracteristicas diferentes;
- validar que o contrato nao depende da primeira plataforma;
- preferir conector generico de ATS quando houver contrato comum;
- medir cobertura, atualidade, custo, falhas e qualidade por fonte;
- preservar todas as publicacoes quando representarem a mesma oportunidade.

Criterios de aceite:

- o novo conector nao exige mudanca nas regras de matching;
- testes de contrato protegem ambos os conectores;
- possiveis duplicidades preservam canais e URLs;
- falha ou mudanca de uma fonte nao quebra a outra.

### Etapa 10 - Playwright publico e somente leitura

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

### Etapa 11 - Preparacao assistida de candidaturas

Escopo:

- classificar campos automaticos e perguntas criticas;
- preparar respostas apenas com fatos validados;
- adaptar curriculo sem inventar informacoes;
- pausar quando faltar regra aprovada ou contexto equivalente;
- mostrar uma pre-visualizacao completa para revisao humana;
- registrar decisao, contexto e aprovacao.

Esta etapa nao envia formularios.

### Etapa 12 - Envio controlado futuro

So sera considerado depois de evidencias operacionais, revisao de seguranca e autorizacao explicita. Devera respeitar termos, exigir confirmacao humana quando aplicavel, impedir respostas criticas nao validadas e manter trilha completa de cada acao.

## Evolucao posterior

- registrar retornos, entrevistas e resultados;
- calibrar pesos com dados reais sem apagar versoes anteriores;
- avaliar probabilidade estatistica somente com amostra suficiente;
- ampliar fontes com base em cobertura, qualidade, custo e confiabilidade;
- extrair modulos para servicos apenas quando limites operacionais medidos justificarem.
