# 22A - Fundamentos visuais e linguagem (UI/UX da 10E)

- Status: `DONE` (aprovada nas chamadas 2 e 3 de 3; publicada com CI verde)
- Branch: `agent/saas-mvp`
- Base: `f8f18f60066d91814a56b82f7de51989448787d9` (20F publicada com CI verde;
  commits locais posteriores somente de documentacao)
- Candidato atual: `dfc2f9a98513d879e96378b297e11f163661efe2`
- Ultimo SHA aprovado: `bbcfba487807b8145b698eff88fd80506deceaff`

## Objetivo e autorizacao

Implementar a 22A do plano
[2026-12-03-ux-onboarding-dashboard.md](../superpowers/plans/2026-12-03-ux-onboarding-dashboard.md):
tokens de design, navegacao lateral, revisao do portugues, cabecalho limpo,
estados de tela e cartoes de vaga com os dados existentes. Somente frontend;
contratos da API, matching, seguranca e backend inalterados.

- 2026-12-03 (Missao 22): o Product Owner autorizou 22A e 22B antes de retomar
  a 10E, com rascunho do onboarding somente em memoria e aviso ao sair;
  orcamento de revisao de ate 3 chamadas na 22A (candidato, delta e reserva) e
  ate 4 na 22B; push e CI apos `APPROVED` de cada incremento. A 22C nao foi
  autorizada. Nao ultrapassa o gate humano da 10E.

## Especificacao

Plano: secoes "Correcoes incorporadas" (itens 4, 6 a 10) e "22A". Sem gatilho
de revisao do plano (visual, sem contrato); o Codex avalia o plano junto do
candidato (secao 5 do workflow).

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (candidato) | `f8f18f60066d91814a56b82f7de51989448787d9..1e3d757619d8bfa25f06e0af9f2b92dd303dcc5b` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F22A-001 a F22A-004 (`IMPORTANT`); ledger `ledger-missao-22a` |
| 2 (delta) | `1e3d757619d8bfa25f06e0af9f2b92dd303dcc5b..dfc2f9a98513d879e96378b297e11f163661efe2` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; F22A-001 a F22A-004 confirmados corrigidos; limitacao: sem Node no clone, gates verificados pelas evidencias e artefatos |
| 3 (delta) | `dfc2f9a98513d879e96378b297e11f163661efe2..bbcfba487807b8145b698eff88fd80506deceaff` | `gpt-5.6-sol`, `high` | `APPROVED`, sem findings; o commit do registro da aprovacao tambem alterou o `ROADMAP.md` e por isso nao era somente de evidencias (secao 11.2); revisado com a chamada de reserva |

## Findings

| Id | Severidade | Status | Resumo e correcao |
|---|---|---|---|
| F22A-001 | IMPORTANT | `FIXED` | Rotulos de proficiencia sem acento (`profileDraft.ts`). Corrigidos para Basico, Intermediario e Avancado com acento; `copy.test.ts` ampliado com as palavras das tabelas de opcoes (proficiencia, prioridades, enums) e outras comuns. |
| F22A-002 | IMPORTANT | `FIXED` | ROADMAP dizia "22A em implementacao" com o candidato em revisao. A proxima acao agora registra a 22A em revisao do candidato, mantendo 22B autorizada, 22C sem autorizacao e a retomada da 10E sem cruzar o gate. |
| F22A-003 | IMPORTANT | `FIXED` | Erros de validacao local so no alerta geral. `formErrors.ts` (funcoes puras testadas) gera uma mensagem por campo; titulo, empresa e descricao da vaga, nome no curriculo e empresa, cargo e ano de inicio de cada experiencia recebem `aria-invalid` e `aria-describedby` para a mensagem, renderizada fora do rotulo (`Field.after`); o foco vai ao primeiro campo invalido e o alerta geral so resume. Sem mudanca de contrato nem de escopo da 22B. |
| F22A-004 | IMPORTANT | `FIXED` | Grade de `.row-editor` exigia mais largura do que o painel tem logo acima de 960 px. `fieldset` passa a ser conteiner (`container-type: inline-size`) e `.row-editor`, `.grid-2` e `.grid-4` colapsam pela largura do painel (`@container` 760 px e 420 px), nao so da janela; `layout.test.ts` protege a regra. A nova medicao do E2E (rolagem da pagina e largura dos conteineres de formulario em 360, 768, 961, 1024 e 1440 px, nas telas Perfil, Importar vaga e Oportunidades) falhou no candidato da chamada 1 tambem em 360 e 768 px nas tres telas: abaixo de 960 px a coluna `1fr` da `.shell` crescia ate a largura do menu em faixa (cerca de 830 px). Corrigido com `minmax(0, 1fr)` e `min-width: 0` no menu, que passa a rolar sozinho; `layout.test.ts` cobre a regra e o E2E fica sem problemas. As capturas de 390 px anteriores nao revelavam o defeito. |

## Implementacao

- `frontend/src/styles.css`: tokens de cor, tipografia do sistema (sem fonte
  remota), espacamento e raios, tema claro e escuro (preferencia do sistema e
  `data-theme`), menu lateral, cartoes, selos, esqueleto de carregamento,
  estados vazios, `visually-hidden`, responsividade ate 360 px.
- `App.tsx`: shell com menu lateral (Oportunidades, Salvas, Tenho interesse,
  Importar vaga, Perfil, Configuracoes); itens sem suporte no backend fora do
  menu; Salvas e Tenho interesse usam o filtro de decisao existente; cabecalho
  sem versoes nem token (`components/Settings.tsx` mostra nome, versoes e o
  acesso, com "Trocar token" ou "Sair"); icones SVG inline (`Icon.tsx`).
- `Opportunities.tsx`: titulo e filtro de decisao por visao, filtros com
  "Aplicar filtros", resumo rotulado "Nesta lista" (contagem das vagas
  carregadas, sem total presumido), datas de publicacao (quando conhecida) e
  de descoberta separadas, selos de recomendacao, decisao, candidatura,
  revisao e disponibilidade encerrada, esqueleto de carregamento, valores
  desconhecidos fora do cartao, pais por nome (`Intl.DisplayNames`, sem dados
  novos).
- `OpportunityDetail.tsx`: datas separadas, "Abrir vaga original" como acao
  principal (com aviso de nova aba para leitor de tela), aderencia explicada
  ("nao e a chance de entrevista"), regras aplicadas recolhidas em "Detalhes
  tecnicos da avaliacao" com o conteudo atual, contador de revisao da decisao
  fora da tela (continua usado no controle de concorrencia).
- Revisao do portugues em todos os textos da SPA (rotulos, mensagens, estados,
  formularios); obrigatorio e opcional escritos nos campos; mensagens de
  sucesso sem versoes.
- Testes novos: `copy.test.ts` (nenhuma palavra sem acento nos textos das
  fontes da SPA), `tokens.test.ts` (contraste AA dos tokens nos dois temas e
  tema escuro pela preferencia do sistema), nome do pais em portugues;
  `vite.config.ts` libera somente o `styles.css` como texto nos testes.
  Contratos, matching, backend e seguranca inalterados.

## Gates

- Frontend: `export-openapi` e `generate` sem diff, `typecheck`, 543 testes,
  `build` (bundle versionado atualizado) e `check:generated`.
- Python: `ruff check src tests`, `mypy src tests` (257 arquivos) e `pytest` com
  PostgreSQL obrigatorio: 1022 aprovados, 4 ignorados.
- E2E local com dados ficticios (roteiros fora do repositorio atualizados para
  os novos textos): 20B (`problems: []`; postings=4, decisions=1,
  applications=1, evaluations=6/6; decisao verificada pelo estado do botao) e
  20C (`problems: []`); capturas de 1440 px e 390 px sem corte. Depois da
  chamada 1: 20B inclui validacao por campo (3 campos marcados, mensagens
  ligadas, foco no primeiro invalido) e medicao de rolagem horizontal em 360,
  768, 961, 1024 e 1440 px, ambos sem problemas; 20C sem problemas.

## Limitacoes

- Textos produzidos pelo backend continuam como hoje e aparecem na tela:
  resumo e motivos da avaliacao (ingles, rotulos como `technology:python`),
  serao traduzidos na 22B; mensagens de recusa da extracao de curriculo e
  outras mensagens de erro do servidor (portugues sem acento) ficam fora da
  22A (backend) e estao registradas como pendencia para decisao do Product
  Owner.
- Pais e estado nos formularios continuam como sigla, com explicacao no
  rotulo, ate os seletores da 22B.
- Captura de pagina inteira mostra o menu lateral deslocado pela rolagem da
  captura (posicao fixa); no navegador ele permanece no topo.

## Proxima acao

Concluida. Ultimo SHA aprovado `bbcfba487807b8145b698eff88fd80506deceaff`,
publicado em `11f1e9e09a2e2209a6784937f814049ee8926d9f` (commit somente de
evidencias da chamada 3), CI `Quality` verde nos runs 47165824398 (push) e
47165836651 (PR). Segue a 22B em
[2026-12-03-ux-22b-onboarding-explanations.md](2026-12-03-ux-22b-onboarding-explanations.md).
