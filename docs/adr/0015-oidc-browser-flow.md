# ADR-0015: Fluxo OIDC no navegador e estado de autorizacao server-side

- Status: Aceito
- Data: 2026-09-22

## Contexto

O ADR-0014 definiu o vinculo externo e a sessao opaca, mas nao conectou o
navegador ao provedor. Guardar `state`, `nonce` ou verificador PKCE em cookie
assinado ou memoria de processo impediria revogacao central, dificultaria
multiplas instancias e ampliaria a exposicao desses segredos.

Discovery dinamico tambem cria risco de SSRF ou mudanca silenciosa de issuer se
URLs e redirecionamentos do provedor forem aceitos sem restricao.

## Decisao

Usar Authlib para Authorization Code com PKCE S256 atras da porta `OidcClient`.
O adaptador busca metadata e JWKS somente por HTTPS, sem redirecionamento, com
limite de tamanho e hosts configurados explicitamente. Issuer, endpoints,
suporte a `code`, PKCE, metodo de autenticacao e algoritmos assimetricos sao
validados antes do uso.

Cada login persiste `OidcAuthorizationAttempt` no PostgreSQL. O registro contem:

- hash SHA-256 do `state`;
- issuer, client id e callback esperados;
- envelope Fernet com `nonce` e verificador PKCE;
- criacao, expiracao e consumo.

O callback seleciona a tentativa pelo hash com row lock e a consome antes de
trocar o codigo. Uma falha posterior exige novo login; reutilizar o callback e
rejeitado. O ID token e validado por assinatura, issuer, audience, expiracao,
`iat`, `nonce`, `azp` e `at_hash` quando presente. Tokens do provedor nao sao
persistidos nem enviados ao frontend.

A URL publica e os hosts aceitos sao configuracao obrigatoria. O sistema nao
confia em `Host`, `Forwarded` ou `X-Forwarded-*` para construir callback.
`TrustedHost` usa o host publico configurado.

A sessao local e enviada em cookie `__Host-`, `Secure`, `HttpOnly` e
`SameSite=Lax`. Um segundo cookie `__Host-` expoe apenas o segredo anti-CSRF; o
backend exige origem exata, igualdade com o header e igualdade do hash
server-side em toda mutacao. O registro automatico permanece desabilitado por
padrao.

## Consequencias

### Positivas

- replay de `state` e bloqueado inclusive entre processos;
- navegador e dashboard nunca recebem tokens OIDC;
- troca de IdP permanece confinada ao adaptador e configuracao;
- callbacks nao dependem de afinidade de sessao ou memoria local;
- discovery nao pode redirecionar livremente para destinos arbitrarios.

### Negativas

- todo login exige escrita e leitura no PostgreSQL;
- a chave Fernet torna-se segredo operacional obrigatorio;
- rotacionar essa chave invalida tentativas ainda nao concluidas;
- logout local nao encerra a sessao global do provedor;
- cadastro fechado exige vinculo administrativo ou habilitacao deliberada do
  primeiro registro em ambiente controlado.

## Alternativas consideradas

### Estado OIDC em cookie assinado

Rejeitada porque replica segredos no navegador e complica consumo atomico entre
instancias.

### Estado OIDC em memoria de processo

Rejeitada porque exige sticky sessions e perde logins durante restart.

### Confiar em headers de proxy para a callback

Rejeitada porque uma configuracao incorreta do proxy pode permitir host-header
injection ou redirect URI inconsistente.

### Persistir tokens do provedor na sessao

Rejeitada. O produto precisa apenas da identidade verificada; guardar tokens
ampliaria escopo, retencao e impacto de incidentes sem caso de uso atual.
