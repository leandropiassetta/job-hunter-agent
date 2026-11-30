# Reconciliacao da arquitetura V2 - Proposta

- Status: proposta para decisao do Product Owner (Missao 19, incremento 19B).
  Nao e normativa: nao substitui ADRs, nao altera `AGENTS.md` nem a sequencia
  do `docs/ROADMAP.md`, e nao autoriza implementacao.
- Fontes comparadas: [plano V2](../../JOB_HUNTER_ARCHITECTURE_V2_PLAN.md),
  `AGENTS.md`, [ROADMAP](../../ROADMAP.md), [PRODUCT_SPEC](../../PRODUCT_SPEC.md),
  ADRs 0001 a 0022 (0019 substituido pelo 0020), o codigo em `src/job_hunter/` no SHA base do registro e a
  [validacao funcional da 19A](../../work/2026-11-30-matching-functional-validation.md).

## 1. Conclusao

A V2 e majoritariamente compativel com a arquitetura vigente: monolito modular,
deterministic-first, PostgreSQL, fila propria, `CatalogScope`, avaliacoes
append-only, IA em shadow mode e envio somente com autorizacao especifica ja
sao regras ou codigo existentes. Nao ha necessidade comprovada de reescrita.
Os pontos de divergencia sao de sequencia, de prioridade entre estrategias de
coleta, de infraestrutura de navegador e de escopo do acompanhamento de
processos; cada um exige decisao do Product Owner e, quando normativo, ADR
propria antes de implementar.

## 2. Capacidades: implementado, planejado e somente V2

Legenda: **I** implementado e testado; **P** parcial; **R** planejado no
roadmap vigente; **V2** somente no plano V2 ou nos requisitos da Missao 19.

| Capacidade | Estado | Evidencia ou etapa | Observacao |
|---|---|---|---|
| Monolito modular, dominio sem HTTP/ORM | I | ADR-0001, `src/job_hunter/domain` | preservar |
| Profile versionado (`User`, `ResumeVersion`, `PreferenceVersion`) | I | Etapa 2, `application/profile.py` | importacao por TOML local |
| Onboarding por texto colado | R | 10B | ADR-0021: sem IA |
| Upload de curriculo PDF/DOCX | V2 | V2-02 | exige ADR (biblioteca, licenca, limites) |
| Catalogo canonico com escopos | I | ADR-0005, ADR-0006 | preservar |
| Greenhouse publico | I | ADR-0010 | preservar |
| Lever e Ashby, registro curado | R | 10D | alinhado com V2-03 |
| Descoberta de fontes | P | `discovery/` (contratos, mock, repositorio) | descoberta real e provedor de busca: V2-04 |
| Matching deterministico explicavel | I | ADR-0022, `deterministic-scorer-4`, 19A | F19A-001 e F19A-002 em calibracao |
| Itens de V2-01 | P | 10A, Missoes 16 a 16G | feitos: preferencias projetadas e consumidas, aliases, negacoes e opcionais, localidade Greenhouse, data desconhecida neutra; faltam: campos da projecao fixados como desconhecidos por construcao (`technologies`, `primary_technology`, `relocation_required` em `matching_projection.py`), conteudo inteiro vindo da observacao mais recente em vez de consolidado por evidencia entre publicacoes, `interview_potential_heuristic` igual ao score e testes de sensibilidade por campo |
| Invalidacao e reavaliacao assincrona | I | ADR-0012, 8B | preservar |
| Matching inicial automatico e feed | R | 10C | V2-06 equivalente |
| Fila PostgreSQL, leases, retries | I | ADR-0011 | reutilizar para novos tipos de tarefa |
| Identidade OIDC, sessoes, CSRF | I | ADR-0013 a 0015 | 9C3 (smoke OIDC real) em andamento |
| Deploy reproduzivel, backup | I | ADR-0016, ADR-0017 | provedor so apos 10E (ADR-0020) |
| Dashboard local e estado pessoal | I | ADR-0009, ADR-0004 | SPA em 10B |
| Candidatura manual (recibo) | I | `ManualApplication` em `domain/user_opportunities.py`, `application/opportunity_interactions.py` | `APPLIED` derivado; `domain/applications.py` e a maquina exploratoria |
| Porta de IA em shadow mode | R | Etapa 11 | alinhado com V2-05; modelo apos 10E |
| Controle de orcamento de IA e cache semantico | V2 | V2-05, secoes 15 e 16 | entra junto da Etapa 11 |
| Estimativa de mercado salarial separada de pretensao e salario anunciado | P | `SalaryReferenceType.MARKET_ESTIMATE` em `domain/enums.py`, `SalaryRange` e proveniencia em `domain/models.py`; `PRODUCT_SPEC` e `AGENTS.md` | modelo existe; nenhuma fonte operacional de estimativas |
| Playwright publico somente leitura | R | Etapa 12 | V2-07 equivalente |
| Memoria operacional de navegacao | R | Etapa 12 | nenhum codigo ainda (`navigation/` contem somente `.gitkeep`) |
| Recipes deterministicas versionadas e Knowledge Registry | V2 | V2-07, V2-08 | DSL, replay, promocao e rollback somente na V2 |
| Navegador remoto no backend, sessoes isoladas por usuario | V2 | requisito da Missao 19 | exige ADR de infraestrutura |
| Interpretacao de formularios desconhecidos | V2 | V2-10 | depende de Etapa 11 e 12 |
| Dashboard de conferencia e edicao das respostas, screenshots | V2 | V2-09, V2-10 | amplia a Etapa 13 |
| Live View do navegador remoto | V2 | requisito da Missao 19 | evolucao, nao dependencia do MVP |
| Preparacao assistida e personalizacao de curriculo | R | Etapa 13 | sem inventar fatos |
| Envio controlado, confirmacao e prevencao de duplicidade | R | Etapa 14 | V2-11 detalha estados e reconciliacao |
| Acompanhamento manual de retornos, entrevistas e resultados | R | Evolucao posterior do roadmap | registro manual futuro |
| Maquina detalhada de entrevistas, rejeicoes e ofertas | V2 | Feedback Engine (V2, secao 13), requisito da Missao 19 | `AGENTS.md` proibe implementa-la agora (D5) |
| Validacao comercial antecipada | V2 | V2-00 | hoje so apos 10E |

## 3. Conflitos e decisoes pendentes do Product Owner

| Id | Decisao | Vigente | Proposta V2 ou Missao 19 | Recomendacao |
|---|---|---|---|---|
| D1 | Ordem das etapas 10B a 10E | 10B, 10C, 10D antes do aceite 10E (ADR-0021) | V2-00 (aceite local) primeiro | manter a ordem vigente: o aceite real depende de feed (10C) e de fontes (10D); antecipar so a validacao com dados reais do fluxo manual |
| D2 | Prioridade entre estrategias de coleta | `AGENTS.md` (Fontes e automacao) e `PRODUCT_SPEC` 3.5: navegacao generica por IA antes de conector dedicado | recipes deterministicas validadas antes de exploracao por IA | aprovar a ordem V2 por ADR e alterar `AGENTS.md` e `PRODUCT_SPEC` antes da Etapa 12; reduz custo e risco |
| D3 | Navegador no backend | sem navegador; nenhuma infraestrutura antes de 10E (ADR-0020); custo alvo US$ 15/mes (ADR-0021) | Playwright e Chromium na infraestrutura do backend, sessoes isoladas por usuario | 10G cobre somente a infraestrutura do lancamento vigente e registra que o navegador remoto nao e escolhido; Playwright local na Etapa 12 mede estabilidade e custo; a ADR do navegador remoto vem depois dessas medicoes e antes da etapa que o consuma |
| D4 | Live View | inexistente | interacao com o navegador remoto | evolucao posterior a Etapa 14; nao bloqueia o MVP comercial |
| D5 | Escopo e momento do acompanhamento de processos | roadmap preve registro futuro de retornos e entrevistas; `AGENTS.md` proibe implementar agora a maquina detalhada de etapas seletivas | acompanhamento de processos seletivos | decidir quando iniciar o registro manual (proposto: apos 10E) e manter a maquina detalhada fora ate nova regra normativa |
| D6 | Upload PDF/DOCX | perfil por texto colado, sem IA (ADR-0021) | upload com extracao local e confirmacao | ADR propria (biblioteca e licenca, limites, privacidade); candidato a etapa logo apos 10B, se priorizado pelo valor de onboarding |
| D7 | Modelo e provedor de IA | escolha somente apos 10E (ADR-0020) | IA seletiva com orcamento | manter o gate; definir orcamento, cache e consentimento na ADR da Etapa 11 |
| D8 | Envio de candidaturas | Etapa 14 futura, autorizacao especifica | envio com autorizacao por payload, confirmacao e reconciliacao | manter a Etapa 14 como gate; adotar a maquina de estados da V2 como proposta na sua ADR |
| D9 | Tratamento de autenticacao, CAPTCHA e MFA | interromper (`AGENTS.md`) | tratamento seguro | manter "parar e devolver ao usuario"; nunca contornar |
| D10 | Validacao comercial | nenhuma regra versionada adia pesquisa com usuarios; ADR-0020 adia provedores, recursos externos e IA, e servicos, despesas e cobranca exigem autorizacao especifica | desde V2-00, com disposicao de pagamento e monetizacao (V2-12) | autorizar o escopo da pesquisa sem cobranca (entrevistas, relevancia percebida, disposicao de pagamento) desde ja; integracao de pagamentos, contratacao e cobranca real continuam sob aprovacao especifica |
| D11 | Provedor de busca para descoberta | nenhum | busca permitida e abstraida | decidir na etapa de descoberta real, por cobertura, licenca e custo |
| D12 | Fontes de estimativa de mercado salarial | modelo sem fonte | nao tratado na V2 | escolher somente fontes permitidas, com proveniencia; nunca scraping protegido |

## 4. Backlog proposto, por dependencia, valor e risco

Mantem a sequencia vigente e encaixa os requisitos novos onde ha dependencia
satisfeita. Cada decisao citada em um item aparece na sua pre-condicao e so a parte
indicada espera por ela. A coluna
"Depende de" contem somente numeros da coluna "Ordem" (ou `-`); ADRs, decisoes e
outros gates ficam na coluna "Pre-condicao".

| Ordem | Incremento | Depende de | Pre-condicao | Valor | Risco | Criterio de aceite observavel |
|---|---|---|---|---|---|---|
| 1 | 10B API JSON e SPA, onboarding por texto colado e "colar vaga" | - | identidade OIDC e sessoes ja implementadas | alto | medio | usuario cria perfil e cola vaga pela SPA; `user_id` sempre do principal; sem Node em producao |
| 2 | Calibracao F19A-001 e F19A-002 e restante de V2-01 (nova revisao da politica) | - | 19A concluido | medio | baixo | aderencia direta distingue evidencia profissional de estudo; recomendacao de modalidade desabilitada coerente; campos da projecao preenchidos somente com valor confirmado, sem fabricar ausencias; campos consolidados por evidencia entre publicacoes, com conflitos sinalizados; heuristica de entrevista rotulada ou separada do score; testes de sensibilidade variando um campo por vez |
| 3 | 10C feed e matching inicial automatico | 1 | - | alto | medio | vagas novas avaliadas no feed sem comando manual; isolamento entre usuarios |
| 4 | 10D Lever, Ashby e registro curado | 3 | - | alto | medio | conectores sem mudar regras de matching; testes de contrato; duplicidades preservam canais |
| 5 | Upload PDF/DOCX (D6) | 1 | ADR de upload (D6) | alto | medio | upload seguro com limites; extracao local; confirmacao antes de criar versao; nenhum fato inventado |
| 6 | 10E aceite local e piloto de duas semanas, com pesquisa comercial em paralelo (D10) | 3, 4 | decisao D10, somente para a pesquisa comercial em paralelo; o aceite local nao depende dela | decisivo | baixo | aceite explicito do usuario; vagas uteis e tempo de busca e triagem por metodo (`LOCAL_MVP_ACCEPTANCE.md`); entrevistas com usuarios registradas com relevancia percebida e disposicao de pagamento |
| 7 | 10F endurecimento para cadastro aberto | 6 | - | alto | alto | cotas, retencao, expurgo, observabilidade sem dados pessoais |
| 8 | 10G infraestrutura e lancamento | 7 | ADR de infraestrutura | alto | alto | aprovacao explicita de alternativa e custo; backup exercitado no ambiente; navegador remoto explicitamente nao escolhido (D3) |
| 9 | Descoberta real e governanca de fontes (D11) | 4 | ADR de descoberta e provedor de busca (D11) | alto | medio | descoberta nunca aprova fonte; propostas persistidas e revisadas; consultas sem dados de usuarios |
| 10 | Etapa 11 IA em shadow mode, com orcamento e cache versionado (D7) | 6 | ADR da porta de IA (D7) | medio | medio | IA nao altera ranking; fallback deterministico; custo e qualidade medidos |
| 11 | Etapa 12 Playwright local somente leitura, recipes versionadas, Knowledge Registry e roteador de estrategias por custo, qualidade e risco, com orcamento de sessoes e medicao de estabilidade e custo (D2) | 10 | ADR da ordem de estrategias (D2) | medio | alto | recipe validada por replay executa sem IA; reutilizacao medida; pagina nao altera politica; rollback |
| 12 | ADR do navegador remoto no backend (D3), com base nas medicoes da Etapa 12 | 11 | decisao D3 (autorizacao para elaborar a proposta do navegador remoto) | medio | alto | alternativa, custo e isolamento por usuario aprovados explicitamente; nenhum provedor antes da aprovacao |
| 13 | Etapa 13 preparacao assistida: personalizacao de curriculo, interpretacao de formularios desconhecidos com revisao, dashboard de conferencia e edicao das respostas, screenshots | 11 | - | alto | alto | respostas so com fatos confirmados; campo novo exige revisao; pre-visualizacao completa; nenhum envio |
| 14 | Etapa 14 envio controlado: autorizacao por payload, confirmacao, prevencao de duplicidade, parada em login, CAPTCHA e MFA (D8, D9) | 13 | revisao de seguranca, autorizacao especifica e decisoes D8 e D9 | alto | muito alto | nenhum envio sem autorizacao especifica; envio incerto nunca e repetido |
| 15 | Acompanhamento manual de processos (D5) | 6 | decisao D5 | medio | baixo | eventos registrados pelo usuario, sem inferencia automatica; maquina detalhada fora |
| 16 | Live View e navegador remoto interativo (D4) | 12, 14 | decisao D4 | medio | alto | sessao isolada por usuario; sem credenciais persistidas pelo produto |
| 17 | Estimativa de mercado salarial (D12) | 4 | fontes permitidas (D12) | medio | medio | proveniencia, moeda, periodo, regime, localidade, data e confianca por estimativa; pretensao, estimativa e salario anunciado preservados de forma independente; sem coleta protegida |
| 18 | Monetizacao (V2-12) apos evidencia de valor (D10) | 6 | pesquisa comercial e aprovacao especifica (D10) | alto | alto | preco decidido com custo real e entrevistas; pagamentos e cobranca somente com aprovacao especifica |

## 5. Inteligencia economica e experiencia comercial

| Requisito da Missao 19 | Onde fica no backlog |
|---|---|
| Deterministic-first e AI-augmented | regra vigente; itens 10 e 11 |
| Reutilizacao de conhecimento operacional | item 11 (recipes validadas executadas sem IA) |
| Cache seguro e versionado | item 10 (cache por hash, versao e escopo) |
| Selecao de estrategia por custo, qualidade e risco | item 11 (roteador) |
| Orcamento de IA e de sessoes de navegador | itens 10 e 11 |
| Aprendizado por resultados verificaveis | item 11 (promocao por replay e metricas) |
| Onboarding simples e upload de curriculo | itens 1 e 5 |
| Descoberta automatica de vagas | itens 3, 4 e 9 |
| Matching personalizado | itens 2 e 3 |
| Personalizacao de curriculos e preparacao assistida | item 13 |
| Acompanhamento de processos | item 15 |
| Seguranca, privacidade e isolamento | item 7 e gates vigentes |
| Validacao comercial antecipada | item 6 e D10 |

## 6. O que preservar

Todos os modulos implementados, contratos de conector, fila, invalidacao,
identidade, backup, o gate do ADR-0020, a proibicao de envio sem fase e
autorizacao especificas e a politica de engenharia (secoes 12 a 16 do
workflow). Nenhum item do backlog exige reescrever modulo existente.

## 7. Proximo passo

Decisao do Product Owner sobre D1 a D12. Com as decisoes, um incremento
documental proprio cria as ADRs necessarias e reconcilia `docs/ROADMAP.md`,
`docs/PRODUCT_SPEC.md` e `docs/ARCHITECTURE.md`, com revisao pelo Codex
(gatilho da secao 5: ADR e sequencia do roadmap).
