# Backup e restauracao

Este runbook implementa a Etapa 9C2. Os comandos usam dados sensiveis e devem
ser executados por um operador autorizado, fora do checkout e com logs de
acesso restritos.

## Politica inicial

| Objetivo | Baseline do beta privado |
| --- | --- |
| RPO | ate 24 horas |
| RTO | ate 4 horas |
| Frequencia | um backup diario |
| Retencao | 14 diarios e 8 semanais |
| Drill | mensal e apos mudanca operacional relevante |
| Copias | ao menos uma em outro dominio de falha |

O agendador e o armazenamento devem alertar quando o ultimo backup ou drill
bem-sucedido ultrapassar esses limites. Reduzir o RPO exigira snapshot ou PITR
do provedor alem deste dump logico.

## Imagem operacional

Construa e publique `Dockerfile.postgres-ops` por commit. O deploy deve usar o
digest publicado em `JOB_HUNTER_POSTGRES_OPS_IMAGE`:

```bash
docker build \
  --file Dockerfile.postgres-ops \
  --build-arg VCS_REF="$(git rev-parse HEAD)" \
  --build-arg BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --tag registry.example/job-hunter-postgres-ops:"$(git rev-parse HEAD)" \
  .
```

A imagem usa PostgreSQL 17.11 e deve ser atualizada junto da major version do
servidor. `pg_dump` recusa servidores de major version superior para evitar um
dump invalido.

## Chaves de backup

Gere a identidade `age` em ambiente controlado. A identidade e segredo de
recuperacao; o recipient e publico:

```bash
docker run --rm --entrypoint age-keygen \
  "$JOB_HUNTER_POSTGRES_OPS_IMAGE" > /private/offline/age-identity.txt
docker run --rm --entrypoint age-keygen \
  --mount type=bind,source=/private/offline/age-identity.txt,target=/identity.txt,readonly \
  "$JOB_HUNTER_POSTGRES_OPS_IMAGE" -y /identity.txt \
  > /private/job-hunter/age-recipients.txt
chmod 600 /private/offline/age-identity.txt
```

O arquivo de recipients pode conter mais de um destinatario. Recomenda-se uma
identidade operacional e outra de recuperacao, custodiadas separadamente. A
identidade privada nao deve existir no host que agenda backups.

Nao altere a permissao da identidade offline para atender ao container. Para um
restore, entregue uma copia operacional temporaria por secret manager ou em
diretorio inacessivel a outros usuarios, com owner UID `70` e modo `0400`.
Remova essa copia depois do procedimento. Secrets baseados em arquivo no Docker
Compose preservam semantica de bind mount e precisam ser legiveis pelo UID
nao-root da imagem.

## Conexao PostgreSQL

Use `deploy/postgresql-service.example.conf` como estrutura. Mantenha dois
arquivos reais fora do Git:

- origem: usuario somente com acesso suficiente para `pg_dump`;
- restore: usuario proprietario apenas do banco isolado de verificacao.

O arquivo pode conter senha. A copia montada deve pertencer ao UID `70`, usar
modo `0400` e ficar em diretorio restrito; a origem mantida pelo operador pode
continuar `0600`. TLS com verificacao do servidor e obrigatorio fora de rede
privada controlada.

## Executar backup

O diretorio deve existir, ser gravavel pelo UID `70` do container e residir em
armazenamento protegido. Configure as variaveis da secao de backup de
`.env.example` em arquivo privado e execute:

```bash
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.backup.yaml run --rm backup
```

O resultado e um par:

- `job-hunter_<data>_<id>.dump.age`;
- `job-hunter_<data>_<id>.dump.age.manifest`.

O manifesto aparece por ultimo. Artefato sem manifesto e incompleto. O processo
registra um evento JSON com identificador, hash, tamanho, schema e data, sem URL
de banco, senha ou payload.

Copie o par para armazenamento em outro dominio de falha, com acesso de escrita
restrito e versionamento ou object lock. O SHA-256 detecta corrupcao, mas o
manifesto adjacente nao e uma assinatura contra um agente capaz de substituir o
par. A politica externa de retencao deve remover os dois arquivos juntos e
registrar identificador, hash, data e motivo da exclusao, sem preservar o dump
eliminado.

## Exercitar restauracao

Crie previamente um banco vazio e descartavel cujo nome termine em
`_restore_verify`. Nunca reutilize o banco ativo ou um alvo de drill anterior.
Configure a identidade `age`, o service file exclusivo do alvo e o basename do
artefato:

```bash
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.restore-verify.yaml run --rm restore-verify
```

O processo:

1. verifica manifesto, tamanho e SHA-256 do arquivo criptografado;
2. rejeita nome inseguro, banco nao vazio ou fingerprint igual ao da origem;
3. descriptografa apenas em `tmpfs`;
4. executa restore limpo em transacao unica;
5. valida revisao do Alembic, tabelas, constraints e inventario;
6. emite evento JSON de restore verificado.

O tamanho de `tmpfs` deve superar o dump custom descriptografado, e o limite de
memoria do container deve superar o `tmpfs` com margem para `pg_restore`. Para
bases que nao caibam em memoria, use volume temporario criptografado e documente
a eliminacao do plaintext antes de alterar este template.

## Recuperacao real

Uma recuperacao nao faz overwrite do banco ativo:

1. provisionar PostgreSQL novo e isolado;
2. executar `restore-verify` com credencial exclusiva;
3. aplicar migrations roll-forward da release que assumira trafego;
4. executar smoke funcional e conferir contagens e datas;
5. registrar aprovacao humana e janela de cutover;
6. trocar o secret da aplicacao e observar readiness;
7. preservar o banco anterior ate o fim da janela de rollback definida.

Roles, grants externos, extensoes e parametros do banco sao responsabilidade da
infraestrutura e devem ser recriados antes do restore. O dump nao substitui
backup dessas configuracoes.

## Drill automatizado

Para validar localmente as imagens e o fluxo completo com dados ficticios:

```bash
JOB_HUNTER_IMAGE=job-hunter-agent:validation \
JOB_HUNTER_POSTGRES_OPS_IMAGE=job-hunter-postgres-ops:validation \
scripts/backup-restore-drill
```

O drill cria dois containers PostgreSQL temporarios, migra e popula a origem,
gera um backup criptografado, restaura no alvo isolado e remove todos os
artefatos ao terminar. O CI executa o mesmo fluxo a cada mudanca.
