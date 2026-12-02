# Contratos da API gerados (20B, F20B-012) - Plano

Resolve a classe de defeitos de F20B-012 pela arquitetura
([ADR-0024](../../adr/0024-generated-api-contracts.md)), aprovada pelo Product
Owner (alternativa A da analise do registro 20B). Introduz dependencias e uma
ADR, logo passa pelo Codex antes da implementacao (secao 5).

## Contratos, regras duplicadas e responsabilidades transversais

- Contrato compartilhado: estrutura das requisicoes e respostas das 11
  operacoes da SPA (`authentication_configuration`, `session`, `get_profile`,
  `save_profile`, `import_pasted_opportunity`, `list_opportunities`,
  `get_opportunity`, `evaluate_opportunity`, `set_decision`,
  `record_manual_application`, `logout`). Fonte unica: modelos Pydantic.
- Regras duplicadas hoje: `frontend/src/types.ts` e `frontend/src/contracts.ts`
  copiam a mao os modelos Pydantic; o status de sucesso de cada operacao copia o
  decorator da rota. Ambos passam a ser gerados.
- Responsabilidades transversais que nao sao esquema e ficam definidas uma vez
  no transporte do frontend: timeout, recusas sem gravacao (`REFUSAL_STATUSES`,
  evidencia no registro), resultado desconhecido e identidade de repeticao.

## Decisoes

1. **Esquema de saida completo**: `json_schema_serialization_defaults_required`
   em `DomainModel` e `ApiModel`; nenhuma rota usa `response_model_exclude_*`,
   entao todo campo e serializado. Prototipo: o esquema `-Output` exige todos os
   campos e o `-Input` permanece igual.
2. **OpenAPI estavel**: `generate_unique_id_function` usa o nome da funcao da
   rota; `/api/v1/auth/config` passa a retornar o modelo fechado
   `AuthenticationConfigurationResponse(ApiModel)` com `mode:
   AuthenticationMode` e entra no esquema; as rotas de redirect OIDC e a pagina
   continuam fora. O tipo `AuthMode` do frontend vem desse esquema.
3. **Exportacao**: comando `job-hunter export-openapi --output PATH`, que cria
   o app com configuracao ficticia de exportacao e um engine cujo conector falha
   em qualquer tentativa de conexao (conexao proibida por construcao), e grava
   JSON com chaves ordenadas, indentacao 2, ASCII e newline final em
   `frontend/openapi.json`.
4. **Geracao** (`npm run generate`, `frontend/scripts/generate-contracts.mjs`,
   versoes exatas `openapi-typescript` 7.13.0 e `ajv` 8.20.0 em
   devDependencies):
   - `src/generated/api-types.ts`: tipos de `openapi-typescript`;
   - `src/generated/validators.js` e `validators.d.ts`: Ajv 2020 standalone ESM,
     modo estrito, um validador por resposta JSON de sucesso das operacoes da
     SPA; os helpers de runtime do Ajv (lista fechada: `ucs2length`, `equal`)
     sao embutidos pelo codigo-fonte; a geracao falha se restar qualquer
     `import` ou `require`, se um helper fora da lista for exigido, se uma
     operacao da SPA nao existir ou nao tiver exatamente um status de sucesso;
     os formatos `uuid`, `date-time` e `uri` sao registrados como conhecidos e
     ignorados, e o modo estrito rejeita qualquer outro formato;
   - `src/generated/operations.ts`: metodo, caminho, status de sucesso e
     validador (ou corpo ausente, no 204) de cada operacao da SPA.
   A lista de operacoes usadas pela SPA e declarada uma vez no gerador.
5. **Cliente**: `exchange()` usa o contrato gerado da operacao; `contracts.ts`
   e os tipos de resposta manuais sao removidos; `types.ts` passa a reexportar
   aliases dos tipos gerados. Timeout, `redirect: "error"`, resultado
   desconhecido e `request_id` estavel permanecem como estao.
6. **CI**: o `pytest` inclui o teste de OpenAPI atualizado; o job `frontend`
   executa `npm run generate` antes de `typecheck`, testes e build, exige diff
   vazio em `frontend/src/generated` e no bundle e executa `npm run
   check:generated`, que importa os validadores copiados para um diretorio sem
   `node_modules` e rejeita `eval` e `new Function` no bundle.

## Validacao

1. Python, independente do gerador: o OpenAPI versionado e igual ao exportado;
   a exportacao roda em subprocesso sem variavel de banco, com conexao proibida,
   e produz bytes identicos em duas execucoes; para toda rota com modelo de
   resposta, o esquema de saida exige todos os campos de cada modelo Pydantic
   alcancavel (caminhado pelos `model_fields`), proibe propriedades adicionais e
   os enums tem exatamente os membros dos `Enum` Python; `auth/config` exige
   `mode` com os modos de `AuthenticationMode`.
2. Frontend, mutacoes geradas a partir de amostras validas por operacao: a
   amostra passa; remover cada campo em qualquer profundidade, trocar o tipo de
   cada valor, usar enum invalido, trocar array por objeto, corromper itens
   aninhados e acrescentar propriedade desconhecida falham; campos anulaveis
   aceitam `null`.
3. A matriz existente (11 operacoes x 25 classes de resposta e matriz de
   repeticao) passa a usar os contratos gerados e continua verde.
4. E2E com o backend real: todas as respostas reais passam pelos validadores
   gerados (o fluxo falharia caso contrario), mais os cenarios de falha atuais.
5. Divergencia: alterar um modelo de resposta em uma copia descartavel faz o
   teste Python e o diff do gerador falharem; resultado registrado.
6. Validadores autocontidos: importados de um diretorio sem `node_modules`;
   gerador falha diante de formato desconhecido. Bundle sem `eval` ou
   `new Function`; CSP inalterada; gates Python completos.

## Criterios de aceite

1. Nenhum tipo ou validador de resposta escrito a mao no frontend.
2. Geracao deterministica: duas execucoes produzem bytes identicos.
3. CI rejeita OpenAPI, artefatos gerados ou bundle desatualizados.
4. Exportacao sem acesso ao banco comprovada pelo teste 1.
5. Testes 1 a 6 acima verdes; registro afirma somente o que eles comprovam.
