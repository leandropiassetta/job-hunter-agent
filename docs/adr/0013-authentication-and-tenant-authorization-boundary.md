# ADR-0013: Fronteira de autenticacao e autorizacao por tenant

- Status: Aceito
- Data: 2026-07-29

## Contexto

O dashboard local usa um unico `user_id` e bearer configurados no ambiente. Essa
protecao evita exposicao acidental no computador do usuario, mas nao oferece
identidades independentes, sessoes, revogacao ou onboarding para um SaaS.

Acoplar as rotas a esse adaptador local faria uma futura integracao de identidade
alterar toda a camada HTTP. Implementar senhas ou escolher um provedor externo
antes de definir requisitos de conta, recuperacao e deploy criaria uma solucao
incompleta com alto risco de reescrita.

## Decisao

Introduzir uma fronteira de autenticacao no composition root da API. Uma
credencial bearer verificada resolve um `AuthenticatedPrincipal` tipado com:

- `user_id` interno e estavel;
- `subject` autenticado, pertencente ao mecanismo de identidade;
- `audit_actor` seguro para registros de autoria.

Rotas privadas derivam ownership exclusivamente do principal. `user_id`
recebido em URL, query, cabecalho ou corpo nunca se torna autoridade. Documentos
de importacao que declaram outro usuario sao recusados, e recursos privados de
outro tenant respondem como inexistentes para impedir enumeracao.

O contrato `BearerAuthenticator` nao depende de FastAPI, banco ou de um provedor
especifico. O adaptador `LocalBearerAuthenticator` continua como implementacao
permanente de desenvolvimento e teste, com comparacao em tempo constante. Ele
permanece limitado ao servidor loopback e nao e autenticacao SaaS.
Seu `audit_actor` continua sendo `local-dashboard` para preservar a proveniencia
e a idempotencia das versoes locais ja existentes; o registro tambem possui o
`user_id` canonico.

Um adaptador de producao futuro sera responsavel por verificar a credencial e
resolver a identidade externa para o `user_id` interno. O identificador externo
nao substituira o `User` canonico de Profile. Tokens e segredos nunca serao
persistidos em campos de auditoria.

Nao serao adicionados nesta etapa:

- armazenamento de senhas;
- tabela de identidades sem um provedor escolhido;
- papeis ou permissoes sem um caso de uso administrativo;
- cookies, refresh tokens ou endpoints de login ficticios;
- autorizacao confiada ao frontend.

## Consequencias

### Positivas

- um provedor real substitui somente o adaptador no composition root;
- casos de uso continuam recebendo o usuario interno explicitamente;
- autoria deixa de usar uma constante global e passa a acompanhar o principal;
- o mesmo processo pode autenticar tenants diferentes;
- testes conseguem verificar isolamento sem depender de um servico externo.

### Negativas

- o dashboard publicado ainda depende de uma etapa adicional de identidade;
- o contrato nao define sozinho onboarding, sessao ou revogacao;
- o mapeamento entre identidade externa e usuario interno precisara de
  persistencia depois da escolha do mecanismo real;
- o adaptador local continua sendo de usuario unico por configuracao.

## Alternativas consideradas

### Transformar o bearer local em autenticacao de producao

Rejeitada. O token nao possui emissao, expiracao, revogacao, recuperacao ou
isolamento operacional adequados para usuarios finais.

### Implementar usuario e senha no proprio produto

Rejeitada. Aumentaria imediatamente a superficie de seguranca e exigiria
recuperacao, verificacao, protecao contra abuso e gestao de sessao sem agregar
valor ao matching.

### Persistir vinculos de um provedor ainda nao escolhido

Adiada. `issuer` e `subject` sao conceitos provaveis, mas constraints, onboarding
e revogacao dependem da estrategia real. A porta atual preserva a substituicao
sem antecipar um schema possivelmente incorreto.

### Adicionar RBAC completo

Rejeitada nesta etapa. O unico requisito atual e ownership por usuario. Papeis
serao modelados quando existir uma operacao administrativa concreta.
