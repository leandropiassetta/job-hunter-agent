# ADR-0014: Identidade OIDC e sessoes opacas server-side

- Status: Aceito
- Data: 2026-07-30

## Contexto

A fronteira da Etapa 9A permite substituir o bearer local, mas ainda nao define
como uma identidade externa se relaciona ao `User` canonico nem como uma sessao
e revogada. Promover o token local, armazenar senhas no produto ou colocar
tokens OIDC no navegador aumentaria a superficie de seguranca e acoplaria o
dominio a um provedor.

OIDC identifica uma pessoa por `(issuer, subject)`. E-mail e nome sao claims
mutaveis e nao formam uma chave segura de conta. O produto tambem precisa
preservar usuarios locais existentes sem migrar seus dados para um identificador
externo.

## Decisao

Adotar OpenID Connect Authorization Code com PKCE como protocolo de identidade
publica. O fluxo HTTP sera conectado na Etapa 9B2; esta decisao implementa
primeiro seu lifecycle persistente e independente do provedor.

`ExternalIdentityBinding` vincula exatamente um par `(issuer, subject)` a um
`User` interno. Os valores OIDC sao validados e preservados exatamente, sem
normalizacao silenciosa. O `subject` externo nunca substitui o `user_id`.

Um vinculo pode nascer de:

- aprovacao explicita para um usuario existente;
- primeiro login somente quando a politica `allow_registration` estiver ativa.

Contas nunca sao vinculadas automaticamente por e-mail. O nome assinado pelo
provedor pode iniciar apenas o nome da conta; ele nao se torna nome profissional
nem fato do curriculo.

`WebSession` usa dois segredos aleatorios independentes:

- token de sessao opaco;
- token anti-CSRF.

Somente SHA-256 desses valores e persistido. Os valores brutos sao retornados uma
vez ao adaptador HTTP e nunca entram em logs, modelos ORM ou auditoria. A sessao
possui expiracao absoluta e revogacao explicita. Revogar a identidade invalida
todas as suas sessoes, inclusive sem atualizar cada registro.

Login, registro, vinculo e revogacao usam uma Unit of Work que compartilha a
mesma transacao com Profile. Concorrencia em `(issuer, subject)` usa advisory
lock; atualizacao e revogacao usam tambem row lock e revisao monotona.

A porta HTTP aceita um `SessionAuthenticator` separado do bearer local.
Requisicoes mutaveis autenticadas por cookie exigem que o token anti-CSRF do
cabecalho coincida com o cookie e com o hash server-side. O fluxo local por
bearer continua inalterado.

## Consequencias

### Positivas

- senhas, MFA e recuperacao permanecem responsabilidade do IdP;
- troca de provedor nao altera Profile, Catalog ou Matching;
- vazamento do banco nao revela tokens de sessao utilizaveis;
- revogacao e expiracao sao verificadas em toda nova requisicao;
- um usuario existente pode receber identidade publica sem trocar seu UUID;
- corrida entre login e revogacao nao reativa uma identidade.

### Negativas

- o PostgreSQL participa de toda autenticacao por sessao;
- ainda sera necessario configurar issuer, client, callback e chaves no deploy;
- logout local nao implica logout global no provedor;
- sessoes expiradas permanecem ate a futura politica de retencao e expurgo;
- a Etapa 9B1 isolada nao oferece uma tela de login publica.

## Alternativas consideradas

### JWT OIDC diretamente no `sessionStorage`

Rejeitada. JavaScript teria acesso ao token, a revogacao dependeria da duracao do
JWT e o backend ficaria acoplado ao token do provedor.

### E-mail como identidade da conta

Rejeitada. E-mail pode mudar, pode nao ser verificado e pode colidir entre
provedores. Vinculos por e-mail exigiriam uma cerimonia explicita de conta.

### Sessao completa em cookie assinado

Rejeitada. Revogacao imediata e auditoria exigiriam estado adicional, e claims
privadas seriam replicadas no navegador.

### Armazenar token de sessao em claro

Rejeitada. Um vazamento do banco permitiria reutilizar sessoes ativas.

## Referencias

- OpenID Connect Core 1.0:
  https://openid.net/specs/openid-connect-core-1_0-18.html
- Authlib Web Clients e PKCE:
  https://docs.authlib.org/en/stable/oauth2/client/web/index.html
- OWASP Session Management Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- OWASP CSRF Prevention Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html
