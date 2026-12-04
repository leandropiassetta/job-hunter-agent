# 22B - Onboarding em tres etapas e explicacoes (UI/UX da 10E)

- Status: `DONE` (aprovada na chamada 5 de 6; publicada em `f3a8033` com CI verde: push 47338184075, PR 47338191328)
- Branch: `agent/saas-mvp`
- Base: `11f1e9e09a2e2209a6784937f814049ee8926d9f` (22A concluida: ultimo SHA
  aprovado `bbcfba4` mais o commit somente de evidencias, CI verde)
- Candidato atual: `b4956f739fe7ab9069b6427c458ee7b45e913767`
- Ultimo SHA aprovado: `b4956f739fe7ab9069b6427c458ee7b45e913767`

## Objetivo e autorizacao

Implementar a 22B do plano
[2026-12-03-ux-onboarding-dashboard.md](../superpowers/plans/2026-12-03-ux-onboarding-dashboard.md)
(secao "22B" e correcoes 1 a 10). Somente frontend: contratos da API, matching,
politica de scoring, criterios de localizacao, seguranca e backend inalterados.

- 2026-12-03 (Missao 22): o Product Owner autorizou 22A e 22B antes de retomar
  a 10E, com rascunho do onboarding somente em memoria e aviso ao sair;
  orcamento de ate 4 chamadas na 22B (plano, candidato, delta e reserva); push
  e CI apos `APPROVED`.
- 2026-12-03 (Missao 22, depois da 22A): o Product Owner autorizou uma
  consulta unica aos dados publicos oficiais do IBGE para gerar o catalogo
  local de UFs e municipios (requisitos na secao "Catalogo de localidades") e
  a 22C depois da 22B aprovada e com CI verde, seguida da retomada da 10E.
  Preservou o orcamento autorizado.
- 2026-12-03 (Missao 22): depois da chamada 1 perdida por `WORKTREE_CHANGED`
  (erro do executor) e da recusa da ferramenta em seguir no mesmo ledger, o
  Product Owner decidiu retomar com novo ledger (`ledger-missao-22b-r2`,
  `prior_calls` 1) e ampliou o limite da 22B de 4 para 5 chamadas, repondo a
  reserva.
- 2026-12-03 (Missao 22): a chamada 3 falhou antes de revisar
  (`PROCESS_FAILED`: limite de uso da conta do Codex, liberado as 19:10
  locais). O Product Owner decidiu repetir a revisao do candidato depois desse
  horario com novo ledger (`ledger-missao-22b-r3`, `prior_calls` 3) e ampliou
  o limite da 22B de 5 para 6 chamadas.
- Gatilhos de revisao do plano (secao 5 do workflow): dados pessoais no
  rascunho e mudanca na forma de gravar evidencia de competencia.

## Especificacao

### Perfil em tres etapas (`ProfileForm` reorganizado)

- Um unico rascunho (`Draft`, estado React) para as tres etapas; Voltar,
  Avancar e o indicador de etapas trocam somente a etapa exibida, nunca o
  rascunho. Etapa 1: curriculo e identificacao (upload existente como ponto de
  partida, texto do curriculo, resumo, nome, pais, UF, cidade, regiao). Etapa
  2: competencias, experiencias e idiomas dominados. Etapa 3: objetivos e
  preferencias (cargos, tecnologias, senioridade, contratacao, modalidades,
  idiomas aceitos nas vagas).
- "Salvar perfil" fica disponivel em todas as etapas e grava pelo endpoint
  existente (versionado). Validacao por campo (padrao da 22A); se o primeiro
  erro estiver em outra etapa, essa etapa e aberta e o foco vai ao campo.
- Estado do rascunho: "Alteracoes nao salvas" quando o payload do rascunho
  difere do payload da ultima versao carregada ou gravada; "Sem alteracoes"
  caso contrario. Nunca "salvo" para algo que so esta em memoria.
- Saida com alteracoes nao salvas: `beforeunload` enquanto houver diferenca;
  troca de secao no menu e "Sair" pedem confirmacao (`window.confirm`). Nada do
  rascunho vai para `localStorage`, `sessionStorage` ou IndexedDB.

### Preservacao exata (F22B-003)

- `toPayload(draft, baseline)`: os valores carregados viajam no rascunho; o
  `baseline` (rascunho como carregado) so decide o que mudou. Cada campo cujo
  valor normalizado e igual ao valor normalizado do `baseline` e serializado
  com o valor carregado, byte a byte; somente campos alterados passam pela
  normalizacao do formulario (aparar espacos, descartar linhas em branco).
  Consequencia aceita: uma edicao que so muda espacos nas bordas ou acrescenta
  uma linha em branco nao cria versao. O nome de exibicao, enviado fora do
  conteudo versionado, tambem conta como alteracao nao salva. Campos nao exibidos sempre vao com o valor
  carregado: conquistas, educacao, `validated` dos idiomas, pretensao salarial,
  `accepted_location_group_ids` (deixa de ser exibido), `other_job_languages_auto_exclude`
  e campos desconhecidos do contrato.
- Nas colecoes (competencias, experiencias, idiomas e objetivos) a regra vale
  por item e por campo (chamada 4): cada linha do rascunho e ligada ao item
  carregado pela chave da linha correspondente no `baseline`; linha inalterada
  volta como carregada; linha editada parte do item carregado (inclusive
  chaves desconhecidas) e substitui somente os campos cujo valor normalizado
  difere do `baseline`; somente linhas novas sao normalizadas por inteiro;
  remover uma linha nao altera as demais.
- Testes de igualdade profunda: sem edicao, payload igual ao conteudo carregado;
  editando um campo, todos os outros iguais ao carregado; resumo com espacos
  nas bordas; ids de grupo de localidade que a ida e volta por texto alteraria;
  edicao de um unico campo aninhado (resumo e datas de experiencia, anos de
  competencia, idioma validado, prioridade de objetivo) com espacos nas bordas,
  valores fora das listas e chaves desconhecidas nos demais campos e itens;
  remocao de item com item novo normalizado; edicao desfeita volta a "Sem
  alteracoes".

### Catalogo de localidades (IBGE)

- Fonte: IBGE, API de Localidades,
  `https://servicodados.ibge.gov.br/api/v1/localidades/municipios?view=nivelado`,
  consulta unica em 2026-12-03T17:37Z (HTTP 200, 5571 linhas, sha256 da
  resposta `28df854e73f8664a78049fed4bd0ca281047cb69dff73ae7e3660812938feb98`).
  A resposta bruta fica arquivada fora do Git; o catalogo gerado
  (`frontend/src/catalogs/br-localities.json`, 27 UFs e 5571 municipios)
  registra fonte, data e hash.
- Condicoes de reutilizacao: nao verificadas nesta missao. As paginas de termos
  do IBGE recusaram a leitura automatizada e a leitura por outro meio nao foi
  permitida nesta sessao; o Product Owner confirma os termos e o registro e
  atualizado. Ate la, o catalogo cita a fonte e e usado somente para os
  seletores locais.
- Reprodutivel: `frontend/scripts/build-br-localities.mjs` gera o catalogo a
  partir da resposta salva e da data informada, sem rede; a mesma entrada gera
  o mesmo arquivo byte a byte (verificado). A atualizacao futura e manual e
  controlada (procedimento no cabecalho do script), sem atualizacao automatica.
- Identificadores oficiais do IBGE (UF e municipio) sao as chaves internas do
  catalogo; a interface mostra nomes; os formularios continuam gravando a
  sigla da UF e o nome da cidade, como o contrato define.
- Municipios filtrados pela UF escolhida; pesquisa com ou sem acentos.
- Nenhuma chamada ao IBGE em execucao: o catalogo e um arquivo do proprio
  bundle, carregado sob demanda da mesma origem (CSP inalterado).
- Localidades existentes fora do catalogo (cidade com outra grafia, UF ou pais
  fora da lista) sao preservadas e exibidas como estao.
- Municipios do IBGE nao sao grupos de localidade do matching; nada muda nos
  grupos, nas regras de localizacao nem no scoring.

### Seletores

- Pais: lista ISO 3166-1 alfa-2 embutida, nome por `Intl.DisplayNames`
  (pt-BR); grava a mesma sigla de hoje.
- UF (quando pais = BR): seletor nativo com os nomes das 27 UFs (teclado e
  leitor de tela nativos); sigla existente fora da lista preservada.
- Cidade: combobox pesquisavel (padrao WAI-ARIA combobox com listbox e
  `aria-activedescendant`; setas, Enter, Esc e Tab) com os municipios da UF
  escolhida, busca com ou sem acentos; aceita texto livre para preservar
  valores existentes e cidades fora da lista. Trocar pais ou UF limpa a
  cidade.
- Mes e ano das experiencias por seletores (mes por nome, ano numerico).
- Formulario de importacao de vaga (`JobForm`): pais, UF e cidade com os
  mesmos componentes; idioma da vaga por lista.

### Competencias (correcao 1)

- "Onde voce usou?" substitui os dois controles atuais. Competencia nova
  comeca sem valor; salvar exige escolha (erro por campo). Opcoes: Trabalho
  (`professional`), Projeto pessoal (`project`), Estudo (`study`), Formacao
  (`education`); `validated_statement` existente aparece com seu rotulo atual.
- Trabalho mostra a confirmacao "Usei em trabalho profissional e posso
  comprovar"; so ela grava `professionally_validated = true`. Sem ela, grava
  `professional` nao validada (ADR-0026: o scorer a trata como nao
  profissional).
- Competencia carregada mantem tipo e validacao enquanto o tipo nao for
  alterado; trocar o tipo grava `false` ate nova confirmacao.

### Idiomas

- Idiomas dominados: lista de idiomas com nomes em portugues (Portugues,
  Ingles, Espanhol e outros), nivel pela lista existente (codigos atuais),
  valor existente fora da lista preservado e exibido. A projecao do matching
  ja normaliza "Ingles" para `english` (`_language_key`), entao o risco de
  ingles obrigatorio continua funcionando.
- Idiomas aceitos nas vagas: selecao multipla por codigos (pt-BR, en, es e
  outros) exibidos por nome (`Intl.DisplayNames`), separada dos idiomas
  dominados; codigos existentes fora da lista preservados.

### Objetivos

- Cargos e tecnologias como lista de itens com "Principal" (`high`) ou
  "Tambem considero" (`medium`); prioridade carregada fora dessas duas e
  mantida e exibida com seu rotulo atual ate ser trocada.
- Senioridade, contratacao e modalidades como hoje (selecao multipla).

### Explicacoes em portugues (correcao 2, F22B-002 e F22B-004)

- `explanations.ts` (funcoes puras): traduz somente textos conhecidos do
  scorer atual por padrao exato de frase (resumo, lacunas, riscos, motivos de
  revisao); valores variaveis (tecnologia, fundamento, campo, numero) sao
  copiados do texto original, nunca inferidos; enums pelos rotulos existentes.
  Ids de cargo e de fundamento so recebem rotulo quando a mesma avaliacao traz
  a regra correspondente (`direct.role.<id>`, `transferability.fundamental.<id>`).
  Texto sem padrao conhecido aparece original.
- Nao reclassifica evidencia, nao usa o sinal de `impact` (F20D-008) e nao
  compoe titulo: o titulo continua sendo a recomendacao.
- A frase composta exibida hoje a partir de `recommended_despite_stack_difference`
  ("os fundamentos transferiveis sustentam a candidatura") sai; fica somente
  um selo que nomeia o proprio campo ("Recomendada mesmo com stack
  diferente"). Teste de componente: todo item visivel das listas de
  explicacao corresponde a uma entrada da avaliacao, na mesma ordem.
- "Detalhes tecnicos da avaliacao" mostra somente o que o contrato ja traz:
  regra, impacto, explicacao e evidencias originais. O contrato nao traz as
  versoes usadas pela avaliacao; elas nao sao exibidas nem inferidas (o plano
  foi ajustado).

### Nova desde sua ultima visita (F22B-005)

- Um unico estado de visita por carga da pagina (modulo, fora dos
  componentes): o horario anterior e o corte atual sao capturados uma vez e
  reutilizados por todas as listas, remontagens e pelo StrictMode.
- `localStorage` guarda somente um horario ISO (`job-hunter.last-visit`), sem
  dado pessoal, gravado uma unica vez depois da primeira carga bem-sucedida de
  uma lista; falha antes disso nao grava; paginacao nunca regrava.
- Vagas com `first_discovered_at` posterior ao horario anterior recebem o
  selo. Sem horario anterior, nenhum selo. Sem contagem total nem progresso.

## Testes previstos

- Vitest: rascunho preservado entre etapas; preservacao exata (secao acima);
  competencia sem "Onde voce usou?" nao grava; Trabalho sem confirmacao grava
  nao validada e com confirmacao validada; trocar tipo zera validacao;
  idiomas e prioridades fora das listas preservados; dicionario de
  explicacoes (cada padrao, texto desconhecido intacto, nenhum item sem
  origem) e teste de componente das listas; estado de visita (remontagem,
  StrictMode, falha inicial, paginacao); gerador do catalogo (determinismo,
  validacao) e catalogo versionado (27 UFs, ids coerentes com a UF, fonte);
  busca com e sem acento filtrada pela UF.
- Contratos gerados e `check:generated` sem diff; gates Python inalterados.
- E2E local com dados ficticios: 20B e 20C adaptados, onboarding completo por
  teclado (inclusive os combobox), 360, 768, 961, 1024 e 1440 px sem rolagem
  horizontal.

## Implementacao

- `profileDraft.ts`: `toPayload(draft, baseline)` com preservacao exata
  (campos simples por `choose`, colecoes por `rowsOf` com mapa de campos),
  `isDirty`, `newSkill`, `setEvidenceType` e `confirmProfessional`; idiomas
  das vagas e tecnologias da experiencia como listas; `accepted_location_group_ids`
  e educacao sempre como carregados.
- `ProfileForm.tsx`: tres etapas com indicador navegavel, Voltar, Avancar e
  "Salvar perfil" em todas as etapas, foco no titulo da etapa ao trocar,
  estado "Alteracoes nao salvas" ou "Sem alteracoes", aviso de
  `beforeunload`, recarga do perfil salvo como nova referencia; competencias
  com "Onde voce usou?" e confirmacao para Trabalho; experiencias com mes por
  nome e tecnologias em chips (`ChipInput.tsx`); idiomas dominados por lista;
  objetivos com "Principal" ou "Tambem considero"; idiomas aceitos nas vagas
  por selecao multipla.
- `App.tsx`: troca de secao e "Sair" pedem confirmacao com alteracoes nao
  salvas no perfil.
- `LocationFields.tsx` (perfil e importacao de vaga), `combobox.ts`,
  `options.ts` (paises ISO, idiomas, meses, prioridades), `localities.ts` e o
  catalogo do IBGE em chunk proprio (`assets/br-localities.js`, mesma origem).
- `EvaluationExplanation.tsx` e `explanations.ts`: explicacoes no detalhe da
  vaga; selo "Recomendada mesmo com stack diferente" no lugar da frase
  composta; idioma da vaga pelo nome.
- `Opportunities.tsx` e `lastVisit.ts`: selo "Nova desde sua ultima visita".
- `formErrors.ts`: erro por campo para competencia sem resposta.

## Gates

- Frontend: `generate` e `export-openapi` sem diff, `typecheck`, 610 testes,
  `build` (bundle versionado atualizado, catalogo em chunk proprio) e
  `check:generated`.
- Python: `ruff check src tests`, `mypy src tests` (257 arquivos) e `pytest` com
  PostgreSQL obrigatorio: 1022 aprovados, 4 ignorados.
- E2E local com dados ficticios (roteiros fora do repositorio adaptados): 20B
  `problems: []` (postings=4, decisions=1, applications=1, evaluations=6/6),
  cobrindo as tres etapas, combobox de cidade so por teclado e sem acentos,
  competencia sem resposta bloqueando a gravacao com foco no campo, rascunho
  preservado ao voltar e avancar, "Alteracoes nao salvas" e "Sem
  alteracoes", confirmacao ao sair com alteracoes e nenhuma ao desfazer, e
  360, 768, 961, 1024 e 1440 px sem rolagem horizontal; 20C `problems: []`.

## Limitacoes

- Condicoes de reutilizacao dos dados do IBGE ainda nao verificadas (secao do
  catalogo).
- Textos do backend fora do dicionario aparecem como recebidos (por exemplo,
  ids de sinais como `developer-title`); mensagens de erro do servidor sem
  acento continuam como pendencia registrada na 22A.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano) | `bbcfba487807b8145b698eff88fd80506deceaff..5add84aa90ab52a9a872d6685bf64a7f832f0f7b` | `gpt-5.6-sol`, `high` | `WORKTREE_CHANGED`: o executor criou arquivos na worktree durante a chamada; veredito descartado pela ferramenta e chamada consumida. A resposta bruta foi lida somente como informacao e seus cinco pontos (F22B-001 a F22B-005) foram adotados neste plano. O candidato 5add84a nao foi publicado e saiu do historico local |
| 2 (plano) | `11f1e9e09a2e2209a6784937f814049ee8926d9f..c0d6722655c1787c83808bd3a83f4626657e405b` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F22B-001 a F22B-005 contemplados, modulos puros sem defeito material; F22B-006 (`IMPORTANT`); ledger `ledger-missao-22b-r2`; restam candidato, delta e reserva (limite 5) |
| 3 (candidato) | `c0d6722655c1787c83808bd3a83f4626657e405b..6babec3038b8197fc5d8b6f7c715e594dda823f1` | `gpt-5.6-sol`, `high` | `PROCESS_FAILED` em 4 s (limite de uso da conta do Codex), sem parecer; chamada consumida; ledger `ledger-missao-22b-r2` |
| 4 (candidato) | `c0d6722655c1787c83808bd3a83f4626657e405b..823db7123db720fd1958fa83a3e346cb2cb4abc3` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: competencia explicita, traducoes, rascunho em memoria, catalogo local, acessibilidade, CSP e matching sem mudanca coerentes; F22B-003 reaberto (`IMPORTANT`, preservacao por colecao inteira); ledger `ledger-missao-22b-r3` |
| 5 (delta) | `823db7123db720fd1958fa83a3e346cb2cb4abc3..b4956f739fe7ab9069b6427c458ee7b45e913767` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; F22B-003 confirmado corrigido nas cinco colecoes; limitacao: sandbox somente leitura, gates verificados pelas evidencias versionadas e inspecao estatica; ledger `ledger-missao-22b-r3`; a chamada 6 (reserva) nao foi usada |

## Findings

| Id | Severidade | Status | Resumo |
|---|---|---|---|
| F22B-001 | BLOCKING | `FIXED` | O commit do registro da aprovacao da 22A tambem alterou o `ROADMAP.md`; o delta `dfc2f9a..bbcfba4` foi revisado com a chamada 3 de 3 da 22A (`APPROVED`) e registrado em commit somente de evidencias. |
| F22B-002 | IMPORTANT | `FIXED` | "Versoes" nos detalhes tecnicos sem dado no contrato: retiradas do plano e deste registro. |
| F22B-003 | IMPORTANT | `FIXED` | `toPayload` normalizava campos nao editados: especificada a serializacao exata (secao "Preservacao exata"). Reaberto na chamada 4: nas colecoes a preservacao era da colecao inteira; corrigido por item e por campo, com testes de campo aninhado. |
| F22B-004 | IMPORTANT | `FIXED` | Frase composta a partir de `recommended_despite_stack_difference`: removida no plano, com teste de componente. |
| F22B-005 | IMPORTANT | `FIXED` | Marcador de visita sujeito a remontagem: estado unico por carga da pagina, gravado uma vez apos sucesso. |
| F22B-006 | IMPORTANT | `FIXED` | Orcamento inconsistente (2 de 4 e totais antigos): registro, ROADMAP e plano reconciliados com o limite de 5 e a chamada 1 consumida (`prior_calls` 1). |

## Aprendizados

- Durante uma chamada ao Codex, nenhuma alteracao na worktree, nem arquivo
  novo nao rastreado (custou a chamada 1).
- O commit que registra `APPROVED` altera somente o registro do incremento;
  `ROADMAP.md` vai no commit seguinte (custou a chamada de reserva da 22A).
- Preservacao exata precisa de teste no nivel mais fino editavel (campo de um
  item de colecao), nao so em campos de topo (custou a chamada 4).

## Proxima acao

Nenhuma neste incremento; segue a 22C
([registro](2026-12-04-ux-22c-dashboard-reads.md)).
