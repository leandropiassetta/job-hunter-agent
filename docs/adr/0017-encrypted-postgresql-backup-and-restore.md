# ADR-0017: Backup PostgreSQL criptografado e restauracao isolada

- Status: Aceito
- Data: 2026-09-24

## Contexto

O banco concentra perfis, vagas privadas, matching, sessoes e trilhas de
auditoria. Copiar somente o volume local, gerar um dump sem criptografia ou
considerar a existencia de um arquivo como prova de recuperacao nao atende o
risco do produto. Ao mesmo tempo, ainda nao existe provedor de infraestrutura
escolhido para adotar snapshots, KMS ou armazenamento de objetos especificos.

O restore e uma operacao destrutiva. Uma variavel digitada incorretamente nao
pode tornar o banco ativo um alvo elegivel.

## Decisao

Usar backup logico em formato custom do `pg_dump`, criado por uma imagem
operacional separada e com a mesma major version do PostgreSQL suportado. O dump
e enviado diretamente ao `age`; somente o artefato criptografado e persistido.
A chave privada nunca e montada no processo de backup.

Cada artefato completo possui manifesto adjacente com:

- identificador e data UTC;
- nome, tamanho e SHA-256 do arquivo criptografado;
- fingerprint nao reversivel do banco de origem;
- fingerprint das contagens das tabelas canonicas;
- versao do servidor, `pg_dump`, schema e release da aplicacao;
- versao do formato e mecanismo de criptografia.

O restore usa credencial e service file diferentes, exige confirmacao explicita,
aceita somente banco cujo nome termine em `_restore_verify` e rejeita o
fingerprint da origem. O alvo deve estar vazio. O arquivo e descriptografado em
`tmpfs`, restaurado em uma unica transacao e verificado por revisao do Alembic,
tabelas obrigatorias, constraints validadas e fingerprint do inventario.

O baseline do beta privado e:

- RPO de 24 horas, com backup diario;
- RTO de 4 horas para restaurar, verificar e decidir o cutover;
- 14 backups diarios e 8 semanais, ajustaveis pelo ambiente;
- restore drill mensal e apos mudanca de schema, PostgreSQL, `age` ou processo;
- ao menos uma copia criptografada em dominio de falha diferente;
- duas identidades de recuperacao sob custodia independente quando possivel.

A politica de ciclo de vida e a copia off-site pertencem ao armazenamento do
ambiente. Ele deve remover arquivo e manifesto como um par e preservar log
auditavel de exclusao. O produto nao implementa delecao generica de caminhos.

## Consequencias

### Positivas

- dados pessoais nao ficam em claro no diretorio de backup;
- o processo diario possui apenas recipients publicos, nao a chave de restore;
- a restauracao acidental sobre o banco ativo possui varias barreiras;
- o drill executa o mesmo artefato e as mesmas ferramentas do procedimento;
- a implementacao continua portavel entre provedores.

### Negativas e limites

- perder todas as identidades `age` torna os backups irrecuperaveis;
- `pg_dump` cobre um banco, mas nao roles e tablespaces globais;
- RPO menor que 24 horas exigira snapshots ou PITR/WAL do provedor;
- agendamento, armazenamento imutavel, copia off-site e alertas continuam
  externos ao processo one-shot;
- SHA-256 detecta corrupcao, mas o manifesto nao e uma assinatura; controle de
  escrita, versionamento ou object lock do storage protegem a autenticidade;
- o restore transacional requer `tmpfs` suficiente para o dump descriptografado.

## Alternativas consideradas

### Dump custom sem criptografia em volume criptografado

Rejeitada como padrao. Um arquivo copiado para fora do volume perderia a
protecao sem deixar evidencia. Criptografia no artefato acompanha o backup.

### Embutir ferramentas PostgreSQL na imagem da API

Rejeitada porque amplia superficie, permissoes e ciclo de atualizacao do
servico que recebe trafego.

### Restaurar diretamente sobre o banco ativo

Rejeitada. Recuperacao cria um banco novo, verifica o resultado e exige decisao
humana antes de qualquer cutover.

### Depender somente do snapshot do provedor

Adiada ate existir provedor. Snapshots e PITR serao complementares ao backup
logico portavel, nao substitutos sem teste de recuperacao.
