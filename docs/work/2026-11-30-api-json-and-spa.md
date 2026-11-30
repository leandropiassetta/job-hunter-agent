# API JSON e SPA (20B, Etapa 10B)

- Status: `BLOCKED`: orcamento de 4 chamadas esgotado com F20B-008 (`IMPORTANT`)
  corrigido apos a chamada 4 e ainda nao revisado; sem push (secao 14)
- Branch: `agent/saas-mvp`
- Base: `db84ca0830d7f540e97f84a8320666f911e2ead4` (20A publicado com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10B: endpoints JSON para perfil e vaga colada e um dashboard
React, TypeScript e Vite servido pelo FastAPI na mesma origem.

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), em
  ordem 20A, 20B, 20C, 20D, 20E e 20F, ate 4 chamadas por incremento e 24 no
  total, push e CI autorizados para cada incremento aprovado, termino no gate
  humano da 10E; sem merge, deploy, cobranca, infraestrutura, IA externa com
  dados pessoais nem envio real de candidaturas. Este incremento (20B) tem ate
  4 chamadas.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-api-json-and-spa.md).

## Implementacao

- `src/job_hunter/api/request_limits.py`: middleware ASGI que recusa com `413`
  um `Content-Length` acima de 2 MiB sem ler o corpo, recusa com `400` um
  `Content-Length` invalido e interrompe com `413` a leitura de corpo sem
  tamanho ou chunked ao cruzar o limite, antes do parse (F20B-001). Aplicado a
  todas as rotas, um superconjunto das rotas de importacao do plano; os demais
  corpos JSON sao pequenos.
- `src/job_hunter/api/payloads.py`: comandos de perfil (`MANUAL_ENTRY`, nome do
  usuario existente prevalece, F20B-002) e de vaga colada (chave
  `pasted-<sha256>` do JSON canonico de usuario, URL e conteudo validado,
  F20B-003).
- `src/job_hunter/api/app.py`: `GET` e `PUT /api/v1/profile` (`404` para
  `ProfileNotFoundError` e `IncompleteProfileError`),
  `POST /api/v1/opportunities/manual`, middleware de limite e assets em
  `static/assets`.
- `frontend/`: SPA React 19, TypeScript 5.9 e Vite 7 com versoes exatas e
  `package-lock.json`, e Vitest 5 somente para testes; telas de acesso (token local em memoria ou login OIDC),
  perfil e preferencias, importar vaga (com avaliacao imediata quando ha
  perfil), lista com filtros, paginacao e estados de carregamento, erro e
  vazio, e detalhe com aderencia ("nao e probabilidade de entrevista"),
  recomendacao, revisao humana, pontos fortes, competencias transferiveis,
  lacunas, riscos, regras aplicadas com evidencias, decisao pessoal e
  candidatura manual.
- `src/job_hunter/api/static/`: bundle versionado (`index.html`,
  `assets/app.js`, `assets/app.css`), sem script ou estilo inline; o
  JavaScript legado foi removido.
- `frontend/src/flows.ts` e `frontend/src/profileDraft.ts`: decisoes de logout,
  importacao com avaliacao, erro do callback OIDC e mapeamento do perfil, sem
  React, testadas por Vitest (F20B-006 a F20B-010).
- CI: job `frontend` com Node 24 (`npm ci`, `npm run typecheck`, `npm test`,
  `npm run build` e `git diff --exit-code` do bundle); `.dockerignore` exclui `frontend`, entao a
  imagem nao contem Node nem fontes da SPA.
- `README`: dashboard, build do frontend e verificacao no CI.

## Gates

- `ruff check src tests`, `ruff format --check src tests`: sem ocorrencias.
- `mypy src tests`: sem erros em 222 arquivos.
- `pytest` com PostgreSQL local obrigatorio: 697 passados, 3 ignorados (testes
  reais do sandbox Codex, opt-in).
- Novos testes: `tests/unit/api/test_request_limits.py` (limite exato aceito,
  limite+1 recusado por tamanho declarado e chunked, JSON e TOML, handler nao
  alcancado), `tests/unit/api/test_payloads.py` (identidade canonica, mudanca de
  URL, conteudo ou usuario, nome de exibicao) e
  `tests/integration/postgresql/test_api_json_endpoints.py` (fluxo JSON
  idempotente e isolado entre dois usuarios, `user_id` no corpo recusado,
  sessao OIDC com Origin e CSRF, limites nas rotas reais, SPA e CSP).
- `npm run typecheck`: sem erros; `npm test`: 15 testes em 2 arquivos
  (`flows.test.ts`, `profileDraft.test.ts`); `npm ci` limpo seguido de
  `npm run build`: bundle identico ao indexado.

## Validacao ponta a ponta

Navegador Chrome headless local via `playwright-core` fora do repositorio,
servidor `job-hunter serve` em loopback e banco descartavel
`job_hunter_e2e_20b` (migrations aplicadas, removido ao final), somente dados
ficticios. Fluxo: token invalido recusado, token valido, perfil vazio, perfil
salvo (v1) e repeticao sem nova versao, duas vagas coladas e avaliadas (77
`recommended`; 43 `review_required` para outra stack com ingles avancado),
decisao "Tenho interesse", candidatura manual registrada, filtro sem
resultados, filtro por decisao, foco do primeiro Tab no link de salto e layout
em 390 px. Na chamada 3 a validacao foi repetida em banco novo, acrescentando:
regiao preservada apos recarregar e salvar sem nova versao; avaliacao com
resposta 503 simulada informando resultado parcial e repetida com sucesso por
"Avaliar agora"; candidatura com resposta 503 simulada mantendo a observacao
digitada. Nenhum erro de JavaScript; os registros de console foram as respostas
HTTP esperadas (401 do token invalido, 404 antes do perfil, 503 simulados). Dez
screenshots locais, fora do repositorio; banco removido ao final.

A validacao revelou um defeito de acessibilidade: um `select` dentro do
`label` recebia como nome acessivel o rotulo seguido de todas as opcoes.
Corrigido com associacao explicita (`components/Field.tsx`, `htmlFor`).

## Limitacoes

- O formulario nao edita formacao, criterios obrigatorios, preferidos e de
  exclusao nem a pretensao salarial; esses valores sao preservados como
  carregados.
- O detalhe mostra a avaliacao vigente; o historico de avaliacoes continua
  disponivel no banco, nao na SPA.
- O fluxo OIDC no navegador foi validado pelos testes de API com sessao, nao
  com um IdP real (9C3b continua dependente do Product Owner).
- Competencia apenas estudada ainda aparece como ponto forte (F19A-001),
  observado na validacao; calibracao em 20D.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `db84ca0830d7f540e97f84a8320666f911e2ead4..b107b549d1bde0d60e2c85a9ba273c19e37e0e11` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-001 a F20B-004 `IMPORTANT`, F20B-005 `MINOR`; 367 s; 143.942 tokens; 14 comandos; resposta revalidada |
| 2 (plano, delta) | `b107b549d1bde0d60e2c85a9ba273c19e37e0e11..e3c4b2e57f2af4fe38d0e5275c4d2c1430566fd8` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: F20B-001 a F20B-005 resolvidos no plano; 138 s; 66.431 tokens; 11 comandos; resposta revalidada |
| 3 (candidato) | `e3c4b2e57f2af4fe38d0e5275c4d2c1430566fd8..2a4cc21d1856164d3c8953e79274db5258a7af22` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: contratos do backend confirmados; F20B-006 a F20B-008 `IMPORTANT`, F20B-009 a F20B-011 `MINOR`; 355 s; 138.228 tokens; 61 comandos; resposta revalidada |
| 4 (delta) | `2a4cc21d1856164d3c8953e79274db5258a7af22..98e9c913425bdd0ae2a1e77f86fec3e253960dc9` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20B-006, F20B-007 e F20B-009 a F20B-011 resolvidos; F20B-008 parcial (falha de rede na avaliacao); 117 s; 85.689 tokens; 8 comandos; resposta revalidada |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20B-001 | `IMPORTANT` | Limite de corpo verificado so depois da materializacao e do parse | corrigido no plano: middleware ASGI antes do parse, `Content-Length` e chunked, testes no limite e limite+1 |
| F20B-002 | `IMPORTANT` | Nome de exibicao do corpo conflitaria com usuario OIDC; `IncompleteProfileError` nao mapeado; sem teste OIDC | corrigido no plano: nome do usuario existente prevalece, `404` para perfil incompleto, testes com sessao OIDC, Origin e CSRF |
| F20B-003 | `IMPORTANT` | Identidade e idempotencia da vaga colada indefinidas | corrigido no plano: chave pelo JSON canonico de usuario, URL e conteudo, com testes |
| F20B-004 | `IMPORTANT` | Handoff sem secao de gates | corrigido: secao "Gates" |
| F20B-005 | `MINOR` | Registro de 20A contava 10 findings validos; sao 8 identificadores | corrigido no registro de 20A |
| F20B-006 | `IMPORTANT` | Salvar perfil existente apagava `resume.location.region` | corrigido: campo Regiao e preservacao dos campos nao editados do curriculo; teste de ida e volta |
| F20B-007 | `IMPORTANT` | Logout OIDC limpava o estado mesmo com a sessao valida no servidor | corrigido: estado limpo somente com sucesso ou 401; demais falhas mantem a sessao e informam; testes 403, 503 e rede |
| F20B-008 | `IMPORTANT` | Falha da avaliacao imediata era descartada; na chamada 4, ainda descartada para falha de rede (`TypeError`) | corrigido no commit seguinte a `98e9c91`: apos a importacao confirmada so a sessao expirada propaga; HTTP e transporte viram resultado parcial; testes de `TypeError` na avaliacao e na importacao; pendente de revisao |
| F20B-009 | `MINOR` | Falha ao registrar candidatura apagava a observacao | corrigido: limpa somente apos sucesso; E2E com 503 |
| F20B-010 | `MINOR` | SPA ignorava `auth_error` do callback OIDC | corrigido: mensagem acessivel na tela de acesso e remocao da query; testes |
| F20B-011 | `MINOR` | Status `REVIEW` inexistente na secao 10 | corrigido: `READY_FOR_REVIEW` |

Causa estrutural de F20B-006 a F20B-010: a SPA nao tinha testes automatizados e
o E2E cobria somente o caminho feliz. Destino: testes Vitest das decisoes de
fluxo, executados no CI, e cenarios de falha no roteiro E2E.

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | plano | `high` | 143.942 | 367 s | 14 | 5 (F20B-001 a F20B-005) |
| 2 | delta do plano | `medium` | 66.431 | 138 s | 11 | 0 |
| 3 | candidato | `high` | 138.228 | 355 s | 61 | 6 (F20B-006 a F20B-011) |
| 4 | delta | `medium` | 85.689 | 117 s | 8 | 0 novos; F20B-008 reaberto |
| Total | 4 chamadas | | 434.290 | 977 s | 94 | 11 |

## Proxima acao

Decisao do Product Owner: autorizar uma chamada adicional (delta, esforco
`low`) para revisar a correcao de F20B-008 neste incremento, ou outra
disposicao. Sem essa decisao nao ha push nem inicio de 20C.
