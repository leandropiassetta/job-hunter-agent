# Liberacao privada

**Status: adiada ate o aceite local do MVP e uma nova decisao conjunta de
infraestrutura. Nao execute este runbook para provisionar recursos.**

Este runbook separa a preparacao automatizavel da Etapa 9C3a da integracao real
da Etapa 9C3b. Executar os comandos abaixo nao declara o produto pronto para
trafego publico.

## Decisoes externas obrigatorias

O ADR-0020 substituiu a selecao antecipada do ADR-0019. Render e Google OIDC
permanecem apenas como alternativas avaliadas. Antes de qualquer operacao real,
continuam obrigatorios o aceite local, uma comparacao conjunta e uma nova ADR,
alem de:

- conta, workspace, aprovacao de custo e administradores;
- hostname real, responsavel por DNS e certificados quando houver dominio;
- projeto Google, politica de MFA, usuarios de teste e administradores;
- responsavel por segredos e rotacao;
- PostgreSQL, storage off-site de backup, agenda e alertas;
- canal privado inicial e pessoas autorizadas.

Nao adicione uma implementacao generica para esconder essas escolhas. Artefatos
especificos de provedor permanecem inativos ate uma decisao aprovada.

## Segredos e usuario do container

A imagem da aplicacao executa como UID `10001`. Secrets Compose cuja origem e
um arquivo sao bind mounts; `uid`, `gid` e `mode` declarados no Compose nao
remapeiam ownership nesse caso. Crie copias operacionais fora do Git, em
diretorio restrito, pertencentes ao UID `10001` e com modo `0400`. A copia
mantida pelo operador pode continuar `0600`.

Nunca use `docker compose config` em log compartilhado. Arquivos referenciados
podem ser lidos pelo processo Compose e devem ser tratados como secretos.

## Preparar o Profile

O arquivo real permanece em `config/local/` ou em diretorio privado equivalente.
Importe-o sem criar vaga ou matching:

```bash
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.private.yaml --profile operations run --rm \
  -v /private/job-hunter-bootstrap:/run/bootstrap:ro \
  migrate python -m job_hunter import-profile \
  --profile /run/bootstrap/profile.toml \
  --allowed-root /run/bootstrap \
  --actor release-operator
```

O comando e idempotente para a mesma proveniencia e conteudo. A saida JSON
registra apenas IDs e flags de criacao.

## Preparar a identidade OIDC

Quando o IdP disponibilizar o `subject` por um canal administrativo confiavel,
grave apenas o valor em `config/local/oidc_subject.txt` com modo `0600` e vincule
ao usuario canonico:

```bash
docker compose --env-file /private/job-hunter.env \
  -f deploy/compose.private.yaml --profile operations run --rm \
  -v /private/job-hunter-bootstrap:/run/bootstrap:ro \
  migrate python -m job_hunter bind-oidc-identity \
  --user-id 00000000-0000-4000-8000-000000000001 \
  --issuer https://identity.example.test \
  --subject-file /run/bootstrap/oidc_subject.txt \
  --allowed-root /run/bootstrap \
  --actor release-operator
```

Substitua todos os valores ficticios fora do Git. O `subject` nao aparece na
saida. A correlacao operacional usa o `identity_id` persistido.

Se o IdP nao fornecer o `subject` previamente, o fallback controlado e:

1. restringir o ingress ao operador;
2. habilitar `JOB_HUNTER_OIDC_ALLOW_REGISTRATION=true`;
3. realizar exatamente o primeiro login aprovado;
4. voltar a variavel para `false` e recriar o servico;
5. confirmar que uma identidade desconhecida continua negada.

Nao abra registro temporario em um endpoint acessivel ao publico.

## Preflight automatizado

Com migration, TLS, banco e IdP configurados, execute:

```bash
docker run --rm --read-only --cap-drop ALL \
  --security-opt no-new-privileges \
  "$JOB_HUNTER_IMAGE" \
  python -m job_hunter preflight-private-deployment \
  --public-base-url https://jobs.example.test \
  --authorization-host identity.example.test
```

O comando valida sem autenticar:

- health e readiness por HTTPS;
- headers de seguranca e HSTS;
- modo OIDC e rejeicao de sessao anonima;
- redirect 303 para o host exato do authorization endpoint;
- callback exato, scope OpenID, `state`, `nonce` e PKCE `S256`.

O redirect nao e seguido. Nenhum parametro da URL de autorizacao e registrado.
Cada execucao cria uma tentativa OIDC nao consumida, removivel somente pela
politica futura de retencao depois de expirar e perder dependencias.

## Smoke humano obrigatorio

Em uma janela registrada:

1. confirmar digest da imagem, migration aplicada e readiness;
2. confirmar backup dentro do RPO e restore drill dentro da politica;
3. abrir a origem HTTPS em navegador limpo;
4. autenticar somente a identidade aprovada, incluindo MFA quando exigido;
5. confirmar callback, dashboard e Profile correto;
6. executar logout pelo frontend e confirmar que a sessao perdeu acesso;
7. confirmar que registro automatico esta desabilitado;
8. verificar logs redigidos, sem `code`, `state`, cookie ou token;
9. parar o servico com o prazo configurado e confirmar encerramento sem
   `SIGKILL`, depois iniciar e repetir readiness.

O teste de graceful shutdown causa indisponibilidade no Compose de instancia
unica. Execute antes da liberacao; ambientes com replicas devem validar o mesmo
contrato durante um rollout.

## Evidencia minima

Preserve fora do Git e sem segredos:

- commit e digest das imagens;
- ambiente, dominio e IdP;
- revisao da migration;
- data e resultado do preflight;
- identidade do operador e aprovacao da revisao humana;
- data do login, logout e teste de cadastro fechado;
- IDs, hashes e datas do backup e restore drill;
- resultado do graceful shutdown;
- falhas encontradas, decisoes e rollback executado.

Falha em qualquer item bloqueia a liberacao. A correcao deve ser validada em
ambiente de teste ou staging antes de nova tentativa quando houver risco de
alterar identidade, dados ou disponibilidade.
