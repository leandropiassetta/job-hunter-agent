# ADR-0007: Matching reproduzivel, isolado e multi-evidencia

- Status: Aceito
- Data: 2026-07-27

## Contexto

O primeiro modelo exploratorio de matching relacionava um usuario apenas a uma
oportunidade compartilhada, mantinha uma lista crescente de avaliacoes dentro de
`UserJobMatch` e identificava as entradas por numeros genericos de projecao.

Esse desenho nao atende ao primeiro fluxo real, que avalia oportunidades privadas
importadas pelo proprio usuario. Tambem nao preserva diretamente as versoes
canonicas de curriculo e preferencias, nem permite que uma oportunidade futura
seja analisada a partir de mais de uma publicacao.

Uma revisao da mesma avaliacao ainda precisa distinguir dois eventos:

- retry da mesma requisicao, que deve ser idempotente;
- nova avaliacao deliberada, que deve criar um registro append-only.

Por fim, identificador e hash de uma politica nao bastam para reconstruir seu
conteudo depois que o arquivo de configuracao mudar.

## Decisao

### Acesso a oportunidade

`UserJobMatch` e `MatchEvaluation` registram o `CatalogScope` da oportunidade.

- uma oportunidade `PRIVATE` somente pode ser avaliada pelo proprio owner;
- uma oportunidade `SHARED` pode ser avaliada por usuarios autorizados pelo caso
  de uso;
- a persistencia da Etapa 5B devera usar referencia composta para proteger o
  escopo, alem das validacoes do dominio e da aplicacao.

### Entradas exatas

`MatchEvaluationInput` referencia:

- usuario, oportunidade e seu escopo;
- `ResumeVersion`;
- `PreferenceVersion`;
- `ScoringPolicyVersion`;
- versao do algoritmo;
- instante de referencia usado por regras temporais;
- uma ou mais `MatchEvaluationEvidence`;
- hash canonico dessas entradas.

Cada evidencia identifica a `SourcePostingObservation`, sua `SourcePosting` e o
hash do payload observado. O modelo aceita inicialmente uma evidencia, mas a
cardinalidade ja suporta uma futura `Opportunity` multi-fonte sem alterar o
contrato persistente.

Somente uma observacao por publicacao pode participar da mesma avaliacao. A ordem
das evidencias nao altera o hash da entrada.

### Politica de scoring

`ScoringPolicyVersion` e um snapshot canonico e imutavel das regras validadas.
Ele preserva:

- identificador e revisao da politica;
- versao do schema;
- data de vigencia;
- JSON canonico completo;
- SHA-256 do JSON;
- data de criacao.

Sua identidade e deterministica para o mesmo conteudo. A persistencia futura
devera proteger `(policy_id, revision)` contra dois hashes diferentes. Cada
`MatchEvaluation` referencia a versao canonica, em vez de duplicar o snapshot.

### Resultado e historico

`ScoreEvaluation` continua sendo a saida reconstruivel do algoritmo.
Uma funcao pura da camada de aplicacao converte esse resultado e suas referencias
canonicas em `MatchEvaluation`.

`MatchEvaluation` preserva componentes, motivos, evidencias dos motivos, pontos
fortes, competencias transferiveis, lacunas, riscos, revisao humana e o indicador
heuristico de entrevista.

`evaluation_request_id` identifica a requisicao logica dentro do escopo do
usuario:

- repetir a mesma requisicao retorna a mesma avaliacao;
- uma nova requisicao cria uma nova avaliacao, mesmo quando as entradas forem
  equivalentes;
- avaliacoes anteriores nunca sao sobrescritas.

`UserJobMatch` guarda somente `current_evaluation_id`. O historico e reconstruido
pelas avaliacoes ligadas ao `match_id`; uma lista duplicada nao sera persistida.

### Escopo do incremento

A Etapa 5A define dominio, mapeamentos puros, invariantes e testes. Ela nao cria
tabelas de matching, API, scheduler, IA, estado pessoal ou candidatura.

`UserOpportunityState` e registro manual de `Application` serao introduzidos
quando o fluxo de organizacao do usuario for implementado. O modelo detalhado
experimental de candidatura nao define o contrato persistente.

## Consequencias

- oportunidades privadas podem atravessar o matching sem enfraquecer isolamento;
- uma futura consolidacao multi-fonte nao exige trocar uma FK singular por um
  novo contrato;
- uma avaliacao pode ser reproduzida a partir de referencias, regras e instante
  exatos;
- retries nao poluem o historico, enquanto reavaliacoes deliberadas permanecem
  auditaveis;
- regras ficam armazenadas uma vez por versao, e nao uma vez por avaliacao;
- tabelas, Unit of Work, repositorios PostgreSQL e o caso de uso transacional
  foram definidos posteriormente pelo ADR-0008.

## Alternativas consideradas

### Referenciar somente a observacao atual

Rejeitada porque a oportunidade podera representar varias publicacoes e porque o
ponteiro atual pode mudar depois da avaliacao.

### Persistir somente identificador e hash da politica

Rejeitada porque o hash comprova igualdade, mas nao permite reconstruir o
conteudo usado.

### Guardar todos os IDs de avaliacao em UserJobMatch

Rejeitada porque duplicaria a relacao persistente e faria cada nova avaliacao
reescrever uma colecao crescente.

### Criar Application junto com o matching

Rejeitada nesta etapa porque candidatura nao participa do calculo nem da
auditoria do score e ampliaria o incremento sem fechar o fluxo principal.
