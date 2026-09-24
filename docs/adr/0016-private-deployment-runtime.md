# ADR-0016: Runtime imutavel para deploy privado

- Status: Aceito
- Data: 2026-09-24

## Contexto

O dashboard autenticado precisa sair do ambiente local sem transformar o
primeiro deploy em uma arquitetura especifica de provedor. Tags mutaveis,
migrations executadas por cada replica e segredos gravados na imagem criariam
estado ambiguo e falhas dificeis de recuperar. Kubernetes, Terraform e um
secret manager especifico ainda nao possuem necessidade operacional medida.

## Decisao

Construir uma unica imagem OCI para API e tarefas operacionais. A imagem usa
base identificada por digest, dependencias de producao com versoes exatas,
usuario numerico sem privilegios e nenhum diretorio de aplicacao gravavel. O
release implantado deve ser referenciado pelo digest publicado no registry, nao
apenas por tag.

Migrations usam a mesma imagem, mas rodam como job separado antes da aplicacao.
A estrategia continua roll-forward; nenhuma replica executa migration durante
o startup.

Configuracoes nao sensiveis entram por variaveis de ambiente. Segredos aceitam
`NAME_FILE`, permitindo montagem por Compose, orchestrator ou secret manager,
sem remover o suporte direto usado no desenvolvimento. Configurar `NAME` e
`NAME_FILE` ao mesmo tempo e erro. A URL do banco e representada por
`SecretStr` no composition root para reduzir exposicao acidental.

`/api/health` mede somente liveness. `/api/ready` executa `SELECT 1` e impede
trafego quando o estado operacional nao esta acessivel. O template privado
aplica filesystem somente leitura, `tmpfs` limitado, usuario sem privilegios,
capabilities removidas, limite de processos, CPU, memoria e encerramento
gracioso.

TLS termina em um ingress controlado que encaminha apenas para o bind local. A
aplicacao continua construindo callbacks a partir da URL publica explicita e
nao confia em `Forwarded` ou `X-Forwarded-*`.

O Compose de producao e uma referencia operacional de uma instancia, nao uma
plataforma de alta disponibilidade. PostgreSQL e TLS permanecem externos.

## Consequencias

### Positivas

- o mesmo artefato validado executa API e migrations;
- replicas nao disputam alteracoes de schema durante startup;
- o contrato de segredos e portavel entre ambientes;
- liveness e capacidade real de receber trafego deixam de ser confundidas;
- o runtime nao exige escrita na imagem nem privilegios de sistema.

### Negativas e limites

- o arquivo de dependencias ainda nao inclui hashes dos artefatos, assinatura
  da imagem ou SBOM;
- atualizar dependencias exige sincronizacao deliberada entre `pyproject.toml`
  e o lock de producao;
- Compose nao oferece rollout, alta disponibilidade ou secret manager por si;
- backup, restauracao exercitada, observabilidade e smoke com IdP real ainda
  bloqueiam a liberacao publica.

## Alternativas consideradas

### Executar migration no startup da API

Rejeitada porque varias replicas podem disputar o schema e uma falha mistura
disponibilidade da aplicacao com manutencao do banco.

### Incluir PostgreSQL no mesmo deploy

Rejeitada para producao. O banco possui ciclo de vida, backup e recuperacao
proprios. O Compose com PostgreSQL permanece apenas para desenvolvimento.

### Adotar Kubernetes e infraestrutura como codigo agora

Adiada. O contrato atual e portavel e nao ha escala ou provedor escolhidos que
justifiquem esse custo.

### Usar somente variaveis com o valor dos segredos

Mantida apenas para desenvolvimento. Em deploy, arquivos montados reduzem a
exposicao por inspecao do ambiente e integram com mecanismos externos.
