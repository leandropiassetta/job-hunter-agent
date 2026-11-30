# Escopo de requisitos no scoring (SCORE-001 e SCORE-002) - Plano

Corrige os findings da revisao retrospectiva da 10A
([registro](../../work/2026-11-30-scoring-retrospective-review.md)). Altera a
politica efetiva de scoring, logo passa pelo Codex antes da implementacao
(secao 5 de `docs/ENGINEERING_WORKFLOW.md`).

## Contexto

`src/job_hunter/scoring/job_requirements.py` classifica cada ocorrencia de um
termo (tecnologia, fundamento ou exigencia de ingles) olhando apenas o texto
imediatamente antes e depois dela. Consequencias confirmadas:

- SCORE-001: qualificadores nao alcancam os demais itens de uma lista
  coordenada; todo item `MENTIONED` de `job.requirements` vira `REQUIRED`,
  inclusive itens opcionais ou negados; `No Java or Python experience is
  required.` produz requisitos; listas opcionais com ingles avancado exigem
  revisao humana e reduzem a prioridade.
- SCORE-002: `Required: Java`, `Requisitos obrigatorios: Python` e
  `Python is a must` nao sao reconhecidos como obrigatorios.

## Decisoes

1. **Classificador unico.** Uma funcao publica do modulo classifica as
   ocorrencias de um conjunto de termos em uma sequencia de textos e e usada
   por `technology_evidence`, `has_job_fundamental` e
   `requests_advanced_english`. Nenhum consumidor reimplementa escopo.
2. **Classes de ocorrencia.** `EXCLUDED` (proibicao explicita), `NOT_REQUIRED`
   (ausencia de obrigatoriedade), `UNDETERMINED` (lista alem do alcance
   analisado, decisao 4), `OPTIONAL`, `MENTIONED` e `REQUIRED`.
   Precedencia dentro da ocorrencia: proibicao, ausencia de obrigatoriedade,
   opcional, obrigatorio, mencao.
3. **Ausencia de obrigatoriedade versus proibicao.** Ambas retiram a
   ocorrencia de requisitos, indicios de stack, aderencia direta, fundamentos e
   ingles, como hoje. Nenhuma vira requisito nem penalidade: a ausencia de
   obrigatoriedade (`not required`, `No X experience is required`,
   `nao e necessario`, `dispensa experiencia`) nao e lida como proibicao, e a
   proibicao (`not looking for`, `we do not use`, `nao utilizamos`,
   `nao trabalhamos com`, `this is not a ... role`) passa a ser reconhecida em
   vez de contar como mencao. Penalizar quem possui uma tecnologia proibida
   exigiria regra de politica nova e fica fora do escopo.
4. **Escopo de lista na oracao.** A oracao continua delimitada por `.`, `;`,
   `!`, `?` e quebra de linha; nenhum qualificador atravessa esse limite.
   Itens coordenados sao separados por `,`, `/`, `or`, `and`, `ou`, `e`,
   `and/or` e `e/ou`, com no maximo 3 palavras por item precedente.
   - Prefixo (por exemplo `Nice to have:`, `Required:`, `No experience with`,
     `not looking for`) vale para todos os itens seguintes da lista.
   - Sufixo (por exemplo `are required`, `is a plus`, `are not required`,
     `sao obrigatorios`) vale para os itens anteriores somente quando o verbo e
     plural ou ausente, ou quando todos os conectores sao disjuntivos (`or`,
     `ou`, `/`); com verbo singular apos conjuncao aditiva, vale somente para o
     termo adjacente (`We use Java, and Python is required` torna obrigatorio
     somente Python). Em portugues, `e` normalizado e ambiguo entre "e" e "e"
     acentuado; a regra conservadora acima se aplica.
   - Forma partida `No <lista> experience|knowledge|proficiency` marca todos os
     itens como ausencia de obrigatoriedade.
   - **Qualificador local prevalece sobre o herdado (PLAN-001).** Um
     qualificador e local quando nao ha itens entre ele e o termo (prefixo
     imediatamente antes, sufixo imediatamente depois ou a forma partida) e
     herdado quando chega ao termo atraves da lista. Havendo qualificador
     local, somente os locais contam; a precedencia da decisao 2 desempata
     apenas qualificadores do mesmo alcance. Itens de lista nao contem verbo
     (`is`, `are`, `sao`, `e`), negacao (`not`, `nao`) nem conectores, entao um
     item com predicado proprio encerra a lista e os itens seguintes nao herdam
     o prefixo anterior. Exemplos: `Nice to have: Java, Python is required`
     torna Java opcional e Python obrigatorio; `We do not use Java, Python
     required` exclui Java e torna Python obrigatorio.
   - **`No <noun> ... is required` (forma de negacao por determinante).** Em
     `No experience with Java or Python is required` e na forma partida, o
     `required` de fechamento e o predicado da propria negacao e nunca conta
     como qualificador obrigatorio.
   - **Alcance e transbordo (PLAN-003).** Por desempenho, cada ocorrencia
     inspeciona no maximo 600 caracteres antes e depois, e um qualificador
     alcanca no maximo 12 itens intermediarios (itens entre o qualificador e a
     ocorrencia, ou entre a ocorrencia e o qualificador de fechamento, contando
     o item que divide a parte com o qualificador). Unidade de contagem: o
     contexto e dividido linearmente pelos separadores de lista; uma parte
     simples e um item de ate 3 palavras sem conector, verbo ou negacao, e
     nenhuma parte que contenha um qualificador reconhecido (por exemplo
     `Requires tool0` ou `tool9 e obrigatorio`, em que `e` e verbo) e simples.
     A partir da ocorrencia, contam-se as partes simples contiguas para tras e
     para frente, cada lado ate o qualificador mais proximo, a primeira parte
     nao simples ou a borda da oracao, e os dois lados sao somados. Ha transbordo quando a soma chega a
     12 ou quando a sequencia de um lado chega a borda da janela de 600
     caracteres. Fronteira: um prefixo seguido de 12 itens intermediarios (11
     partes simples mais o item junto ao qualificador) ainda e herdado; com 13
     itens intermediarios (12 partes simples) ha transbordo. Uma lista sem
     qualificador com 12 ou mais partes simples tambem transborda, pois a
     primeira parte pode conter um qualificador curto (`Optional Kotlin`). Sob
     transbordo, a ocorrencia sem qualificador local e `UNDETERMINED`: nao conta
     como requisito, indicio de stack, aderencia, fundamento ou ingles, e o
     padrao estruturado nunca a promove; um `required` de fechamento tambem nao
     e considerado, pois pode ser o predicado de uma negacao fora do alcance.
     Qualificadores de abertura locais continuam valendo.
5. **Cabecalhos em requisitos estruturados.** Em `job.requirements`, um item
   sem termo reconhecido que seja somente um cabecalho conhecido (com ou sem
   `:`) define o modo dos itens seguintes ate o proximo cabecalho:
   opcional (`Nice to have`, `Diferenciais`, `Desejavel`, `Bonus`,
   `Preferred qualifications`), obrigatorio (`Requirements`, `Requisitos`,
   `Requisitos obrigatorios`, `Required`, `Required skills`, `Must have`,
   `Minimum qualifications`, `Obrigatorio`) ou sem obrigatoriedade
   (`Not required`, `Nao obrigatorio`). Restauram o padrao (PLAN-002): todo
   item terminado em `:` que nao seja cabecalho conhecido e os cabecalhos
   neutros de secao conhecidos, com ou sem `:`, em ingles (`Responsibilities`,
   `What you will do`, `What you'll do`, `About the role`, `About you`,
   `About us`, `Benefits`, `Perks`, `What we offer`, `Our stack`,
   `Tech stack`) e em portugues (`Responsabilidades`, `Atividades`,
   `Atribuicoes`, `O que voce vai fazer`, `Sobre a vaga`, `Sobre voce`,
   `Sobre nos`, `Beneficios`, `O que oferecemos`, `Nossa stack`). Um cabecalho
   desconhecido sem `:` nao e distinguivel de um item comum e mantem o modo
   anterior; limitacao registrada no roadmap. O padrao dos itens
   estruturados continua obrigatorio. O modo so altera ocorrencias classificadas
   como `MENTIONED`; qualificadores da propria oracao prevalecem.
6. **Descricao.** Na descricao, qualificadores valem somente na oracao, e
   `MENTIONED` nunca vira `REQUIRED`. Cabecalhos de descricao nao se propagam
   entre linhas: a conversao HTML do Greenhouse coloca cada elemento, inclusive
   negrito inline, em linha propria, entao secoes por linha seriam inferencia
   pouco confiavel. Limitacao registrada no roadmap.
7. **SCORE-002.** Formas obrigatorias acrescentadas: prefixos `Required:`,
   `Required skills|qualifications|experience|technologies:`, `Must-have(s):`,
   `Requisitos obrigatorios:`, `Requisitos minimos:`, `Obrigatorios:`;
   sufixos `is a must`, `(is|are) essential`, `(e|sao) essencia(l|is)`,
   `(e|sao) indispensave(l|is)`, plurais `obrigatori(o|a)s` e `exigid(o|a)s`.
8. **Agregacao inalterada.** Por termo, vale a maior classe positiva entre as
   ocorrencias (`OPTIONAL < MENTIONED < REQUIRED`); ocorrencias negativas nao
   contribuem. `mentioned`, `stack_hints` e `required` mantem o significado.
9. **Versionamento.** O vocabulario de qualificadores e codigo do algoritmo,
   nao regra configuravel; o schema e o conteudo das regras nao mudam, logo a
   politica permanece na revisao 3 e o algoritmo passa a
   `deterministic-scorer-4`. A invalidacao existente
   (`ALGORITHM_CHANGED`, ADR-0012) reavalia os matches em novas avaliacoes
   append-only, preservando o historico. Adendo na ADR-0022.
10. **Seguranca de desempenho.** As expressoes de lista sao limitadas por
    item e ancoradas; um teste com oracao longa sem pontuacao garante tempo
    linear pratico.

## Criterios de aceite

1. Matriz adversarial, com dados ficticios, em descricao e em requisito
   estruturado, cobrindo tecnologias, fundamentos e ingles:

| Texto | Esperado |
|---|---|
| `Nice to have: Kotlin, Scala` (estruturado) | nenhum requisito; ambos opcionais |
| `Nice to have: Python, Java and Go.` | nenhum requisito nem indicio de stack |
| `Python, Java and Go are required.` | os tres obrigatorios |
| `Kotlin or Ruby is a plus` (estruturado) | ambos opcionais |
| `No Java or Python experience is required.` (ambos) | nenhum requisito, indicio ou aderencia |
| `No experience with Java or Python is required.` | idem |
| `Java is not required, Python is mandatory.` | somente Python obrigatorio |
| `We use Java, and Python is required.` | Python obrigatorio; Java somente mencao |
| `Not looking for Java developers; Python required` | Java excluido; Python obrigatorio |
| `Nice to have:` seguido do item `Kotlin` (estruturado) | Kotlin opcional |
| `Nice to have:`, `Kotlin`, `Requirements:`, `Python` (estruturado) | Kotlin opcional; Python obrigatorio |
| `Nice to have:`, `Kotlin`, `Responsibilities:`, `Python` (estruturado) | Python volta ao padrao obrigatorio |
| `Nice to have:`, `Kotlin`, `Responsibilities`, `Python` (estruturado) | idem, sem `:` |
| `Diferenciais`, `Kotlin`, `Responsabilidades`, `Python` (estruturado) | idem, em portugues |
| `Nice to have: Java, Python is required` | Java opcional; Python obrigatorio |
| `Diferencial: Java, Python e obrigatorio` (acentuado no texto real) | Java opcional; Python obrigatorio |
| `No Java experience required, Python required` | Java sem obrigatoriedade; Python obrigatorio |
| `We do not use Java, Python required` | Java excluido; Python obrigatorio |
| `Nao utilizamos Java, Python obrigatorio` (acentuado no texto real) | Java excluido; Python obrigatorio |
| `Nice to have: Java, Python is required, Go` | Go nao herda o opcional (somente mencao) |
| `Nice to have:`, `No experience with` ou `We do not use` + 12 itens + `Python` | Python opcional, sem obrigatoriedade ou excluido |
| os mesmos prefixos + 13 ou 30 itens + `Python` (estruturado) | Python `UNDETERMINED`; nunca requisito nem indicio |
| `tool0, ... tool11` (12 itens, sem qualificador) + `Python` (estruturado) | Python `UNDETERMINED` |
| 6 itens + `Python` + 5 itens, sem qualificador (estruturado) | Python obrigatorio (11 partes) |
| 6 itens + `Python` + 6 itens, sem qualificador (estruturado) | Python `UNDETERMINED` (12 partes), para tecnologias, fundamentos e ingles |
| `Nice to have:` + itens que somam mais de 600 caracteres + `Python` | Python `UNDETERMINED` |
| `Python, <13 itens> are not required` (estruturado) | Python `UNDETERMINED` |
| `No experience with <13 itens> or Python is required.` | Python `UNDETERMINED`, nao obrigatorio |
| `Nice to have:` na descricao seguido de linha `Kotlin` | Kotlin somente mencao, nunca obrigatorio |
| `Required: Java`; `Requisitos obrigatorios: Python, Django`; `Python is a must` | obrigatorios |
| `Nice to have: Kotlin, advanced English.` | sem risco de ingles nem revisao |
| `Nice to have: Kotlin, aws` | `cloud` nao e fundamento exigido |

2. Regressao de impacto: o cenario ficticio da Missao 15 com ingles em lista
   opcional mantem a prioridade e a recomendacao do baseline, sem revisao
   humana; lacunas obrigatorias falsas e `recommended_despite_stack_difference`
   falso nao ocorrem.
3. Todos os testes existentes continuam validos, exceto a assercao da versao do
   algoritmo, atualizada para `deterministic-scorer-4`.
4. Teste de desempenho com oracao longa sem pontuacao (abaixo de 2 s).
5. Gates completos: `ruff check`, `ruff format --check`, `mypy`, `pytest` com
   PostgreSQL obrigatorio. Sem migration.
6. Documentacao: adendo na ADR-0022, limitacoes da 10A atualizadas no
   roadmap.

## Fora do escopo

Penalidade para tecnologia proibida, secoes da descricao por linha, nova
revisao da politica, mudanca na ferramenta `codex_review`, plano V2 e 10B.

## Tarefas (TDD)

1. Testes da matriz para o classificador e para os tres consumidores
   (vermelho); implementar escopo de lista e as novas formas (verde).
2. Testes de cabecalhos estruturados (vermelho); implementar modo de secao
   (verde).
3. Testes de impacto no scorer e de desempenho; ajustar a versao do algoritmo.
4. ADR-0022, roadmap, gates e registro.
