# Avaliacao de liberacao privada no Render

**Status: alternativa nao selecionada. Este documento preserva a avaliacao
tecnica e nao autoriza login, Blueprint, provisionamento ou custo. O ADR-0020
substitui a decisao do ADR-0019.**

Este runbook aplica a decisao do ADR-0019. Ele prepara um deploy real, mas nao
substitui o checklist e as evidencias de [PRIVATE_RELEASE.md](PRIVATE_RELEASE.md).
Criar o Blueprint provisiona recursos pagos; confirme precos e limites atuais
no painel antes de concluir a operacao.

## Controles antes do provisionamento

1. Criar ou selecionar um workspace Render com MFA para os administradores.
2. Criar um projeto Google Cloud separado para o cliente OAuth.
3. Configurar a tela de consentimento com o menor conjunto de usuarios de teste.
4. Confirmar que a branch possui CI verde e revisar o diff do template.
5. Confirmar responsaveis por custo, DNS, segredos, banco, backup e incidentes.

O baseline pago do Blueprint usa uma instancia web `0.5c-512mb`, PostgreSQL
`0.1c-256mb` e 1 GB de disco. Ele serve ao beta privado, nao e uma declaracao de
capacidade para trafego publico.

## Publicar a imagem imutavel

Crie e envie uma tag deliberada `private-v*` somente sobre um commit com CI
verde. O workflow `Publish release image` publica no GHCR uma imagem
`linux/amd64` com a tag do commit, SBOM e proveniencia. Registre a referencia
`ghcr.io/...@sha256:...` exibida no resumo da execucao.

No Render, crie um registry credential chamado `job-hunter-ghcr` com permissao
somente de leitura para o pacote. O token fica no Render e nunca no Blueprint.
Confirme a visibilidade do pacote antes de usar o digest; nao torne a imagem
publica por conveniencia.

A candidata produzida durante a avaliacao foi:

- tag: `private-v0.1.0-rc.3`;
- commit-fonte: `9dce699cf7e748a8a1f86a2665cb29b20232102f`;
- workflow: `36599486959`;
- imagem: `ghcr.io/leandropiassetta/job-hunter-agent@sha256:e7e4045e322d02a03a969fd8ab8da31c07c2c9148672e909083c69120a75a38e`.

A `rc.1` falhou antes da publicacao por falta de um builder compativel com
atestacoes. A `rc.2` foi publicada, mas nao foi promovida porque seu rotulo de
data vinha de metadado inadequado do repositorio. As tags permanecem imutaveis
como evidencia das tentativas; nao as reutilize.

## Criar o Blueprint

Nao existe `render.yaml` efetivo. O arquivo
`deploy/render/blueprint.example.yaml` e somente um artefato de comparacao e
mantem um digest invalido de proposito. Se Render for escolhido futuramente por
uma nova ADR, uma candidata nova devera ser gerada e revisada antes de criar um
manifesto ativo.

Conecte o repositorio ao Render e selecione `render.yaml`. Durante a criacao,
informe apenas no painel:

- `JOB_HUNTER_OIDC_CLIENT_ID`;
- `JOB_HUNTER_OIDC_CLIENT_SECRET`.

O valor de `JOB_HUNTER_OIDC_TRANSACTION_KEY` e gerado pela plataforma. Nao
copie qualquer um desses valores para arquivo versionado, issue ou log. O banco
usa somente a URL privada injetada pelo proprio Blueprint e rejeita conexoes
externas com `ipAllowList: []`.

Render deve mostrar o servico como image-backed e a referencia precisa conter
`@sha256:`. Uma tag isolada ou um build Git-backed bloqueia a liberacao.

O primeiro deploy pode iniciar antes de o redirect OAuth estar autorizado. Isso
nao abre cadastro: `JOB_HUNTER_OIDC_ALLOW_REGISTRATION` permanece `false`.
Registre o hostname HTTPS efetivamente criado pelo Render.

## Configurar o Google OIDC

Crie uma credencial OAuth do tipo Web application e cadastre exatamente:

```text
https://HOST-REAL.onrender.com/auth/callback
```

Nao use wildcard. O issuer e `https://accounts.google.com`; os hosts permitidos
do discovery estao explicitados no Blueprint. O aplicativo solicita apenas
`openid profile`. Mantenha a tela de consentimento em modo de teste e inclua
somente a conta aprovada durante o bootstrap privado, salvo se uma politica mais
restritiva ja existir no tenant.

Depois de salvar o redirect, execute novo deploy e confirme que `/api/ready`
responde sem expor detalhes do banco.

## Preparar usuario e Profile

O caminho preferido e obter o `subject` por canal administrativo confiavel,
importar o Profile com o UUID canonico e executar `bind-oidc-identity` em um
one-off job. Suba `profile.toml` e `oidc_subject.txt` como secret files
temporarios, execute os comandos de [PRIVATE_RELEASE.md](PRIVATE_RELEASE.md) com
`--allowed-root /etc/secrets` e remova os arquivos depois da confirmacao.

Se o `subject` nao puder ser obtido previamente, o fallback controlado e:

1. manter no Google somente a conta aprovada como usuario de teste;
2. alterar temporariamente `JOB_HUNTER_OIDC_ALLOW_REGISTRATION` para `true`;
3. realizar exatamente um login e registrar a janela operacional;
4. voltar a variavel para `false` e concluir o redeploy;
5. obter o `user_id` criado por consulta administrativa sem exportar o subject;
6. importar o Profile real usando esse `user_id` por secret file temporario;
7. confirmar que uma identidade desconhecida continua negada.

O fallback cria o `User` antes das versoes de curriculo e preferencias. Nao
importe previamente outro `User` com UUID diferente, pois isso dividiria o
perfil canonico e a identidade.

## Validar e liberar

Execute localmente contra o hostname real:

```bash
python -m job_hunter preflight-private-deployment \
  --public-base-url https://HOST-REAL.onrender.com \
  --authorization-host accounts.google.com
```

Em seguida execute o smoke humano completo, incluindo login, callback, CSRF,
logout, cadastro fechado e graceful shutdown. Registre o commit e o identificador
do deploy, sem registrar URLs de callback com query, cookies ou tokens.

O PostgreSQL pago possui recuperacao gerenciada, mas a liberacao continua
bloqueada ate existir backup logico criptografado off-site e restore drill
dentro do RPO. Nao marque a Etapa 9C3b como concluida apenas porque o painel
indica que PITR esta habilitado.

## Limites operacionais iniciais

- Render Virginia nao oferece residencia nem latencia local no Brasil.
- Uma instancia web nao oferece redundancia de aplicacao.
- O menor PostgreSQL nao oferece HA.
- O Blueprint mantem autoscaling e pool desabilitados ate haver medidas.
- Alterar regiao exige novos recursos e migracao de dados.

Colete p50, p95, erros, saturacao de memoria, conexoes e custo antes de elevar
capacidade. Os gatilhos formais de reavaliacao estao no ADR-0019.
