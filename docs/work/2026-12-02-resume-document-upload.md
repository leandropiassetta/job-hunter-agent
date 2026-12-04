# Upload de curriculo PDF e DOCX (20C, Etapa 10B2)

- Status: `DONE` (publicada com CI verde); `APPROVED` na chamada 5
- Branch: `agent/saas-mvp`
- Base: `ac9dc6db879ece6c97461068a49c7c538a9a30c4` (20B publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: `742cb59d4e1f4f09732ad4a3535e4648a88faf3e` (chamada 5)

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
- 2026-12-02: o Product Owner autorizou a alteracao pontual do workflow de CI
  para validar a extracao dentro da imagem de producao (PDF e DOCX validos,
  recusas, usuario nao privilegiado, limites e isolamento, somente documentos
  ficticios versionados, gates preservados, reutilizando testes e fixtures) e
  uma chamada adicional: 20C ate 5 chamadas e lote ate 32. Nao autoriza outras
  mudancas na infraestrutura.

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

Delta da chamada 3: os 24 testes novos de codificacao e de teto de leitura
falham contra a implementacao do candidato `f8c8886` e passam com a correcao;
`pytest` completo com PostgreSQL: 783 aprovados e 4 ignorados (os mesmos);
Linux: 75 aprovados; `ruff`, `ruff format --check` e `mypy` sem problemas; o
frontend nao mudou; roteiro ponta a ponta da 20C repetido sem problemas.

## Contrato da imagem no CI

Passo novo `Verify resume extraction in the production image` no job `test`,
depois do contrato da imagem existente: instala no runner somente o pytest da
mesma versao do ambiente de testes em `$RUNNER_TEMP` e executa, dentro da
imagem `job-hunter-agent:test` inalterada, com `--network none`, com o usuario
da imagem (o comando falha se `id -u` nao for 10001) e com `tests/` montado
somente leitura, o modulo versionado
`tests/unit/infrastructure/test_resume_document.py` e seus construtores de
documentos ficticios, sem duplicar testes. `-p no:skipping` impede que o teste
de memoria, restrito a Linux, seja ignorado (o pytest emite um aviso de marca
desconhecida para esse `skipif`). Os demais passos e o job `frontend` nao
mudam.

Execucao local do passo exatamente como escrito (YAML lido e `run` executado
com `RUNNER_TEMP` temporario) sobre a imagem construida do candidato: 73
aprovados, inclusive PDF e DOCX validos, recusas, isolamento do filho, CPU,
memoria e teto de saida. O mesmo comando como root falha na verificacao do
usuario.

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
  texto fora do corpo nao sao extraidos; partes XML somente em UTF-8 (padrao
  do Word); UTF-16 e UTF-32 sao recusados.
- O limite de memoria do filho vale somente em Linux (producao e CI); no macOS
  valem CPU, tempo de parede e saida.
- Cotas por usuario e limite de taxa ficam para a 10F.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano e ADR-0025) | `ac9dc6db879ece6c97461068a49c7c538a9a30c4..2d13a69c76549df0bc610f0af04cc891f70075c5` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20C-001 a F20C-006; 321 s; 107.049 tokens; ledger `ledger-missao-20c` |
| 2 (delta do plano) | `2d13a69c76549df0bc610f0af04cc891f70075c5..64dca7b6b495d49fca7cb84fc37a3fbb46e928d9` | `gpt-5.6-sol`, `medium` | `APPROVED`: F20C-001 a F20C-006 resolvidos no plano; 105 s; 62.550 tokens |
| 3 (candidato) | `64dca7b6b495d49fca7cb84fc37a3fbb46e928d9..f8c8886976a071ce7fd90bc145b8b4ce27f0cdfd` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20C-007 e F20C-002 reaberto; 324 s; 120.347 tokens |
| 4 (delta) | `f8c8886976a071ce7fd90bc145b8b4ce27f0cdfd..eb5189e9f58bd211e52ff60f54cf28f3f8d52383` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; F20C-007 e F20C-002 resolvidos (matriz de 36 combinacoes e teto exato reproduzidos); 313 s; 82.097 tokens |
| 5 (contrato da imagem no CI) | `eb5189e9f58bd211e52ff60f54cf28f3f8d52383..742cb59d4e1f4f09732ad4a3535e4648a88faf3e` | `gpt-5.6-sol`, `high` | `APPROVED`: gates preservados, imagem inalterada sem rede como UID 10001, testes reutilizados, `-p no:skipping` forca o teste de memoria; F20C-008 `MINOR` (proxima acao citava a chamada 4), corrigido neste registro; limitacao declarada: sem Docker no sandbox para reproduzir o conteiner; 166 s; 56.359 tokens; ledger `ledger-missao-20c-c5` |

## Findings

| ID | Severidade | Resumo | Tratamento |
|---|---|---|---|
| F20C-001 | IMPORTANT | erros de validacao padrao podem ecoar `content_base64` no 422 | handler global de `RequestValidationError` sem `input` nem `ctx` para toda a API; testes com marcador ficticio na nova rota e no perfil |
| F20C-002 | IMPORTANT | `subprocess.run` com `capture_output` acumula a saida inteira; reaberto na chamada 3: cada leitura pedia 64 KiB sem considerar o orcamento restante | `Popen` com prazo unico, stderr descartado, `kill` e `wait`, limite derivado do texto maximo; cada leitura pede no maximo o restante ate limite + 1; teste instrumentado de `os.read` prova total lido igual a limite + 1 para saida ilimitada (limites 1, 1000, 65536, 65537 e o padrao) e igual ao limite para saida no limite |
| F20C-003 | IMPORTANT | espera pelo semaforo ocupa threads da API | aquisicao sem espera e 503 imediato; rota sincrona no threadpool; teste com duas extracoes retidas, terceira recusada e health responsivo |
| F20C-004 | IMPORTANT | macros detectadas so pelo tipo principal | exame do pacote inteiro (partes VBA, content types e relacoes de macro, nomes duplicados); fixtures adversariais |
| F20C-005 | IMPORTANT | faltam fronteiras n e n+1 e provas de CPU e memoria | matriz de fronteiras derivada das constantes, corpo maximo por `Content-Length` e chunks, testes Linux de CPU e memoria com limites reduzidos |
| F20C-007 | IMPORTANT | a recusa de `DOCTYPE` procurava bytes ASCII e XML UTF-16 ou UTF-32 chegava ao parser com entidade expandida | classe: verificacao e parser viam representacoes diferentes; cada parte e decodificada como UTF-8 estrito, NUL e outra codificacao recusados, `DOCTYPE` procurado no texto e o parser recebe o mesmo texto; matriz de 6 codificacoes x 3 partes, com e sem `DOCTYPE` |
| F20C-008 | MINOR | a proxima acao citava a chamada 4 em vez da 5 | corrigido no registro do parecer da chamada 5 |
| F20C-006 | IMPORTANT | `python -I -m` da ADR nao funciona na imagem | ADR alinhada ao bootstrap `-I -c` com raiz `src` derivada do `__file__`; extracao executada na imagem como evidencia; passo de CI proposto ao Product Owner |

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | plano e ADR-0025 | `high` | 107.049 | 321 s | 16 | 6 (F20C-001 a F20C-006) |
| 2 | delta do plano | `medium` | 62.550 | 105 s | 6 | 0 (`APPROVED`) |
| 3 | candidato | `high` | 120.347 | 324 s | 21 | 1 novo (F20C-007) e F20C-002 reaberto |
| 4 | delta | `high` | 82.097 | 313 s | 25 | 0 (`APPROVED`) |
| 5 | contrato da imagem no CI | `high` | 56.359 | 166 s | 23 | 1 `MINOR` (F20C-008), corrigido |
| Total | 5 chamadas | | 428.402 | 1.229 s | 91 | 9 |

## Proxima acao

Concluida. Push de `76ec3426f412c040b97a322949484c1d3af5f548` confirmado por
`git ls-remote` e `FETCH_HEAD`; CI Quality 46816525481 verde nos jobs `test` e
`frontend`, com o passo de extracao na imagem (73 aprovados). Segue a 20D.
