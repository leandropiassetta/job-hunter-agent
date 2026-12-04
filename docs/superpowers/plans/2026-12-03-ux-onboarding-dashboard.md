# UI/UX do onboarding e do dashboard (Missao 22: 22A, 22B, 22C) - Plano

Intervencao pontual de UI/UX durante a 10E (registro
[work/2026-12-03-ux-onboarding-intervention.md](../../work/2026-12-03-ux-onboarding-intervention.md)).
A direcao visual foi aprovada pelo Product Owner em 2026-12-03, com as
correcoes do parecer independente da Missao 22 incorporadas abaixo. Nao altera
matching, politica de scoring, seguranca, autenticacao nem a sequencia do
roadmap; nao ultrapassa o gate humano da 10E. Depois de 22A e 22B (e da 22C, se
autorizada) publicadas com CI verde, a 10E e retomada no ponto registrado.

## Correcoes incorporadas do parecer (Missao 22)

1. Competencia nunca e assumida como experiencia profissional: ao adicionar,
   "Onde voce usou?" comeca sem valor; salvar exige escolha explicita. A opcao
   "Trabalho" so grava `professionally_validated = true` com uma confirmacao
   propria ("Usei em trabalho profissional e posso comprovar"); sem ela, grava
   `evidence_type = professional` nao validada (o scorer ja a trata como nao
   profissional, ADR-0026). Projeto, Estudo e Formacao mapeiam para os tipos
   existentes. Competencias ja cadastradas mantem os valores atuais.
2. Explicacoes sem contradicao: o resumo da recomendacao e as evidencias
   detalhadas vem da mesma avaliacao (`strengths`, `transferable_skills`,
   `gaps`, `risks`, `review_reasons` e `score_reasons` com suas evidencias).
   O frontend so traduz textos conhecidos por `rule_id` e por padrao de motivo;
   nao cria frases com fatos novos, nao reclassifica evidencia e nao deduz
   sentido do sinal de `impact` (F20D-008). Motivo sem traducao aparece com o
   texto original. O titulo da justificativa e a recomendacao existente, nunca
   uma frase composta.
3. Voltar e avancar entre as etapas preservam tudo (um unico rascunho para as
   tres etapas).
4. A interface nunca diz que o rascunho foi salvo quando ele esta so em
   memoria: o rotulo e "Alteracoes nao salvas" ate a gravacao no servidor.
5. Recuperacao do rascunho (decisao do Product Owner, recomendacao abaixo):
   rascunho somente em memoria, aviso ao sair com alteracoes nao salvas
   (`beforeunload` e troca de secao), e gravacao real somente no servidor
   (endpoint de perfil existente, versionado). Nenhum dado pessoal em
   `localStorage`, `sessionStorage` ou IndexedDB.
6. Mobile sem conteudo cortado: 360 a 1440 px sem rolagem horizontal, textos
   longos quebram, acoes acessiveis sem zoom.
7. Acessibilidade WCAG 2.2 AA: contraste verificado por teste dos tokens nos
   dois temas, foco visivel, navegacao completa por teclado, seletores no
   padrao combobox do WAI-ARIA, erros ligados aos campos, estado nunca so por
   cor, `prefers-reduced-motion`.
8. CSP preservado (`default-src 'self'`): fontes do sistema, sem fonte remota,
   sem CDN e sem dependencia nova de runtime; icones SVG inline.
9. Toda acao existente continua funcionando: login local e OIDC, filtros,
   busca, paginacao, selecao, decisao pessoal, avaliar e reavaliar, candidatura
   manual, importar vaga colada e upload de curriculo.
10. Campos ja cadastrados e preferencias nao exibidas no novo formulario sao
    preservados: o rascunho parte do perfil carregado e o payload devolve os
    valores ocultos intactos (resumo, conquistas, anos, prioridades, pretensao
    salarial, grupos de localidade, exclusao de outros idiomas, nivel
    comprovado dos idiomas). Gravar sem editar nao cria versao nova.

## 22A - Fundamentos visuais e linguagem (somente frontend)

- Tokens de design (cor, tipografia do sistema, espacamento, raios, sombras)
  em CSS, tema claro e escuro, contraste AA.
- Navegacao lateral: Oportunidades, Salvas, Tenho interesse, Perfil e
  Configuracoes (token ou sessao). Itens sem suporte no backend nao aparecem.
  Salvas e Tenho interesse usam o filtro de decisao que a API ja tem.
- Revisao integral do portugues brasileiro (acentos, gramatica, termos) em
  todos os textos da SPA; tabela de rotulos unica.
- Cabecalho sem versoes nem "Trocar token" (vao para Perfil e Configuracoes).
- Estados de carregamento (esqueleto), vazio, sucesso e erro consistentes.
- Cartao de vaga e detalhe reorganizados com os dados que ja existem: titulo,
  empresa, local, modalidade, recomendacao, aderencia (0 a 100, "nao e chance
  de entrevista"), data de publicacao quando conhecida e data de descoberta,
  sempre rotuladas separadamente, e acesso direto a vaga original.

## 22B - Onboarding em tres etapas e explicacoes (somente frontend)

- Etapa 1, curriculo e identificacao: upload PDF ou DOCX existente como
  ponto de partida (ou colar texto), nome, UF e cidade em seletores
  pesquisaveis com lista estatica local de UF e municipios (dado publico,
  embutido, sem chamada externa; grava os mesmos campos de hoje).
- Etapa 2, experiencia, competencias e idiomas: cartoes de experiencia, mes e
  ano por seletor, tecnologias como chips; competencias com a regra da
  correcao 1; idiomas dominados com lista e niveis.
- Etapa 3, objetivos e preferencias: cargos e tecnologias como chips com
  "principal" ou "tambem considero" (mapeados para as prioridades atuais),
  senioridade, modalidade e contratacao por selecao multipla, idiomas aceitos
  nas vagas separados dos idiomas dominados.
- Grupos de localidade: a 22B nao exibe nem reescreve regras; mantem o valor
  cadastrado. A escolha por nome entra na 22C pela fonte canonica.
- Explicacoes em portugues conforme a correcao 2, com "Detalhes tecnicos da
  avaliacao" recolhido (regras, impacto, explicacoes e evidencias que o
  contrato ja traz; o contrato nao traz as versoes usadas pela avaliacao e
  elas nao sao exibidas nem inferidas).
- Dashboard: oportunidades ordenadas como hoje (aderencia); selo "Nova desde
  sua ultima visita" calculado com a data de descoberta e um marcador de
  horario da ultima visita guardado neste navegador (somente um horario, sem
  dado pessoal), sem contagem total; nenhuma contagem, progresso ou atividade
  simulada.

## 22C - Indicadores e leituras novas na API (backend somente leitura)

Somente com autorizacao propria; inclui plano revisado (contrato novo).

- Estado real do monitoramento e das avaliacoes: leitura agregada por usuario
  (ultima coleta bem-sucedida e proxima permitida por fonte, quantidade de
  vagas avaliadas e pendentes), a partir de `source_sync_states` e dos matches.
- Grupos de localidade pela fonte canonica: leitura dos `location_groups` da
  politica ativa (`id`, `label`), para escolha por nome no onboarding.
- Filtros novos na lista: recomendacao e "com candidatura", para Recomendadas,
  Candidaturas e contagens reais.
- Contagem real de vagas novas desde um horario informado.
- Contratos regenerados (ADR-0024), testes de contrato e de isolamento por
  usuario; nenhuma escrita, nenhuma mudanca de matching.

## Fora do escopo

- Sugestao estruturada de campos a partir do curriculo (futura: primeiro
  deterministica, cada sugestao confirmada; com IA somente apos a ADR da
  Etapa 11).
- Feedback explicito de relevancia e aprendizado (requisito futuro registrado
  no ROADMAP; nada automatico).
- Textos do scorer em portugues (mudaria a politica), mudancas de matching,
  autenticacao ou infraestrutura.

## Decisoes do Product Owner

1. Rascunho: somente em memoria com aviso ao sair (recomendado) ou
   `sessionStorage` por aba, limpo ao gravar e ao fechar a aba (mais
   conveniente, guarda dados pessoais no navegador).
2. Escopo antes de retomar a 10E: 22A e 22B (recomendado), deixando 22C para
   uma autorizacao separada, ou 22A, 22B e 22C em sequencia.
3. Orcamento de revisao abaixo.

## Testes e criterios de aceite

- Vitest: mapeamento de rotulos completo (nenhuma chave sem traducao nos
  enums), contraste dos tokens (funcao pura, AA nos dois temas), rascunho
  preservado ao navegar entre etapas, ida e volta do perfil sem edicao gera
  payload identico (campos ocultos preservados), competencia sem escolha nao
  grava, "Trabalho" sem confirmacao grava nao validada, explicacoes so com
  motivos da avaliacao (nenhuma frase sem origem), datas de publicacao e
  descoberta distintas.
- Contratos gerados e `check:generated` sem diff em 22A e 22B.
- E2E local (fora do repositorio) com dados ficticios: fluxos 20B e 20C
  adaptados, onboarding completo por teclado, 360, 768 e 1440 px sem rolagem
  horizontal, capturas antes e depois.
- Gates Python completos inalterados (22A e 22B nao tocam o backend).
- Criterios de usabilidade do registro (teste com 3 a 5 pessoas, SUS de ao
  menos 75) medidos na retomada da 10E.

## Orcamento de revisao (Codex)

| Incremento | Gatilho de revisao do plano | Chamadas |
|---|---|---|
| 22A | nenhum (visual, sem contrato) | ate 3: candidato, delta e reserva |
| 22B | dados pessoais no rascunho e mudanca na gravacao de evidencia | ate 6 (ampliado de 4 pelo Product Owner em 2026-12-03 apos uma chamada perdida por `WORKTREE_CHANGED` e outra por limite de uso da conta do Codex): plano perdido, plano, candidato perdido, candidato, delta e reserva |
| 22C | contrato novo da API | ate 5 (ampliado de 4 pelo Product Owner em 2026-12-04 apos uma chamada perdida por limite de uso da conta do Codex): plano, candidato, delta perdido, delta e reserva |

Total de ate 9 chamadas para 22A e 22B, ou 14 com 22C (22C autorizada pelo
Product Owner em 2026-12-03, depois da 22B aprovada e com CI verde). Push e CI somente apos
`APPROVED` de cada incremento, se autorizado pelo Product Owner.
