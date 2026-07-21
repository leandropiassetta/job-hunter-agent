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

## Fase 3 - Persistencia, deduplicacao e API

Objetivos previstos:

- introduzir SQLAlchemy 2 e Alembic;
- usar SQLite apenas no desenvolvimento inicial e testes;
- preparar PostgreSQL para producao;
- persistir vagas, fontes, observacoes, evidencias, consolidacoes, avaliacoes e transicoes;
- implementar hash e sinais de deduplicacao;
- preservar varias fontes de uma mesma vaga;
- versionar regras de consolidacao e avaliacoes de confianca;
- persistir ultima tentativa, sucesso remoto, mudanca, erro e cursor por fonte;
- introduzir uma porta de cache com backend local de desenvolvimento;
- expor casos de uso estaveis por FastAPI;
- adicionar logs estruturados e redacao de dados sensiveis.

Criterios de aceite previstos:

- primeira coleta e ultima verificacao preservadas;
- valores originais e normalizados permanecem ligados;
- novas consolidacoes nao apagam evidencias ou projecoes anteriores;
- reavaliacoes nao apagam scores historicos;
- possiveis duplicidades exigem revisao quando incertas;
- transicoes de status sao auditaveis;
- vagas encerradas ficam fora da fila ativa e dentro do historico;
- cache hit nao altera a data do ultimo sucesso remoto.

## Fase 4 - Primeiras fontes permitidas

Objetivos previstos:

- avaliar termos e mecanismos de acesso de cada fonte;
- implementar estrategias permitidas de descoberta de plataformas;
- gerar propostas priorizadas para fontes ainda nao integradas;
- priorizar APIs, feeds e paginas publicas simples;
- implementar poucos conectores independentes;
- validar cada conector por testes de contrato;
- oferecer importacao manual de URLs;
- agendar coleta incremental com limites por fonte;
- monitorar falhas e mudancas de formato por fonte;
- provar que falha de um conector nao interrompe os demais;
- provar que cache e requisicoes condicionais reduzem consultas repetidas;
- provar que uma fonte descoberta nao e habilitada sem revisao.

Fontes serao selecionadas por facilidade de acesso autorizado, qualidade dos dados e relevancia. A lista nominal de fontes nao representa autorizacao para scraping.

## Fase 5 - Navegacao adaptativa e resiliencia

Objetivos previstos:

- implementar politica deterministica de acoes permitidas e bloqueadas;
- usar IA para planejar leitura de paginas publicas permitidas;
- registrar cada decisao, justificativa, confianca e resultado;
- adaptar sessoes a pequenas mudancas de interface;
- classificar e explicar falhas de navegacao;
- armazenar memorias contextuais de sucesso e falha;
- construir replay com fixtures sanitizadas ou sinteticas;
- validar adaptacoes em teste ou shadow mode antes da promocao;
- recomendar conectores quando metricas indicarem estabilidade ou desempenho.

Criterios de aceite previstos:

- conteudo de pagina nao consegue alterar politicas ou ampliar escopo;
- CAPTCHA, login, escrita e dominio inesperado interrompem a sessao;
- recuperacao automatica conserva dominio, proveniencia e invariantes;
- regra aprendida fica limitada ao contexto e possui versao reversivel;
- falha sem recuperacao produz diagnostico e solucao proposta;
- conector dedicado exige justificativa e testes de contrato.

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
