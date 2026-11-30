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

Missao 16E (alternativa 1 escolhida pelo Product Owner): as decisoes 2, 4 e 10
foram reescritas e a decisao 11 substitui os dois mecanismos paralelos (alcance
por expressoes e contagem de transbordo) por um analisador estrutural unico,
sem limite de alcance.

1. **Classificador unico.** Uma funcao publica do modulo classifica as
   ocorrencias de um conjunto de termos em uma sequencia de textos e e usada
   por `technology_evidence`, `has_job_fundamental` e
   `requests_advanced_english`. Nenhum consumidor reimplementa escopo.
2. **Classes de ocorrencia.** `EXCLUDED` (proibicao explicita), `NOT_REQUIRED`
   (ausencia de obrigatoriedade), `AMBIGUOUS` (qualificador positivo separado
   da lista, decisao 4), `OPTIONAL`, `MENTIONED` e `REQUIRED`. A classe
   `UNDETERMINED` deixa de existir com o alcance ilimitado. `AMBIGUOUS` nao e
   evidencia e nunca e promovida pelo padrao estruturado (decisao 5).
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
   - **Alcance ilimitado (PLAN-003, Missao 16E).** O qualificador alcanca a
     lista coordenada inteira, de qualquer comprimento: nao ha limite de itens
     nem janela de caracteres, e portanto nao ha transbordo. O limite de 3
     palavras define o que e um item de lista (os itens atravessados entre o
     qualificador e o termo), nao o alcance.
   - **Termo dentro do proprio segmento.** O termo herda pelo lado esquerdo
     somente se for a primeira palavra do seu segmento e pelo lado direito
     somente se for a ultima (ou seguida apenas do substantivo da forma
     partida); palavras coladas ao termo sem separador bloqueiam a heranca
     daquele lado, como antes.
   - **Qualificador separado da lista (PLAN-003, chamada 8).** Depois de
     virgula, `Kotlin, a plus` e `Python, not required` aplicam o qualificador
     restritivo (opcional ou sem obrigatoriedade) a lista que o precede. Um
     qualificador positivo depois de qualquer separador (`, required`,
     `, mandatory`, `, essential`, `, obrigatorio`, `, exigido`, `/ required`,
     `, and required`) e ambiguo: a ocorrencia que ele alcanca, sem outro
     qualificador aplicavel, e `AMBIGUOUS`, nunca evidencia nem obrigatoria,
     em descricao e em requisitos estruturados. Um qualificador explicito de
     abertura (`Requirements:`, `Nice to have:`, `No experience with`)
     continua prevalecendo.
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
   como `MENTIONED`; qualificadores da propria oracao prevalecem, e
   `AMBIGUOUS` nunca e promovida.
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
10. **Desempenho linear.** Cada oracao e lida uma vez por padrao de termos.
    As ocorrencias do termo e os qualificadores ja saem ordenados das buscas;
    sao combinados por uma fusao linear e percorridos com cursores que so
    avancam, sem ordenar a oracao nem fazer busca por token, e as duas
    passagens sobre a estrutura sao lineares no numero de elementos. Os limites
    operacionais de entrada existentes (por exemplo, `max_response_bytes` do
    Greenhouse) permanecem; o analisador nao precisa de limite proprio.
11. **Analisador estrutural unico.** `_structure` le a oracao uma unica vez:
    localiza as ocorrencias do termo e os qualificadores (um vocabulario de
    abertura e um de fechamento, unica definicao do que abre ou fecha uma
    lista, sobreposicoes fundidas) e divide o restante em separadores (com o
    conector registrado; `e` seguido de qualificador e verbo, ja absorvido no
    qualificador), palavras e quebras (verbos e negacoes soltos, pontuacao).
    Palavras consecutivas formam segmentos. `_classify` percorre essa estrutura
    duas vezes: primeiro da direita para a esquerda, registrando o
    qualificador de fechamento que alcanca o fim de cada segmento, os
    conectores atravessados e se um substantivo encerra a lista (forma partida
    `No <lista> experience`); depois da esquerda para a direita, determinando o
    qualificador de abertura que alcanca o inicio de cada segmento (local se
    adjacente, herdado se chega atraves de segmentos de ate 3 palavras ligados
    por separadores) e classificando cada ocorrencia nessa mesma passagem. Nao
    existe outro mecanismo que interprete a lista.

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
| `Nice to have:`, `No experience with` ou `We do not use` + 12, 13, 30 ou 60 itens + `Python` | Python opcional, sem obrigatoriedade ou excluido, em qualquer comprimento |
| `Requirements:` + 60 itens + `Python` | Python obrigatorio |
| `Python, <60 itens> are not required` | Python sem obrigatoriedade |
| `No experience with <60 itens> or Python is required.` | Python sem obrigatoriedade |
| `Nice to have: <60 itens>, Python is required` | Python obrigatorio (local prevalece) |
| `Kotlin, a plus`; `Python, not required` | opcional; sem obrigatoriedade |
| `Python, <12 itens>, required` e `Python, required` (descricao e estruturado) | `AMBIGUOUS`: nem requisito, nem indicio, nem fundamento, nem ingles |
| idem com `, mandatory`, `, essential`, `, obrigatorio`, `, exigido`, `/ required` e `, and required` | `AMBIGUOUS` |
| `Requirements: tool0, Python, required`; `Nice to have: tool0, Python, required` | obrigatorio; opcional (abertura explicita prevalece) |
| `Nice to have:` na descricao seguido de linha `Kotlin` | Kotlin somente mencao, nunca obrigatorio |
| `Required: Java`; `Requisitos obrigatorios: Python, Django`; `Python is a must` | obrigatorios |
| `Nice to have: Kotlin, advanced English.` | sem risco de ingles nem revisao |
| `Nice to have: Kotlin, aws` | `cloud` nao e fundamento exigido |

2. Regressao de impacto: o cenario ficticio da Missao 15 com ingles em lista
   opcional mantem a prioridade e a recomendacao do baseline, sem revisao
   humana; lacunas obrigatorias falsas e `recommended_despite_stack_difference`
   falso nao ocorrem.
3. Todos os testes existentes continuam validos, exceto a assercao da versao do
   algoritmo, atualizada para `deterministic-scorer-4`, e os casos que
   codificavam os limites de alcance, substituidos pela semantica ilimitada.
4. Desempenho: oracao com 8.000 ocorrencias (64 mil caracteres) abaixo de
   0,5 s e crescimento linear (dobrar a entrada no maximo triplica o tempo).
7. Modelo de referencia independente versionado, derivado do texto deste
   plano, verificado em teste combinatorio (contagens 0, 1, 2, 12, 13 e 60 em
   cada lado) e em teste aleatorio com sementes fixas (separador sorteado por
   intervalo, itens de 1 a 3 palavras, qualificador ligado por espaco,
   virgula ou verbo, listas de ate 60 itens).
8. Simplicidade estrutural demonstrada no registro: um unico mecanismo de
   interpretacao da lista, sem limites de alcance.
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
