# Upload de curriculo PDF e DOCX (20C, Etapa 10B2) - Plano

Implementa a 10B2 conforme o
[ADR-0025](../../adr/0025-resume-document-extraction.md). Introduz uma ADR e
uma dependencia de producao (`pypdf`), logo passa pelo Codex antes da
implementacao (secao 5).

## Contratos, regras duplicadas e responsabilidades transversais

- Contrato compartilhado: a operacao `extract_resume_text`
  (`POST /api/v1/profile/resume-text`), com requisicao e resposta em modelos
  Pydantic, exportada no OpenAPI e gerada no frontend (ADR-0024). Nenhum tipo
  ou validador escrito a mao.
- Regras que nao podem ser duplicadas: os limites do documento ficam em um
  unico modulo Python; o limite de corpo HTTP da rota deriva deles; o SPA nao
  repete nenhum limite: o servidor recusa (413 pelo `Content-Length`, antes de
  ler o corpo, ou 422) e o SPA exibe o detalhe.
- Responsabilidades transversais:
  - entrada nao confiavel: toda analise de documento acontece somente no
    processo filho isolado, nunca no processo da API, eliminando por
    construcao a classe de travamento ou esgotamento do servidor por
    documento malicioso;
  - recusas: 413 e 422 (ja em `REFUSAL_STATUSES`) e 503 por ocupacao; a
    operacao nao grava nada, entao qualquer resultado desconhecido e repetivel
    sem duplicacao, e a mensagem atual do transporte continua verdadeira;
  - privacidade: um unico ponto converte erros de extracao em codigos sem
    conteudo do documento, e um handler global de `RequestValidationError`
    remove `input` e `ctx` de todos os erros de validacao da API (F20C-001),
    pois o eco de conteudo enviado e uma classe transversal a todas as rotas,
    inclusive perfil e vaga colada; nada e logado nem persistido;
  - disponibilidade: o processo da API nunca espera vaga para extrair; a
    ocupacao vira recusa imediata (F20C-003);
  - ownership: a rota exige o principal autenticado e CSRF em OIDC como as
    demais mutacoes; nao ha `user_id` no corpo.

## Decisoes de implementacao

1. **Modulo** `src/job_hunter/infrastructure/resume_document.py`:
   - constantes de limite (ADR-0025, decisao 6) e codigos de recusa
     (`invalid_base64`, `unsupported_type`, `type_mismatch`, `encrypted`,
     `macro_enabled`, `too_large`, `too_many_pages`, `archive_limits`,
     `forbidden_xml`, `no_text`, `text_too_long`, `processing_limit`,
     `unreadable`, `busy`);
   - os limites ficam em um `ExtractionLimits` imutavel com os valores da
     ADR como padrao; os testes passam valores menores para exercitar CPU,
     memoria e tempo sem esperar os padroes;
   - `extract_resume_text(media_type, data) -> ExtractedResumeText` no pai:
     valida tamanho, adquire o semaforo (`BoundedSemaphore(2)`) sem espera
     (`acquire(blocking=False)`, senao `busy`), executa o filho e valida a
     resposta com um modelo Pydantic;
   - execucao do filho (F20C-002) com `subprocess.Popen`
     (`[sys.executable, "-I", "-c", <bootstrap>, <raiz src>]`, `env={}`,
     `stdin` e `stdout` em pipe, `stderr` em `DEVNULL`, sem arquivo
     temporario): uma thread escreve a entrada e fecha o stdin (pipe quebrado
     e tratado); o pai le o stdout em blocos com `selectors` ate um prazo
     unico de parede e no maximo limite + 1 bytes; prazo excedido vira
     `processing_limit` e saida acima do limite vira `unreadable`; em qualquer
     saida antecipada o pai encerra o filho (`kill`) e o aguarda (`wait`); o
     limite de saida deriva do texto maximo (4 bytes por caractere em UTF-8
     mais 1 KiB, JSON sem escapes ASCII);
   - o bootstrap recebe a raiz `src` absoluta, derivada pelo pai de
     `Path(__file__).resolve()` (F20C-006: funciona com instalacao editavel e
     na imagem, onde o pacote vem de `PYTHONPATH=/app/src`, ignorado por
     `-I`), insere-a em `sys.path` e chama `_child_main()`;
   - `_child_main()` aplica `RLIMIT_CPU`, `RLIMIT_FSIZE=0` e, em Linux,
     `RLIMIT_AS`, le stdin, detecta o tipo, extrai, normaliza e escreve JSON;
     qualquer excecao, inclusive `MemoryError`, vira `unreadable` sem
     mensagem; encerramento por sinal (CPU) vira `processing_limit`;
   - PDF (`pypdf.PdfReader`, `strict=False`): recusa `is_encrypted`, mais de 20
     paginas; texto por pagina unido por linha em branco;
   - DOCX: `zipfile` com no maximo 200 entradas e nomes unicos (comparacao
     sem diferenciar maiusculas); o pacote inteiro e examinado (F20C-004):
     recusa partes `vbaProject.bin` ou `vbaData.xml` em qualquer caminho,
     content types `Default` ou `Override` de macro (`macroEnabled`,
     `vbaProject`, `vbaData`) e relacoes de tipo `vbaProject` em qualquer
     `.rels`; `[Content_Types].xml` deve declarar exatamente um documento
     principal do Word, em `/word/document.xml`; toda leitura (content types,
     relacoes e documento) e limitada (`read(limite + 1)`) sem confiar no
     tamanho declarado, e a soma descomprimida lida e a declarada sao
     limitadas; cada XML lido e decodificado como UTF-8 estrito (outra
     codificacao ou NUL recusados), `<!DOCTYPE` e procurado no texto
     decodificado e o parser recebe esse texto (F20C-007); texto por paragrafo
     `w:p`, com `w:t`, `w:tab` e `w:br`/`w:cr`, incluindo paragrafos de
     tabelas;
   - normalizacao da decisao 8; texto vazio vira `no_text`; acima de 100.000
     caracteres, `text_too_long` (sem truncar).
2. **API**: `ResumeTextRequest(media_type: Literal[...], content_base64: str
   com max_length derivado)` e `ResumeTextResponse(media_type, text,
   page_count: int | None)` em `schemas.py`; rota sincrona
   `extract_resume_text` em `app.py` (executada no threadpool, fora do event
   loop), mapeando codigos para 413 (`too_large`), 503 (`busy`) e 422
   (demais) com detalhes fixos em portugues ASCII. Limite de corpo por rota
   no middleware existente (`path_limits`): a rota de extracao aceita a
   requisicao maxima, derivada do base64 do documento maximo mais o envelope
   JSON, e as demais rotas mantem 2 MiB. (Desvio registrado na implementacao:
   elevar o limite global afrouxaria o de todas as rotas, o que os testes de
   limite existentes detectaram.)
   Handler global de `RequestValidationError` devolvendo 422 com
   `{"detail": [{"loc", "msg", "type"}]}` (F20C-001).
3. **Dependencia**: `pypdf>=7.2,<8` no `pyproject.toml` e `pypdf==7.2.0` no
   lock (o teste do lock exige os dois). Sem extras.
4. **Frontend**:
   - `SPA_OPERATIONS` ganha `extract_resume_text`; artefatos regenerados;
     `types.ts` ganha os aliases; `ApiClient.extractResumeText(payload)` pelo
     transporte unico (idempotente por conteudo, sem `request_id`);
   - `samples.ts` e a matriz de `api.test.ts` incluem a operacao (identidade
     `content`); `contract.test.ts` cobre o validador gerado;
   - componente `ResumeUpload` no fieldset do curriculo: `<input type="file"
     accept=".pdf,.docx">`, leitura por `arrayBuffer`, base64 em blocos,
     tipo pelo arquivo; mostra o texto extraido em uma previa somente leitura
     com "Usar este texto" (substitui o campo do curriculo, apos confirmacao
     quando ele nao estiver vazio) e "Descartar"; aviso: "Confira e corrija o
     texto antes de salvar. O arquivo nao e guardado.";
   - o salvamento continua sendo o do formulario; nenhum outro campo muda.
5. **Documentacao**: ADR-0025 e indice; README (funcionalidade e limites);
   ROADMAP (10B2); registro `docs/work/2026-12-02-resume-document-upload.md`.

## Testes

- Unitarios do modulo (documentos ficticios gerados nos testes, sem binarios
  versionados): DOCX valido com paragrafos, tabela, tabulacao e quebra; PDF
  valido gerado por um construtor minimo de PDF no teste; PDF cifrado
  (`PdfWriter.encrypt`); PDF sem texto (pagina em branco); DOCM; DOCX com
  documento principal comum e `vbaProject.bin`, com relacao `vbaProject` e com
  `Default` de macro; nomes duplicados; DOC binario e conteudo arbitrario;
  tipo declarado divergente; base64 invalido; bomba de descompressao;
  tamanho declarado no ZIP menor que o real; `<!DOCTYPE` com entidade;
  normalizacao.
- Matriz de fronteiras (F20C-005), derivada das mesmas constantes, com o
  maximo aceito e o seguinte recusado: documento 2 MiB e 2 MiB + 1 (PDF e
  DOCX com preenchimento calculado); 20 e 21 paginas; 200 e 201 entradas;
  20 MiB e 20 MiB + 1 descomprimidos no total; 10 MiB e 10 MiB + 1 em
  `word/document.xml`; 100.000 e 100.001 caracteres de texto; saida do filho
  no limite e limite + 1.
- Isolamento: o filho nao recebe variaveis do pai (segredo ficticio no
  ambiente do teste ausente no filho); tempo de parede excedido encerra e
  aguarda o filho (`processing_limit`, sem processo remanescente); falha do
  filho vira `unreadable`; filho que escreve saida ilimitada e encerrado ao
  passar do limite, sem acumular a saida; em Linux (CI), filho com limites
  reduzidos que consome CPU ou memoria e encerrado (`processing_limit` ou
  `unreadable`); duas extracoes retidas e a terceira recusada imediatamente
  com `busy`.
- API (PostgreSQL): extracao autenticada devolve o texto e nao altera nenhuma
  tabela; sem autenticacao 401; OIDC exige Origin e CSRF; corpo JSON maximo
  aceito e maximo + 1 recusado com 413, por `Content-Length` e em chunks;
  recusas 422 com detalhe fixo; erros de validacao (tipo, `max_length`,
  `media_type`, campo extra, base64 invalido) com um marcador ficticio no
  conteudo nunca devolvem o marcador, nem na rota de perfil; com duas
  extracoes retidas, a terceira recebe 503 de imediato e `/api/health`
  responde.
- Imagem (F20C-006): extracao de DOCX e PDF ficticios executada dentro da
  imagem construida localmente, registrada como evidencia; a alteracao do
  passo de contrato da imagem no CI fica fora da autorizacao vigente para o
  sistema de engenharia e e proposta ao Product Owner.
- OpenAPI e frontend: testes de fidelidade existentes cobrem a nova operacao;
  matriz HTTP de `api.test.ts` com 12 operacoes; teste do base64 em blocos e da
  aplicacao do texto ao rascunho.
- E2E (roteiro local fora do repositorio, banco novo): enviar DOCX e PDF
  ficticios, usar o texto, salvar o perfil e conferir a nova `ResumeVersion`
  com o texto; enviar PDF cifrado e arquivo invalido e ver a recusa; capturas.

## Criterios de aceite

- documentos invalidos, protegidos, maliciosos ou sem texto sao recusados com
  seguranca e sem gravacao;
- nenhuma informacao profissional e inventada: somente o texto do documento,
  revisado pelo usuario, entra no campo existente;
- isolamento por `user_id`, retencao e versionamento preservados; o arquivo
  nao e persistido;
- gates Python e frontend verdes; imagem com `pypdf` do lock.

## Orcamento

Ate 4 chamadas: plano e ADR (`high`), candidato (`high`), delta (`medium`) e
uma reserva.
