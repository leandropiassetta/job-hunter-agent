# Intervencao de UI/UX durante o aceite 10E (Missao 21)

- Status: `PLANNING` concluido; execucao autorizada (22A, 22B e depois 22C) nos registros proprios
- Branch: `agent/saas-mvp`
- Base: `f8f18f60066d91814a56b82f7de51989448787d9` (20F publicada com CI verde)
- Candidato atual: nenhum (sem codigo alterado)
- Ultimo SHA aprovado: nenhum neste incremento

## Natureza do incremento

Intervencao pontual de UI/UX decorrente do uso real na Etapa 10E. Nao muda a
estrategia, a sequencia do roadmap nem as decisoes arquiteturais; nao reinicia
o projeto. A 10E continua aberta e e retomada depois desta intervencao, na
ordem registrada em `docs/ROADMAP.md` (Etapa 10E, "Retomada apos a intervencao
de UI/UX"). O `docs/ROADMAP.md` continua sendo a unica fonte da sequencia e da
proxima acao.

Autorizacoes do Product Owner (2026-12-03): revisao estrategica de UI/UX sem
alterar codigo, sem chamadas ao Codex e sem interromper o feed; registrar o
contexto antes de implementar. Esta autorizacao nao inicia incrementos
funcionais novos nem ultrapassa o gate humano da 10E.

## Ponto de interrupcao da validacao funcional (2026-12-03T15:32Z)

Somente metricas agregadas; dados pessoais e resultados reais ficam fora do Git
(`config/local/`).

- Piloto 10E iniciado em 2026-12-02 conforme `docs/LOCAL_MVP_ACCEPTANCE.md`,
  em um banco local dedicado; o banco anterior, com o usuario ficticio de
  exemplo, foi preservado sem alteracao e fica fora do processamento do piloto.
- Fontes: 15 aprovadas pelo Product Owner na lista curada local (Greenhouse,
  Lever e Ashby); 3 propostas nao habilitadas (uma excluida pelo Product Owner
  e duas sem vagas abertas a residentes no Brasil). Condicoes de acesso
  verificadas na documentacao oficial das tres APIs: leitura publica sem
  autenticacao, sem autorizacao ou proibicao expressa de agregacao, sem
  limites, cache ou retencao definidos; uso do piloto pessoal, local, no maximo
  uma consulta remota por hora por fonte, sem redistribuicao. Termos proprios
  de cada empresa nao revisados.
- Feed (`run-feed-worker`) ativo desde 2026-12-02: 21 ciclos, 1995
  publicacoes de 15 fontes, 20 marcadas como possivelmente encerradas pela
  ausencia em listagem completa, 0 agrupamentos entre fontes, 105 tentativas
  de coleta (97 remotas, 0 falhas). Configuracao local: ciclo de 10 min e ate
  1000 avaliacoes por usuario e ciclo; coleta remota limitada pelo intervalo
  de 1 h de cada fonte.
- Persistencia apos reinicio do dashboard e do feed confirmada; o ciclo apos o
  reinicio nao fez consulta remota.
- Onboarding do perfil real nao concluido: 0 perfis no banco do piloto, 0
  avaliacoes. A conclusao foi bloqueada pelos problemas de usabilidade abaixo,
  que motivaram esta intervencao.

## Feedback de uso que motivou a intervencao

- Formulario unico e longo (cerca de 30 controles antes da primeira vaga
  avaliada); o upload do curriculo nao e o ponto de partida.
- Campos tecnicos expostos: pais por codigo ISO, estado por sigla, grupos de
  localidade por id de regra, idiomas de vaga por codigo, listas separadas por
  virgula, versoes e token no cabecalho.
- Portugues sem acentuacao em toda a interface; justificativas do matching em
  ingles, com ids de regra e impacto numerico.
- Idiomas dominados e idiomas aceitos nas vagas misturados; tipo de evidencia e
  "validada profissionalmente" em dois controles redundantes.
- Aparencia de ferramenta administrativa, sem navegacao lateral nem estados de
  carregamento, vazio, sucesso e erro consistentes; nenhum retorno sobre quando
  a primeira recomendacao aparece.

## Proposta apresentada (resumo normativo deste registro)

A proposta completa (auditoria, jornadas, wireframes, prototipo com dados
ficticios e design system) foi publicada como pagina privada para o Product
Owner; este resumo e o que vale para implementacao e revisao.

- Onboarding em tres etapas: (1) curriculo e identificacao, comecando pelo
  upload; (2) experiencia, competencias e idiomas; (3) objetivos e
  preferencias. Rascunho preservado entre etapas; gravacao no endpoint de
  perfil existente; obrigatorio e opcional sempre escritos.
- Seletores pesquisaveis para pais, UF e municipios (lista estatica local, sem
  chamada externa), selecao multipla para cargos, tecnologias, senioridade,
  modalidade e contratacao, listas de idiomas e niveis, separando idiomas
  dominados de idiomas aceitos nas vagas. Nenhum codigo ISO, id interno ou id
  de regra visivel fora de "detalhes tecnicos".
- Justificativas do matching em portugues por dicionario no frontend, por
  prefixo de regra, com o texto original disponivel em "detalhes tecnicos"; o
  scorer, a politica e o matching nao mudam.
- Identidade visual com tokens (cor, tipografia, espacamento, raios), botoes,
  campos, cartoes, icones, estados e regras de responsividade e WCAG 2.2 AA;
  navegacao lateral com Oportunidades, Salvas, Candidaturas e Perfil; areas
  futuras nao aparecem como disponiveis.

Ondas e classificacao (funcionalidades existentes versus futuras):

| Onda | Itens | Tipo |
|---|---|---|
| 1 | portugues, onboarding em 3 etapas, justificativas em portugues, seletores, selecao multipla, idiomas, evidencia em um controle, navegacao e identidade, Salvas e Tenho interesse, cabecalho limpo | visual e frontend; sem mudar contratos |
| 2 | status da primeira avaliacao, lista de candidaturas, grupos de localidade com nome | leitura nova na API; plano e revisao proprios |
| 3 | sugestoes estruturadas a partir do curriculo (deterministicas, cada uma confirmada), desempenho | desenho proprio; versao com IA somente apos a ADR da Etapa 11 |

Decisoes pendentes do Product Owner: (1) aprovar a Onda 1; (2) decidir se a
Onda 2 entra durante o piloto; (3) confirmar que "Onde voce usou? Trabalho"
grava evidencia profissional validada (efeito no matching por desenho,
ADR-0026); (4) manter as sugestoes a partir do curriculo como futuras.

Criterios de aceite de usabilidade propostos: em teste com 3 a 5 pessoas sem
perfil tecnico, ao menos 4 de 5 concluem o onboarding sem ajuda, mediana de ate
8 min do upload ao fim da etapa 3, nenhuma digita codigo ISO, sigla, codigo de
idioma ou id de regra, ao menos 4 de 5 explicam a recomendacao do topo, SUS de
ao menos 75; no produto, zero texto sem acentuacao correta ou em ingles na
interface, zero id interno fora de "detalhes tecnicos", rascunho preservado
entre etapas, WCAG 2.2 AA nos dois temas, 360 a 1440 px sem rolagem
horizontal, contratos, matching e seguranca inalterados na Onda 1.

## Parecer independente (Missao 22, 2026-12-03)

O Product Owner obteve um parecer independente sobre o HTML do prototipo,
executado em Chromium com Playwright. Direcao visual, navegacao lateral e
onboarding em tres etapas aprovados; correcoes obrigatorias: nao assumir
experiencia profissional ao adicionar competencia; eliminar contradicao entre
resumo e evidencias (o prototipo dizia "Go usado no trabalho" no resumo e
tratava Go como estudo no detalhe); derivar explicacoes da mesma fonte, sem
fatos novos; preservar dados ao voltar e avancar; nao afirmar rascunho
persistido quando so existe em memoria (o prototipo afirmava); avaliar
recuperacao segura do rascunho; corrigir corte no mobile; acessibilidade,
contraste e teclado; preservar CSP sem fontes remotas; manter todas as acoes
existentes funcionando; preservar campos nao exibidos. Dashboard prioriza
recomendadas, vagas novas desde a ultima consulta, datas de publicacao e de
descoberta diferenciadas, justificativas compreensiveis, acesso a vaga
original e estado real de monitoramento e avaliacoes; indicadores sem suporte
no backend vao para a 22C, sem contagem ou progresso simulado; grupos de
localidade pela fonte canonica. Feedback explicito de relevancia registrado
como requisito futuro, sem aprendizado automatico.

Plano final com as correcoes:
[2026-12-03-ux-onboarding-dashboard.md](../superpowers/plans/2026-12-03-ux-onboarding-dashboard.md).
Na proposta anterior, as Ondas 1, 2 e 3 correspondem agora a 22A e 22B
(somente frontend), 22C (leituras novas na API) e itens fora do escopo.

## Preservado

Banco do piloto, banco anterior, copia de seguranca anterior as migrations,
fontes aprovadas, configuracoes locais, feed em execucao, metricas iniciais e
registros do piloto (todos em `config/local/`, fora do Git); ADRs, regras do
`AGENTS.md`, contratos da API, matching e seguranca.

## Proxima acao

Autorizado pelo Product Owner em 2026-12-03 (Missao 22): 22A e 22B, rascunho
somente em memoria com aviso ao sair, ate 3 chamadas na 22A e ate 4 na 22B;
22C nao autorizada naquele momento. Depois da 22A, ainda em 2026-12-03, o
Product Owner autorizou a consulta unica ao IBGE para o catalogo de UFs e
municipios e a 22C depois da 22B aprovada e com CI verde (orcamento do plano).
Execucao nos registros
[22A](2026-12-03-ux-22a-visual-language.md) (concluida) e
[22B](2026-12-03-ux-22b-onboarding-explanations.md). Em seguida, seguir o `docs/ENGINEERING_WORKFLOW.md` (revisao do plano quando
houver gatilho, candidato, Codex, push e CI) e entao retomar a 10E conforme o
ROADMAP.
