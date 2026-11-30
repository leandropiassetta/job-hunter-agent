# Job Hunter Agent V2 | Plano de evolução arquitetural e de produto

> Reconciliado pelo [ADR-0023](adr/0023-v2-reconciliation-value-deliveries.md) em 2026-11-30.
> Este documento e referencia historica; decisoes e sequencia vigentes estao no
> ADR-0023 e em [ROADMAP.md](ROADMAP.md).

**Data:** 27/11/2026  
**Status:** proposta consolidada para revisão e implementação incremental  
**Escopo:** evolução do repositório existente, sem reescrita e sem MVP paralelo  
**Princípios:** deterministic-first, AI-augmented, source-agnostic, aprendizado operacional verificável, privacidade por padrão.

> Este documento é uma proposta de arquitetura-alvo e plano de execução. Não representa funcionalidades já entregues, autorização para provisionar recursos externos, enviar candidaturas ou alterar o roadmap automaticamente. Após aprovação, deve ser reconciliado com `AGENTS.md`, `docs/ARCHITECTURE.md`, `docs/PRODUCT_SPEC.md`, `docs/ROADMAP.md` e ADRs vigentes.

## 1. Objetivo e tese de produto

Construir um assistente de recolocação que encontre oportunidades relevantes em fontes diversas, compreenda o perfil profissional, explique a compatibilidade e reduza o esforço necessário para candidaturas de qualidade. A meta é aumentar entrevistas relevantes por unidade de tempo do candidato, não maximizar cliques ou volume de currículos enviados.

O sistema deve ser capaz de:

1. Receber currículos PDF/DOCX e preferências confirmadas pelo usuário.
2. Descobrir fontes conhecidas e novas, sem depender exclusivamente de APIs públicas.
3. Escolher o método de coleta permitido mais eficiente para cada fonte.
4. Coletar, normalizar, consolidar e manter vagas atualizadas, com proveniência.
5. Recomendar oportunidades considerando experiência real, preferências e competências transferíveis.
6. Preparar candidaturas e preencher formulários, com intervenção humana nas decisões críticas e autorização específica para envio.
7. Aprender padrões operacionais de sites e plataformas, validar e reutilizar estratégias em execuções futuras.
8. Aprender com feedback explícito e resultados observáveis sem inventar fatos, alterar políticas sozinho ou retreinar o LLM implicitamente.

**Proposta de valor:** IA para interpretar e explorar; programação convencional para repetir; memória para reutilizar; feedback para avaliar e melhorar.

**Hipótese comercial inicial:** profissionais de tecnologia no Brasil, incluindo vagas remotas nacionais e internacionais quando elegíveis. O nicho e a disposição de pagamento precisam ser validados. A arquitetura deve permitir expansão posterior sem incorporar prematuramente taxonomias de todas as profissões.

### 1.1 Não objetivos desta versão

- Garantir cobertura integral da internet ou contratação do candidato.
- Enviar candidaturas em massa, contornar CAPTCHA, bloqueios, login ou termos de utilização.
- Construir um navegador próprio, treinar LLMs ou permitir código arbitrário produzido pelo agente em produção.
- Adotar microsserviços, Kafka, Redis, Kubernetes, LangGraph ou banco vetorial externo sem necessidade demonstrada.
- Reimplementar Profile, Catalog, Matching, identidade, fila ou auditoria já existentes.

## 2. Baseline do repositório e mudanças propostas

Base documental e de código inspecionada: `job-hunter-agent(9).zip`. Referências principais ao fim do documento. Os estados abaixo descrevem a implementação/documentação encontrada, não uma nova execução dos testes.

| Capacidade | Baseline | Evolução V2 |
|---|---|---|
| Arquitetura | Monólito modular Python/FastAPI; domínio, aplicação e adaptadores | Preservar |
| Profile | `User`, `ResumeVersion`, `PreferenceVersion`, importação local e persistência | Upload privado PDF/DOCX, extração, confirmação e onboarding |
| Catalog | `SourcePosting`, `SourcePostingObservation`, `Opportunity`, `CatalogScope` | Mais fontes, evidências de campos, consolidação não destrutiva |
| Discovery | Contratos `DiscoveryStrategy`, `SourceDiscoveryStore`, candidatos, propostas e estratégia fictícia | Descoberta real permitida e persistência durável/revisão de propostas |
| Collectors | `Collector.collect(SearchQuery) -> CollectionBatch`, mocks e adaptador Greenhouse | Adaptadores de ATS, HTML estruturado, browser e roteamento por capacidade |
| Greenhouse | API pública de leitura, fonte local explicitamente aprovada | Expandir instâncias de boards aprovados e melhorar normalização |
| Matching | Scorer determinístico, avaliações append-only, snapshots e versões | Corrigir projeções e regras, seleção híbrida e enriquecimento semântico seletivo |
| Workers | Filas PostgreSQL, leases, retries, scheduler e reavaliação de matches existentes | Matching inicial automático, descoberta/coleta programadas e orçamento operacional |
| Identidade | Principal autenticado, OIDC e sessões persistentes; smoke real pendente conforme docs | Reusar; completar gates de release antes de beta externo |
| Dashboard | API, dashboard local, organização pessoal e recibos manuais | Feed, revisão de perfil, alertas, preparação e acompanhamento |
| Navegação e aprendizado | Especificação futura de Playwright, memória, replay e promoção de estratégias; diretórios estruturais | Implementar incrementalmente recipes declarativas, registro de conhecimento e recuperação |
| Candidatura | Manual persistida; máquina detalhada exploratória | Preparação assistida, execução controlada e recibo de envio confirmado |
| Deploy | Runtime e backup preparados, escolha de provedor em aberto pelo ADR-0020 | Não escolher cloud antes dos gates; avaliar alternativas e custos |

### 2.1 Correção conceitual em relação ao plano anterior

O aprendizado operacional e a descoberta de fontes **não são ideias inteiramente novas**: já constam em `PRODUCT_SPEC.md`, seções 3.3, 3.5 e 3.6. A V2 concretiza esses mecanismos, distingue memória episódica de recipe operacional e altera a prioridade de navegação: preferir contratos/receitas determinísticas validadas antes de gastar tokens em exploração genérica. Isso modifica explicitamente a ordem indicada na seção 3.5 original e exige ADR/revisão de documentação.

O ADR-0020 mantém o aceite local antes da escolha de infraestrutura. Preservar esse gate. A nova ordem das etapas posteriores é uma proposta de revisão, não uma substituição silenciosa do roadmap vigente.

## 3. Princípios e invariantes

- Domínio e aplicação independentes de HTTP, ORM, navegador, LLM e fornecedores cloud.
- Fonte descoberta, fonte autorizada, conector implementado e estratégia validada são estados distintos.
- Uma fonte não passa a ser autorizada porque a IA encontrou uma página ou porque o navegador consegue acessá-la.
- Priorizar APIs oficiais, feeds permitidos e contratos estáveis. Usar IA somente quando o ganho justificar custo e risco.
- Dados desconhecidos permanecem desconhecidos. Ausência de informação não equivale a requisito não atendido.
- Diferença de stack ou idioma não exclui automaticamente oportunidade de engenharia; vagas remotas no Brasil entram na análise conforme política de produto vigente.
- Evidências originais não são substituídas silenciosamente por inferências ou consolidações.
- `CatalogScope` é obrigatório; oportunidades públicas compartilháveis não implicam perfil, match, sessão ou candidatura compartilhados.
- Toda afirmação profissional deve ser sustentada por dado confirmado ou ser apresentada como inferência pendente de validação.
- Regras e estratégias têm versão, autoria, justificativa, evidência, política aplicada e histórico.
- Cache é recriável. Checkpoints, aprovações, estado operacional e recibos são persistentes.
- Nenhuma ação externa de envio pode ocorrer sem autorização válida e específica; na dúvida, parar.
- Evoluir por fatias verticais testáveis e reversíveis. Abstrações novas exigem necessidade concreta.

## 4. Arquitetura-alvo

Os nomes Engine abaixo representam responsabilidades dentro do monólito, não serviços separados nem obrigação de criar uma classe por Engine.

```mermaid
flowchart TD
    U[Usuário / Dashboard] --> P[Profile: upload, extração, confirmação]
    P --> PV[ResumeVersion e PreferenceVersion]
    D[Source Discovery] --> SR[Propostas e registro de fontes]
    SR --> AUTH[Política de acesso e aprovação]
    AUTH --> R[Connector Router]
    R --> A[API / Feed / ATS]
    R --> H[HTTP / HTML / JSON-LD]
    R --> B[Playwright / Browser Provider]
    R --> X[Exploração seletiva por agente]
    X --> B
    A --> C[Catalog: observação, normalização, consolidação]
    H --> C
    B --> C
    C --> M[Matching determinístico e semântico seletivo]
    PV --> M
    M --> F[Feed e alertas]
    F --> AP[Preparação da candidatura]
    PV --> AP
    AP --> EX[Preenchimento determinístico ou assistido]
    EX --> B
    EX --> REVIEW[Revisão e autorização específica]
    REVIEW --> SEND[Envio controlado]
    SEND --> TRACK[Recibo e acompanhamento]
    R --> L[Aprendizado operacional]
    X --> L
    EX --> L
    L --> V[Replay, testes, promoção e rollback]
    V --> K[Knowledge Registry]
    K --> R
    K --> EX
    F --> FB[Feedback do usuário e resultados observados]
    TRACK --> FB
    FB --> EVAL[Avaliação e revisão de políticas]
    EVAL -. política versionada aprovada .-> M
```

### 4.1 Fronteiras funcionais

| Módulo | Responsabilidade | O que não faz |
|---|---|---|
| Profile | Ingestão, extração, confirmação e versionamento | Não inventa competências ou envia candidaturas |
| Discovery | Encontra URLs, fontes, ATSs e evidências de descoberta | Não concede permissões |
| Source governance / Router | Política, estratégia elegível, seleção e orçamento | Não interpreta conteúdo profissional |
| Collectors / Navigation | Coleta e interação controlada com páginas | Não calcula score nem decide permissões |
| Catalog | Observações, normalização, deduplicação e disponibilidade | Não incorpora perfil privado em catálogo público |
| Matching | Aderência, transferência, preferências, ranking e explicações | Não submete formulários |
| Application | Preparação, revisão, execução autorizada e recibos | Não publica recipes arbitrárias |
| Adaptive Learning | Episódios, proposals de recipes, replay e promoção | Não altera políticas, código ou pesos do LLM sozinho |
| Feedback / Evaluation | Métricas, relevância, erros e resultados | Não confunde sucesso de clique com contratação |
| Operations | Filas, retries, limites, observabilidade e reconciliação | Não substitui estado de negócio por cache |

## 5. Profile Engine: onboarding econômico e confiável

### 5.1 Jornada

1. Upload de PDF/DOCX privado (texto colado como alternativa permanente).
2. Extração textual local: bibliotecas candidatas PyMuPDF ou alternativa compatível com a licença comercial; `python-docx` para DOCX. Verificar licenças antes de incorporar (PyMuPDF possui opções AGPL/comercial).
3. Parser determinístico de cabeçalhos, seções, contatos, datas, tecnologias e campos estruturados. Preservar posição/trecho de evidência e precisão das datas.
4. Detectar ambiguidade, campos essenciais ausentes, inconsistências e páginas digitalizadas. OCR local opcional apenas quando necessário; caso falhe, solicitar texto/correção.
5. Fallback semântico opcional para interpretar experiências e estruturar trechos difíceis; saída validada, sem autoridade de escrita sobre fatos confirmados.
6. Exibir formulário de confirmação e preferências: cargos, senioridade, tecnologias desejadas, região, remoto, contratos, idiomas, salário, restrições explícitas e exceções negociáveis.
7. Confirmar snapshot em `ResumeVersion` e `PreferenceVersion` via casos de uso e Unit of Work existentes. Novo upload não sobrescreve versão ativa sem confirmação.
8. Gerar primeiras recomendações e programar reavaliações quando o perfil mudar.

### 5.2 Decisão sobre IA no currículo

Não usar LLM para converter PDF/DOCX em texto, localizar e-mail, ou extrair campos já estruturados. Não construir centenas de regex para interpretar livremente qualquer currículo sem medir o custo de manutenção.

O upload ocorre com baixa frequência, portanto uma chamada de IA pequena pode ser mais econômica do que um parser semântico artesanal. Comparar três abordagens em currículos fictícios/sanitizados e formatos variados: determinística, híbrida e LLM sobre texto extraído. Medir exatidão por campo, fidelidade, tempo, correções humanas e custo. Fallback baseado em qualidade observada, não em autoconfiança do LLM.

Distinguir `EXPLICIT`, `INFERRED`, `USER_CONFIRMED` e `UNKNOWN` em evidências de extração (nomes propostos). Inferência como "provável experiência em sistemas distribuídos" não prova domínio de Kafka, anos de experiência ou senioridade.

### 5.3 Proteções

Limites de bytes, páginas, tempo e descompressão; MIME e assinatura verificados; impedir macros/execução de conteúdo; parser isolado; armazenamento privado de curta retenção conforme política; evitar logs com conteúdo; segregação de PII; enviar ao fornecedor de IA apenas trechos necessários, quando houver base legal, transparência e autorização aplicável. Hash semântico e versão de extrator para reaproveitar resultados dentro do escopo privado.

## 6. Discovery Engine: fontes conhecidas e desconhecidas

### 6.1 Separar descobrir, autorizar e coletar

Uma busca web descobre páginas e possíveis fontes, não substitui a verificação da vaga. Usar integração de busca permitida e abstraída, listas aprovadas de empresas, páginas de carreira oficiais, identificação de ATS, referências em vagas, feeds e sugestão manual. Consultas orientadas pela demanda agregada, sem expor currículos ou nomes de usuários em buscas.

Exemplos de famílias de ATS a avaliar: Greenhouse, Lever e Ashby. Um adaptador de ATS serve muitos boards; não criar um conector por empresa. Para plataformas com restrições (ex.: LinkedIn/Gupy/Indeed), usar somente modalidades permitidas/licenciadas ou importação manual. A disponibilidade pública de uma API não garante direito de coleta/republicação comercial.

### 6.2 Ciclo de vida

Reutilizar os estados de `SourceLifecycleStatus` previstos, sem duplicar a máquina existente:

`DISCOVERED -> PROPOSED -> UNDER_REVIEW -> TECHNICALLY_VALIDATED -> APPROVED -> IMPLEMENTED -> ENABLED -> ACTIVE`

`DEGRADED`, `PAUSED`, `REJECTED` conforme eventos e regras. A ordem efetiva de revisão/validação deve respeitar política: acesso técnico remoto somente dentro de escopo previamente permitido. Uma proposta pode ser validada com documentação/fixtures sem acessar domínio não aprovado.

Persistir evidências, domínio, URLs, família ATS, capacidade, método sugerido, estimativa de cobertura, custo, confiança justificada, política e restrições. A aprovação define operações e limites por fonte: leitura de vagas, preenchimento e envio são permissões independentes. Permitir revisão administrativa em lote somente com política explícita e evidência de cada fonte; descoberta não implica aprovação automática.

### 6.3 Cobertura e frescor

- Coletar fontes compartilháveis uma vez por versão/consulta necessária, não por usuário.
- Priorizar fontes por demanda agregada, qualidade, frescor, novidade e custo marginal.
- Programar exploração contínua com orçamento separado da sincronização de fontes conhecidas.
- Preservar importação manual privada de URL/conteúdo quando não houver acesso automático permitido.
- Medir recuperação de vagas em amostra de empresas e fontes auditadas, e reportar lacunas. Não prometer cobertura total de internet; páginas não indexadas, privadas ou proibidas continuam limitações.

## 7. Connector Router e conectores

### 7.1 Estratégia de roteamento

O conector é a abstração de integração com a fonte. O método de execução é uma capacidade do adaptador. Cloud Browser é infraestrutura, não uma fonte de vagas. Search API é principalmente uma estratégia de descoberta, não a mesma responsabilidade de um coletor.

```mermaid
flowchart TD
    S[Fonte autorizada e tarefa] --> Q{Contrato oficial permitido e suficiente?}
    Q -->|Sim| API[API / Feed / ATS conhecido]
    Q -->|Não| H{HTML ou dados estruturados suficientes?}
    H -->|Sim| HTTP[HTTP + parser / JSON-LD]
    H -->|Não| W{Recipe de browser válida?}
    W -->|Sim| P[Playwright determinístico]
    W -->|Não| B{Exploração por IA permitida e com orçamento?}
    B -->|Sim| I[Agente supervisionado explora]
    B -->|Não| M[Importação manual / revisão]
    I --> V{Resultado verificável?}
    V -->|Sim| C[Observação canônica + proposta de recipe]
    V -->|Não| M
    API --> C
    HTTP --> C
    P --> C
```

A sequência é uma preferência padrão, não cadeia obrigatória de tentativas. O roteador usa capacidades conhecidas, recipes validadas, custo, estabilidade e permissões. Uma receita de browser estável pode ser escolhida diretamente se os métodos mais simples forem sabidamente insuficientes. Se houver bloqueio de acesso, não experimentar outra técnica para contorná-lo. A degradação técnica só permite fallback quando a alternativa também estiver autorizada.

### 7.2 Contratos e compatibilidade

Preservar `collectors/base.py::Collector` e o envelope canônico de `application/public_sources.py`; investigar a diferença entre o contrato legado `CollectionBatch` e a integração canônica Greenhouse antes de unificá-los. Não criar segundo catálogo. `DiscoveryStrategy.discover()` e `SourceDiscoveryStore` continuam fronteiras de descoberta.

Novas portas sugeridas (pseudocódigo conceitual, não API final):

```python
class AccessPolicy(Protocol):
    def authorize(self, source, operation, target, context) -> AccessDecision: ...

class ConnectorRouter(Protocol):
    def select(self, source, task, capabilities, budget) -> ExecutionPlan: ...

class BrowserProvider(Protocol):
    def session(self, *, scope, network_policy, limits) -> AsyncContextManager[BrowserSession]: ...

class RecipeExecutor(Protocol):
    async def execute(self, recipe, context) -> ExecutionResult: ...

class KnowledgeRegistry(Protocol):
    def find_eligible_recipes(self, context) -> Sequence[RecipeVersion]: ...
    def record_episode(self, episode) -> None: ...
```

O executor devolve evidência, resultado, erros tipados e métricas. O serviço de aplicação valida e persiste, sob Unit of Work, observações e estado de execução quando aplicável. Chamadas remotas não devem permanecer dentro de transações longas. Revalidar política/lease/snapshot antes de confirmar resultados. Compatibilidade de schemas e versionamento obrigatório.

## 8. Browser Provider: local e cloud

Uma infraestrutura de navegador pode atender Discovery e Application, mas não compartilhar sessões, cookies, credenciais ou permissões entre tarefas/usuários.

```mermaid
flowchart LR
    D[Discovery / leitura] --> BP[BrowserProvider]
    A[Application / sessão privada] --> BP
    BP --> LOCAL[Chromium local + Playwright]
    BP --> CLOUD[Provedor remoto opcional]
    AG[Agente de IA] --> G[Policy Gate + ações tipadas]
    G --> BP
```

Começar com Playwright + Chromium local isolado. Browserbase e Browserless são candidatos de infraestrutura remota; Browser Use ou Stagehand são candidatos de integração agentiva (avaliar compatibilidade Python, licenças, segurança, custo e operação). Não são escolhas definitivas e não foram testados neste projeto.

O agente observa DOM, árvore de acessibilidade e, quando necessário, imagens sanitizadas; propõe ações tipadas; uma camada determinística verifica o escopo e executa. Navegação conhecida usa Playwright direto. Preferir seletores semânticos (role, label, atributos estáveis) em vez de XPath/posição visual frágil.

Cada sessão deve ter timeout, máximo de ações, páginas, downloads bloqueados por padrão, limite de bytes/tokens, política de rede, isolamento de storage e destruição ao término. Proteger CDP/URLs de conexão, controlar redirects e subrecursos; impedir acesso a rede interna, metadata cloud e endpoints administrativos. Não permitir shell, `eval` de código arbitrário, acesso a arquivos do host ou segredos pelo agente. Fluxos autenticados requerem política e sessão privada própria; CAPTCHA, MFA não automatizável ou login não aprovado pausam a execução.

Cloud somente se testes mostrarem benefício em estabilidade, capacidade, custo total ou manutenção. Provedor remoto não resolve automaticamente bloqueios, permissões ou mudanças de layout.

## 9. Catalog e normalização

### 9.1 Pipeline

`Resultado permitido -> validação -> normalização determinística -> SourcePostingObservation -> SourcePosting -> Opportunity -> matching inicial/reavaliação`

Extrair campos explícitos de JSON, JSON-LD `JobPosting`, HTML e DOM: título, empresa, localidade, país, modalidade, contrato, senioridade, URLs, datas, idioma, salário e descrição/requisitos. Usar taxonomias, aliases e heurísticas contextuais. Preservar trecho de evidência, método, versão de adaptador, hash, timestamp e confiança por campo. Evitar transformar `updated_at` em `published_at`; manter nulo quando desconhecido.

### 9.2 Deduplicação não destrutiva

Identidade de publicação permanece `(scope, source_id, original_id)`; fontes sem ID estável precisam de regra versionada de identidade, com tratamento de URLs canônicas e parâmetros que identificam a vaga. Nunca misturar escopos privados e compartilhados.

Agrupar `Opportunity` por sinais fortes: requisition ID/ATS equivalente, empresa confirmada, título, localização e similaridade de descrição. Similaridade isolada não prova identidade. Casos ambíguos ficam separados ou em revisão. Preservar todas as observações e conflitos; unmerge auditável. Definir migração/reconciliação de estados e matches antes de introduzir agrupamento persistente.

### 9.3 Disponibilidade e cache

Manter `OPEN`, `CLOSED`, `UNKNOWN` e estados já definidos no domínio. Uma falha ou ausência em lista parcial não prova encerramento. Fechar somente com evidência de encerramento ou política confirmatória versionada. Cache por fonte/consulta/escopo/versão, TTL e validadores HTTP quando suportados; não contém credenciais e não avança `last_remote_success`.

## 10. Matching Engine: corrigir antes de expandir

### 10.1 Backlog de correções prioritárias

- [ ] Auditar `application/matching_projection.py` e `scoring/scorer.py`: garantir que preferências existentes sejam projetadas e efetivamente consumidas (cargo, prioridade, senioridade, região, modalidade, contratos, salário e restrições).
- [ ] Corrigir projeção que hoje preenche `technologies=[]`, `primary_technology=None`, `relocation_required=None` por construção; preservar desconhecido quando sem evidência e preencher apenas informação confirmada.
- [ ] Melhorar normalização geográfica e campos explícitos do Greenhouse; não fabricar data de publicação.
- [ ] Criar regras contextuais para aliases ambíguos como `go` em linguagem natural, negações, requisitos obrigatórios e diferenciais.
- [ ] Revisar identidade entre `priority_score` e `interview_potential_heuristic`; não apresentar score como chance percentual de entrevista.
- [ ] Adicionar testes de sensibilidade: variar um campo por vez e verificar efeito esperado no ranking; exceções negociáveis sinalizadas.
- [ ] Reproduzir avaliação usando evidências de todas as publicações, sem assumir que a observação mais recente é a mais confiável em todos os campos.

### 10.2 Matching híbrido em cascata

1. Restrições comprovadas e política de candidatura. Separar exclusão de elegibilidade comprovada (ex.: vaga confirmadamente encerrada) de preferência, risco ou requisito desconhecido. Não excluir automaticamente stack diferente, idioma, salário ausente ou local negociável.
2. Busca de candidatos à recomendação com PostgreSQL, filtros amplos, FTS e taxonomia de competências. Manter ramo de exploração de competências transferíveis e auditoria de amostra descartada.
3. Score determinístico explicável (aderência direta, transferibilidade, preferência, senioridade, localização/modalidade, frescor, lacunas e riscos).
4. Opcionalmente, embeddings para recuperação semântica se melhorarem recall/precision em benchmark. Não tratá-los como prova de competência.
5. LLM seletivo em shadow mode: interpretação de requisitos complexos, conflitos e transferibilidade. Saída estruturada com evidências e lacunas, sem alterar ranking inicialmente.
6. Após avaliação e aprovação, integrar sinais semânticos a política de ranking versionada e recalculável; fallback determinístico se LLM estiver indisponível.

Enriquecimento de vaga compartilhável uma vez por hash semântico, versão de extrator/modelo/prompt e política de retenção; matching individual usa versões privadas exatas. Não chamar LLM para cada combinação usuário-vaga indiscriminadamente. Cache privado inclui usuário e snapshots; resultados privados não vazam para catálogo.

### 10.3 Explicabilidade

Exibir principais aderências, lacunas obrigatórias, competências transferíveis, evidências, dados desconhecidos, riscos e por que a oportunidade é priorizada. Uma nota de 90/100 não é 90% de probabilidade de entrevista. Qualquer futura estimativa probabilística exige dados suficientes e calibração por contexto.

## 11. Adaptive Learning Engine e Knowledge Registry

### 11.1 O que realmente aprende

O agente não retreina o LLM. O produto acumula conhecimento operacional e melhora a seleção de estratégias pela observação de sucessos, falhas, atualidade e custo. Existem dois artefatos distintos:

- **NavigationEpisode:** evidência histórica append-only de tentativa, observações sanitizadas, ações, resultado e métricas.
- **RecipeVersion:** fluxo declarativo validável e executável por código determinístico, limitado a plataforma, domínio/tenant, tipo de página, tarefa, política e fingerprint estrutural.

O episódio explica o que aconteceu; a recipe descreve o que repetir. Um episódio bem-sucedido não basta para promover uma recipe.

### 11.2 Ciclo de retroalimentação

```mermaid
flowchart TD
    T[Nova tarefa em fonte permitida] --> Q[Consultar Knowledge Registry]
    Q --> E{Recipe ativa aplicável?}
    E -->|Sim| RUN[Executor determinístico]
    E -->|Não| EXP[Exploração limitada por IA]
    RUN --> VAL{Invariantes atendidas?}
    EXP --> VAL
    VAL -->|Sim| OK[Resultado + episódio de sucesso]
    VAL -->|Não| ERR[Classificar falha + episódio]
    ERR --> REC{Mudança técnica recuperável e permitida?}
    REC -->|Sim| EXP
    REC -->|Não| STOP[Pausar ou revisar]
    OK --> PROP[Propor recipe se reutilizável]
    PROP --> TEST[Replay + fixtures + políticas]
    TEST --> SH[Shadow / canary permitido]
    SH --> G{Gate de promoção aprovado?}
    G -->|Sim| REG[Ativar versão e manter rollback]
    G -->|Não| STOP
    REG --> Q
```

Fluxo limitado por contador de tentativas e orçamento; sem loop infinito. `STOP` não aciona exploração alternativa se a falha for de política. Para candidaturas, replay e shadow jamais submetem formulários reais.

### 11.3 Exemplo operacional

1. Busca permitida encontra página de carreiras de empresa não cadastrada.
2. Discovery cria candidato e proposta; revisão autoriza coleta pública. O roteador tenta reconhecer ATS/JSON-LD/HTML primeiro.
3. Se a página autorizada exigir navegação desconhecida, o agente explora com orçamento e registra evidências. Identifica lista, links e paginação.
4. Uma recipe de leitura é proposta e testada com fixtures de mais de uma vaga e verificações de identidade, campos essenciais e escopo.
5. Após promoção, o próximo worker executa Playwright diretamente. Se o site mudar, classifica a falha, reverte versão ou solicita nova exploração.
6. O usuário seleciona uma vaga. O Application Engine usa uma recipe de formulário separada, se a operação for permitida, e a memória privada de respostas confirmadas. Campo novo exige interpretação/validação. Antes de enviar, exibe dados e pede autorização específica.
7. O mapeamento estrutural do formulário pode virar recipe compartilhável quando permitido e sanitizado. Respostas pessoais, sessão e recibos nunca entram nela.

### 11.4 Modelo persistente proposto

Nomes indicativos para modelagem futura; verificar entidades existentes antes de criar migrations. Preferir PostgreSQL relacional + JSONB validado.

| Entidade lógica | Conteúdo principal | Escopo |
|---|---|---|
| SourceRegistration / SourcePolicyVersion | fonte, domínio/board, operações, limites, evidência de permissão, vigência | Operacional, sem PII |
| NavigationEpisode | ID de execução, tarefa, fingerprints, recipe/política/modelo, ações sanitizadas, evidências, resultado, custo, falha | Compartilhável somente se público/sanitizado; privado quando autenticado |
| Recipe / RecipeVersion | identidade, versão imutável, schema DSL, escopo, pré-condições, ações, invariantes, evidências, estado | Compartilhado permitido ou privado |
| RecipeValidation | fixtures, replay, testes de segurança, métricas, decisão e aprovador | Operacional |
| RecipeActivation | contexto, versão ativa, timestamps, promoção, rollback | Operacional |
| StrategyMetrics | contadores por contexto, sucesso verificado, falhas, latência, custo, freshness | Agregado sem dados pessoais |
| PrivateAnswerRule | `user_id`, campo/conceito, contexto equivalente, valor aprovado, versão, validade | Privado |
| ApplicationAttempt / Authorization / Receipt | snapshots, payload hash, consentimento, tentativa e evidência de envio | Privado |
| FeedbackEvent | avaliação de relevância, correção, entrevista e origem do resultado | Privado; agregação controlada |

Não persistir chain-of-thought interno do modelo. Registrar resumo operacional de decisão, evidências, alternativas elegíveis e regra aplicada. Armazenar dados mínimos; screenshots/DOM completos apenas se necessários, permitidos e com retenção controlada. Reutilizar a política de dependências e expurgo da arquitetura original; definir proteção de dados e retenção antes de habilitar memória real.

### 11.5 Recipe declarativa (exemplo fictício)

```yaml
schema_version: 1
recipe_key: example-careers-list
version: 1
scope: shared_public
context:
  domain: careers.example.invalid
  task: collect_jobs
  page_kind: job_listing
  allowed_path_prefix: /jobs
  policy_version: example-read-only-v1
preconditions:
  - kind: expected_origin
  - kind: page_has_role
    role: main
steps:
  - action: navigate_approved_url
  - action: extract_job_links
    locator: {role: link, within: main}
    output: candidate_job_urls
  - action: validate_job_links
    max_items: 100
postconditions:
  - kind: urls_in_approved_scope
  - kind: no_write_actions
limits:
  max_actions: 10
  timeout_seconds: 30
```

Exemplo conceitual, não executável até definir schema, semântica e executor. A DSL deve possuir lista fechada de ações tipadas, limites de loops/paginação, pré e pós-condições. Proibir JavaScript/shell arbitrário, acesso a segredos, mudanças de política e envio embutido em recipe de leitura. Receitas de preenchimento usam referências tipadas a dados privados, nunca valores de usuários na recipe compartilhada. O passo de envio pertence ao executor autorizado, não à recipe aprendida.

### 11.6 Validação, promoção e seleção

Estados propostos: `DRAFT`, `VALIDATING`, `VALIDATED`, `ACTIVE`, `DEGRADED`, `PAUSED`, `RETIRED` (compatibilizar com domínio antes de implementar).

- Validar schema, origem, operações, limites e ausência de ações proibidas.
- Replay em fixtures sanitizadas/sintéticas de múltiplas variações; testar cenários negativos e mutações de layout.
- Shadow mode sem efeitos externos; canary apenas para leitura ou preenchimento autorizado sem envio.
- Comparar acurácia de extração, sucesso verificável, latência, custo e regressões com baseline.
- Promover versão por gate determinístico aprovado e auditável; inicialmente revisão humana de novas recipes. Automação futura de promoção limitada a ajustes de baixo risco em política já aprovada, nunca ampliação de permissões.
- Ativação atômica por contexto; rollback para última versão válida se ela ainda for autorizada e compatível; caso contrário pausar.
- Seleção inicial por regras transparentes (compatibilidade obrigatória + métricas com amostra mínima + frescor + custo). Não usar taxa de sucesso com uma única tentativa como evidência robusta. Adotar ML somente com dados e vantagem mensurável.
- Reutilização entre empresas do mesmo ATS exige contrato/fingerprint compatível e validação por contexto; domínio sozinho é insuficiente.

## 12. Application Engine: candidatura assistida e autonomia controlada

A coleta é leitura; candidatura é uma ação com efeitos externos. Devem usar permissões, máquinas de estado e controles de segurança distintos.

### 12.1 Fluxo

1. Usuário seleciona oportunidade ainda disponível e autorizada para o canal.
2. Gerar documento personalizado e respostas usando exclusivamente fatos confirmados; vincular cada afirmação relevante à versão do perfil. Manter original e versão derivada.
3. Usar adaptador/recipe determinística de formulário quando conhecida. Para páginas desconhecidas permitidas, agente propõe mapeamento de campos e respostas; preencher apenas dados já aprovados em contexto equivalente e campos de baixo risco sem efeito externo indevido. Detectar autosave, uploads, consentimentos e mudanças de estado: exigem política/autorizações próprias antes da interação.
4. Perguntas sobre salário, experiência, idiomas, autorização de trabalho, mudança, dados sensíveis, declarações eliminatórias e consentimentos precisam de regra privada contextual válida ou revisão explícita.
5. Mostrar destino, vaga, currículo final, respostas, declarações e mudanças; obter autorização específica de envio vinculada ao payload exato e à sessão/tarefa.
6. Revalidar disponibilidade, política, domínio, formulário, snapshot, validade da autorização e hash imediatamente antes da submissão. Mudança material invalida aprovação.
7. Executor determinístico realiza a ação autorizada uma vez. Registrar confirmação confiável, protocolo ou evidência disponível. Sem confirmação, status desconhecido e reconciliação; nunca retry cego de envio.
8. Registrar recibo e atualizar o tracker; `APPLIED` permanece derivado de recibo confirmado, preservando candidaturas manuais.

```mermaid
stateDiagram-v2
    [*] --> PREPARING
    PREPARING --> NEEDS_REVIEW
    NEEDS_REVIEW --> AUTHORIZED: aprovação específica
    AUTHORIZED --> SUBMITTING: revalidar e consumir autorização
    AUTHORIZED --> NEEDS_REVIEW: mudança / expiração
    SUBMITTING --> CONFIRMED: evidência de confirmação
    SUBMITTING --> UNKNOWN: resultado incerto
    SUBMITTING --> FAILED: falha comprovada
    UNKNOWN --> CONFIRMED: reconciliar evidência
    UNKNOWN --> NEEDS_REVIEW: falha comprovada e nova autorização
    PREPARING --> CANCELLED
    NEEDS_REVIEW --> CANCELLED
    AUTHORIZED --> CANCELLED
```

Estado acima é proposta para etapa futura; não substituir diretamente `UserOpportunityState` nem a máquina exploratória existente. Modelar autorização de uso único, locks/idempotência por tentativa e reconciliação de efeitos externos. Exactly-once não pode ser garantido unilateralmente em sites de terceiros. Bloquear duplicidade concorrente e exigir revisão antes de nova tentativa se o efeito for incerto.

### 12.2 Significado de "candidatar-se sozinho"

O agente pode preparar, navegar, interpretar e preencher grande parte do fluxo de maneira autônoma. O envio permanece controlado por autorização humana específica, conforme princípios já estabelecidos no projeto. Não assumir autorização permanente/global para enviar currículos. Autonomia de exploração não é autonomia de consentimento.

## 13. Feedback Engine: três ciclos independentes

| Ciclo | Entradas | Resultado esperado |
|---|---|---|
| Operacional | falhas, sucesso verificado, layout, custo, replay | melhor seleção e reutilização de recipes |
| Matching | gostei/ignorei com motivo, correções, lacunas, relevância humana | ajustes de preferências e propostas de política de ranking |
| Resultado de carreira | candidatura, entrevista, rejeição, oferta, origem e data | avaliação longitudinal de utilidade |

Não confundir clicar/visualizar com relevância; ausência de resposta não comprova rejeição nem baixa aderência. Não alterar perfil automaticamente com base em formulários. Feedback agregado pode orientar versão de política depois de validação offline/shadow; não treinar com rótulos frágeis ou otimizar apenas taxa bruta de aplicação. Integração de e-mail é opcional e posterior, com consentimento e escopo mínimo; inicialmente registrar resultados manualmente.

## 14. Segurança, governança e compliance

| Risco | Controle mínimo |
|---|---|
| SSRF / redirects / DNS rebinding | HTTPS, validação por requisição e resolução, política de egress, negar redes locais/privadas e metadata; aplicar também no browser remoto |
| Prompt injection em vagas/páginas | conteúdo externo como dado não confiável; agentes sem autoridade para ampliar política; validação de ações fora do LLM |
| Envenenamento de memória | quarentena de recipes, proveniência, fixtures, revisão, promoção versionada e rollback |
| Vazamento cross-tenant | `user_id` do principal, `CatalogScope`, sessões isoladas, cache privado, testes de autorização |
| Credenciais e PII | secret manager/arquivos montados, criptografia adequada, acesso mínimo, redaction, retenção e exclusão |
| Fornecedor LLM/cloud | avaliação contratual, finalidade, retenção, subprocessadores e transferência internacional conforme aplicável; consentimento/base legal |
| Coleta comercial não permitida | política por fonte e operação, termos/licenças revisados, pausa/revogação e expurgo conforme obrigações |
| Ações externas indevidas | gate determinístico, autorização específica, hash, sessão vinculada, reconciliação |
| CAPTCHA, MFA, bloqueio | parar, solicitar intervenção permitida ou usar importação manual; nunca contornar |
| Arquivo malicioso / browser inseguro | sandbox de parser/browser, limites de recursos, downloads controlados e dependências atualizadas |
| Logs com dados pessoais | redaction estruturada, acesso mínimo, sem cookies/tokens/payloads sensíveis |
| Mudança de política de fonte | bloquear novas execuções, revalidar recipes e tratar retenção/licenciamento de dados existentes |

LGPD: definir controlador/operadores, inventário de dados, finalidade, base legal, transparência, direitos de acesso/correção/exportação/exclusão, retenção e resposta a incidentes. Não presumir que consentimento é a única ou sempre adequada base legal. Consultar especialista antes do beta comercial. Preservar backup/restore, OIDC/CSRF, gestão de segredos e regras de ownership do repositório. Não registrar dados reais ou credenciais no Git.

## 15. Operações, filas e consistência

Reusar fila PostgreSQL e padrões de scheduler/worker existentes. Novos tipos de tarefa somente quando houver consumidores e limites concretos: descoberta, sync, matching inicial, reavaliação, extração/semântica, validação de recipe e tentativa de candidatura autorizada.

- Leases, retries/backoff/jitter e idempotência para tarefas seguras. Adicionar heartbeat se duração das tarefas de browser exigir.
- Matching inicial: ao importar nova oportunidade compartilhável, selecionar usuários elegíveis por filtros amplos/demanda e paginar fan-out com cursor durável. Para privada, apenas proprietário. Reutilizar mecanismo de reavaliação e identidade de snapshot; evitar produto cartesiano de usuários x vagas.
- Começar com scheduler reconciliador persistente. Introduzir outbox somente se houver necessidade de entrega transacional demonstrada.
- Checkpoint avança após persistência confirmada; falha parcial não perde registros válidos.
- Chaves de idempotência e hashes incluem escopo, versões e identidade lógica. Mudanças de perfil/política invalidam resultados conforme mecanismos atuais.
- Limites de concorrência por fonte e usuário, orçamento global, circuit breaker/pausa, dead-letter/revisão de falhas permanentes conforme necessidade.
- Separar quotas de busca, browser, LLM, coleta e candidatura. Interromper ao atingir orçamento; usar fallback determinístico seguro.
- Observabilidade: correlação de execuções, tempos, tokens, bytes, sessões de browser, erros tipados, frescor, fila, custo e sucesso por estratégia. Não logar conteúdo privado.

## 16. Controle de custo e escolha tecnológica

| Responsabilidade | Baseline / proposta |
|---|---|
| Runtime | Python >= 3.12, FastAPI, Pydantic, Typer |
| Banco e migrations | PostgreSQL, SQLAlchemy, Alembic, psycopg |
| HTTP e HTML | HTTPX, BeautifulSoup (já presentes no pyproject) |
| Currículo | parser PDF com licença compatível, python-docx; OCR condicional |
| Browser | Playwright + Chromium local; remoto opcional |
| Search | porta de busca; fornecedor a escolher por cobertura, licença e preço |
| Semântica | porta LLM independente de fornecedor, saída estruturada; embeddings/pgvector opcionais |
| Memória | PostgreSQL + JSONB, índices por contexto/fingerprint; vetor não necessário para recipes |
| Testes | pytest, mypy, Ruff, PostgreSQL real, fixtures e replay |
| Deploy | OCI, migrations separadas, segredos e backup existentes; provedor após aceite |

Não instalar toda a stack de uma vez. Avaliar licenças (incluindo bibliotecas OSS, browsers gerenciados, dados e modelos), maturidade, suporte e dependências no incremento que usar cada ferramenta.

### 16.1 Modelo de custos (medir, não presumir)

```text
Custo mensal = infraestrutura fixa
              + chamadas de busca licenciadas
              + coleta HTTP e tráfego
              + horas/sessões de browser
              + tokens de entrada/saída de LLM
              + embeddings
              + armazenamento, suporte e operação

Custo por vaga válida = custo de discovery/coleta/enriquecimento / vagas únicas válidas
Custo por candidatura confirmada = custo do fluxo de candidatura / envios confirmados
Custo por usuário ativo = custos alocados por usuário e compartilhados / usuários ativos
```

Exemplo apenas ilustrativo: 10.000 vagas únicas novas/alteradas por dia e LLM em 5% delas implica 500 análises de vaga, contra 10.000 no fluxo indiscriminado; 95% menos chamadas nessa etapa, **não** 95% menos custo total. Matching individual, tokens, browser e buscas têm custos separados. A proporção ótima depende de recall e qualidade; revisar descartes para não esconder vagas transferíveis.

Medir também custo de engenharia/manutenção de parsers e recipes. Browser/IA podem ser mais econômicos em fontes raras que não justificam adaptador dedicado; em fontes volumosas, API/receita estável tendem a ser mais adequadas. Fixar budgets e limites com base em dados de pilotos, não em preços imaginados.

## 17. Roadmap incremental proposto

Não reiniciar etapas concluídas. Antes de qualquer implementação, revisar `AGENTS.md`, roadmap, ADR-0020 e estado real da branch. Identificar alterações de decisão em ADRs; aprovar nova ordem explicitamente. Os gates abaixo são sequenciais onde há dependência de segurança, mas correções e testes podem avançar em paralelo sem duplicar implementação. Sem prazos fictícios.

| Incremento | Escopo e entregável | Critério de aceite / gate |
|---|---|---|
| V2-00 | Aceite local e reconciliação documental | Executar `docs/LOCAL_MVP_ACCEPTANCE.md` com dados reais fora do Git; registrar limitações; testes e PostgreSQL real; nenhuma contratação cloud |
| V2-01 | Corrigir matching e normalização atuais | Testes de projeção, preferências, aliases, datas, regiões e transferibilidade; nenhuma regressão de escopo/auditoria |
| V2-02 | Onboarding PDF/DOCX e preferências | Upload seguro, extração determinística, formulário de validação e persistência das versões; primeiro valor sem TOML manual |
| V2-03 | Segundo ATS e catálogo automatizado | Adaptador autorizado (Lever ou Ashby a escolher), múltiplos boards, coleta idempotente, matching inicial e dedup conservadora com rollback |
| V2-04 | Discovery real e governança | Busca permitida, propostas persistentes, revisão, roteador de fontes conhecidas/desconhecidas; descoberta não aprova fonte |
| V2-05 | Semântica seletiva em shadow mode | Benchmark de extração/matching, portas de IA, consentimento, budgets, fallback; ranking não alterado sem gate |
| V2-06 | Feed e beta local/privado de recomendação | Novas oportunidades automáticas, feedback, alertas simples, métricas, isolamento; release externo somente após gates de identidade, segurança, retenção e deploy |
| V2-07 | Browser determinístico de leitura | Playwright local, política de rede, fixtures, coleta de uma fonte autorizada sem API, falhas seguras, nenhum envio |
| V2-08 | Memória operacional e exploração seletiva | Registrar episódios, recuperar recipes, agente limitado, replay, promoção manual, segunda execução determinística e rollback |
| V2-09 | Preparação assistida | Currículo derivado com evidências, respostas confirmadas, formulário de revisão, nenhum envio automático |
| V2-10 | Preenchimento controlado e aprendizagem de formulários | Recipe de formulário separada de leitura, sandbox/simulador, detecção de autosave, agente fallback, revisão; nenhum envio real neste gate |
| V2-11 | Envio controlado futuro | Política expressa do canal, autorização de payload exato, confirmação/reconciliação, testes de timeout e duplicidade; piloto autorizado separado |
| V2-12 | Monetização e expansão | Evidência de valor e custo, termos/licenças, suporte, pagamentos e limites; avaliar cloud/browser remoto e promoção mais automatizada apenas se justificados |

**Validação comercial começa em V2-00 e continua nos demais incrementos**, não precisa esperar V2-12. Conversar com candidatos, medir relevância e testar disposição de pagamento cedo. Não transformar candidatura autônoma universal em dependência do primeiro produto vendável.

### 17.1 Primeira fatia vertical a executar

- [ ] Revisar o aceite local definido no ADR-0020 e documentar evidências reais.
- [ ] Fixar baseline do scorer com fixtures de currículos e vagas variadas, incluindo pares de stack diferente.
- [ ] Corrigir projeções e regras prioritárias de V2-01 com testes antes da mudança.
- [ ] Verificar normalização Greenhouse e executar coleta somente de fonte aprovada quando houver autorização.
- [ ] Persistir e exibir ranking correto, explicável e reproduzível no dashboard existente.
- [ ] Validar localmente com dados reais fora do Git, registrar erros e custo/tempo, decidir próximo incremento.

## 18. Estratégia de testes e critérios de aceite global

### 18.1 Engenharia

- Unitários: parser, normalização, preferências, negação, skills, regras de roteamento, DSL, políticas e invariantes.
- Contratos: respostas de APIs/HTML/browsers com fixtures e mudanças simuladas, schemas versionados e falhas parciais.
- PostgreSQL real: migrations, UoW, isolamento, idempotência, leases, concorrência, invalidação e promoção/rollback.
- End-to-end local: upload -> confirmação -> coleta permitida -> match -> feed -> preparação -> revisão. Envio apenas no simulador antes do gate específico.
- Replay: verificar que recipe aprendida executa em contexto equivalente sem LLM, falha diante de layout incompatível, não escapa da política e pode ser revertida.
- Adversarial: HTML contendo instruções maliciosas, SSRF, redirect, arquivo hostil, CAPTCHA, token vazado, tenant incorreto, recipe envenenada, resposta inventada, autorização expirada, envio incerto e retries concorrentes.
- LLM eval: exatidão por campo, evidência, falsa inferência, robustez, latência/custo, comparação offline e shadow; usar fixtures fictícias/sanitizadas.
- Testes padrão e CI sem rede externa. Smoke real somente com fontes/credenciais e autorização explícita, fora do Git.

### 18.2 Produto e qualidade (metas experimentais, não benchmarks comprovados)

Criar dataset inicial com cerca de 200 a 300 vagas e perfis variados, com classificação humana de relevância, requisitos, preferências e transferência. Separar conjuntos de ajuste e avaliação. Comparar determinístico, híbrido e semântica seletiva. Avaliar também amostra de vagas que o filtro descartou.

| Métrica | Meta inicial sugerida / interpretação |
|---|---|
| Precision@10 | >= 0,80 na amostra rotulada; reportar por perfil |
| Recall de oportunidades relevantes | estabelecer baseline e evitar regressão; medir amostra descartada |
| Tempo até primeira recomendação | < 5 minutos quando catálogo já disponível |
| Duplicidade residual no feed | < 5% em amostra auditada; medir falsos agrupamentos também |
| Vagas encerradas apresentadas como abertas | < 5% em amostra verificada |
| Fatos profissionais inventados | zero nos cenários avaliados; bloquear produção se detectados |
| Violações de acesso / envio não autorizado | zero tolerância; interromper fluxo |
| Economia de tempo percebida | >= 50% em piloto, medir tempo real quando possível |
| Reutilização determinística | % de tarefas elegíveis que usam recipe validada sem LLM; baseline antes de meta |
| Sucesso de recipe | campos corretos e invariantes satisfeitas, não apenas ausência de exception |
| Custo/latência p50/p95 | medir por estratégia, fonte e fluxo; estabelecer budgets após piloto |
| Entrevistas relevantes por usuário ativo | comparar com baseline e tempo/candidaturas investidos; não afirmar causalidade sem desenho adequado |
| Disposição real de pagamento | piloto com 20 a 30 pessoas e pelo menos 5 pagantes como hipótese inicial |

Medir cobertura em universo observável de fontes autorizadas; denominador de todas as vagas da internet é desconhecido. Em amostras pequenas, apresentar incerteza e não promover políticas por diferenças irrelevantes.

## 19. Experiência do usuário e comercialização

Primeiro produto: perfil validado, feed atualizado, explicações e alertas, organização de candidaturas e preparação progressiva. Mostrar claramente vagas não verificadas, fonte, última atualização e lacunas. O usuário não deve precisar conhecer TOML, hash, versão de recipe ou seletor de browser. Uma tela avançada de auditoria pode exibir detalhes.

Hipóteses de monetização: plano gratuito limitado; plano profissional na faixa experimental de R$ 39,90/mês; premium de R$ 79,90/mês com preparação/limites adicionais; ou passe de recolocação por período. Não aprovar preços sem custo real e entrevistas com usuários. Churn após contratação é estrutural; avaliar B2B2C com escolas, bootcamps e consultorias de carreira após validação. Não prometer emprego ou probabilidade de entrevista.

## 20. Alterações documentais e pontos de decisão

| Arquivo | Mudança após aprovação |
|---|---|
| `AGENTS.md` | incorporar invariantes deterministic-first, recipes, gates de acesso e novo sequenciamento, preservando regras de segurança e aceite |
| `docs/ARCHITECTURE.md` | documentar fronteiras, router, browser provider, memória e aplicação; distinguir implementado/planejado |
| `docs/PRODUCT_SPEC.md` | atualizar onboarding, ordem de estratégias da seção 3.5, aprendizagem e métricas |
| `docs/ROADMAP.md` | reconciliar etapas 9 a 14 e novos incrementos V2; não marcar funcionalidades futuras como concluídas |
| `docs/adr/` | ADRs incrementais de roteamento, extração, IA seletiva, browser, DSL/knowledge registry, autorização de envio e infraestrutura quando necessário |
| `docs/LOCAL_MVP_ACCEPTANCE.md` | manter gate atual; acrescentar critérios de cada fatia posterior em documentos próprios quando implementados |

Decisões ainda pendentes: segundo ATS, provedor de busca, biblioteca PDF/licença, modelo de IA e seus limites, critérios precisos de ativação de recipes, retenção, política por fonte, hospedagem/browser cloud, preço e estratégia de pagamento. Não provisionar ou contratar sem aprovação específica. Não criar dependências ou tabelas para capacidades ainda não necessárias.

## 21. Referências internas consultadas

- `AGENTS.md`: regras permanentes, estado atual, fontes/automação, isolamento e ordem aprovada.
- `docs/ARCHITECTURE.md`: diretrizes, contexto futuro, catálogo central, Profile versionado e estrutura de diretórios.
- `docs/PRODUCT_SPEC.md`: seções 3.3 a 3.8, princípios de inclusão, transferibilidade, salário, estados, perguntas críticas e sucesso.
- `docs/ROADMAP.md`: Etapas 7, 8A/8B, 9, 10 a 14 e sequência aprovada.
- `docs/adr/0010-greenhouse-public-job-board-connector.md`: política de coleta, identidade, hashes, limitações e adaptador ATS genérico.
- `docs/adr/0020-local-acceptance-before-infrastructure.md`: aceite local antes de escolha de infraestrutura.
- `src/job_hunter/collectors/base.py`, `src/job_hunter/discovery/base.py`, `src/job_hunter/domain/discovery.py`, `src/job_hunter/application/source_discovery.py`: contratos e modelos de descoberta/coletores existentes.
- `src/job_hunter/application/matching_projection.py`: projeções canônicas e campos atualmente desconhecidos por construção.
- `pyproject.toml`: stack e dependências atuais.

As decisões V2, nomes de novas portas, DSL, métricas e sequência são propostas derivadas da discussão arquitetural, não extrações literais do repositório. Não foram executados novos testes, benchmarks, validação de provedores ou alterações de código para produzir este plano.

## 22. Instrução de execução para o próximo agente de engenharia

Use este documento como arquitetura-alvo, não como ordem para implementar tudo. Leia os arquivos normativos do repositório e inspecione o código real antes de cada incremento. Identifique conflitos, proponha ADRs, verifique gates, implemente uma fatia por vez e preserve contratos existentes. Não reescreva módulos funcionais, não introduza dependências sem uso e não declare capacidades entregues sem evidências.

Para cada incremento, entregar: objetivo, estado encontrado, arquivos/contratos afetados, decisões e alternativas, invariantes, implementação mínima, testes e comandos realmente executados, resultados, limitações, custos/riscos, documentação atualizada e próxima decisão. Não acessar sites externos, provisionar recursos ou realizar candidaturas sem autorização aplicável. O primeiro trabalho é V2-00/V2-01, não o agente universal de navegador.

**Critério final:** ampliar oportunidades relevantes e reduzir trabalho/custo de forma verificável, preservando verdade, privacidade, segurança e controle do candidato.
