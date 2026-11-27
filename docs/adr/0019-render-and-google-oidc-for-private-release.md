# ADR-0019: Render e Google OIDC para a primeira liberacao privada

- Status: Substituido pelo ADR-0020
- Data: 2026-09-25

O ADR-0020 cancelou esta selecao antes de qualquer provisionamento. O
`render.yaml` efetivo foi removido; o restante deste documento preserva o
raciocinio historico da alternativa avaliada.

## Contexto

A Etapa 9C3a definiu o contrato de liberacao, mas deixou ambiente, banco,
ingress, secret manager e IdP deliberadamente em aberto. A primeira liberacao
precisa colocar o fluxo pessoal real em uso sem transformar operacao de cloud em
um segundo produto. Ao mesmo tempo, a escolha nao pode acoplar dominio ou casos
de uso a um provedor nem depender de recursos gratuitos sem recuperacao.

Foram comparados Render, Google Cloud Run e um host Docker autogerenciado. O
Cloud Run oferece regiao em Sao Paulo e uma trilha mais ampla de IAM e escala,
mas Cloud SQL, jobs, Secret Manager e o load balancer recomendado para dominio
proprio ampliam o custo operacional antes de validar o uso pessoal. Um host
autogerenciado exige que o projeto assuma patching, TLS e disponibilidade.

O Render oferece o conjunto necessario por contratos gerenciados: imagem
Docker externa por digest, migration anterior ao deploy, health check, TLS,
PostgreSQL privado, segredos e Blueprint versionado. A ausencia de regiao
brasileira e a principal restricao: Virginia e a regiao inicial por proximidade
relativa, mas latencia precisa ser medida com trafego real.

## Decisao

Usar Render na regiao `virginia` para a primeira liberacao privada e Google
OpenID Connect como IdP inicial.

O template de Blueprint cria somente depois de receber um digest real:

- um web service Docker pago minimo, inicialmente com uma instancia;
- um PostgreSQL 17 pago minimo, sem acesso externo e sem pool gerenciado;
- migration `alembic upgrade head` como pre-deploy bloqueante;
- readiness em `/api/ready` e encerramento gracioso de 30 segundos;
- OIDC com cadastro fechado, client credentials fornecidas fora do Git e chave
  de transacao gerada pelo secret store da plataforma.

A imagem da aplicacao e publicada no GHCR somente por uma tag explicita
`private-v*`. O workflow gera uma imagem `linux/amd64`, SBOM e proveniencia e
informa seu digest. O template nao aceita tag mutavel nem e provisionavel com o
marcador versionado. O arquivo `render.yaml` efetivo e criado a partir dele
somente depois da revisao do digest e registra a candidata, o commit e o
workflow de origem.

O hostname HTTPS `onrender.com` sera a origem inicial. Um dominio proprio nao e
pre-requisito tecnico para o beta privado e pode ser adicionado sem mudar a
aplicacao. O script de startup usa `JOB_HUNTER_PUBLIC_BASE_URL` quando definido;
caso contrario, usa a origem HTTPS publicada pelo Render.

O Render fornece `postgresql://` sem selecionar DBAPI. A fronteira de banco
normaliza apenas URLs PostgreSQL sem driver para `postgresql+psycopg`, mantendo
intacta qualquer escolha explicita de driver. Essa compatibilidade tambem e
valida para outros provedores.

O plano inicial nao representa capacidade para milhares de usuarios. O desenho
continua valido porque compute, numero de instancias, banco, pool e HA podem ser
elevados sem alterar dominio ou casos de uso. Antes do beta publico, devem ser
reavaliados com medidas de carga, latencia e custo.

## Gatilhos de reavaliacao

Reavaliar regiao ou provedor antes do beta publico se ocorrer qualquer um:

- latencia p95 medida no Brasil acima do objetivo que vier a ser aprovado;
- exigencia de residencia de dados no Brasil;
- necessidade de HA, autoscaling ou isolamento nao atendida pelo plano;
- custo projetado superior a uma alternativa equivalente;
- controles de rede, auditoria ou recuperacao insuficientes;
- operacao de workers e backups exigir contornos especificos da plataforma.

Trocar o ambiente e uma migracao operacional de adapters, dados e DNS. Nao deve
exigir mudanca no dominio, nos casos de uso ou nos contratos de repositorio.

## Consequencias

### Positivas

- a topologia fica reproduzivel sem credenciais no repositorio;
- API e migration executam exatamente a imagem publicada pelo mesmo digest;
- migration falha antes de substituir uma revisao saudavel;
- banco nao possui entrada publica e usa rede privada do provedor;
- o fluxo OIDC atual e compativel com discovery, PKCE `S256` e
  `client_secret_basic` anunciados pelo Google;
- a configuracao minima pode crescer vertical e horizontalmente sem reescrever
  o produto.

### Negativas e limites

- o menor ambiente pago custa continuamente e deve ser aprovado antes de criar
  recursos;
- o Render nao possui regiao no Brasil e nao permite mudar a regiao de um
  recurso existente sem migracao;
- o plano inicial do PostgreSQL nao tem HA;
- algumas configuracoes secretas continuam sendo operadas no dashboard;
- o credential de leitura do GHCR precisa ser criado no Render;
- o filesystem read-only e as restricoes Linux do template Compose nao possuem
  equivalentes completos no Blueprint;
- PITR gerenciado nao substitui o backup logico criptografado off-site nem o
  restore drill exigidos pelo projeto;
- Blueprint e testes de contrato nao comprovam deploy, login ou recuperacao.

## Alternativas consideradas

### Google Cloud Run em Sao Paulo

Mantida como principal alternativa para o beta publico. Ganha localidade,
integra Secret Manager e escala a zero, mas exige mais recursos e operacao agora.
A escolha sera superior se latencia, residencia ou escala justificarem o custo.

### Host Docker autogerenciado

Rejeitado para a primeira liberacao. Reaproveitaria o Compose quase diretamente,
mas transferiria patching, TLS, disponibilidade e recuperacao para o projeto.

### Planos gratuitos

Rejeitados. Suspendem servicos, limitam recuperacao e nao oferecem o pre-deploy
necessario para migrations bloqueantes.
