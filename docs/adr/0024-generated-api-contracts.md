# ADR-0024: Contratos da API gerados a partir do FastAPI

- Status: Aceito
- Data: 2026-11-30
- Complementa: ADR-0021

## Contexto

O dashboard (10B) validava as respostas da API com tipos TypeScript e
validadores escritos a mao, uma segunda e uma terceira copia dos modelos
Pydantic. Sete revisoes do incremento 20B reabriram o mesmo defeito (F20B-012)
em partes diferentes dessas copias: campos obrigatorios ausentes, nulos,
estruturas aninhadas e status. A causa e estrutural: o contrato nao tem fonte
unica.

## Decisao

1. Os modelos Pydantic das rotas FastAPI sao a fonte unica dos contratos da
   API. O documento OpenAPI 3.1 gerado pelo FastAPI e exportado de forma
   deterministica e versionado.
2. As bases `DomainModel` e `ApiModel` declaram
   `json_schema_serialization_defaults_required`: no esquema de saida, todo
   campo serializado e obrigatorio e campos anulaveis continuam aceitando
   `null`. O esquema de entrada nao muda.
3. O frontend gera, no build e sem rede, os tipos TypeScript
   (`openapi-typescript`) e validadores de runtime pre-compilados (Ajv em modo
   standalone, JSON Schema 2020-12) para as operacoes usadas pela SPA, alem do
   status de sucesso de cada operacao. Tipos e validadores escritos a mao para
   respostas da API sao removidos.
4. Os artefatos gerados sao versionados. O CI rejeita divergencia em duas
   camadas: um teste Python compara o OpenAPI exportado com o versionado, e o job
   do frontend regenera tipos, validadores e bundle e exige diff vazio.
5. Nenhuma dependencia nova roda em producao: o Ajv e o `openapi-typescript`
   sao dependencias de desenvolvimento, os helpers de runtime do Ajv sao
   embutidos no codigo gerado, que nao tem `import` nem `require`, e o bundle
   continua sem `eval` ou `new Function`, compativel com a CSP atual. Continua
   nao havendo servidor Node em producao.
6. Os formatos `uuid`, `date-time` e `uri` sao registrados como conhecidos e
   validados apenas como string; qualquer outro formato falha a geracao.
   Obrigatoriedade, nulos, enums, arrays, objetos aninhados e propriedades
   adicionais sao validados.
7. A exportacao do OpenAPI nao acessa o banco: o engine de exportacao recusa
   qualquer conexao.

## Alternativas consideradas

- Validadores manuais completos: sem dependencias, mas mantem tres copias e
  repete a classe de defeito a cada mudanca de esquema.
- Redefinir a garantia para status, objeto JSON e identificador do resultado:
  menor custo, mas nao protege o dashboard contra respostas incompativeis.
- `zod` com `openapi-zod-client` ou `orval`: geram clientes e esquemas, mas
  levam uma biblioteca de validacao ao bundle e um cliente HTTP proprio, que
  substituiria o transporte unico com timeout e resultado desconhecido.
- `json-schema-to-typescript` sobre o JSON Schema dos modelos: perde o vinculo
  com rotas e status, que o OpenAPI ja descreve.
- TypeBox: exige definir os esquemas em TypeScript, invertendo a fonte unica.

`openapi-typescript` (MIT) e Ajv (MIT) sao maduros, amplamente usados, geram
codigo deterministico para versoes fixas e nao exigem runtime proprio.

## Consequencias

- Uma mudanca em um modelo de resposta exige regenerar `frontend/openapi.json`
  e os artefatos do frontend; o CI falha enquanto isso nao for feito.
- O nome de cada operacao no OpenAPI passa a ser o nome da funcao da rota,
  estavel e legivel.
- Politicas que nao sao esquema, como o timeout, os status de recusa sem
  gravacao e a identidade de repeticao, continuam definidas uma unica vez no
  transporte do frontend.
