# ADR-0022: Scoring v2 e preferencias por usuario

- Status: Aceito
- Data: 2026-11-27
- Complementa: ADR-0012, ADR-0021

## Contexto

A Etapa 10A do ADR-0021 corrige defeitos do scoring v1 observados com dados
reais:

1. grupos de localidade nunca casavam, porque o codigo de estado da vaga se
   perdia no catalogo;
2. aliases ambiguos de tecnologia geravam falsos positivos ("go-to-market"
   contava como Go);
3. o scorer ignorava a maior parte das preferencias do candidato, e os grupos de
   localidade e os pesos de cargo eram globais para todos os usuarios;
4. titulos em portugues, como "Desenvolvedor Java" e "Engenheira de Software",
   nao eram reconhecidos como cargo;
5. o endpoint de listagem do Greenhouse nao traz data de publicacao, entao toda
   vaga Greenhouse exigia revisao, e o texto de localidade nao era interpretado.

## Decisao

- O estado das vagas e preservado no catalogo e o texto de localidade do
  Greenhouse e interpretado de forma conservadora.
- Os grupos de localidade formam um catalogo versionado na politica e cada
  usuario escolhe os seus; UF ou pais ausentes contam como desconhecidos.
- Aliases de tecnologia ficam sem termos ambiguos; termos curtos usam
  `case_sensitive_aliases`, e `case_sensitive_exclusions` descarta expressoes
  como "go-to-market".
- Sinais de cargo ganham `case_sensitive_terms`, `excluded_terms` e `title_only`.
  Termos genericos de desenvolvedor valem somente no titulo.
- Os pontos de cargo da politica sao iguais (30); a preferencia pessoal vem dos
  `role_targets`, com bonus de cargo e de tecnologia alvo e ajuste de
  senioridade fora do aceito (`[scoring.preferences]`). Todos sao nao
  eliminatorios.
- A modalidade desabilitada pelo usuario recebe nota de localidade configuravel
  (`disabled_work_mode_location_score`).
- A data de publicacao desconhecida recebe nota neutra e revisao opcional
  (`[freshness_unknown]`); exigencias de ingles sao detectadas por
  `mandatory_english_terms`.
- A politica `default-job-prioritization` passa para a revisao 2 e o algoritmo
  para `deterministic-scorer-2`.
- Desvios aceitos em relacao ao plano mestre: `default_country_code` por fonte
  adiado (sem proveniencia por campo, uma vaga remota em cidade de regiao
  brasileira conta como remoto Brasil); pontos globais de cargo igualados em 30,
  com preferencia pessoal pelos alvos de cargo; termos genericos de
  desenvolvedor somente no titulo.

## Consequencias

- Cada vaga recebe uma observacao nova uma unica vez (schema do catalogo 2 e
  Greenhouse 3).
- Todos os matches sao reavaliados pela invalidacao existente (ADR-0012),
  preservando o historico; nao ha migration.
- Toda mudanca no schema das regras ou na saida de `BusinessRules.model_dump`
  exige nova revisao da politica.
- Limites de precisao: "go" em minuscula nao e detectado e "Go beyond" ainda e.
- A lista de cidades cobre regioes selecionadas e cresce por configuracao.

## Alternativas consideradas

- Aplicar `title_only` a todos os sinais: rejeitada, porque perde vagas cujo
  titulo e curto e cujo texto descreve a funcao.
- Inferir o pais pelo pais padrao da fonte: adiada, porque falta proveniencia por
  campo.
- Manter grupos e pesos de cargo globais: rejeitada, porque sao preferencias de
  um so usuario.

## Revisao 3 da politica

- `deterministic-scorer-3` usa objetivos de cargo somente como preferencias.
- Requisitos explicitos de tecnologia sem evidencia profissional aparecem como
  lacunas proprias. Negacoes e opcionais em formatos reconhecidos nao contam
  como requisitos. A analise continua limitada a sinais deterministicos.
- A prioridade do usuario ajusta o bonus de cargo e tecnologia. Desacordos em
  tipos de contrato comparaveis ou salario anunciado comparavel ajustam a
  prioridade sem excluir a vaga.
- O Greenhouse passa para `greenhouse-job-board-4` e reconhece pais em rotulos
  explicitos de remoto Brasil. O scorer reconhece rotulos regionais configurados
  e aplica as preferencias de remoto e revisao de localidade por usuario.
- A revisao 2 permanece no historico. A configuracao local deve adotar uma
  revisao inedita ao incorporar as regras novas.

## Algoritmo 4 (escopo de requisitos)

Corrige SCORE-001 e SCORE-002 da revisao retrospectiva
([registro](../work/2026-11-30-scoring-retrospective-review.md)), conforme o
[plano](../superpowers/plans/2026-11-30-scoring-requirement-scope.md).

- Um classificador unico interpreta tecnologias, fundamentos e exigencia de
  ingles. Cada ocorrencia e excluida (proibicao explicita), sem
  obrigatoriedade, ambigua, opcional, mencionada ou obrigatoria; somente as
  tres ultimas sao evidencia, e somente mencao e obrigatoriedade indicam a
  stack. Um qualificador positivo separado da lista (`Python, required`) torna
  a ocorrencia ambigua, que nunca e evidencia nem e promovida.
- Qualificadores alcancam a lista coordenada que abrem ou fecham, nunca outra
  oracao; o qualificador junto ao termo prevalece sobre o herdado. Em
  requisitos estruturados, um item de cabecalho define o padrao dos itens
  seguintes, e cabecalhos neutros conhecidos restauram o padrao obrigatorio.
- Cada oracao e lida uma unica vez em uma estrutura de segmentos,
  separadores e qualificadores, a unica interpretacao da lista; o alcance e
  ilimitado e o custo e linear, sem janela nem limite de itens.
- O vocabulario de qualificadores e parte do algoritmo, nao regra configuravel:
  o algoritmo passa a `deterministic-scorer-4` e a politica permanece na
  revisao 3. A invalidacao por `ALGORITHM_CHANGED` (ADR-0012) reavalia os
  matches em avaliacoes novas, preservando o historico.
- Penalizar quem possui uma tecnologia proibida exigiria regra de politica nova
  e nao faz parte desta decisao.
