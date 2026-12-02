# Upload de curriculo PDF e DOCX (20C, Etapa 10B2)

- Status: `READY_FOR_REVIEW` (plano aprovado na chamada 2; candidato na chamada 3)
- Branch: `agent/saas-mvp`
- Base: `ac9dc6db879ece6c97461068a49c7c538a9a30c4` (20B publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10B2: envio de curriculo PDF ou DOCX com extracao local do
texto, sem IA externa, e confirmacao e correcao pelo usuario antes de criar uma
`ResumeVersion`, com a ADR exigida pelo ADR-0023 (D6).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20C "upload de PDF/DOCX com uma ADR, extracao local e confirmacao do
  usuario", ate 4 chamadas; push e CI autorizados apos `APPROVED`; sem IA
  externa com dados pessoais e sem inventar informacoes profissionais.
- 2026-12-02: o limite total do lote passou a 31 chamadas (ampliacao da 20B);
  a 20C mantem 4.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-resume-document-upload.md);
[ADR-0025](../adr/0025-resume-document-extraction.md).

## Validacao previa do plano

Prototipo fora do repositorio com `pypdf` 7.2.0 (BSD-3-Clause, sem dependencias
em Python 3.12): texto extraido de um PDF minimo gerado no proprio teste,
`is_encrypted` verdadeiro para PDF cifrado pelo `PdfWriter`, texto vazio para
pagina em branco; processo filho com `-I`, ambiente vazio e raiz `src`
inserida pelo bootstrap importa o pacote.

## Implementacao

- `src/job_hunter/infrastructure/resume_document.py`: `ExtractionLimits`
  (padroes do ADR-0025), codigos de recusa, `extract_resume_text` no pai
  (tamanho, semaforo sem espera, filho isolado, validacao Pydantic da
  resposta), `run_isolated` (`Popen` com ambiente vazio, escrita por thread,
  leitura por `selectors` com prazo unico e limite + 1 bytes, stderr
  descartado, `kill` e `wait`), `child_main` (limites de CPU, arquivo e, em
  Linux, memoria; deteccao por conteudo; PDF por `pypdf`; DOCX por `zipfile` e
  `ElementTree` com exame do pacote inteiro; normalizacao).
- API: `ResumeTextRequest` e `ResumeTextResponse` em `schemas.py`;
  `decode_resume_document` (base64 estrito) em `payloads.py`; rota sincrona
  `extract_resume_text` (`POST /api/v1/profile/resume-text`) com detalhes
  fixos e `Retry-After` no 503; handler global de `RequestValidationError`
  somente com `loc`, `msg` e `type`; `RequestBodyLimitMiddleware` com
  `path_limits` (limite proprio da rota, 2 MiB nas demais).
- Dependencia: `pypdf>=7.2,<8` no `pyproject.toml` e `pypdf==7.2.0` no lock.
- Frontend: operacao `extract_resume_text` gerada; `ApiClient.extractResumeText`;
  `resumeUpload.ts` (extensao para tipo, base64 em blocos); componente
  `ResumeUpload` no fieldset do curriculo com previa somente leitura, "Usar
  este texto" (confirmacao quando o campo nao esta vazio) e "Descartar"; o
  rotulo do campo passa a "Texto do curriculo (colado ou extraido)".
- Documentacao: ADR-0025 aceito, README e ROADMAP.

Desvio do plano: o plano elevava o limite de corpo global ao maior payload; os
testes de limite existentes mostraram que isso afrouxaria o limite de 2 MiB de
todas as rotas. A implementacao usa limite por rota no middleware existente;
ADR e plano foram ajustados.

## Gates

- `ruff check src tests`, `ruff format --check src tests`, `mypy src tests`
  (229 arquivos) e `pytest` com PostgreSQL: 758 aprovados e 4 ignorados (3
  opt-in do sandbox real do Codex e 1 de memoria somente em Linux);
  ambiente local instalado pelo lock (`pip check` sem problemas).
- Linux (contener `python:3.12.14-slim-bookworm` da imagem, lock e projeto
  instalados): `tests/unit/infrastructure/test_resume_document.py` e
  `tests/unit/test_dependency_lock.py` com 50 aprovados, inclusive os limites
  de CPU e memoria.
- Frontend: `npm run generate` (OpenAPI reexportado), `npm run typecheck`,
  `npm test` (498 aprovados), `npm run build` e `npm run check:generated` (11
  validadores sem dependencias, bundle sem `eval` ou `new Function`).
- Imagem (Dockerfile inalterado, construida localmente): extracao de PDF e
  DOCX ficticios dentro da imagem como usuario 10001, com o pacote somente por
  `PYTHONPATH`; DOCX com `vbaProject.bin` recusado (`macro_enabled`); `pypdf`
  7.2.0.

## Validacao ponta a ponta

Roteiro local fora do repositorio, banco novo descartado ao fim, Chrome
headless, documentos ficticios: DOCX extraido, revisado, aplicado ao campo
vazio sem confirmacao, corrigido e salvo (curriculo v1); PDF de 2 paginas
descartado e depois aplicado sobre o texto existente com uma confirmacao e
salvo (curriculo v2); PDF protegido e DOCX com macro recusados com os detalhes
fixos e arquivo `.txt` recusado no navegador, sem alterar o campo; o perfil
salvo tem exatamente o texto aplicado e nenhuma experiencia ou competencia
inferida; extracao tambem em 390 px. Respostas de extracao: 200, 200, 200,
422, 422, 200. Banco ao fim: `resume=2 prefs=1` e nenhuma outra escrita. O
roteiro da 20B foi repetido como regressao (sem problemas; mesmas contagens).
Capturas `20c-01` a `20c-04` fora do repositorio.

## Limitacoes

- PDF digitalizado (somente imagem) nao tem texto: e recusado com orientacao
  para colar o texto; nao ha OCR.
- A extracao do PDF segue a ordem do conteudo do arquivo; colunas e tabelas
  podem sair fora de ordem e exigem revisao.
- DOCX: somente `word/document.xml`; cabecalhos, rodapes, notas e caixas de
  texto fora do corpo nao sao extraidos.
- O limite de memoria do filho vale somente em Linux (producao e CI); no macOS
  valem CPU, tempo de parede e saida.
- O passo de contrato da imagem no CI nao executa a extracao: a alteracao do
  workflow esta fora da autorizacao vigente; a evidencia na imagem e local e
  fica proposta ao Product Owner.
- Cotas por usuario e limite de taxa ficam para a 10F.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano e ADR-0025) | `ac9dc6db879ece6c97461068a49c7c538a9a30c4..2d13a69c76549df0bc610f0af04cc891f70075c5` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20C-001 a F20C-006; 321 s; 107.049 tokens; ledger `ledger-missao-20c` |
| 2 (delta do plano) | `2d13a69c76549df0bc610f0af04cc891f70075c5..64dca7b6b495d49fca7cb84fc37a3fbb46e928d9` | `gpt-5.6-sol`, `medium` | `APPROVED`: F20C-001 a F20C-006 resolvidos no plano; 105 s; 62.550 tokens |
| 3 (candidato) | `64dca7b6b495d49fca7cb84fc37a3fbb46e928d9..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Findings

| ID | Severidade | Resumo | Tratamento |
|---|---|---|---|
| F20C-001 | IMPORTANT | erros de validacao padrao podem ecoar `content_base64` no 422 | handler global de `RequestValidationError` sem `input` nem `ctx` para toda a API; testes com marcador ficticio na nova rota e no perfil |
| F20C-002 | IMPORTANT | `subprocess.run` com `capture_output` acumula a saida inteira | `Popen` com leitura limitada a limite + 1 por prazo unico, stderr descartado, `kill` e `wait`; limite derivado do texto maximo; teste de saida ilimitada |
| F20C-003 | IMPORTANT | espera pelo semaforo ocupa threads da API | aquisicao sem espera e 503 imediato; rota sincrona no threadpool; teste com duas extracoes retidas, terceira recusada e health responsivo |
| F20C-004 | IMPORTANT | macros detectadas so pelo tipo principal | exame do pacote inteiro (partes VBA, content types e relacoes de macro, nomes duplicados); fixtures adversariais |
| F20C-005 | IMPORTANT | faltam fronteiras n e n+1 e provas de CPU e memoria | matriz de fronteiras derivada das constantes, corpo maximo por `Content-Length` e chunks, testes Linux de CPU e memoria com limites reduzidos |
| F20C-006 | IMPORTANT | `python -I -m` da ADR nao funciona na imagem | ADR alinhada ao bootstrap `-I -c` com raiz `src` derivada do `__file__`; extracao executada na imagem como evidencia; passo de CI proposto ao Product Owner |

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | plano e ADR-0025 | `high` | 107.049 | 321 s | 16 | 6 (F20C-001 a F20C-006) |
| 2 | delta do plano | `medium` | 62.550 | 105 s | 6 | 0 (`APPROVED`) |

## Proxima acao

Revisao do candidato (chamada 3, esforco `high`).
