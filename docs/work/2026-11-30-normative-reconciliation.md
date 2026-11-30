# Reconciliacao normativa da V2 (20A)

- Status: `DONE` (publicado com CI verde); `APPROVED` na chamada 4 (Missao 20)
- Branch: `agent/saas-mvp`
- Base: `7650084cce9c5bd68bb982b6550bfba14fbf8337` (publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` (Codex, chamada 4)

## Objetivo e autorizacao

Formalizar D1 a D12 e a sequencia do lote nos documentos normativos e
reescrever o `README`. Somente documental.

- 2026-11-30 (Missao 20): o Product Owner aprovou D1 a D12 e autorizou um lote
  (secao 14), em ordem: 20A reconciliacao normativa; 20B API JSON e SPA (10B);
  20C upload de curriculo; 20D calibracao do matching; 20E feed automatico
  (10C); 20F Lever, Ashby e registro curado (10D); cada incremento com ate 4
  chamadas ao Codex, 24 no total; push e CI autorizados para cada incremento
  aprovado; avanco automatico apos `APPROVED`, publicacao e CI verde; termino no
  gate humano da 10E. Nao autorizou merge, deploy, cobranca, infraestrutura, IA
  externa com dados pessoais, envio real de candidaturas, alterar a ferramenta
  `codex_review` nem criar frameworks de engenharia.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-11-30-normative-reconciliation.md).

## Gates

Plano: `git diff --check`, ASCII, links e SHAs.

Candidato, por script antes da revisao: links relativos e SHAs validos em todos
os documentos alterados; ASCII em todos, exceto no corpo historico do plano V2;
tabelas com numero de colunas consistente; D1 a D12 presentes no ADR-0023 e em
cada destino da tabela do plano (`AGENTS.md`: D2, D5, D12; `PRODUCT_SPEC`: D2,
D5, D6, D8, D12; `ROADMAP.md`: D1, D3 a D12); todas as etapas canonicas com
secao no roadmap; `README` sem estado, runbooks nem versao obsoleta; nenhuma
versao de scoring anterior ao algoritmo 4 como vigente; `AGENTS.md` com 2 regras
reformuladas e 1 acrescentada, nenhuma removida. Somente documentos alterados.

Causa estrutural de F20A-004 a F20A-008 (recorrente desde F19B-008): a
validacao conferia a presenca do identificador da decisao (`D5`), nao o seu
conteudo. Para a chamada 4, um verificador de conteudo confere as frases
obrigatorias de cada decisao em cada destino exigido pelo plano, os gates de beta
e lancamento e verificacoes negativas (Live View sem dependencia da Etapa 14,
`README` sem reavaliacao automatica): sem erros.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Parecer |
|---|---|---|---|
| 1 (plano) | `7650084cce9c5bd68bb982b6550bfba14fbf8337..03d4ab0aee619961d2ee8707902b82d15839093c` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: F20A-001 a F20A-003 `IMPORTANT`; 199 s; 74.786 tokens; 32 comandos; resposta revalidada |
| 2 (plano, delta) | `03d4ab0aee619961d2ee8707902b82d15839093c..f90c9aad699470a1246a4815ffe962b45d11330a` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: F20A-001 a F20A-003 resolvidos; 77 s; 45.883 tokens; 4 comandos; resposta revalidada |
| 3 (candidato) | `f90c9aad699470a1246a4815ffe962b45d11330a..2fd158a28adcc014911c1e7d30a845c331798a0c` | `gpt-5.6-sol`, `high` | status `ACCEPTED`, `CHANGES_REQUESTED`: gates mecanicos reproduzidos; F20A-004 a F20A-008 `IMPORTANT`; 292 s; 111.867 tokens; 14 comandos; resposta revalidada |
| 4 (candidato, delta) | `2fd158a28adcc014911c1e7d30a845c331798a0c..f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` | `gpt-5.6-sol`, `medium` | status `ACCEPTED`, `APPROVED`: F20A-004 a F20A-008 resolvidos; 96 s; 42.741 tokens; 7 comandos; resposta revalidada |

## Findings

| Id | Severidade | Evidencia | Disposicao |
|---|---|---|---|
| F20A-001 | `IMPORTANT` | Entregas de valor sem alocacao unica (descoberta real e acompanhamento dentro e fora de 10B a 10E) | `FIXED f90c9aad699470a1246a4815ffe962b45d11330a` (tabela de rotulos com cada etapa canonica uma unica vez); encerrado pelo Codex na chamada 2 |
| F20A-002 | `IMPORTANT` | Beta sem gates operacionais | `FIXED f90c9aad699470a1246a4815ffe962b45d11330a` (beta local, beta hospedado (10F e ADR de infraestrutura aprovada) e lancamento comercial amplo); encerrado pelo Codex na chamada 2 |
| F20A-004 | `IMPORTANT` | Live View recebeu dependencia da Etapa 14 nao autorizada | `FIXED f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` (dependencia removida do ADR-0023 e do roadmap); encerrado pelo Codex na chamada 4 |
| F20A-005 | `IMPORTANT` | Roadmap sem condicoes de D1, beta hospedado, D10 e D12 | `FIXED f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` (antecipacao da validacao manual, beta hospedado sem cobranca, pesquisa comercial e aprovacoes de D10, proibicao de coleta protegida); encerrado pelo Codex na chamada 4 |
| F20A-006 | `IMPORTANT` | `PRODUCT_SPEC` com D8 e D9 incompletos | `FIXED f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` (revalidacao antes do envio, envio incerto nao repetido, parada em CAPTCHA, MFA e login); encerrado pelo Codex na chamada 4 |
| F20A-007 | `IMPORTANT` | `PRODUCT_SPEC` sem o limite de D5 antes do lancamento comercial amplo | `FIXED f60dfc5a6d8b01a49f259d8ea483079fdc3ca829`; encerrado pelo Codex na chamada 4 |
| F20A-008 | `IMPORTANT` | `README` afirmava reavaliacao automatica | `FIXED f60dfc5a6d8b01a49f259d8ea483079fdc3ca829` (invalidacao e reavaliacao por comandos one-shot; feed continuo planejado); encerrado pelo Codex na chamada 4 |
| F20A-003 | `IMPORTANT` | D1 a D12 formalizadas de forma generica | `FIXED f90c9aad699470a1246a4815ffe962b45d11330a` (tabela com o conteudo normativo e o destino de cada decisao); encerrado pelo Codex na chamada 2 |

## Consumo

4 chamadas (plano `high`, delta `medium`, candidato `high`, delta `medium`):
275.277 tokens, 664 s medidos; 10 findings validos (F20A-001 a F20A-008 mais
os dois do plano encerrados na chamada 2). Metricas do Claude indisponiveis.

## Retrospectiva

A causa estrutural da rodada do candidato foi validar identificadores de
decisao em vez do conteudo; o verificador de conteudo por destino resolveu a
classe na rodada seguinte. Destino: aplicar verificadores de conteudo, nao de
identificadores, em toda formalizacao normativa (secao 12 do workflow, como
recomendacao).

## Publicacao e CI

- `P = db84ca0830d7f540e97f84a8320666f911e2ead4` (`git ls-remote` codigo 0;
  `FETCH_HEAD` igual a `P`); `C = f60dfc5a6d8b01a49f259d8ea483079fdc3ca829`
  ancestral estrito de `P` com 1 commit somente deste registro;
- CI `Quality`, execucao `46514808257`, tentativa 1, `completed`/`success`.
- Correcao de evidencia: o total de tokens registrado como 274.277 e 275.277.

## Proxima acao

Nenhuma. Incremento concluido e encerrado como `DONE`; o lote segue para 20B.
