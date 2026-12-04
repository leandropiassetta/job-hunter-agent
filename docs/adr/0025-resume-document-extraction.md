# ADR-0025: Extracao local do texto de curriculos PDF e DOCX

- Status: Aceito
- Data: 2026-12-02
- Complementa: ADR-0021 e ADR-0023 (D6)

## Contexto

O perfil da 10B recebe o texto do curriculo colado em um campo do formulario
(`ResumeContent.normalized_text`), sem IA. A 10B2 (ADR-0023, D6) acrescenta o
envio de um arquivo PDF ou DOCX, com extracao local e confirmacao e correcao
pelo usuario antes de criar uma `ResumeVersion`, e exige esta ADR antes da
implementacao: biblioteca e licenca, limites de tamanho, tipo e recursos,
privacidade e retencao.

Documentos enviados por usuarios sao entrada nao confiavel. Analisadores de PDF
e de XML ja tiveram defeitos de laco infinito, consumo de memoria e expansao de
entidades; arquivos ZIP podem esconder bombas de descompressao; DOCX pode ser
um container com macros; PDF pode estar cifrado ou ser somente imagem.

## Decisao

1. **Fluxo sem estado novo.** `POST /api/v1/profile/resume-text` recebe o
   documento e devolve somente o texto extraido; nada e persistido nem
   registrado em log. O SPA coloca o texto no campo existente do curriculo,
   onde o usuario o confere e corrige, e somente o salvamento do formulario
   (`PUT /api/v1/profile`, inalterado) cria a `ResumeVersion`. Nenhum campo
   estruturado (experiencias, formacao, competencias, datas, niveis) e
   inferido do arquivo.
2. **Contrato.** Requisicao JSON `{media_type, content_base64}` validada pelo
   Pydantic e gerada no OpenAPI como as demais (ADR-0024), pelo transporte
   unico do SPA, sem multipart nem dependencia nova de upload. `media_type`
   aceita somente `application/pdf` e
   `application/vnd.openxmlformats-officedocument.wordprocessingml.document`;
   o base64 e decodificado em modo estrito. Resposta
   `{media_type, text, page_count}` (`page_count` somente para PDF).
3. **Tipo pelo conteudo.** O formato e determinado pelos bytes (`%PDF-` ou ZIP
   com `[Content_Types].xml` declarando exatamente um documento principal do
   Word, sem macros, em `/word/document.xml`) e precisa coincidir com o
   `media_type` declarado. O pacote DOCX inteiro e examinado: qualquer parte
   VBA (`vbaProject.bin`, `vbaData.xml`), content type ou relacao de macro,
   mesmo com o documento principal comum, e nomes de entrada duplicados
   (inclusive por maiusculas) levam a recusa. DOC binario, PDF cifrado e
   qualquer outro conteudo sao recusados.
4. **Bibliotecas.** PDF: `pypdf` (BSD-3-Clause, Python puro, sem dependencias
   em Python 3.12), versao exata no lock, sem extras. DOCX: biblioteca padrao
   (`zipfile` e `xml.etree.ElementTree`), lendo somente `word/document.xml`.
   Toda parte XML lida e decodificada como UTF-8 estrito; outra codificacao ou
   caractere NUL e recusado, qualquer `<!DOCTYPE` no texto decodificado e
   recusado, e o parser recebe esse mesmo texto, de modo que verificacao e
   parse veem os mesmos caracteres.
5. **Isolamento.** A extracao roda em um processo filho dedicado,
   `python -I -c <bootstrap> <raiz src>`, com ambiente vazio, entrada por stdin
   e saida JSON por stdout. Como `-I` ignora `PYTHONPATH` e a imagem nao instala
   o pacote (somente `PYTHONPATH=/app/src`), o pai deriva a raiz `src` absoluta
   do `__file__` resolvido do proprio modulo e a passa como argumento; o
   bootstrap a insere em `sys.path`, sem depender de ambiente nem de diretorio
   corrente. O filho aplica a si mesmo limites de CPU, de escrita em arquivo e,
   em Linux, de memoria antes de ler a entrada. O pai le o stdout com limite
   real (no maximo limite + 1 bytes, com prazo), descarta o stderr, impoe tempo
   de parede sobre escrita e leitura e, ao exceder qualquer limite, encerra e
   aguarda o filho. O semaforo de simultaneidade e adquirido sem espera: sem
   vaga, a recusa e imediata. Defeitos de analisador ficam restritos ao filho e
   se tornam recusa.
6. **Limites** (constantes versionadas): documento ate 2 MiB decodificado; PDF
   ate 20 paginas; DOCX ate 200 entradas, 20 MiB descomprimidos no total e 10
   MiB em `word/document.xml`, com leitura limitada que nao confia no tamanho
   declarado; texto final ate 100.000 caracteres; 10 s de parede, 10 s de CPU
   e 512 MiB de memoria; 2 extracoes simultaneas; saida do filho ate 4 bytes
   por caractere do texto maximo mais 1 KiB. A rota de extracao tem limite de
   corpo HTTP proprio, derivado do base64 do documento maximo mais o envelope
   JSON; as demais rotas mantem o limite atual. Cada limite aceita o valor
   maximo e recusa o seguinte.
7. **Recusas.** Documento invalido, protegido, com macros, acima dos limites,
   que excede tempo ou memoria, ou sem texto extraivel (por exemplo,
   digitalizado) e recusado com 413 ou 422, sem gravacao; ocupacao do limite de
   simultaneidade responde 503. O detalhe da resposta nunca contem conteudo do
   documento: alem dos detalhes fixos da rota, os erros de validacao de
   requisicao de toda a API (`RequestValidationError`) passam a devolver
   somente `loc`, `msg` e `type`, sem `input` nem `ctx`, campos opcionais no
   contrato, eliminando o eco de conteudo enviado em qualquer rota.
8. **Texto.** Normalizacao minima e deterministica: quebras de linha
   unificadas, caracteres de controle removidos exceto quebra de linha e
   tabulacao, espacos finais e mais de duas linhas em branco seguidas
   colapsados. O texto nao e resumido, reescrito nem completado.
9. **Privacidade e retencao.** Os bytes do documento existem somente em
   memoria durante a requisicao e no processo filho; nao ha arquivo temporario,
   cache, log de conteudo ou nome de arquivo. O texto confirmado segue a
   retencao e o versionamento ja existentes do Profile. Nenhum dado e enviado a
   servico externo.

## Alternativas consideradas

- `pdfminer.six` (MIT): extracao com layout melhor, porem maior e mais lento;
  `pypdf` atende curriculos de texto e tem superficie menor.
- PyMuPDF: AGPL, incompativel com o produto; rejeitado.
- `python-docx` (MIT): depende de `lxml` (extensao C); o DOCX precisa apenas do
  texto de `word/document.xml`, lido com a biblioteca padrao.
- Multipart (`python-multipart`): dependencia e caminho de transporte novos;
  o JSON com base64 reutiliza o contrato gerado e o transporte unico, ao custo
  de 33% no tamanho do corpo.
- Extrair no navegador (pdf.js): bundle muito maior e worker incompativel com
  a CSP atual sem ajustes.
- Extrair no processo da API: um defeito do analisador derrubaria ou travaria
  o processo que atende todos os usuarios.
- Persistir o arquivo original: sem uso atual e aumenta o risco de privacidade.
- OCR para documentos digitalizados: fora do escopo; o usuario cola o texto.

## Consequencias

- O usuario envia PDF ou DOCX e revisa o texto antes de salvar; a qualidade da
  extracao depende do documento e a revisao humana continua obrigatoria.
- `pypdf` entra no lock de producao; atualizacoes seguem o lock (ADR-0024,
  decisao 8).
- Cada extracao inicia um processo Python (centenas de milissegundos), aceito
  para uma acao rara por usuario.
- Cotas por usuario e limites de taxa ficam para a 10F.
