# API JSON e SPA (20B, Etapa 10B)

- Status: `REVIEW` (Missao 20, lote 20A a 20F; plano aprovado na chamada 2)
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
  `package-lock.json`; telas de acesso (token local em memoria ou login OIDC),
  perfil e preferencias, importar vaga (com avaliacao imediata quando ha
  perfil), lista com filtros, paginacao e estados de carregamento, erro e
  vazio, e detalhe com aderencia ("nao e probabilidade de entrevista"),
  recomendacao, revisao humana, pontos fortes, competencias transferiveis,
  lacunas, riscos, regras aplicadas com evidencias, decisao pessoal e
  candidatura manual.
- `src/job_hunter/api/static/`: bundle versionado (`index.html`,
  `assets/app.js`, `assets/app.css`), sem script ou estilo inline; o
  JavaScript legado foi removido.
- CI: job `frontend` com Node 24 (`npm ci`, `npm run typecheck`, `npm run build`
  e `git diff --exit-code` do bundle); `.dockerignore` exclui `frontend`, entao a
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
- `npm run typecheck` e `npm run build`: sem erros; rebuild identico ao bundle
  versionado.

## Validacao ponta a ponta

Navegador Chrome headless local via `playwright-core` fora do repositorio,
servidor `job-hunter serve` em loopback e banco descartavel
`job_hunter_e2e_20b` (migrations aplicadas, removido ao final), somente dados
ficticios. Fluxo: token invalido recusado, token valido, perfil vazio, perfil
salvo (v1) e repeticao sem nova versao, duas vagas coladas e avaliadas (77
`recommended`; 43 `review_required` para outra stack com ingles avancado),
decisao "Tenho interesse", candidatura manual registrada, filtro sem
resultados, filtro por decisao, foco do primeiro Tab no link de salto e layout
em 390 px. Nenhum erro de JavaScript; os registros de console foram as
respostas HTTP esperadas (401 do token invalido, 404 antes do perfil). Nove
screenshots locais, fora do repositorio.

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
| 3 (candidato) | `e3c4b2e57f2af4fe38d0e5275c4d2c1430566fd8..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20B-001 | `IMPORTANT` | Limite de corpo verificado so depois da materializacao e do parse | corrigido no plano: middleware ASGI antes do parse, `Content-Length` e chunked, testes no limite e limite+1 |
| F20B-002 | `IMPORTANT` | Nome de exibicao do corpo conflitaria com usuario OIDC; `IncompleteProfileError` nao mapeado; sem teste OIDC | corrigido no plano: nome do usuario existente prevalece, `404` para perfil incompleto, testes com sessao OIDC, Origin e CSRF |
| F20B-003 | `IMPORTANT` | Identidade e idempotencia da vaga colada indefinidas | corrigido no plano: chave pelo JSON canonico de usuario, URL e conteudo, com testes |
| F20B-004 | `IMPORTANT` | Handoff sem secao de gates | corrigido: secao "Gates" |
| F20B-005 | `MINOR` | Registro de 20A contava 10 findings validos; sao 8 identificadores | corrigido no registro de 20A |

## Proxima acao

Chamada 3: revisao do candidato de implementacao (esforco `high`: endpoints
privados, limite de corpo, dependencias novas e CI).
