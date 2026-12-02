# ADR-0026: Calibracao do matching (politica 4, `deterministic-scorer-5`)

- Status: Proposto
- Data: 2026-12-02
- Complementa: ADR-0022 e ADR-0023 (10B3)

## Contexto

A validacao funcional da 19A registrou dois desvios de calibracao: competencia
apenas estudada soma pontos de aderencia direta e aparece como ponto forte
(F19A-001), e vaga presencial com presencial desabilitado nas preferencias
recebe `recommended` (F19A-002). A reconciliacao V2 (V2-01) deixou pendentes:
projecao do scorer com o conteudo inteiro da observacao mais recente em vez de
consolidado entre publicacoes, campos estruturais sem origem canonica e
`interview_potential_heuristic` igual ao score.

## Decisao

1. **Aderencia direta por tipo de evidencia.** Somente competencias com
   validacao profissional somam pontos de aderencia direta e aparecem como
   pontos fortes. Coincidencias com competencias de projeto, formacao, estudo
   ou declaracao nao validada profissionalmente entram como competencia
   transferivel rotulada pelas origens (`technology:kotlin (study)`) e somam a
   transferibilidade pontos configuraveis por tecnologia, com teto. As
   evidencias sao agrupadas por tecnologia canonica (aliases da politica): uma
   unica evidencia profissional validada torna a tecnologia profissional, e a
   projecao do perfil preserva a evidencia profissional das experiencias mesmo
   quando a competencia tambem aparece com outro tipo. Nenhuma coincidencia e
   descartada nem promovida.
2. **Modalidade desabilitada exige revisao.** Quando a modalidade da vaga
   (hibrido ou presencial) esta desabilitada nas preferencias, a avaliacao
   registra motivo de revisao humana; a recomendacao fica limitada a
   `review_required` quando o score atinge o limiar de revisao. A vaga continua
   analisada e listada (preferencias nao eliminam). Configuravel por
   `work_modes.disabled_work_mode_requires_review`.
3. **Projecao consolidada por evidencia.** Para cada campo estruturado
   (pais, estado, cidade, regiao, modalidade, contrato, senioridade, idioma),
   a projecao considera as observacoes correntes de todas as publicacoes da
   oportunidade: um unico valor conhecido e usado mesmo que a observacao mais
   recente nao o informe; valores conhecidos divergentes deixam o campo
   desconhecido e registram o conflito, que exige revisao humana; ausencia em
   todas mantem desconhecido. Requisitos e referencias salariais sao a uniao
   sem duplicatas, na ordem da observacao mais recente para a mais antiga;
   titulo, empresa e descricao vem da observacao mais recente; a data de
   publicacao e a mais antiga conhecida.
4. **Campos sem origem canonica.** `technologies` e `primary_technology`
   permanecem vazios na projecao: o conteudo canonico nao tem esses campos e a
   evidencia de tecnologia vem do analisador estrutural unico (ADR-0022), que
   nao e duplicado. `relocation_required` passa a `True` somente quando uma
   clausula da vaga contem uma frase configuravel de realocacao obrigatoria
   (`risk_rules.mandatory_relocation_terms`) e nenhuma negacao configuravel
   (`risk_rules.relocation_negation_terms`); caso contrario permanece
   desconhecido, nunca `False`. Na duvida o resultado e desconhecido: um falso
   positivo penalizaria a vaga.
5. **Sem indicador de entrevista fabricado.** Nao ha modelo independente de
   potencial de entrevista; novas avaliacoes registram
   `interview_potential_heuristic` como desconhecido (`null`), e a coluna passa
   a aceitar nulo. Avaliacoes anteriores mantem o valor registrado. O score
   nunca e apresentado como probabilidade de entrevista. O rollback da
   migration restaura `NOT NULL` somente sem linhas nulas; com elas, falha sem
   alterar dados, sem excluir linhas nem fabricar valores.
6. **Versionamento.** As chaves novas mudam o schema das regras: a politica de
   exemplo passa a revisao 4 e o algoritmo a `deterministic-scorer-5`. A
   invalidacao existente (`SCORING_POLICY_CHANGED` e `ALGORITHM_CHANGED`,
   ADR-0012) gera avaliacoes novas; o historico e preservado.

## Alternativas consideradas

- Descartar coincidencias de estudo: perderia evidencia real e contrariaria a
  regra de competencias transferiveis.
- Rebaixar a recomendacao por peso de localidade: depende de calibracao por
  usuario e continuaria a surpreender; o motivo de revisao e explicito.
- Usar sempre a observacao mais recente: sobrescreve silenciosamente evidencia
  divergente, contrariando as regras de fontes.
- Escolher o valor mais recente em conflito: idem; o desconhecido com conflito
  sinalizado preserva a rastreabilidade.
- Extrair `technologies` na projecao: duplicaria o analisador estrutural.
- Detectar realocacao com o analisador de listas de tecnologia: classifica
  `No relocation required.` e mencoes a auxilio de mudanca como exigencia.
- Downgrade que preenche o indicador com o score: fabricaria o valor que esta
  decisao remove.
- Manter o indicador igual ao score: apresenta uma heuristica sem base como
  medida distinta.

## Consequencias

- Pontuacoes mudam para perfis com competencias nao profissionais e vagas com
  modalidade desabilitada; testes de regressao e sensibilidade registram o
  efeito.
- Vagas com publicacoes divergentes passam a pedir revisao humana.
- Uma migration torna `interview_potential_heuristic` anulavel; relatorios e
  API mostram o valor como nao estimado.
