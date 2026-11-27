# ADR-0005: Modelos canonicos e projecoes reconstruiveis

- Status: Aceito
- Data: 2026-07-26

## Contexto

O nucleo deterministico inicial criou modelos orientados ao pipeline ficticio de
scoring. A evolucao para Profile versionado, catalogo compartilhado e matching
auditavel introduziu entidades com identidade, ownership e historico proprios.

Persistir os dois conjuntos criaria fontes de verdade concorrentes, conversoes em
duas direcoes e recomendacoes que nao apontam inequivocamente para os dados que
as produziram.

## Decisao

Somente modelos canonicos possuem identidade persistente e ciclo de vida proprio:

- `User`, `ResumeVersion` e `PreferenceVersion` representam Profile;
- `SourcePostingObservation` representa uma observacao imutavel de uma fonte;
- `SourcePosting` representa a identidade e o estado atual de uma publicacao;
- `Opportunity` agrupa publicacoes sem apagar seus canais de origem;
- `ScoringPolicyVersion` preserva uma versao completa das regras aplicadas;
- `MatchEvaluation` registra uma avaliacao auditavel por usuario.

O termo `SourceObservation` usado no ADR-0003 corresponde, a partir desta
decisao, ao nome canonico `SourcePostingObservation`.

Os modelos orientados ao algoritmo sao projecoes reconstruiveis:

```text
ResumeVersion + PreferenceVersion
    -> CandidateProfileVersion

SourcePostingObservation + SourcePosting + Opportunity
    -> JobPosting

algoritmo deterministico
    -> ScoreEvaluation

ScoreEvaluation + referencias canonicas
    -> MatchEvaluation
```

Uma projecao:

- nao possui ciclo de vida independente;
- nao e persistida como segunda fonte de verdade;
- pode ser descartada e reconstruida a partir das entradas canonicas;
- depende dos modelos canonicos, enquanto o dominio canonico nao importa modelos
  do scorer;
- deve ter testes que comprovem a correspondencia com suas entradas e versoes.

Snapshots canonicos evolutiveis podem usar JSONB versionado. Identidade,
ownership, ordenacao, unicidade, proveniencia e referencias usadas para auditoria
permanecem em colunas e restricoes explicitas.

Importacoes manuais permanecem privadas por padrao. Uma entrada somente pode
integrar o catalogo compartilhado depois que sua natureza publica e a politica
de uso forem verificadas. A modelagem de visibilidade sera fechada antes das
migrations do catalogo.

## Consequencias

- a Etapa 3 persiste somente Profile;
- `CandidateProfileVersion`, `JobPosting` e `ScoreEvaluation` nao originam tabelas;
- o catalogo sera persistido somente depois de definir ownership e visibilidade;
- `Opportunity` existira desde o primeiro catalogo, inicialmente com uma
  publicacao por oportunidade;
- matching persistente referenciara as versoes exatas de curriculo, preferencias,
  regras e todas as observacoes da vaga usadas na avaliacao;
- mudancas em projecoes nao exigem migrations quando as fontes canonicas
  permanecerem compativeis.

## Alternativas consideradas

### Persistir todos os modelos atuais

Rejeitada porque criaria dominios paralelos e historicos impossiveis de
reconciliar com seguranca.

### Substituir imediatamente o scorer pelos modelos canonicos

Rejeitada porque a projecao e uma fronteira util e permite evoluir o algoritmo
sem acoplar entidades persistentes a detalhes de scoring.

### Declarar apenas observacoes como canonicas

Rejeitada porque observacao, publicacao e oportunidade possuem responsabilidades
distintas de evidencia, identidade da fonte e agrupamento multi-fonte.
