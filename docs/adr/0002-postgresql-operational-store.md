# ADR-0002: PostgreSQL como estado operacional persistente

- Status: Aceito
- Data: 2026-07-25

## Contexto

O produto exige historico, isolamento multiusuario, idempotencia, auditoria,
reprocessamento e retencao. Mapas em memoria validam contratos, mas nao oferecem
durabilidade, transacoes entre processos ou controle concorrente.

Usar SQLite no fluxo operacional criaria diferencas de concorrencia, tipos,
restricoes e migrations em relacao ao banco de producao.

## Decisao

PostgreSQL sera usado desde o primeiro fluxo persistente, inclusive no
desenvolvimento local por Docker Compose. SQLAlchemy 2 implementara os
adaptadores e Alembic versionara o schema.

Casos de uso de escrita coordenarao transacoes por uma Unit of Work. Repositorios
persistirao agregados e protegerao unicidade, referencias e isolamento, sem
executar scoring ou outras regras de negocio.

Consultas do dashboard poderao usar query services e projecoes de leitura
tipadas. Elas nao precisam reconstruir agregados quando nao houver mudanca de
estado.

Adaptadores em memoria permanecerao para testes unitarios e desenvolvimento
isolado. Testes de integracao da persistencia usarao PostgreSQL.

Para Profile, uma escrita de nova versao usa uma unica transacao:

```text
SELECT FOR UPDATE no usuario
    -> calcula proximo version_number
    -> insere snapshot imutavel
    -> atualiza ponteiro ativo
    -> commit
```

`UNIQUE(user_id, version_number)` e a defesa final contra conflito. A `revision`
permanece como versao do estado, sem participar do mecanismo normal de escrita.
Retry nao e implicito e somente podera ser aplicado a falhas transitorias
classificadas.

Migrations usam roll-forward como estrategia operacional principal. Downgrade e
implementado quando for tecnicamente seguro e util, sem prometer reversao de
transformacoes destrutivas.

## Consequencias

- o ambiente local precisara de PostgreSQL;
- migrations passam a fazer parte de toda alteracao persistente;
- escritas relacionadas poderao ser atomicas;
- o modelo de leitura pode evoluir sem transformar repositorios em interfaces
  genericas de consulta;
- cache continua restrito a dados recriaveis e nunca substitui o banco.

## Alternativas consideradas

### SQLite ate a estabilizacao do produto

Rejeitada para o fluxo operacional por introduzir diferencas que apareceriam
somente na migracao para producao.

### Persistir diretamente nos casos de uso

Rejeitada porque acoplaria aplicacao ao ORM e dificultaria testes.

### Banco separado por modulo desde o inicio

Rejeitada porque exigiria transacoes distribuidas antes de existir essa
necessidade.
