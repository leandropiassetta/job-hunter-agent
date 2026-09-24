# ADR-0018: Preflight de release privada e bootstrap de identidade

- Status: Aceito
- Data: 2026-09-24

## Contexto

A aplicacao ja possui runtime nao-root, OIDC, banco transacional e recuperacao
exercitada, mas uma liberacao real depende de dominio, TLS, IdP e secret manager
que ainda nao foram escolhidos. Declarar a Etapa 9C3 concluida apenas com mocks
confundiria contrato testado com operacao comprovada.

O cadastro OIDC fica fechado por padrao. Em um banco novo, o primeiro usuario
precisa existir e ser vinculado deliberadamente sem exigir uma vaga artificial
nem expor o `subject` em argumentos, saidas ou historico de shell.

## Decisao

Dividir a Etapa 9C3 em duas entregas permanentes:

- 9C3a implementa preparacao verificavel no repositorio;
- 9C3b integra um ambiente escolhido e produz evidencias reais de liberacao.

O bootstrap administrativo reutiliza os casos de uso canonicos de Profile e
Identity. O Profile pode ser importado isoladamente. Um `subject` conhecido e
lido de arquivo privado limitado ao diretorio aprovado e vinculado ao `user_id`
existente. A saida contem apenas IDs e issuer; o `subject` continua restrito ao
banco e ao arquivo local.

O preflight remoto:

- aceita somente origem HTTPS sem path;
- limita tamanho e tempo das respostas;
- nao segue redirects;
- valida health, readiness, modo OIDC, headers e rejeicao de sessao anonima;
- valida host de autorizacao, callback exato, `state`, `nonce`, scope OpenID e
  PKCE `S256`;
- nao recebe credencial, cookie, authorization code ou token;
- emite somente hosts, checks e data, sem query string ou payload remoto.

O login completo continua humano. A liberacao exige evidencia do callback,
sessao, CSRF, logout, cadastro fechado, graceful shutdown, backup recente e
restore drill. Nenhum desses itens e considerado aprovado pelo preflight.

Nao sera criada uma abstracao generica de cloud, ingress ou secret manager.
Essas integracoes serao adicionadas quando o ambiente for escolhido.

## Consequencias

### Positivas

- o primeiro Profile nao exige criar uma vaga ou matching sem valor;
- um `subject` conhecido pode ser provisionado mantendo registro automatico
  desabilitado;
- o mesmo preflight atende qualquer ambiente compativel com o contrato HTTPS;
- falhas possuem codigos estaveis sem vazar dados do fluxo OIDC;
- a documentacao distingue claramente teste automatizado de evidencia humana.

### Negativas e limites

- nem todo IdP permite obter o `subject` antes do primeiro login;
- bootstrap por registro temporario ainda pode ser necessario e exige ingress
  restrito ao operador durante a janela;
- o preflight cria uma tentativa OIDC que expirara sem consumo;
- o smoke humano e a integracao do ambiente nao podem ser executados no CI;
- evidencias da release permanecem no sistema operacional do ambiente ate
  existir necessidade concreta de persistencia central no produto.

## Alternativas consideradas

### Marcar OIDC real como validado pelos testes com doubles

Rejeitada. Os testes cobrem o contrato do adaptador, nao DNS, certificado,
metadata, credenciais, politicas ou comportamento do IdP escolhido.

### Habilitar registro automatico permanentemente

Rejeitada. Ampliaria o acesso sem necessidade para o beta privado.

### Criar agora uma camada generica para qualquer cloud e secret manager

Rejeitada. Nao existe segunda implementacao nem ambiente escolhido que
justifique esse contrato.
