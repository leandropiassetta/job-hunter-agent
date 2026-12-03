# 22A - Fundamentos visuais e linguagem (UI/UX da 10E)

- Status: `READY_FOR_REVIEW` (candidato da 22A)
- Branch: `agent/saas-mvp`
- Base: `f8f18f60066d91814a56b82f7de51989448787d9` (20F publicada com CI verde;
  commits locais posteriores somente de documentacao)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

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
| 1 (candidato) | `8c2b51e0f228cf01b947078653ff47d20e0e634e..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente; ledger `ledger-missao-22a` |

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

- Frontend: `export-openapi` e `generate` sem diff, `typecheck`, 533 testes,
  `build` (bundle versionado atualizado) e `check:generated`.
- Python: `ruff check src tests`, `mypy src tests` (257 arquivos) e `pytest` com
  PostgreSQL obrigatorio: 1022 aprovados, 4 ignorados.
- E2E local com dados ficticios (roteiros fora do repositorio atualizados para
  os novos textos): 20B (`problems: []`; postings=4, decisions=1,
  applications=1, evaluations=6/6; decisao verificada pelo estado do botao) e
  20C (`problems: []`); capturas de 1440 px e 390 px sem corte.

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

Revisao do candidato pelo Codex (chamada 1 de 3).
