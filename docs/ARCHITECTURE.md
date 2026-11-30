# Arquitetura

## 1. Status do documento

Este documento descreve componentes implementados e planejados. O estado e a
sequencia de cada etapa ficam somente em [ROADMAP.md](ROADMAP.md). Os
componentes implementados incluem dominio, configuracao, consolidacao, scoring,
descoberta ficticia, Profile versionado, Catalog canonico, Matching
reproduzivel, interacoes pessoais, API, dashboard local e uma primeira fonte
publica permitida com sincronizacao operacional, alem da fronteira de
identidade e do lifecycle persistente de sessoes.

Runtime reproduzivel, segredos, backup e restauracao estao preparados, mas a
escolha de infraestrutura externa permanece deliberadamente aberta. O aceite
local (10E) continua obrigatorio antes de escolher hospedagem, IdP ou modelos
de IA. As decisoes de reconciliacao da V2, a ordem de estrategias de acesso, as
entregas de valor e as dependencias entre navegador local, navegador remoto,
preparacao e submissao de candidaturas estao no
[ADR-0023](adr/0023-v2-reconciliation-value-deliveries.md).

## 2. Diretrizes

A arquitetura deve permanecer modular sem introduzir camadas que nao removam uma dependencia real. As principais diretrizes sao:

- monolito modular evoluido por fluxos verticais verificaveis;
- MVP como primeiro fluxo habilitado do produto final, nao como sistema paralelo;
- dominio independente de frameworks e fontes externas;
- casos de uso independentes de ORM, HTTP, filas e provedores de IA;
- regras de negocio deterministicas antes de qualquer analise por IA;
- configuracao externa, validada e versionada;
- conectores independentes por fonte;
- consolidacao multi-fonte sem perda das evidencias originais;
- rastreabilidade de dados, confianca e decisoes;
- falhas explicitas, sem ocultar informacao ausente;
- dados pessoais fora do controle de versao;
- automacao de candidatura somente com revisao e autorizacao especificas.

Cada incremento devera responder se continuara valido em producao, se introduz acoplamento desnecessario, se cria uma migracao futura insegura e se alguma abstracao ainda nao possui necessidade demonstravel. Qualidade de producao nao significa implementar toda a visao antecipadamente: significa preservar invariantes, rastreabilidade e evolucao segura no proximo fluxo validavel.

## 3. Contexto futuro

```text
Usuario -> ResumeVersion -> PreferenceVersion
                                  |
                                  v
Fontes permitidas -> SourcePosting/Observation -> Opportunity
                                                   |
                                                   v
                                     Matching deterministico
                                                   |
                                                   v
                                          Dashboard do usuario

Descoberta -> Proposta -> Revisao -> SourceRegistry -> Coleta central
Importacao manual -------------------------------> Pipeline canonico
```

O fluxo deve conservar a origem de cada campo relevante. Uma transformacao nao pode apagar o valor original recebido da fonte, e um valor consolidado deve apontar para todas as evidencias que o sustentam ou contradizem.

### 3.1 Catalogo central e isolamento multiusuario

Vagas e evidencias publicas sao coletadas uma vez e permanecem no catalogo compartilhado. Perfis, avaliacoes, candidaturas, respostas aprovadas, decisoes humanas e memoria privada sao sempre isolados por `user_id`. Uma vaga pode atender varios usuarios sem compartilhar score, justificativa ou estado de candidatura.

```text
SourceRegistry -> SourceSyncState -> SourcePosting -> SourcePostingObservation
                                              |
                                              v
                                         Opportunity
                                              |
                      +-----------------------+-----------------------+
                      |                                               |
             UserJobMatch do usuario A                       UserJobMatch do usuario B
                      |                                               |
          UserOpportunityState A                      UserOpportunityState B
```

`SourcePosting` preserva a publicacao de cada canal. `Opportunity` apenas
relaciona publicacoes provavelmente equivalentes; o agrupamento nunca apaga
LinkedIn, Indeed, pagina oficial ou outra evidencia. Nesta etapa cada publicacao
possui sua propria oportunidade e nenhuma heuristica de deduplicacao e executada.

`SourcePostingObservation` e append-only e registra cada versao observada. A
projecao atual pode mudar, mas descricao, status e salario anteriores continuam
reconstruiveis. `SourcePosting` guarda somente o ponteiro atual; a relacao das
observacoes reconstrui o historico sem uma lista duplicada e crescente. A
identidade e `(scope, source_id, original_id)`; fontes sem identificador estavel
exigirao uma regra explicita posterior.

`CatalogScope` define a fronteira de visibilidade. `PRIVATE` exige
`owner_user_id`; `SHARED` nao admite owner. Toda consulta de repositorio recebe
o escopo, e o banco impede que uma oportunidade relacione uma publicacao de
outro escopo. O ownership privado usa `ON DELETE RESTRICT` para que exclusoes
futuras passem pela politica de retencao, em vez de apagarem historico por
cascata.

`UserJobMatch` registra o mesmo escopo da oportunidade. Um usuario somente pode
avaliar uma oportunidade privada que lhe pertence; oportunidades compartilhadas
podem originar matches independentes para varios usuarios. Referencias compostas
no PostgreSQL protegem o escopo, o ownership e o pertencimento de cada evidencia
a oportunidade avaliada.

`SourceSyncState` e estado operacional persistente, nao cache. Ultima tentativa,
ultimo sucesso remoto, ultimo uso de cache, ultima mudanca, erro e proxima
consulta permitida sobrevivem a limpeza do cache. Os campos de cursor e
validadores HTTP existem no contrato, mas o conector Greenhouse atual nao os
preenche porque a listagem usada nao os fornece ao adaptador.

O coletor normaliza somente campos explicitos e preserva o conteudo original permitido ou seu hash. Enriquecimento por IA sera um processo posterior, versionado e reexecutavel, sem acesso a ferramentas ou autoridade para alterar politicas.

A coleta central usara planos de cobertura derivados da demanda agregada. Fontes publicas compartilhadas poderao ser centrais; fontes autenticadas, personalizadas ou restritas exigirao fluxos especificos por usuario e permissao.

### 3.2 Estado minimo do usuario

Disponibilidade da publicacao, avaliacao de matching e decisao pessoal sao dimensoes independentes. O relacionamento inicial usa `NEW`, `SAVED`, `INTERESTED` ou `IGNORED`.

Uma candidatura manual cria um recibo `ManualApplication` minimo com usuario,
oportunidade, publicacao, canal e instante. `APPLIED` e uma projecao derivada da
existencia de um ou mais recibos. Canais diferentes nao sao consolidados
destrutivamente. A maquina detalhada de candidatura atualmente modelada em
memoria e exploratoria, nao faz parte do contrato persistente do MVP e devera
ser reavaliada antes de qualquer migration.

### 3.3 Importacao manual

A importacao manual e um adaptador permanente. Conteudo informado pelo usuario e
sua URL de proveniencia entram no mesmo pipeline canonico das fontes futuras.
Essa entrada e privada por construcao e nao contamina o catalogo compartilhado.
A URL armazenada e somente proveniencia e nao e acessada. Qualquer acesso remoto posterior devera validar
destino privado, autenticacao, redirecionamentos, limites e politica da fonte.

O campo atualmente chamado `idempotency_key` funciona como a identidade logica
estavel da publicacao manual dentro do escopo do usuario. Ele nao representa a
chave de retry de uma futura requisicao HTTP; a API devera separar esses dois
conceitos e usar um nome como `manual_posting_key` no contrato externo. Repetir
o mesmo payload nao cria registros; alterar conteudo ou proveniencia cria uma
nova `SourcePostingObservation` e atualiza atomicamente o ponteiro da
publicacao. O arquivo local original permanece fora do banco, com referencia
relativa e hash do artefato preservados.

### 3.4 Profile versionado

`User` e o proprietario dos dados privados e guarda somente os identificadores das versoes atuais. Seu nome de exibicao pertence a conta e nao e sincronizado pelo curriculo; `ResumeContent.candidate_name` registra separadamente o nome declarado no artefato. `ResumeVersion` e `PreferenceVersion` sao snapshots imutaveis com UUID proprio, numero sequencial, ator, instante, origem e hash do conteudo estruturado.

O arquivo original permanece fora do repositorio e nao e incorporado silenciosamente ao snapshot. A importacao local calcula um hash exato do artefato bruto e hashes semanticos independentes para curriculo e preferencias. Assim, a auditoria distingue representacao de conteudo estruturado sem persistir o arquivo original. Datas profissionais aceitam precisao anual quando o mes nao estiver comprovado; o sistema nao completa datas ausentes. O adaptador textual atual aceita somente UTF-8 em `.txt`, normaliza quebras de linha e exige uma raiz local permitida.

Idempotencia e relativa a versao ativa: repetir conteudo, fonte e ator nao cria versao. Restaurar A depois de B cria uma nova versao C; o mesmo conteudo recebido de outra fonte ou ator tambem cria versao para preservar proveniencia. Um recibo separado para tentativas sem mudanca nao foi criado porque ainda nao existe consumidor desse dado.

`ProfileRepository` permanece unico porque os casos de uso atuais tratam `User` e suas versoes como uma unica fronteira transacional. Separar tres repositorios agora aumentaria coordenacao sem permitir transacoes independentes demonstradas; a decisao devera ser revista se os padroes de acesso divergirem. O contrato usa erros explicitos de conflito, concorrencia e referencia, evitando que erros do futuro ORM vazem para a aplicacao.

O UUID e a identidade da versao. O numero sequencial serve para exibicao e
ordenacao. O caso de uso bloqueia a linha do usuario com `SELECT FOR UPDATE`,
calcula o proximo numero, insere a versao, atualiza o ponteiro ativo e confirma a
transacao. `UNIQUE(user_id, version_number)` permanece como defesa final. A
`revision` registra a evolucao do estado, mas nao participa do mecanismo normal
de escrita concorrente.

As implementacoes PostgreSQL e em memoria obedecem a mesma porta de Unit of
Work. A primeira usa transacao SQL; a segunda trabalha sobre uma copia e publica
o estado somente no commit. Uma falha intermediaria em `import_profile` causa
rollback total nos dois adaptadores. Erros de SQLAlchemy e Psycopg sao traduzidos
para a taxonomia de Profile, e retries futuros serao permitidos somente para
falhas transitorias explicitamente classificadas.

As preferencias incluem alvos de cargo e tecnologia, criterios obrigatorios, desejaveis e de exclusao, localidades, modalidades, senioridade e contratos. `remote_brazil` representa a politica inicial aprovada, nao uma generalizacao internacional; a expansao para outros paises exigira evolucao versionada do schema quando houver caso de uso concreto.

### 3.5 Modelos canonicos e projecoes

Somente modelos com identidade, ownership e historico proprios sao canonicos.
Modelos do scorer sao projecoes descartaveis e reconstruiveis:

```text
ResumeVersion + PreferenceVersion
    -> CandidateProfileVersion

SourcePostingObservation + SourcePosting + Opportunity
    -> JobPosting

algoritmo deterministico
    -> ScoreEvaluation

ScoreEvaluation + referencias canonicas
    -> MatchEvaluation
```

Uma projecao nao possui ciclo de vida proprio e nao pode ser persistida como
segunda fonte de verdade. O dominio canonico nunca importa modelos do scorer.
Esta decisao e suas consequencias estao registradas no ADR-0005.

`MatchEvaluationInput` referencia as versoes exatas de curriculo, preferencias e
politica, o algoritmo, o instante de referencia e uma ou mais observacoes da
oportunidade. A avaliacao e append-only e possui uma chave de requisicao
separada: retry e idempotente, enquanto uma reavaliacao deliberada cria historico.

`ScoringPolicyVersion` preserva o JSON canonico completo e seu hash. O snapshot
e armazenado uma vez por versao e referenciado pelas avaliacoes. `UserJobMatch`
mantem somente o ponteiro para a avaliacao atual; a relacao das avaliacoes
reconstroi o historico sem uma lista duplicada.

Essas decisoes estao detalhadas no ADR-0007.

## 4. Estrutura de diretorios

```text
src/job_hunter/
  api/              # Rotas e contratos HTTP futuros
  application/      # Casos de uso e portas de repositorio
  domain/           # Entidades, valores, enums e invariantes atuais
  infrastructure/   # Adaptadores em memoria e PostgreSQL
  collectors/       # Porta comum e adaptadores ficticios atuais
  discovery/        # Descoberta e propostas de novas fontes
  navigation/       # Navegacao adaptativa e memoria futura
  scoring/          # Regras deterministicas e explicacoes atuais
  reports/          # Renderizacao atual de Markdown e CSV
  config/           # Carregamento e validacao atual das regras
tests/
  unit/              # Regras isoladas atuais
  integration/       # Pipeline, relatorios e CLI atuais
    postgresql/       # Migrations, transacoes e concorrencia reais
  contract/          # Compatibilidade dos coletores ficticios
  replay/            # Reproducao de navegacoes futuras
config/
  local/             # Dados reais, ignorados pelo Git
docs/                # Decisoes, produto e evolucao
  adr/               # Registros de decisoes arquiteturais
scripts/             # Operacoes locais futuras
```

Os diretorios `navigation` e `tests/replay` permanecem apenas estruturais.

## 5. Limites dos modulos

### Domain

Contera os conceitos centrais sem importar FastAPI, SQLAlchemy, HTTPX ou implementacoes de coletores. As validacoes de integridade pertencem ao dominio; validacoes especificas de transporte pertencem aos adaptadores.

Conceitos planejados:

- `User`, `ResumeVersion` e `PreferenceVersion` implementados;
- evidencia profissional validada;
- preferencias e respostas aprovadas;
- vaga normalizada;
- fonte, observacao e evidencia publica;
- informacao consolidada e conflito entre fontes;
- avaliacao de confianca;
- faixa salarial e referencia salarial;
- avaliacao e motivos de pontuacao;
- possivel duplicidade;
- transicao de status;
- registro geral de decisao automatica;
- solicitacao e decisao de revisao humana.

### Application

Orquestrara casos de uso sem conhecer detalhes de HTTP ou SQL. Casos de uso previstos:

- descobrir fontes e gerar propostas de integracao;
- selecionar a estrategia permitida de acesso;
- monitorar fontes habilitadas;
- executar navegacao publica somente leitura;
- coletar vagas;
- normalizar observacoes;
- deduplicar, consolidar e persistir;
- reconciliar informacoes publicas por campo;
- avaliar ou reavaliar vagas;
- listar prioridades;
- gerar relatorios;
- registrar decisao humana;
- importar manualmente uma URL.

### Infrastructure

Implementa adaptadores para portas definidas pela aplicacao. Os repositorios apenas armazenam, consultam e protegem unicidade, referencias e isolamento por usuario; nao calculam score, nao agrupam oportunidades e nao decidem transicoes.

O adaptador em memoria usa copias profundas e commit explicito para validar os
contratos sem compartilhar mutacoes acidentais. Ele permanece como ferramenta de
teste, sem durabilidade ou concorrencia entre processos.

Profile, Catalog, Matching e interacoes pessoais usam PostgreSQL, SQLAlchemy 2
e Alembic no fluxo persistente.
Os adaptadores armazenam snapshots JSONB versionados e mantem identidade,
ownership, hashes, ordenacao e ponteiros atuais em colunas e restricoes
explicitas. Matching preserva avaliacoes append-only e serializa somente o par
usuario-oportunidade por advisory lock transacional, permitindo que outras
oportunidades do mesmo usuario sejam processadas em paralelo. Casos de uso de
escrita coordenam transacoes por Unit of Work.
O dashboard usa um query service tipado e um adaptador de leitura PostgreSQL com
paginacao por cursor. Escopo e usuario sao aplicados na consulta, sem obrigar a
reconstrucao de agregados de escrita ou expor ORM na API.

### Collectors

Cada fonte implementara um contrato comum e versionado. O adaptador sera responsavel por converter o resultado permitido da fonte para um envelope canonico de coleta, preservando o conteudo original permitido ou seu hash quando a retencao integral nao for autorizada.

A primeira implementacao usa a Job Board API publica oficial do Greenhouse. O
conector e generico por board, mas cada instancia precisa de configuracao local,
revisao de politica e aprovacao explicita. O host e o metodo `GET` sao fixos; o
adaptador nao segue redirecionamentos, nao recebe credenciais e limita timeout,
tamanho da resposta e quantidade de registros.

O envelope `PublicCollectionBatch` pertence a aplicacao e separa registros
validos de falhas individuais. O schema JSON do Greenhouse fica privado ao
adaptador. A coleta termina antes da primeira escrita; depois cada registro e
importado em uma Unit of Work independente. Assim, uma falha remota nao altera o
catalogo e uma falha pontual de persistencia nao desfaz registros validos do
mesmo lote.

Publicacoes Greenhouse usam escopo `SHARED` e identidade
`(shared, source_id, original_id)`. Um advisory lock transacional serializa a
primeira gravacao concorrente e a restricao unica permanece como defesa final.
Uma mudanca cria nova observacao; o mesmo hash nao cria historico duplicado.
Ausencia em uma listagem nao prova encerramento e nao altera disponibilidade.
Hash do artefato remoto e hash do payload normalizado sao separados. Mudanca da
versao do adaptador reprocessa o mesmo artefato em nova observacao, preservando
a linhagem da transformacao.

O restante do sistema nao podera depender de classes especificas de LinkedIn, Gupy, Greenhouse ou qualquer outra fonte.

O contrato conceitual de saida de um coletor deve conter:

- fonte e identificador original;
- URL original;
- instante da coleta;
- datas declaradas pela fonte;
- versao do conector e do schema;
- registros coletados ou falhas individuais;
- cursor de continuacao, quando suportado;
- metadados do mecanismo de acesso permitido.

Adicionar uma fonte exigira um novo adaptador e testes de contrato, sem alteracao dos casos de uso existentes. Mudancas incompativeis no envelope exigem uma nova versao de schema e uma estrategia explicita de migracao.

Uma politica de fonte deve registrar:

- mecanismo autorizado de acesso;
- frequencia permitida;
- identificacao e versionamento do adaptador;
- campos disponibilizados;
- limitacoes conhecidas;
- data da ultima verificacao da politica.

Coletores devem ser isolados operacionalmente. Timeout, indisponibilidade ou mudanca de formato em uma fonte nao pode invalidar observacoes historicas nem impedir a execucao de conectores independentes. Falhas devem ser registradas por fonte, com data e contexto suficiente para diagnostico.

### Discovery

Contem o servico deterministico de descoberta em memoria e estrategias independentes que implementam uma porta comum.

Somente IDs presentes na allowlist da configuracao podem ser executados. Falhas sao isoladas por estrategia e nao descartam resultados produzidos pelas demais.

O incremento atual normaliza o hostname de forma conservadora, compara dominios exatos com o registro conhecido e deduplica evidencias por fingerprint. Ele nao tenta inferir automaticamente dominios registraveis.

Cada evidencia preserva estrategia, tipo, URLs, instante observado, mecanismo de acesso sugerido, capacidades e confianca. Candidatos consolidam evidencias sem confundir instancia de fonte com tipo de conector.

O resultado e uma proposta auditavel que exige revisao humana e nunca aprova nem habilita uma fonte automaticamente.

As estrategias atuais usam apenas dados ficticios `.example.test`. Descoberta em rede, agendamento e persistencia pertencem aos incrementos seguintes.

Modelos de linguagem poderao futuramente ajudar a resumir documentacao ou classificar uma proposta, mas nao terao autoridade para aprovar acesso, interpretar termos como permissao ou habilitar um conector.

Conectores genericos devem ser priorizados quando varias instancias compartilham um contrato estavel. `ConnectorDefinition` descrevera o adaptador, enquanto `SourceInstance` representara uma plataforma ou portal configurado para utiliza-lo.

### Navigation

Contera o planejador de navegacao, executor de ferramentas permitidas, avaliador de politicas, verificador de resultados e memoria de episodios. A camada sera independente de sites especificos.

O planejador podera interpretar a interface grafica e semantica e escolher a proxima acao com IA. Playwright executara somente comandos aprovados pelo avaliador de politicas, com limites deterministas antes e depois de cada acao. A IA nao tera acesso direto e irrestrito ao navegador, credenciais ou sistema de arquivos.

A navegacao sera somente leitura nesta etapa futura. Acoes como login, upload, preenchimento, envio, candidatura, aceite de termos ou mudanca de dados pertencem a outros fluxos e permanecem bloqueadas.

O seletor de estrategia avaliara disponibilidade de API oficial, feed, navegacao generica, conector existente e importacao manual. Um novo conector sera recomendado apenas com evidencia de beneficio operacional.

### Scoring

O scoring sera uma funcao deterministica do perfil validado, da vaga normalizada e de uma versao das regras. A mesma entrada e a mesma versao devem produzir o mesmo resultado.

Cada motivo de score devera conter:

- identificador estavel da regra;
- categoria;
- valor observado;
- evidencia e sua origem;
- impacto numerico;
- texto explicativo;
- indicador de revisao humana, quando aplicavel.

O resultado nao pode conter somente uma nota final. As dimensoes permanecem acessiveis separadamente para evitar que uma media esconda uma lacuna importante.

### Infrastructure

Contera adaptadores para SQLAlchemy, PostgreSQL, HTTPX, cache, agenda, relogio e logs estruturados. O dominio dependera de protocolos, nunca dessas implementacoes. PostgreSQL sera usado tambem no fluxo operacional local; adaptadores em memoria atenderao testes unitarios.

### API

FastAPI expoe os casos de uso estaveis e serve o dashboard. A camada HTTP
depende de portas de bearer e sessao, que resolvem uma credencial verificada para um
`AuthenticatedPrincipal` com usuario interno, subject autenticado e ator de
auditoria. Rotas derivam ownership somente desse principal e nunca aceitam
`user_id` do cliente como autoridade.

O adaptador local combina usuario e bearer configurados por ambiente. Ele fica
em `127.0.0.1` e usa `TrustedHost`, CSP, `no-store`, token somente em memoria e
comparacao em tempo constante. Esse adaptador permanece exclusivo de
desenvolvimento e nao e autenticacao de producao.

No modo publico, OIDC Authorization Code com PKCE substitui o bearer no
composition root sem mudar dominio ou casos de uso. O vinculo entre identidade
externa e `User` interno e persistido por `(issuer, subject)` sem usar e-mail
como chave.
Sessoes opacas possuem expiracao e revogacao server-side; somente hashes do
token e do segredo anti-CSRF chegam ao banco. O adaptador HTTP valida sessao,
origem e CSRF e emite cookies `__Host-`, `Secure` e `SameSite=Lax`. O cookie de
sessao e `HttpOnly`; o cookie anti-CSRF e legivel pelo dashboard e conferido
tambem contra o hash server-side.

Cada inicio de login cria uma tentativa OIDC curta e de uso unico. O banco
recebe somente o hash do `state`; `nonce` e verificador PKCE ficam em envelope
Fernet autenticado. O callback bloqueia e consome a tentativa antes da troca do
codigo, o que impede replay entre instancias. Discovery e JWKS usam HTTPS,
allowlist explicita, limites de tamanho e nenhum redirecionamento. A origem
publica e a callback derivam somente da configuracao, nunca de headers do proxy.
Tokens OIDC existem apenas durante a validacao no backend.

Schemas de mutacao HTTP nao sao entidades persistidas; as respostas
de leitura usam read models da aplicacao, nunca registros SQLAlchemy.

### Reports

Renderizadores receberao estruturas prontas dos casos de uso. Markdown e CSV nao recalcularao scores e nao consultarao fontes externas.

## 6. Estrategia de configuracao

Regras de negocio nao devem ficar espalhadas em condicionais. Elas serao carregadas de arquivos versionados e validados antes da execucao.

Precedencia planejada:

1. definicoes de estrutura e valores nao pessoais mantidos no repositorio;
2. configuracoes locais ignoradas pelo Git;
3. variaveis de ambiente para caminhos, ambiente e segredos;
4. argumentos explicitos do comando, quando suportados.

Uma configuracao carregada devera ter:

- versao de schema;
- identificador da politica;
- numero da revisao;
- data de vigencia;
- origem;
- validacao completa antes do uso.

O resultado da avaliacao guardara a revisao exata usada. Alterar regras nao modifica silenciosamente scores historicos; uma reavaliacao cria um novo resultado.

### Configuracao pessoal

Dados reais ficarao sob `config/local/`, que sera ignorado pelo Git. Exemplos publicados nao terao nome, contato, empregadores, historico ou pretensoes reais.

Variaveis de ambiente apontarao para os arquivos locais. Segredos futuros nao devem ser colocados em TOML versionado nem no `.env.example`.

### Configuracao de localidade

Localidades sao grupos nomeados, compostos por cidades canonicas e aliases. Os grupos formam um catalogo versionado na politica e cada usuario escolhe os seus. Regras de modalidade referenciam esses grupos, permitindo expansao sem alteracao de codigo.

UF ou pais ausentes contam como desconhecidos, nunca como divergencia.

Remoto no Brasil e uma regra independente dos grupos de cidades. Uma sede fora da regiao prioritaria nao reduz a compatibilidade quando a vaga aceita trabalho remoto no Brasil.

### Configuracao de idioma

Idiomas podem receber prioridade relativa. Nenhum idioma sera configurado como exclusao automatica por padrao.

### Configuracao de frescor

Faixas de dias produzem prioridade ou ajuste gradual. Nao existe idade maxima de elegibilidade enquanto a vaga estiver aberta. A data de publicacao desconhecida recebe uma nota neutra configuravel (`freshness_unknown`), com revisao humana opcional.

### Configuracao de fontes

Um registro declarativo de fontes definira quais conectores podem operar. Estar listado nao implica permissao automatica: a fonte precisa estar habilitada e ter um mecanismo de acesso revisado.

Cada entrada deve permitir configurar:

- identificador estavel e nome de exibicao;
- mecanismo de acesso;
- estado habilitado ou desabilitado;
- tipos de informacao oferecidos;
- limites de requisicao e timeout;
- politica de retencao do conteudo original;
- nivel de confianca inicial, sem substituir avaliacao por evidencia;
- data e responsavel pela revisao de permissao;
- versao do conector e do schema esperado.

Politicas de descoberta, monitoramento e cache ficam separadas do estado operacional. Datas de execucao, cursores e erros sao dados persistidos, nao configuracao editavel.

### Configuracao de navegacao

A politica de navegacao definira estrategia de acesso, dominios aprovados, acoes permitidas e bloqueadas, orcamentos, confianca minima, condicoes de parada, memoria e criterios de promocao.

Configuracao nao concede permissao por si so. Uma fonte tambem precisa estar aprovada no registro. Estado da sessao, decisoes e resultados pertencem ao historico operacional, nao ao arquivo de politica.

### Configuracao de retencao

A politica global definira ciclo de vida por classe de dado, simulacao, tamanho de lote, bloqueios, tombstones e reconciliacao de backups. Uma fonte podera impor prazo mais restritivo. Conflitos que nao possam ser resolvidos de modo deterministico serao bloqueados para revisao.

Prazos reais ficarao em configuracao local ignorada pelo Git. O repositorio mantera apenas valores ilustrativos desabilitados. Alterar uma politica criara uma nova versao; execucoes anteriores permanecerao ligadas a versao efetivamente aplicada.

### Configuracao de confianca

Faixas de confianca, pesos e regras de resolucao devem ser configuraveis e versionados. Uma classificacao inicial pode usar `HIGH`, `MEDIUM`, `LOW` e `UNKNOWN`, sempre acompanhada por motivos.

A classificacao deve considerar o campo avaliado. Uma pagina oficial da vaga pode ter alta confianca sobre titulo e disponibilidade, mas nao fornece uma estimativa independente de mercado. Concordancia entre fontes pode elevar a confianca, mas nao transforma repeticao em prova quando as fontes apenas reproduzem o mesmo conteudo.

## 7. Modelo conceitual de dados

### CandidateProfileVersion

Representa uma versao imutavel da fonte unica da verdade. Evidencias devem distinguir experiencia profissional, projeto, formacao, estudo e declaracao validada. Anos de experiencia permanecem ausentes quando nao houver informacao aprovada.

### JobPosting

Representa uma vaga normalizada. Deve conter identificacao interna, fonte, identificacao original, URL, titulo, empresa, localidade, modalidade, contrato, senioridade, descricao, requisitos, tecnologias, salario anunciado, publicacao, datas de coleta, status e indicadores de revisao.

### JobObservation

Registra cada observacao da fonte, incluindo instante, disponibilidade, campos originais relevantes, URL, identificador original e versao do coletor. Permite saber quando uma vaga apareceu, mudou ou encerrou.

### SourceReference

Identifica uma fonte cadastrada e sua politica de uso. Registra mecanismo de acesso, estado de permissao, revisao da politica, capacidades conhecidas e restricoes de retencao.

### ConnectorDefinition e SourceInstance

`ConnectorDefinition` identifica um adaptador versionado e suas capacidades. `SourceInstance` configura uma plataforma, empresa ou portal que usa esse adaptador. Essa separacao permite que um conector de ATS atenda novas empresas sem duplicacao de codigo.

### SourceCandidate e ConnectorProposal

`SourceCandidate` registra uma plataforma descoberta, suas evidencias, data, estrategia e confianca. `ConnectorProposal` registra analise de duplicidade, mecanismo de acesso provavel, valor esperado, esforco, riscos, conector reutilizavel e decisao humana.

### NavigationSession e NavigationDecision

`NavigationSession` representa uma tentativa limitada por tarefa, fonte, dominio, politica, tempo e quantidade de acoes. `NavigationDecision` registra observacao, alternativas, acao escolhida, justificativa, confianca, verificacoes de politica e resultado.

### DecisionAuditRecord

Envelope comum para qualquer decisao automatica. Registra decisao, resultado, motivo, alternativas, evidencias, origens, regras e versoes, confianca, ator, instante e eventual necessidade de revisao. Registros especializados, como `NavigationDecision`, `ScoreEvaluation` e decisoes de consolidacao, devem poder ser projetados nesse envelope sem perder seus detalhes de dominio.

### NavigationFailure e AdaptationProposal

`NavigationFailure` classifica causa, etapa, impacto, evidencias e recuperacoes tentadas. `AdaptationProposal` descreve uma mudanca candidata, escopo de aplicacao, riscos, casos de replay e criterios de promocao ou reversao.

### OperationalMemoryEpisode e StrategyPerformance

`OperationalMemoryEpisode` preserva uma tentativa com contexto, estrategia, versao, decisoes, evidencias, resultado, falhas, recuperacoes, custo e confianca. O registro e imutavel; correcoes e novas tentativas geram novos episodios.

`StrategyPerformance` e uma projecao reconstruivel por fonte, dominio, tipo de pagina, tarefa e versao da estrategia. Resume tentativas, sucessos, falhas classificadas, atualidade, custo e confianca sem substituir os episodios que sustentam as metricas.

### RetentionPolicy, PurgeRun e PurgeTombstone

`RetentionPolicy` define por classe de dado os prazos de uso ativo, arquivamento e expurgo, alem de bloqueios, tratamento de backup e versao aplicada. A politica efetiva pode ser restringida por uma fonte especifica.

`PurgeEligibility` representa o resultado deterministico da verificacao de dependencias. Um episodio sera elegivel somente quando a lista de dependencias estiver vazia e a verificacao estiver completa; estado desconhecido equivale a bloqueio.

`PurgeRun` registra planejamento, simulacao, lotes, resultados e falhas de uma execucao. `PurgeTombstone` preserva somente identificador ou hash nao reversivel, classe, periodo, motivo, politica, executor e instante. Ele nao contem o payload eliminado.

### LearnedNavigationRule e ValidationRun

`LearnedNavigationRule` e uma estrategia persistente, versionada e limitada a um contexto equivalente. `ValidationRun` registra fixtures, episodios reproduzidos, invariantes, resultados, regressao e ambiente usados antes da promocao.

### EvidenceClaim

Representa uma afirmacao extraida de uma observacao, como titulo, localidade, modalidade, salario anunciado ou estado da vaga. Deve ligar o valor original ao valor normalizado, ao campo correspondente e a sua `SourceReference`.

Uma evidencia e imutavel. Correcao de parser, nova coleta ou mudanca na pagina produz uma nova evidencia em vez de alterar silenciosamente a anterior.

### ConfidenceAssessment

Classifica a confianca de uma evidencia ou fato consolidado. Registra faixa, motivos, regra e revisao utilizadas, instante da avaliacao e ator responsavel. A avaliacao pode mudar sem apagar a anterior.

Faixas conceituais iniciais:

- `HIGH`: evidencia direta, atual e suficientemente completa para o campo;
- `MEDIUM`: evidencia rastreavel, mas indireta, parcial ou dependente de confirmacao;
- `LOW`: evidencia antiga, incompleta ou com conflito relevante;
- `UNKNOWN`: ainda nao ha base suficiente para classificar.

### ConsolidatedFact

Representa a visao atual de um campo consolidado. Aponta para evidencias favoraveis e conflitantes, regra de resolucao, confianca resultante e data da consolidacao.

O valor consolidado e uma projecao reconstruivel, nao a unica copia do dado. Mudancas na regra podem gerar uma nova projecao sem perder a decisao anterior.

### SourceSyncState

Mantem estado operacional independente para cada instancia de fonte:

- `last_attempt_at`;
- `last_remote_success_at`;
- `last_not_modified_at`;
- `last_data_change_at`;
- `last_cache_hit_at`;
- `next_allowed_at`;
- `last_error_at` e resumo do erro;
- `consecutive_failures`;
- cursor confirmado.

Atualizacoes devem ser atomicas. Um lote parcial nao pode avancar o cursor alem da ultima pagina persistida com sucesso.

### CacheEntry

Representa uma resposta reutilizavel com chave normalizada, fonte, instante de obtencao remota, expiracao, validadores HTTP, politica aplicada e indicador de conteudo permitido. Segredos e cabecalhos de autenticacao ficam fora da chave e do valor persistido.

### SalaryReference

Usa um tipo obrigatorio:

- `CANDIDATE_EXPECTATION`;
- `MARKET_ESTIMATE`;
- `JOB_ADVERTISED`.

Cada referencia deve informar, quando disponivel, moeda, periodo, faixa, regime, localidade, senioridade, origem e data. Estimativas de mercado tambem exigem fonte consultada e aviso de que nao representam uma oferta.

### ScoreEvaluation

Armazena dimensoes, motivos, recomendacao, revisao das regras e instantes da avaliacao. Resultados futuros calibrados com dados reais nao devem sobrescrever a heuristica que originou uma decisao anterior.

### StatusTransition

Registra estado anterior, novo estado, data, ator e motivo dentro de uma dimensao explicita. Disponibilidade da publicacao, estado do matching e decisao pessoal do usuario nao compartilham a mesma maquina. Uma publicacao encerrada sai da fila ativa sem apagar seu registro.

## 8. Descoberta, navegacao, monitoramento e cache

### Sequencia do primeiro fluxo real

O primeiro fluxo real seguira a ordem registrada no roadmap:

1. versionar usuario, curriculo e preferencias;
2. introduzir PostgreSQL, migrations e Unit of Work;
3. persistir o catalogo canonico e importar uma vaga privada;
4. executar matching deterministico e auditavel;
5. disponibilizar FastAPI e dashboard para concluir o MVP pessoal;
6. integrar uma primeira fonte permitida com sincronizacao manual;
7. automatizar sincronizacao por scheduler e workers;
8. adicionar autenticacao e controles operacionais para o MVP publico.

A sincronizacao por scheduler e worker one-shot foi habilitada na Etapa 8A, e a
reavaliacao assincrona de matching na Etapa 8B. IA em shadow mode, segundo
conector e Playwright entram depois desse fluxo. A descoberta ficticia ja
implementada permanece como fundacao, mas nao habilita fontes nem antecipa
navegacao.

### Descoberta configuravel

Cada estrategia de descoberta implementara uma porta comum e retornara candidatos normalizados. O scheduler executara continuamente as estrategias habilitadas conforme frequencias configuraveis. Estrategias podem ser ativadas, pausadas e agendadas sem alterar o fluxo de coleta de vagas.

O processo previsto e:

1. Executar estrategias permitidas dentro de seus limites.
2. Normalizar dominio, nome, tipo de plataforma e ATS provavel.
3. Comparar o candidato com `SourceInstance` e propostas anteriores.
4. Reunir URLs e evidencias da descoberta.
5. Classificar confianca e potencial de cobertura.
6. Gerar ou atualizar uma proposta, sem habilitar acesso.
7. Apresentar beneficio, custo, riscos e proximo passo para decisao humana.

Uma proposta rejeitada ou pausada permanece registrada para evitar sugestoes repetidas sem nova evidencia relevante.

### Selecao da estrategia de acesso

O sistema usara uma politica configuravel para escolher entre:

1. API oficial ou feed permitido;
2. navegacao generica por IA em pagina publica permitida;
3. conector generico existente;
4. conector dedicado;
5. importacao manual.

API e feed oficiais continuam preferidos por estabilidade e eficiencia. Na ausencia deles, a navegacao por IA e Playwright reduz a necessidade de criar conectores especificos para cada pagina. Um conector dedicado sera promovido quando metricas mostrarem volume recorrente, alto custo de navegacao, latencia, falhas repetidas, necessidade de dados estruturados ou reutilizacao em varias instancias.

### Navegacao adaptativa

O ciclo de navegacao planejado e:

1. Carregar tarefa, fonte, politica e limites.
2. Observar pagina, dominio, estado e sinais de risco.
3. Gerar alternativas de baixo risco.
4. Avaliar cada alternativa por regras deterministas.
5. Executar uma acao permitida.
6. Verificar resultado, invariantes e confianca.
7. Registrar a decisao e continuar, recuperar ou interromper.

Pequenas mudancas de interface poderao ser tratadas por elementos semanticos, rotulos, estrutura, URLs, dados estruturados e relacoes entre conteudos, em vez de depender somente de seletores frageis.

Adaptacao automatica durante a sessao sera aceita apenas quando:

- o dominio continuar autorizado;
- a acao for somente leitura e reversivel;
- nao houver CAPTCHA, login ou escrita;
- os campos extraidos conservarem proveniencia;
- invariantes da tarefa forem satisfeitos;
- a confianca permanecer acima do limite;
- o orcamento de acoes, tempo e requisicoes nao for excedido.

### Aprendizado controlado

Episodios bem-sucedidos e falhos formarao a memoria operacional e um conjunto de avaliacao. A memoria armazenara padroes contextuais, nao instrucoes globais irrestritas.

Antes do planejamento, uma porta de memoria recuperara episodios equivalentes e projecoes de desempenho. O seletor inicial usara regras deterministicas para ponderar equivalencia de contexto, atualidade, taxa de sucesso, falhas, confianca e custo. A decisao devera referenciar os episodios consultados e explicar como influenciaram a escolha.

Depois da execucao, o novo episodio sera anexado e as projecoes serao recalculadas. O dado original nao sera sobrescrito. Retencao, expiracao e reducao de peso de memorias antigas serao configuraveis.

Uma recuperacao pode ser usada apenas na sessao atual quando verificavel. Para virar uma regra persistente, deve passar por replay, fixtures sanitizadas ou sinteticas, verificacao de politicas, regressao e, quando possivel, shadow mode ou ambiente de teste.

Promocoes de regras serao versionadas e reversiveis. Resultados antigos permanecerao ligados a versao efetivamente usada.

Quando todas as recuperacoes seguras falharem, sera criado um diagnostico com causa, evidencia, impacto, opcoes consideradas, solucao recomendada e resultado de eventual validacao em teste. Intervencao humana sera solicitada apenas quando nenhuma continuacao automatica permanecer segura e confiavel.

### Retencao e expurgo

Uma porta de retencao calculara a politica efetiva por classe de dado e fonte. O mecanismo de recuperacao consultara apenas memorias ativas; arquivamento e expurgo serao executados por jobs separados para que falhas de limpeza nao afetem a navegacao.

O fluxo de expurgo sera:

1. selecionar candidatos pelo relogio injetavel e pela versao da politica;
2. construir o grafo de dependencias e aceitar apenas candidatos sem nenhuma dependencia;
3. produzir e persistir uma simulacao;
4. executar lotes idempotentes em transacoes curtas;
5. gravar tombstones e metricas sem copiar o payload removido;
6. reconciliar replicas e backups conforme sua politica de ciclo de vida.

Integridade referencial sera verificada novamente antes de cada lote para evitar corrida entre simulacao e exclusao. Conflitos de politica, dependencias desconhecidas ou falhas de reconciliacao interrompem somente o lote afetado e geram revisao, sem transformar uma exclusao parcial em sucesso.

### Monitoramento por fonte

Na Etapa 8A, cada invocacao do scheduler avalia uma instancia habilitada e cria
no maximo um job idempotente. O ambiente executa periodicamente esse comando,
por exemplo com cron ou `CronJob`. O worker reivindica no maximo um job e nao
mantem transacao aberta durante HTTP ou importacao.

A fila transacional usa PostgreSQL, `FOR UPDATE SKIP LOCKED`, leases
persistentes e recuperacao de leases expirados. A agenda e serializada por
fonte e coalesce novas janelas enquanto existir um job nao terminal da mesma
fonte. Tentativas, resultado, retry, backoff e jitter sao auditaveis. A
indisponibilidade de uma fonte abre falha apenas para aquela instancia.

APIs oficiais e feeds publicos tem precedencia. Consultas incrementais, cursores e filtros estaveis devem ser usados quando suportados para reduzir trafego e latencia.

O sistema diferenciara tentativa, sucesso remoto, resposta sem alteracao, mudanca detectada e uso de cache. Essa distincao sera exibida em diagnosticos e relatorios operacionais.

Ainda nao existe heartbeat durante um lote. O lease deve exceder o timeout HTTP
e o tempo esperado de importacao; heartbeat sera introduzido se a duracao ou o
volume observado exigirem renovacao segura.

### Invalidacao e reavaliacao de matching

Uma avaliacao atual e comparada a um `MatchDependencySnapshot` reconstruivel.
O snapshot referencia as versoes ativas de curriculo e preferencias, a politica
de scoring, o algoritmo, as observacoes atuais da oportunidade e a regra de
frescor aplicavel. O instante bruto nao participa do hash; o tempo invalida o
resultado apenas ao atravessar uma faixa configurada de frescor.

O scheduler recebe `user_id`, pagina somente seus `UserJobMatch` existentes e
agenda as relacoes cujo hash mudou. Ele nao lista usuarios, nao combina todo o
catalogo com todos os perfis e nao cria matches iniciais. Cada job preserva a
avaliacao anterior, o hash esperado e as causas explicitas da invalidacao.

Jobs e tentativas de reavaliacao usam tabelas e portas proprias. Eles
compartilham apenas o contrato de lifecycle operacional com a sincronizacao de
fontes: claim com `SKIP LOCKED`, lease recuperavel, retry limitado, backoff e
jitter. No maximo um job nao terminal pode existir por usuario-oportunidade.

Antes do scoring, o worker reconstrui as dependencias mais recentes. O caso de
uso de Matching confirma novamente o hash sob o advisory lock da identidade e
mantem locks compartilhados no usuario, nas publicacoes e na oportunidade ate o
commit. Avaliacoes concorrentes podem ler as mesmas dependencias; uma escrita no
mesmo perfil ou vaga aguarda. Mudanca na composicao da oportunidade durante a
aquisicao gera erro transitorio. O request id deterministico por snapshot
permite recuperar uma avaliacao ja persistida sem criar outra se o worker cair
antes de concluir o job.

### Cache

O cache operacional e acessado por uma porta independente. A implementacao
atual persiste no PostgreSQL apenas o `PublicCollectionBatch` normalizado,
recriavel e sem credenciais. A chave inclui fonte, hash da configuracao, versao
do adaptador e versao do schema. TTL e expurgo sao configuraveis por fonte.

Uma leitura do cache e registrada como tal e preserva o instante da coleta
remota original. Ela nao atualiza `last_remote_success_at`.

Comportamentos futuros:

- chave composta por fonte, endpoint, consulta normalizada, pagina e escopo nao secreto;
- TTL configuravel e invalidacao por mudanca de regras ou schema;
- uso de `ETag` e `If-None-Match` quando suportado;
- uso de `Last-Modified` e `If-Modified-Since` quando suportado;
- identificacao explicita de resposta vinda do cache;
- preservacao do instante da ultima verificacao remota;
- opcao `stale-if-error` somente quando permitida e claramente sinalizada;
- nao armazenamento quando a politica ou os termos proibirem retencao;
- metricas de acerto, expiracao, revalidacao e economia de requisicoes.

Cache reduz consultas repetidas, mas nao substitui persistencia de evidencias. Uma resposta cacheada reutiliza uma observacao remota existente; nao cria uma falsa confirmacao de atualidade.

### Envelope de auditoria

Toda decisao automatica sera registrada por um envelope comum com:

- motivo, alternativas e resultado;
- referencias para as evidencias utilizadas;
- regras, politicas e versoes aplicadas;
- nivel de confianca e justificativa;
- origem, URL e datas das informacoes;
- ator, componente e instante;
- recuperacao, revisao humana ou proximo passo, quando aplicavel.

O envelope nao substitui os modelos especificos de navegacao, scoring, descoberta ou consolidacao. Ele fornece uma visao transversal para depuracao e permite reconstruir a cadeia entre observacao, decisao e efeito.

## 9. Consolidacao e resolucao de conflitos

A consolidacao opera sobre vagas possivelmente equivalentes depois da deduplicacao. Ela nao deve misturar automaticamente publicacoes apenas porque titulo e empresa se parecem.

Regras iniciais de resolucao:

- comparar evidencias por campo, nunca escolher uma fonte global para toda a vaga;
- preferir evidencia direta e recente para disponibilidade e dados anunciados;
- preservar salario anunciado separado de estimativas de mercado;
- nao preencher datas, modalidade ou localidade ausentes por suposicao;
- mostrar valores divergentes quando a regra nao produzir uma decisao segura;
- exigir revisao humana para conflitos criticos;
- recalcular a projecao quando chegar evidencia mais recente, preservando o historico.

Datas distintas devem ser mantidas:

- `source_published_at`: data declarada pela fonte;
- `observed_at`: instante em que o sistema observou o valor;
- `retrieved_at`: instante tecnico da resposta coletada;
- `last_verified_at`: ultima confirmacao do mesmo estado;
- `valid_from` e `valid_until`: validade conhecida, quando informada.

O relatorio futuro deve permitir abrir as URLs originais e entender por que uma evidencia venceu ou permaneceu em conflito.

## 10. Priorizacao planejada

A ordenacao futura combinara dimensoes configuraveis, mantendo seus resultados separados:

- natureza do trabalho;
- aderencia direta;
- competencias transferiveis;
- localidade e modalidade;
- senioridade;
- frescor;
- riscos e lacunas;
- idioma;
- disponibilidade confirmada da vaga.

Regras negativas fortes exigem uma evidencia igualmente forte. Stack diferente, descricao em outro idioma, salario ausente e idade elevada nao sao causas isoladas de descarte.

O indicador inicial de potencial de entrevista sera heuristico e identificado dessa forma. Uma probabilidade calibrada depende de volume suficiente de candidaturas, entrevistas e resultados observados.

## 11. Deduplicacao futura

A deduplicacao usara sinais progressivos:

- identificador original dentro da fonte;
- URL canonica;
- empresa e titulo normalizados;
- localidade e modalidade;
- similaridade de descricao;
- periodo de publicacao.

Casos incertos serao marcados como possiveis duplicidades. A consolidacao preservara todas as fontes e URLs observadas.

## 12. Persistencia operacional

PostgreSQL e usado no primeiro fluxo operacional persistente, inclusive no
desenvolvimento local por Docker Compose. SQLAlchemy 2 implementa os adaptadores
de Profile e Catalog, e Alembic controla migrations. SQLite nao e referencia do
fluxo operacional; mapas em memoria continuam atendendo testes unitarios que nao
exercitam persistencia.

Escritas de Profile, Catalog, Matching, interacoes e operacoes de fonte ou
reavaliacao sao
coordenadas por Unit of Work. A importacao
manual bloqueia o usuario para serializar a chave de idempotencia dentro do
escopo, insere observacao, publicacao, oportunidade e associacao na mesma
transacao. Repositorios permanecem orientados a agregados e invariantes de
armazenamento. Consultas do dashboard usam read models proprios, filtros e
cursor opaco, sem colocar regras de negocio no adaptador de leitura. Vagas sem
avaliacao permanecem na lista depois das vagas pontuadas.

Jobs de fonte e de matching possuem modelos e tabelas separados. Ambos usam
leases e `SKIP LOCKED`, mas nenhum repositorio operacional executa regras do
dominio. O scheduler de fontes serializa a janela por fonte; o de matching
serializa usuario-oportunidade e seleciona somente relacoes existentes. Cache
recriavel e estado duravel permanecem separados.

As migrations seguem roll-forward como estrategia principal. Downgrade sera
implementado e testado quando a transformacao for segura e operacionalmente
util, sem prometer reversao automatica de operacoes destrutivas.

### 12.1 Runtime de deploy

API e tarefas operacionais usam a mesma imagem OCI imutavel. A imagem roda com
usuario numerico sem privilegios, codigo somente leitura e dependencias de
producao em versoes exatas. O artefato implantado e selecionado por digest; tags
servem apenas para descoberta no registry.

Migrations sao um job explicito anterior ao startup da aplicacao. Nenhuma
replica altera o schema ao iniciar. PostgreSQL possui ciclo de vida externo ao
container e a estrategia de mudanca do schema permanece roll-forward.

Segredos podem ser fornecidos diretamente no desenvolvimento ou por arquivos
montados usando `_FILE` no deploy. As duas formas sao mutuamente exclusivas. O
contrato nao depende de Compose: um orchestrator ou secret manager futuro pode
montar os mesmos arquivos sem alterar regras de negocio.

`/api/health` mede liveness do processo e `/api/ready` confirma acesso ao banco.
TLS termina em ingress controlado, que encaminha para uma porta ligada ao
loopback. A origem OIDC continua vindo da URL publica validada; headers de proxy
nao participam da construcao de callbacks.

### 12.2 Backup e recuperacao

Uma imagem operacional separada contem `pg_dump`, `pg_restore`, `psql` e
`age`. Ela nao recebe trafego e nao compartilha dependencias ou permissoes com a
API. O backup logico custom e criptografado em streaming para recipients
publicos; a identidade privada existe somente no processo de restauracao.

Arquivo e manifesto formam uma unidade. O manifesto registra hash do artefato,
schema, versoes e fingerprints sem URL de conexao, credenciais ou conteudo do
banco. Copia off-site, retencao e exclusao auditavel pertencem ao storage do
ambiente, pois remover caminhos arbitrarios nao e responsabilidade do produto.

Restore sempre usa um banco vazio, isolado e descartavel de verificacao, com
credencial propria. Nome seguro, confirmacao humana, ausencia de objetos e
fingerprint diferente da origem sao pre-condicoes independentes. O plaintext
existe apenas em `tmpfs`, e o restore usa uma transacao antes de validar schema,
constraints e inventario. Recuperacao real faz cutover para um banco novo
somente apos verificacao e aprovacao.

### 12.3 Bootstrap e gate de liberacao privada

O bootstrap nao possui modelo canonico concorrente. A importacao administrativa
reutiliza `ProfileService`; o vinculo deliberado reutiliza `IdentityService` e
seu Unit of Work. O adapter local aceita o `subject` apenas por arquivo privado
dentro de uma raiz permitida. A CLI nao recebe nem registra o valor original.

O preflight pertence a infraestrutura operacional. Ele observa somente
endpoints publicos, limita bytes e tempo, nao segue redirects e nao possui
credenciais. Seu resultado comprova health, readiness e a construcao segura da
requisicao OIDC, mas nao representa autenticacao concluida.

O gate final pertence ao ambiente de deploy: TLS, secret manager, login humano,
callback, sessao, CSRF, logout, cadastro fechado, graceful shutdown, backup e
restore drill geram evidencias fora do Git. Adaptadores especificos de cloud so
serao criados depois da escolha concreta do ambiente.

Historico de perfil, fontes candidatas, propostas, estado de sincronizacao, observacoes, evidencias, consolidacoes, scores, estados pessoais e decisoes humanas sera imutavel ou auditavel. Exclusao logica sera preferida quando a rastreabilidade for requisito, respeitando a politica explicita de expurgo.

## 13. Seguranca e observabilidade

- Logs serao estruturados e terao redacao de campos sensiveis.
- Tokens e credenciais virao de mecanismos locais ou secretos do ambiente.
- Arquivos locais terao orientacao de permissoes restritas.
- Conteudo de vagas sera tratado como dado nao confiavel.
- Integracoes respeitarao termos de uso e limites publicados.
- CAPTCHA ou bloqueio de acesso interrompera a operacao; nunca sera contornado.
- Decisoes criticas terao ator, contexto, data e regra aprovada.
- Conteudo original so sera armazenado quando os termos e a politica de retencao permitirem; caso contrario, serao preservados campos permitidos, metadados e hash.
- Falhas, latencia e ultima coleta bem-sucedida serao observadas separadamente por fonte.
- Cache hits nao serao contabilizados como consultas remotas bem-sucedidas.
- Chaves de cache nao incluirao tokens, cookies ou dados pessoais.
- Conteudo da pagina sera tratado como entrada nao confiavel e isolado das instrucoes do sistema.
- A politica deterministica bloqueara mudanca de dominio, escrita, envio, login, CAPTCHA e ampliacao de escopo nao autorizada.
- Logs de navegacao terao redacao de dados sensiveis e nao armazenarao credenciais ou cookies.
- Orcamentos de tempo, acoes, tokens e requisicoes limitarao loops e custos.

## 14. Dependencias

Dependencias so entram quando houver uso concreto:

- Pydantic para modelos e validacao;
- Typer para comandos locais;
- SQLAlchemy 2, Alembic e Psycopg para a persistencia implementada;
- FastAPI e Uvicorn para API e dashboard local implementados;
- HTTPX no ambiente de teste da API e, futuramente, para integracoes permitidas;
- BeautifulSoup para paginas publicas simples e autorizadas;
- Playwright para navegacao futura somente em fontes e acoes permitidas;
- PostgreSQL em producao;
- Pytest, Ruff e MyPy para qualidade.

LangGraph e modelos de linguagem ficam fora dos primeiros incrementos deterministas. A fase de navegacao avaliara o menor conjunto necessario de ferramentas e nao adotara LangGraph sem necessidade concreta.

## 15. Decisoes registradas

Os ADRs em `docs/adr/` sao a fonte autoritativa para decisoes que possuem contexto e consequencias proprias. A tabela abaixo resume decisoes complementares.

| Decisao | Motivo |
| --- | --- |
| Fluxos verticais em monolito modular | Validar resultados reais sem criar um MVP paralelo ou microservicos prematuros |
| PostgreSQL no primeiro fluxo persistente | Evitar divergencias tardias de concorrencia, tipos e migrations |
| Importacao manual permanente | Cobrir vagas sem conector usando o mesmo pipeline auditavel |
| Estado pessoal minimo | Evitar antecipar a maquina completa de candidatura e duas fontes de verdade para `APPLIED` |
| Configuracao pessoal fora do Git | Reduzir exposicao de dados pessoais |
| Regras versionadas e configuraveis | Permitir ajuste sem alterar logica central e preservar auditoria |
| Dominio independente | Evitar acoplamento com frameworks e fontes |
| Scoring deterministico inicial | Garantir teste, explicacao e repetibilidade |
| Stack e idioma nao eliminatorios | Preservar oportunidades com competencias transferiveis |
| Remoto Brasil independente de cidade | Evitar penalizacao pela sede da empresa |
| Tres referencias salariais | Impedir confusao entre expectativa, mercado e oferta |
| Vaga encerrada preservada | Manter historico e rastreabilidade |
| Evidencias imutaveis por fonte | Permitir auditoria e reprocessamento sem perda do original |
| Consolidacao por campo | Evitar que uma fonte seja tratada como autoridade para todos os dados |
| Confianca explicada por evidencia | Evitar classificacao opaca ou baseada apenas no nome do site |
| Contrato versionado de conectores | Adicionar e atualizar fontes sem quebrar casos de uso existentes |
| Isolamento de falhas por fonte | Manter o sistema util quando um site estiver indisponivel ou mudar |
| Descoberta separada de coleta | Impedir que uma sugestao ainda nao revisada seja acessada automaticamente |
| Conector separado de instancia | Reutilizar integracoes de ATS e evitar codigo por empresa |
| Estado de sincronizacao fora da configuracao | Preservar datas e cursores operacionais com consistencia |
| Cache nao confirma atualidade | Evitar registrar reutilizacao local como nova consulta remota |
| IA planeja e politica executa | Permitir adaptacao sem conceder controle irrestrito a entrada nao confiavel |
| Aprendizado contextual e versionado | Evitar generalizacao insegura de uma plataforma para outra |
| Adaptacao persistente validada | Reduzir regressao antes de promover uma estrategia aprendida |
| Conector guiado por metricas | Assumir custo de manutencao somente quando houver estabilidade ou desempenho mensuravel |
