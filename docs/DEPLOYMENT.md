# Deploy privado

Este runbook descreve o runtime de referencia da Etapa 9C1. Backup e restauracao
da Etapa 9C2 estao em [BACKUP_RESTORE.md](BACKUP_RESTORE.md). Bootstrap,
preflight e evidencia de release estao em
[PRIVATE_RELEASE.md](PRIVATE_RELEASE.md). O produto ainda nao esta pronto para
trafego publico: smoke test com um IdP real e controles operacionais do ambiente
continuam obrigatorios.

O primeiro ambiente gerenciado foi selecionado no ADR-0019. Seu template de
Blueprint e o runbook especifico estao em `deploy/render/` e
[RENDER_PRIVATE_RELEASE.md](RENDER_PRIVATE_RELEASE.md). O Compose permanece como
referencia portavel e para ambientes Docker autogerenciados; nao e uma segunda
topologia ativa da liberacao privada.

## Contrato do ambiente

- registry que preserve imagens OCI por digest;
- PostgreSQL externo, migrado separadamente e acessivel pela aplicacao;
- ingress ou proxy controlado terminando TLS;
- cliente OIDC confidencial com callback
  `https://host-publico/auth/callback`;
- arquivos de segredo fora do repositorio, com copias operacionais legiveis
  somente pelo UID `10001` do container;
- Docker Engine com Compose para este template de uma instancia.

O ingress deve encaminhar apenas para `127.0.0.1:8000`, preservar o `Host`
publico configurado e remover ou sobrescrever cabecalhos recebidos do cliente.
A aplicacao nao usa cabecalhos de proxy para descobrir sua URL publica.

## Construir e publicar

Construa uma vez por commit e informe metadados verificaveis:

```bash
docker build \
  --build-arg VCS_REF="$(git rev-parse HEAD)" \
  --build-arg BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --tag registry.example/job-hunter-agent:"$(git rev-parse HEAD)" \
  .
docker push registry.example/job-hunter-agent:"$(git rev-parse HEAD)"
```

Resolva a imagem publicada para `registry/repository@sha256:...` e use esse
valor em `JOB_HUNTER_IMAGE`. Uma tag isolada nao e uma referencia de release.
A base Python esta fixada por digest e o fechamento de dependencias de producao
esta em `deploy/requirements.lock`, o mesmo usado pelo CI e pelo ambiente de
desenvolvimento. Os pacotes ainda nao possuem hashes; isso e um endurecimento
posterior, nao uma garantia atual.

## Configurar

Mantenha um arquivo de ambiente e os tres arquivos de segredo fora do checkout.
As variaveis exigidas pelo template estao documentadas em `.env.example`:

- URL publica, issuer, metadata, hosts permitidos e client id OIDC;
- digest da imagem e porta HTTP local;
- caminho da URL do banco;
- caminho do client secret OIDC;
- caminho da chave Fernet das tentativas OIDC.

Restrinja as permissoes das origens ao usuario do operador. Para Compose com
secrets baseados em arquivo, prepare copias pertencentes ao UID `10001`, modo
`0400`, em diretorio restrito: esse tipo de secret usa bind mount e nao remapeia
ownership. A aplicacao rejeita configurar ao mesmo tempo o valor direto e sua
variante `_FILE`.

## Migrar e iniciar

Valide primeiro a configuracao renderizada, sem imprimir seu conteudo em logs
compartilhados. Execute a migration como operacao unica e somente depois inicie
a aplicacao:

```bash
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.private.yaml config --quiet
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.private.yaml --profile operations run --rm migrate
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.private.yaml up -d web
```

O servico nao faz migration no startup. Uma falha de migration interrompe o
release e exige diagnostico ou uma nova migration roll-forward.

## Verificar

O ingress deve consultar dois endpoints sem autenticacao:

- `GET /api/health`: processo HTTP vivo, sem consultar dependencias;
- `GET /api/ready`: PostgreSQL responde a uma consulta simples.

Depois do readiness, valide via HTTPS o redirect de login, callback, criacao de
sessao, acesso ao dashboard e logout. Nao registre `code`, `state`, cookies,
client secret ou URLs completas de callback em logs do ingress.

Antes do teste humano, execute o preflight automatizado descrito em
[PRIVATE_RELEASE.md](PRIVATE_RELEASE.md). Ele nao substitui login real nem prova
graceful shutdown.

## Rotacao e rollback

- Client secret: atualize o IdP e o arquivo montado de forma coordenada, depois
  recrie o servico.
- Chave de transacao: a troca invalida logins OIDC iniciados e ainda pendentes,
  mas nao as sessoes ja emitidas.
- URL do banco: valide conectividade e migration antes de redirecionar a API.
- Imagem: rollback pode apontar para o digest anterior somente quando ele e
  compativel com o schema atual. O banco continua roll-forward.

## Bloqueios conhecidos

Antes de liberar trafego publico ainda e necessario:

1. escolher ambiente, dominio, IdP e secret manager;
2. conectar o backup one-shot a agenda, storage off-site e alertas do ambiente;
3. executar o fluxo completo com um IdP real e cadastro fechado;
4. confirmar que o ultimo backup e drill atendem ao RPO definido;
5. definir metricas, alertas, redacao e retencao operacional;
6. revisar as imagens com hashes, SBOM, assinatura e varredura de vulnerabilidades.
