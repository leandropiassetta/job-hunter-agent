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
  unico modulo Python; o limite de corpo HTTP global deriva deles; o SPA nao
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
  - privacidade: um unico ponto converte erros em codigos sem conteudo do
    documento; nada e logado nem persistido;
  - ownership: a rota exige o principal autenticado e CSRF em OIDC como as
    demais mutacoes; nao ha `user_id` no corpo.

## Decisoes de implementacao

1. **Modulo** `src/job_hunter/infrastructure/resume_document.py`:
   - constantes de limite (ADR-0025, decisao 6) e codigos de recusa
     (`invalid_base64`, `unsupported_type`, `type_mismatch`, `encrypted`,
     `macro_enabled`, `too_large`, `too_many_pages`, `archive_limits`,
     `forbidden_xml`, `no_text`, `text_too_long`, `processing_limit`,
     `unreadable`, `busy`);
   - `extract_resume_text(media_type, data) -> ExtractedResumeText` no pai:
     valida tamanho, adquire o semaforo (`BoundedSemaphore(2)`, espera ate o
     tempo de parede, senao `busy`), executa o filho com `subprocess.run`
     (`[sys.executable, "-I", "-c", <bootstrap>]`, `input=data`, `env={}`,
     `timeout`, `capture_output`), limita o stdout lido a 1 MiB e valida a
     resposta com um modelo Pydantic;
   - o bootstrap insere a raiz `src` derivada de `__file__` (funciona com
     instalacao editavel e com `PYTHONPATH=/app/src` na imagem, pois `-I`
     ignora `PYTHONPATH`) e chama `_child_main()`;
   - `_child_main()` aplica `RLIMIT_CPU`, `RLIMIT_FSIZE=0` e, em Linux,
     `RLIMIT_AS`, le stdin, detecta o tipo, extrai, normaliza e escreve JSON;
     qualquer excecao vira `unreadable` sem mensagem;
   - PDF (`pypdf.PdfReader`, `strict=False`): recusa `is_encrypted`, mais de 20
     paginas; texto por pagina unido por linha em branco;
   - DOCX: `zipfile` com no maximo 200 entradas; `[Content_Types].xml` deve
     declarar o documento principal do Word sem macros; leitura limitada de
     `word/document.xml` (`read(limite + 1)`) e soma descomprimida limitada;
     recusa `<!DOCTYPE`; texto por paragrafo `w:p`, com `w:t`, `w:tab` e
     `w:br`/`w:cr`, incluindo paragrafos de tabelas;
   - normalizacao da decisao 8; texto vazio vira `no_text`; acima de 100.000
     caracteres, `text_too_long` (sem truncar).
2. **API**: `ResumeTextRequest(media_type: Literal[...], content_base64: str
   com max_length derivado)` e `ResumeTextResponse(media_type, text,
   page_count: int | None)` em `schemas.py`; rota `extract_resume_text` em
   `app.py`, mapeando codigos para 413 (`too_large`), 503 (`busy`) e 422
   (demais) com detalhes fixos em portugues ASCII; o limite global passa a
   `max(perfil, vaga, requisicao de curriculo)`.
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
  (`PdfWriter.encrypt`); PDF sem texto (pagina em branco); 21 paginas; DOCM;
  DOC binario e conteudo arbitrario; tipo declarado divergente; base64
  invalido; acima de 2 MiB; bomba de descompressao; `<!DOCTYPE` com entidade;
  muitas entradas; texto acima do limite; normalizacao.
- Isolamento: o filho nao recebe variaveis do pai (segredo ficticio no
  ambiente do teste ausente no filho); tempo de parede excedido encerra o
  filho (`processing_limit`); falha do filho vira `unreadable`; stdout acima
  do limite e recusado; semaforo ocupado vira `busy`.
- API (PostgreSQL): extracao autenticada devolve o texto e nao altera nenhuma
  tabela; sem autenticacao 401; OIDC exige Origin e CSRF; 413 pelo limite de
  corpo; recusas 422 com detalhe sem conteudo do documento.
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
