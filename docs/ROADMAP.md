# Roadmap

## Principios de evolucao

- Cada fase precisa entregar um fluxo verificavel antes da proxima.
- Nenhuma fase pode inventar ou completar dados profissionais por inferencia.
- Regras devem permanecer configuraveis e explicaveis.
- Conectores dependem de acesso permitido e revisao dos termos da fonte.
- Envio de candidatura nao faz parte do MVP deterministico.

## Fase 1 - Definicao e estrutura

**Status:** concluida.

Objetivos:

- consolidar requisitos e criterios de aceite;
- documentar arquitetura e limites de responsabilidade;
- definir estrategia de configuracao e privacidade;
- definir proveniencia, confianca e consolidacao multi-fonte;
- definir descoberta, monitoramento e cache por fonte;
- definir navegacao adaptativa, memoria e validacao de recuperacoes;
- criar exemplos declarativos sem dados pessoais;
- criar a estrutura vazia do projeto;
- registrar ferramentas e versoes pretendidas.

Fora do escopo:

- qualquer codigo funcional;
- testes de negocio;
- instalacao ou execucao da aplicacao;
- banco de dados e API;
- coleta ou consulta de vagas.

Criterios de conclusao:

- documentos coerentes entre si;
- regras de remoto, cidades, idioma, salario e frescor registradas;
- contrato conceitual e registro configuravel de fontes documentados;
- origem, datas, confianca e conflitos definidos por evidencia;
- estados de proposta e sincronizacao definidos;
- limites e logs de decisao da navegacao definidos;
- configuracoes pessoais protegidas pelo `.gitignore`;
- nenhum dado real em exemplos;
- nenhum modulo Python funcional.

## Fase 2 - Nucleo deterministico em memoria

**Status:** concluida.

Objetivos entregues:

- implementar modelos de dominio tipados;
- validar perfil, vaga, evidencias e referencias salariais;
- modelar fontes, observacoes, fatos e avaliacoes de confianca;
- implementar regras deterministicas de scoring;
- registrar motivos detalhados da pontuacao;
- implementar contrato comum de coletores;
- criar coletores mockados de fontes distintas com dados ficticios;
- consolidar evidencias concordantes e conflitantes em memoria;
- gerar relatorios Markdown e CSV;
- disponibilizar comando Typer para o fluxo mockado;
- criar testes unitarios e de integracao.

Criterios de aceite atendidos:

- vagas backend, frontend, full stack e software engineering nao sao eliminadas somente por stack diferente;
- vagas em outro idioma nao sao eliminadas automaticamente;
- remoto Brasil e considerado independentemente da sede;
- cidades sao alteradas por configuracao;
- idade reduz gradualmente a urgencia sem descartar vaga aberta;
- cada nota apresenta regra, evidencia e impacto;
- cada fato consolidado aponta para origem, datas e confianca;
- conflitos mockados permanecem rastreaveis e podem exigir revisao;
- testes de contrato protegem a interface comum de coletores;
- Ruff, MyPy e Pytest passam em Python 3.12 ou superior.

## Fase 3 - Descoberta e primeiro fluxo real auditavel

**Objetivo:** encontrar vagas reais permitidas o mais cedo possivel, sem construir a API antes de validar o fluxo principal.

**Status:** em andamento; Incrementos 3.1 e 3.2 concluidos.

A fase sera entregue em incrementos pequenos e verificaveis. As primeiras execucoes com paginas reais permanecerao somente leitura e nao serao consideradas operacionais ate que a proveniencia e as decisoes possam ser persistidas.

### Incremento 3.1 - Descoberta continua de fontes

**Status:** concluido em memoria com estrategias e dados ficticios, sem acesso a rede ou agendamento.

- implementar o registro de fontes conhecidas e candidatas;
- executar estrategias permitidas e configuraveis de descoberta;
- identificar plataformas, ATSs, APIs, feeds e paginas de carreira ainda nao registradas;
- guardar origem, data, estrategia, evidencias e confianca da descoberta;
- gerar propostas priorizadas sem habilitar automaticamente a nova fonte;
- evitar propostas repetidas quando nao houver nova evidencia relevante.

### Incremento 3.2 - Catalogo central e relacoes multiusuario em memoria

**Status:** concluido em memoria, sem persistencia, scheduler, cache ou IA.

- modelar publicacoes por fonte com identidade `(source_id, original_id)`;
- preservar observacoes versionadas e a descricao integral;
- agrupar canais em oportunidades sem remover publicacoes;
- separar disponibilidade da vaga, matching, candidatura e etapa seletiva;
- manter `SourceSyncState` fora do cache;
- isolar matches e candidaturas por `user_id`;
- definir portas de repositorio sem regras de negocio;
- validar contratos com adaptadores em memoria e dados ficticios.

### Incremento 3.3 - Selecao de acesso e conectores inteligentes

- avaliar termos e mecanismos de acesso antes de habilitar uma fonte;
- implementar uma politica configuravel de selecao de estrategia;
- priorizar API oficial ou feed permitido quando disponivel;
- reutilizar conectores genericos de ATS e contratos versionados;
- oferecer importacao manual de URLs como alternativa segura;
- recomendar conectores dedicados apenas por ganho mensuravel de estabilidade, desempenho, confiabilidade ou reutilizacao.

### Incremento 3.4 - Navegacao adaptativa com Playwright e IA

- introduzir Playwright como executor de navegador controlado;
- usar IA para interpretar interfaces graficas e semanticas de paginas publicas permitidas;
- limitar a navegacao a leitura, dominios aprovados, orcamentos e acoes deterministicas;
- implementar memoria operacional de tentativas, estrategias, sucessos e falhas;
- recuperar episodios equivalentes antes de cada nova decisao;
- registrar observacao, alternativas, decisao, motivo, evidencias, regra, confianca e resultado;
- adaptar a sessao a pequenas mudancas verificaveis de interface;
- classificar falhas e propor correcoes antes de solicitar intervencao humana;
- construir replay com fixtures sanitizadas ou sinteticas;
- validar regras persistentes em teste ou shadow mode antes da promocao.

### Incremento 3.5 - Cache, agenda e monitoramento

- introduzir uma porta de cache com backend local;
- usar TTL e requisicoes condicionais quando permitidos;
- persistir cursores e checkpoints no `SourceSyncState`, fora do cache;
- adicionar scheduler configuravel por fonte;
- registrar ultima tentativa, ultimo sucesso remoto, ultima mudanca, uso de cache, cursor e erro;
- isolar falhas para que uma fonte nao interrompa as demais;
- aplicar timeout, limites, retry, backoff e jitter por fonte.

### Incremento 3.6 - Persistencia minima e fluxo ponta a ponta

- introduzir SQLAlchemy 2 e Alembic;
- usar SQLite apenas no desenvolvimento inicial e testes;
- persistir fontes, propostas, vagas, observacoes, evidencias, decisoes, episodios operacionais, desempenho de estrategias e estado de sincronizacao;
- implementar politica versionada de retencao, arquivamento e expurgo por classe de dado;
- executar simulacao e expurgo idempotente com protecao de referencias e tombstones;
- adicionar logs estruturados e redacao de dados sensiveis;
- executar coleta permitida, normalizacao, scoring e relatorio com ao menos uma fonte real aprovada;
- preservar os dados originais e a versao das regras usada em cada decisao.

Criterios de aceite da fase:

- uma nova plataforma relevante pode ser descoberta e sugerida com evidencias;
- nenhuma fonte descoberta e habilitada sem revisao de acesso;
- ao menos uma fonte publica permitida produz vagas reais no pipeline;
- toda decisao automatica possui motivo, evidencias, regras, confianca e origem;
- uma nova decisao referencia memorias equivalentes que influenciaram sua estrategia;
- sucessos e falhas alteram escolhas futuras sem apagar episodios anteriores;
- memoria expirada deixa de influenciar decisoes antes do expurgo fisico;
- somente episodios com zero dependencias sao removidos e todo expurgo concluido gera tombstone sem payload;
- conteudo de pagina nao consegue alterar politicas ou ampliar escopo;
- CAPTCHA, login, escrita e dominio inesperado interrompem a sessao;
- falha sem recuperacao gera causa, impacto, estrategia proposta e pedido humano apenas quando necessario;
- cache hit nao altera a data do ultimo sucesso remoto;
- primeira coleta, ultima verificacao e estado por fonte permanecem rastreaveis;
- o fluxo termina em relatorio Markdown e CSV usando o scoring deterministico existente.

Ficam fora desta fase FastAPI, navegacao autenticada, escrita por navegador, envio de candidatura e expansao indiscriminada de fontes.

## Fase 4 - Consolidacao operacional e robustez

Objetivos previstos:

- preparar PostgreSQL para producao;
- implementar hash e sinais de deduplicacao;
- preservar varias fontes de uma mesma vaga;
- consolidar valores por campo sem apagar evidencias divergentes;
- versionar regras de consolidacao e avaliacoes de confianca;
- preservar scores, projecoes e transicoes historicas;
- manter vagas encerradas fora da fila ativa e dentro do historico;
- ampliar fontes com base em cobertura, qualidade e custo observados;
- validar conectores por testes de contrato e falhas por testes de resiliencia;
- medir latencia, sucesso, mudancas de formato, cache e custo por estrategia.

Criterios de aceite previstos:

- possiveis duplicidades exigem revisao quando incertas;
- novas consolidacoes nao apagam evidencias anteriores;
- reavaliacoes nao apagam scores historicos;
- transicoes de status sao auditaveis;
- conflitos criticos permanecem visiveis;
- promocao de conector ou regra adaptativa possui evidencia operacional.

## Fase 5 - API e operacao

Objetivos previstos:

- expor por FastAPI apenas casos de uso estabilizados nas fases anteriores;
- consultar vagas, evidencias, scores, fontes e estado de sincronizacao;
- apresentar filas de revisao de fontes, conflitos e falhas;
- permitir transicoes manuais de status com trilha de auditoria;
- disponibilizar health checks e diagnosticos operacionais sem expor segredos;
- manter schemas HTTP independentes das entidades de dominio e persistencia.

A API e uma interface de operacao do produto, nao uma dependencia para descobrir vagas.

## Fase 6 - Feedback e calibracao

Objetivos previstos:

- registrar candidaturas, retornos e entrevistas;
- comparar recomendacoes com resultados reais;
- ajustar pesos sem perder historico de revisoes;
- medir desempenho por fonte, perfil e tipo de vaga;
- avaliar um modelo calibrado de probabilidade somente com dados suficientes.

A heuristica inicial continuara identificada como heuristica ate que haja validacao estatistica adequada.

## Fase 7 - Assistencia controlada a candidatura

Objetivos previstos:

- classificar campos automaticos e criticos;
- preparar respostas usando apenas dados validados;
- pausar em perguntas criticas sem regra equivalente;
- registrar decisao, contexto e aprovacao humana;
- adaptar curriculo sem inventar informacoes;
- produzir uma pre-visualizacao completa antes de qualquer envio.

Envio automatico, navegacao autenticada, escrita por navegador e integracoes autenticadas exigirao projeto e autorizacao especificos. CAPTCHA nunca sera contornado.

## Pendencias para fases futuras

- validar nivel de ingles;
- definir contexto completo das pretensoes salariais: moeda, periodo, regime e bruto ou liquido;
- escolher o primeiro conjunto de fontes permitidas;
- escolher provedor e modelo para o planejador de navegacao;
- definir politica de retencao dos logs e episodios de navegacao;
- definir limites iniciais e pesos numericos do scoring;
- definir politica de retencao dos dados locais;
- definir quando uma localidade externa e uma oportunidade excepcional;
- provisionar Python 3.12 ou superior no ambiente de desenvolvimento.
