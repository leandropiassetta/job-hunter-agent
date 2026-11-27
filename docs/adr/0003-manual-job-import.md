# ADR-0003: Importacao manual como entrada permanente

- Status: Aceito
- Data: 2026-07-25

## Contexto

Nenhum conjunto de conectores cobrira todas as plataformas, paginas de carreira
e vagas compartilhadas diretamente. Importar uma URL manualmente tambem permite
ao usuario analisar uma oportunidade antes que uma fonte possua integracao.

Tratar essa entrada como atalho fora do pipeline perderia proveniencia,
deduplicacao, politicas de acesso e auditoria.

## Decisao

A importacao manual sera uma funcionalidade permanente do produto:

> Cole uma vaga encontrada fora da plataforma e receba uma analise.

Ela sera um adaptador de entrada do pipeline canonico. Uma URL submetida passara
por validacao de seguranca e politica de acesso antes de qualquer leitura. O
resultado permitido produz `SourcePosting` e `SourceObservation` com metodo de
obtencao, instante, usuario solicitante e evidencias preservados.

Quando a pagina nao puder ser lida de forma permitida, o usuario podera informar
o conteudo da vaga. O sistema registrara que o conteudo foi fornecido
manualmente, sem atribui-lo ao site como coleta confirmada.

Uma entrada somente podera integrar o catalogo compartilhado quando a informacao
for publica e sua politica permitir esse uso. URLs autenticadas, personalizadas
ou privadas permanecerao no escopo do usuario.

## Requisitos de seguranca

- rejeitar esquemas diferentes de HTTP e HTTPS;
- bloquear enderecos locais, privados e destinos internos;
- validar cada redirecionamento;
- remover credenciais e parametros de rastreamento da URL persistida;
- nunca reutilizar cookies ou sessoes pessoais sem fluxo futuro aprovado;
- limitar tamanho, tempo, redirecionamentos e tipo de conteudo;
- preservar a URL original somente quando a politica de privacidade permitir.

## Consequencias

- o produto amplia cobertura sem exigir um conector por site;
- a importacao manual usa o mesmo matching e a mesma auditoria das demais fontes;
- deduplicacao pode relacionar a entrada a uma oportunidade existente sem apagar
  o canal manual;
- falha de leitura nao impede a analise de conteudo fornecido conscientemente
  pelo usuario.

## Alternativas consideradas

### Importacao apenas como ferramenta de desenvolvimento

Rejeitada porque elimina uma capacidade util ao usuario final.

### Analisar a URL fora do catalogo

Rejeitada porque criaria um fluxo paralelo sem proveniencia e historico.
