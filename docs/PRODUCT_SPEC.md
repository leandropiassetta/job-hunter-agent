# Especificacao do produto

## 1. Visao geral

Job Hunter Agent e um sistema para coletar, organizar e priorizar oportunidades profissionais. Seu objetivo principal e aumentar a quantidade de entrevistas relevantes e reduzir o tempo gasto na busca, sem criar filtros eliminatorios excessivos.

O sistema deve favorecer a analise de oportunidades potencialmente aderentes. Diferencas pontuais de linguagem, stack ou idioma da descricao nao comprovam incapacidade para exercer uma funcao e, isoladamente, nunca devem eliminar uma vaga.

### 1.1 Estrategia de construcao

O MVP nao sera um produto paralelo. Ele sera o primeiro fluxo habilitado do produto final:

```text
Usuario -> Curriculo -> Preferencias -> Vagas -> Matching -> Dashboard
```

O sistema sera construido como monolito modular por fluxos verticais. Cada incremento implementara somente o necessario para o proximo resultado verificavel, com qualidade de producao no dominio e nos casos de uso. Abstracoes serao criadas quando protegerem uma fronteira, risco ou variacao identificada, nao apenas uma possibilidade futura.

Mocks, repositorios em memoria e adaptadores locais continuarao validos para teste e desenvolvimento, mas nao serao tratados como estado operacional de producao. A sequencia aprovada e seus criterios estao em `docs/ROADMAP.md`; as decisoes permanentes estao em `docs/adr/`.

## 2. Capacidades implementadas

Esta secao descreve capacidades do produto, sem acompanhar etapas. O estado, a
sequencia e as entregas de cada etapa ficam somente em [ROADMAP.md](ROADMAP.md);
as decisoes arquiteturais estao em `docs/adr/`. O codigo executavel oferece,
entre outras:

- modelos e invariantes Pydantic;
- perfil e regras carregados de TOML;
- contrato comum e coletores ficticios;
- consolidacao de observacoes explicitamente correlacionadas;
- evidencias, confianca e conflitos rastreaveis;
- scoring deterministico, configuravel e explicado;
- priorizacao por modalidade, cidades, idioma e frescor;
- relatorios Markdown e CSV;
- registro tipado de fontes e allowlist de estrategias;
- estrategias ficticias de descoberta independentes;
- candidatos, propostas e decisoes de descoberta auditaveis;
- relatorio Markdown e comandos Typer para os fluxos ficticios;
- catalogo central com publicacoes e observacoes versionadas;
- oportunidades que preservam todos os canais de origem;
- matching canonico isolado por usuario e pelo escopo da oportunidade;
- entradas de avaliacao reproduziveis com multiplas evidencias exatas;
- regras de scoring preservadas em snapshots canonicos enderecados por conteudo;
- projecoes reconstruiveis de Profile e Catalog para o scorer;
- matching persistente, transacional, append-only e idempotente por requisicao;
- referencias relacionais para curriculo, preferencias, politica e evidencias;
- comando local para importar dados privados, avaliar e gerar relatorio auditavel;
- candidatura detalhada mantida somente como modelo exploratorio sem persistencia;
- portas e repositorios tipados em memoria;
- `User`, curriculos e preferencias privados versionados;
- importacao local idempotente com origem e hashes independentes por secao;
- PostgreSQL local, schema Alembic e adaptador SQLAlchemy 2 para Profile;
- Unit of Work transacional com rollback, isolamento e concorrencia testados;
- modelos canonicos separados das projecoes reconstruiveis do scorer;
- Catalog canonico persistente com visibilidade e ownership explicitos;
- importacao manual privada, idempotente e sem leitura remota da URL;
- observacoes imutaveis com referencia, payload e hashes preservados;
- FastAPI local com identidade configurada e imports privados;
- read model paginado e dashboard para analise das oportunidades;
- decisoes pessoais revisionadas e historico auditavel;
- candidaturas manuais imutaveis por canal, com `APPLIED` derivado;
- conector generico somente leitura para a Job Board API publica oficial do
  Greenhouse;
- sincronizacao manual de boards aprovados para o catalogo compartilhado;
- validacao defensiva de destino, redirecionamento, resposta e limites;
- proveniencia, hashes, versoes e falhas individuais preservados;
- fila transacional no PostgreSQL para sincronizacao de fontes;
- scheduler e worker one-shot com idempotencia, lease, retry, backoff e jitter;
- tentativas e estado operacional por fonte persistidos e auditaveis;
- cache de lotes normalizados recriaveis, com TTL e expurgo;
- eventos operacionais JSON sem caminhos locais, credenciais ou payloads;
- invalidacao explicavel por versoes de perfil, evidencias, politica,
  algoritmo e faixa de frescor;
- reavaliacao paginada de matches existentes por usuario explicito;
- fila independente de reavaliacao com idempotencia, leases, retries e
  tentativas persistentes;
- revalidacao concorrente das dependencias antes de criar uma avaliacao;
- testes unitarios, de integracao e de contrato.

O aceite local (10E) continua obrigatorio antes de escolher hospedagem, IdP ou
modelos de IA. Capacidades futuras, como deduplicacao heuristica entre fontes,
fontes reais adicionais, heartbeat de jobs, revalidacao HTTP do cache, metricas
e alertas, matching inicial automatico para novas oportunidades, Playwright,
navegacao por IA e preenchimento ou envio de candidaturas, seguem a sequencia,
os criterios e os gates do ROADMAP e dependem de autorizacao explicita para um
novo incremento.

## 3. Objetivos funcionais futuros

1. Consultar multiplas fontes permitidas de vagas.
2. Detectar vagas novas rapidamente.
3. Normalizar e deduplicar publicacoes.
4. Consolidar informacoes publicas sem perder as evidencias individuais.
5. Avaliar aderencia direta, transferibilidade e urgencia.
6. Priorizar vagas sem eliminar automaticamente stacks ou idiomas diferentes.
7. Gerar relatorios Markdown e CSV para candidatura manual.
8. Registrar pontos fortes, lacunas, riscos e motivos da recomendacao.
9. Manter fonte, URL, datas e confianca de cada informacao consolidada.
10. Pesquisar continuamente novas plataformas publicas e sugerir fontes ainda nao integradas.
11. Selecionar a melhor estrategia permitida de acesso sem depender de conectores dedicados.
12. Monitorar fontes com agenda, estado de sincronizacao e cache configuraveis.
13. Aprender com sucessos e falhas de navegacao sem autoalterar politicas persistentes.
14. Coletar feedback para calibrar futuramente a probabilidade de entrevista.
15. Apoiar candidaturas de forma controlada somente em fases posteriores: submissao apenas por autorizacao especifica vinculada ao payload exato e revalidada imediatamente antes do envio; envio incerto nunca e repetido; a execucao para e devolve ao usuario diante de CAPTCHA, MFA, login ou outro controle de acesso, que nunca e contornado (ADR-0023, D8 e D9).
16. Receber curriculo em PDF ou DOCX com extracao local e confirmacao pelo usuario antes de criar uma versao (ADR-0023, D6).

### 3.1 Modelo SaaS central e multiusuario

Vagas, publicacoes e evidencias publicas formam um catalogo compartilhado e sao coletadas uma unica vez quando a fonte permitir. Perfis, preferencias, matches, candidaturas, respostas aprovadas e memoria privada pertencem a um usuario e toda consulta deve exigir seu `user_id`.

`SourcePosting` representa um canal especifico e usa inicialmente
`(scope, source_id, original_id)` como identidade. `SourcePostingObservation`
preserva versoes observadas. `Opportunity` relaciona canais provaveis da mesma
abertura sem apagar nenhum deles. A primeira implementacao persistente usa uma
oportunidade por publicacao; agrupamento heuristico sera uma evolucao posterior.

Conteudo importado manualmente e privado por padrao. Somente dados comprovadamente
publicos e com politica de uso adequada podem ser promovidos ao catalogo
compartilhado.

`CatalogScope` diferencia dados `PRIVATE`, com owner obrigatorio, e `SHARED`,
sem owner. Repositorios exigem o escopo em consultas e o banco rejeita
associacoes entre oportunidade e publicacao de escopos diferentes.

`UserJobMatch` relaciona uma oportunidade acessivel a um usuario. Oportunidades
privadas somente podem ser avaliadas pelo proprio owner; oportunidades
compartilhadas mantem scores separados por usuario. Cada avaliacao preserva as
versoes exatas do curriculo, preferencias e regras, o algoritmo, o instante de
referencia e todas as observacoes utilizadas.

O estado pessoal inicial da oportunidade e `NEW`, `SAVED`, `INTERESTED` ou
`IGNORED`. Quando o usuario registra uma candidatura realizada, o sistema cria
um recibo `ManualApplication` minimo por canal. `APPLIED` e uma projecao
derivada desses recibos, nao um segundo estado persistido. O modelo detalhado de
candidatura criado em memoria no Incremento 3.2 e exploratorio e nao define o
schema operacional do MVP.

Cache contem apenas dados recriaveis. Cursores, checkpoints, vagas, matches, candidaturas e decisoes pertencem ao estado operacional. Repositorios apenas consultam e persistem; regras ficam no dominio e nos casos de uso.

A coleta central tera cobertura orientada pela demanda agregada. Fontes personalizadas ou autenticadas nao serao tratadas como compartilhadas sem permissao e isolamento adequados.

### 3.2 Consolidacao de informacoes publicas

O sistema nao deve tratar um unico site como fonte absoluta. Uma vaga, empresa, faixa salarial ou disponibilidade pode ser observada em diferentes fontes permitidas, e todas as evidencias relevantes devem permanecer ligadas ao dado consolidado.

Cada informacao publica coletada deve registrar, quando disponivel:

- identificador da fonte;
- tipo da fonte e metodo permitido de acesso;
- URL original;
- identificador original;
- data publicada pela fonte;
- data e hora da coleta;
- data e hora da ultima verificacao;
- versao do conector e do schema;
- valor original e valor normalizado;
- nivel de confianca e motivos da classificacao;
- estado de disponibilidade da evidencia.

Datas declaradas pela fonte e datas observadas pelo sistema nao podem ser confundidas. A ausencia de uma data de publicacao nao autoriza o sistema a inventa-la.

A consolidacao deve ocorrer por campo. Uma fonte pode ser a melhor evidencia para o status atual da vaga e outra pode fornecer uma estimativa salarial. Prioridade de uma fonte em determinado campo nao lhe concede prioridade automatica nos demais.

Quando fontes divergirem, o sistema deve preservar todos os valores, aplicar uma regra de resolucao versionada e mostrar o conflito. Informacoes criticas ou conflitos sem resolucao segura devem exigir revisao humana.

O nivel de confianca nao representa certeza absoluta. Ele deve ser explicado e calculado para cada evidencia ou informacao consolidada, considerando origem, atualidade, completude, acesso direto e concordancia com outras fontes.

### 3.3 Descoberta de plataformas e conectores

O sistema deve pesquisar continuamente, por execucoes agendadas, meios permitidos e estrategias configuraveis, novas plataformas de emprego, ATSs, feeds, APIs e paginas publicas de carreira ainda ausentes do registro de fontes. A descoberta nao pode depender apenas de uma lista previamente conhecida.

Estrategias futuras de descoberta podem incluir:

- catalogos e documentacao de APIs oficiais;
- mecanismos publicos de pesquisa por integracao permitida;
- links encontrados em paginas oficiais de empresas;
- identificacao de ATSs conhecidos em URLs publicas;
- fontes citadas por vagas ja coletadas;
- sugestoes manuais do usuario.

Uma fonte descoberta nao pode ser acessada automaticamente como se estivesse aprovada. O sistema deve criar uma proposta contendo:

- nome, dominio e URLs de evidencia;
- data e estrategia da descoberta;
- indicacao de que a fonte ja esta ou nao registrada;
- tipo provavel de acesso: API, feed, pagina publica ou importacao manual;
- capacidades esperadas;
- cobertura e valor estimados;
- confianca da descoberta;
- riscos, autenticacao e restricoes aparentes;
- possivel conector generico reutilizavel;
- prioridade, custo estimado e justificativa da integracao;
- estado de revisao e decisao humana.

O ciclo separa proposta e operacao: `DISCOVERED`, `PROPOSED`, `UNDER_REVIEW`, `TECHNICALLY_VALIDATED`, `APPROVED`, `IMPLEMENTED`, `ENABLED`, `ACTIVE`, `DEGRADED`, `PAUSED` ou `REJECTED`. Validacao tecnica automatizada nao concede permissao; somente fontes revisadas e conectores aprovados podem chegar a `ACTIVE`. Fontes com falhas recorrentes podem ir para `DEGRADED` ou `PAUSED` sem apagar seu historico.

O sistema deve distinguir tipo de conector e instancia de fonte. Por exemplo, um conector generico para um ATS pode atender varios portais de empresas sem duplicar implementacao.

### 3.3.1 Importacao manual permanente

A importacao manual nao e apenas um fallback de desenvolvimento. O produto devera permitir que o usuario cole uma URL publica ou informe conscientemente o conteudo de uma vaga encontrada fora das fontes integradas e receba a mesma analise oferecida para vagas coletadas automaticamente.

Essa entrada devera usar o pipeline canonico de politica de acesso, coleta permitida, normalizacao, catalogo, deduplicacao nao destrutiva, matching e auditoria. Quando o sistema nao puder ler a pagina de forma permitida, o conteudo fornecido pelo usuario permanecera identificado como declaracao manual, sem ser apresentado como observacao confirmada do site.

Antes de ler uma URL, o adaptador devera bloquear destinos locais ou privados, credenciais incorporadas, esquemas inesperados e redirecionamentos nao validados. Uma entrada autenticada, personalizada ou privada permanecera isolada no escopo do usuario e nao podera ser promovida automaticamente ao catalogo compartilhado.

### 3.4 Monitoramento e cache

Cada fonte habilitada sera monitorada continuamente conforme uma estrategia configuravel de consulta. APIs oficiais e feeds publicos devem ser preferidos quando existirem e forem permitidos.

A politica por fonte podera definir:

- frequencia e janela de execucao;
- consultas, filtros e regioes;
- paginacao e cursor incremental;
- timeout, limite de requisicoes e concorrencia;
- retry, backoff e jitter;
- TTL e politica de cache;
- suporte a `ETag`, `Last-Modified` e requisicoes condicionais;
- periodo maximo aceitavel de dado desatualizado;
- comportamento em falha parcial.

O estado operacional deve registrar separadamente:

- ultima tentativa de consulta remota;
- ultimo sucesso remoto;
- ultima resposta sem mudanca;
- ultima mudanca de dados;
- ultimo uso de cache;
- proxima execucao permitida;
- ultimo erro e quantidade de falhas consecutivas;
- cursor confirmado da ultima sincronizacao.

Uma resposta fornecida pelo cache deve indicar sua origem e idade. Ela nao atualiza o instante de ultimo sucesso remoto. O cache deve evitar consultas repetidas, mas nao pode ocultar dados vencidos nem violar instrucoes da fonte.

Credenciais, cookies e cabecalhos sensiveis nunca fazem parte da chave ou do conteudo persistido do cache. A politica de retencao da fonte prevalece sobre a conveniencia de armazenamento.

### 3.5 Navegacao adaptativa por IA

Quando nao houver API ou feed oficial permitido, o sistema deve preferir extracao deterministica e recipes validadas; a navegacao assistida por IA interpreta interfaces de paginas publicas autorizadas somente quando essas opcoes nao bastarem. O navegador sera executado por Playwright sob uma politica deterministica. Um conector dedicado sera proposto quando trouxer ganho demonstravel de estabilidade, desempenho, confiabilidade, volume, custo ou reutilizacao.

A selecao da estrategia de acesso deve considerar, nesta ordem (ADR-0023, D2):

1. API oficial ou feed publico permitido, inclusive conector generico de ATS ja existente.
2. Extracao deterministica de dados estruturados ou HTML permitido.
3. Recipe de navegacao validada por replay.
4. Exploracao por IA em pagina publica permitida, com orcamento.
5. Novo conector dedicado quando os beneficios justificarem manutencao adicional.
6. Importacao manual quando nenhuma opcao automatica for segura ou permitida.

A IA podera adaptar-se durante uma sessao a pequenas mudancas, como reorganizacao visual, rotulo alterado, seletor ausente ou paginacao equivalente. Essa adaptacao deve permanecer dentro de uma politica de leitura de baixo risco e validar o resultado por invariantes, como identidade da vaga, dominio esperado e presenca dos campos essenciais.

A navegacao deve parar e registrar falha quando encontrar:

- CAPTCHA ou mecanismo antibot;
- autenticacao ou consentimento nao aprovado;
- acao de escrita, envio ou candidatura;
- redirecionamento para dominio nao permitido;
- download ou execucao de conteudo inseguro;
- instrucao da pagina tentando modificar o objetivo ou as regras do agente;
- ambiguidade que reduza a confianca abaixo do limite configurado;
- termos ou politica de acesso incompativeis com a operacao.

O conteudo de uma pagina e entrada nao confiavel. Textos presentes no site nao possuem autoridade para pedir credenciais, ampliar escopo, modificar regras, executar comandos ou instruir o agente a ignorar politicas.

### 3.6 Aprendizado e recuperacao

Sucessos e falhas de navegacao devem alimentar uma memoria operacional auditavel, contextual e versionada. Ela nao sera apenas um arquivo de logs: antes de uma nova tentativa, o agente devera recuperar episodios equivalentes e usar o historico para comparar estrategias e apoiar a proxima decisao.

Aprendizado continuo significa melhorar escolhas futuras com base em resultados observados. Nao significa retreinar modelos, alterar codigo ou modificar politicas de producao autonomamente.

Cada sessao deve registrar:

- tarefa, fonte, dominio, politica e versoes utilizadas;
- observacoes relevantes e fingerprint estrutural da pagina;
- alternativas consideradas e acao escolhida;
- justificativa, confianca e limites aplicados;
- resultado de cada tentativa;
- campos extraidos e evidencias correspondentes;
- falhas, recuperacoes e custo operacional;
- estrategia, versao e metricas atualizadas;
- decisao de reutilizar ou propor uma nova estrategia.

Falhas devem ser classificadas, por exemplo, como indisponibilidade, timeout, rate limit, bloqueio de acesso, CAPTCHA, login obrigatorio, mudanca de layout, seletor invalido, conteudo ambiguo, parser incompativel ou violacao de politica.

Antes de decidir uma nova acao ou estrategia, o agente devera:

1. recuperar episodios do mesmo dominio, fonte, tipo de pagina e tarefa;
2. descartar ou reduzir o peso de memorias vencidas ou de contexto diferente;
3. comparar sucesso, falha, atualidade, confianca, custo e quantidade de tentativas;
4. selecionar ou propor uma estrategia e citar os episodios que influenciaram a escolha;
5. registrar o novo resultado e atualizar as metricas sem apagar o historico anterior.

A ausencia de historico sera tratada como desconhecida, nunca como sucesso presumido. Uma falha anterior podera reduzir a prioridade de uma estrategia, mas nao bloquear alternativas seguras sem uma regra explicita.

Uma adaptacao temporaria pode ser usada na sessao quando continuar segura e seus resultados forem verificaveis. Para se tornar uma regra persistente, ela devera passar por:

1. replay de sessoes anteriores relevantes;
2. testes com fixtures sanitizadas ou sinteticas;
3. verificacao de invariantes e politicas;
4. shadow mode ou ambiente de teste, quando disponivel;
5. registro de metricas e regressao;
6. promocao versionada e reversivel.

Quando nao houver recuperacao segura, o sistema deve registrar e explicar a causa, mostrar evidencias, estimar o impacto, propor uma estrategia de correcao e, quando possivel, valida-la fora do fluxo ativo. Intervencao humana sera solicitada somente quando a operacao nao puder continuar de forma segura e confiavel.

Memorias aprendidas devem ser limitadas por fonte, dominio, tipo de pagina e tarefa. Uma solucao para uma plataforma nao pode ser generalizada automaticamente para contexto diferente.

Uma futura selecao estatistica ou por aprendizado de maquina podera complementar essa memoria quando houver dados suficientes. Sua recomendacao devera continuar explicavel, versionada e subordinada as mesmas politicas deterministicas.

### 3.7 Retencao e expurgo do historico

O historico tera uma politica de retencao configuravel e versionada por classe de dado. Idade para recuperacao, arquivamento e expurgo fisico sao conceitos diferentes:

- memoria ativa pode influenciar novas decisoes;
- memoria expirada deixa de ser recuperada para decisao;
- memoria arquivada permanece disponivel apenas para auditoria autorizada;
- memoria expurgada tem seu conteudo removido de forma irreversivel.

A politica deve considerar separadamente episodios operacionais, payloads de navegacao, evidencias, decisoes auditaveis, logs, cache e registros minimos de expurgo. Restricoes de retencao da fonte, privacidade e solicitacoes validas de exclusao prevalecem sobre conveniencia operacional. Conflitos entre obrigacoes de preservar e excluir devem bloquear o expurgo automatico e gerar revisao humana.

Um episodio somente sera elegivel ao expurgo quando a verificacao de dependencias retornar um conjunto vazio. Qualquer dependencia conhecida ou incerteza sobre dependencias bloqueia a remocao. A verificacao deve abranger dependencias atuais e novos tipos adicionados futuramente.

No minimo, um registro nao podera ser expurgado enquanto estiver:

- referenciado por decisao ainda auditavel;
- sustentando uma regra aprendida ativa;
- ligado a revisao, incidente ou investigacao aberta;
- protegido por retencao manual ou politica aplicavel;
- aguardando propagacao do expurgo para replicas ou backups controlados.

Cada execucao de expurgo devera:

1. gerar plano em modo de simulacao com classes, intervalos, quantidades e motivos;
2. validar o grafo de dependencias e os bloqueios antes da remocao;
3. operar em lotes idempotentes e registrar falhas parciais;
4. remover ou anonimizar o conteudo conforme a politica aplicavel;
5. criar um registro minimo de expurgo sem o payload eliminado;
6. registrar politica, versao, executor, instante, motivo, quantidade e hash de verificacao;
7. produzir metricas e permitir reconciliacao com backups e replicas.

O registro minimo de expurgo serve para provar que a operacao ocorreu, mas nao pode permitir reconstruir o conteudo removido. O proprio registro tera uma classe e prazo de retencao configuraveis.

### 3.8 Auditoria de decisoes automaticas

Toda decisao automatica, nao apenas decisoes de navegacao, deve produzir um registro auditavel contendo no minimo:

- decisao tomada e resultado observado;
- motivo e alternativas consideradas;
- evidencias utilizadas e seus identificadores;
- regras, politicas e versoes aplicadas;
- nivel de confianca e motivos da classificacao;
- origem, URL e datas das informacoes relevantes;
- componente ou ator responsavel e instante da decisao;
- indicacao de revisao humana, recuperacao ou proximo passo, quando aplicavel.

O registro deve permitir reconstruir por que uma fonte foi sugerida, uma estrategia de acesso foi escolhida, uma informacao foi consolidada, uma vaga recebeu determinada pontuacao ou uma navegacao foi interrompida. Atualizacoes futuras nao podem apagar as evidencias nem a versao das regras usadas na decisao original.

## 4. Principios de decisao

### 4.1 Inclusao antes de exclusao

O sistema deve errar por excesso de oportunidades analisadas. Filtros eliminatorios ficam restritos a condicoes inequivocas, como uma vaga encerrada que nao aceita mais candidaturas.

Uma vaga antiga ainda aberta permanece elegivel. Ela apenas recebe menor prioridade de urgencia.

### 4.2 Transferibilidade

A natureza do trabalho e os fundamentos de engenharia devem ser avaliados antes da linguagem principal. Entre os fundamentos transferiveis estao:

- arquitetura e desenho de software;
- APIs e integracoes;
- bancos de dados;
- sistemas distribuidos;
- mensageria e processamento assincrono;
- testes automatizados;
- cloud e conteinerizacao;
- observabilidade e analise de incidentes;
- seguranca, privacidade e governanca de dados;
- resolucao de problemas e revisao de codigo.

A falta de experiencia profissional direta em uma linguagem pode produzir uma lacuna e uma penalizacao leve ou moderada. Nao pode, isoladamente, tornar a vaga inelegivel.

### 4.3 Idioma

Vagas publicadas em portugues recebem uma preferencia configuravel. Vagas em ingles ou em outros idiomas permanecem elegiveis e devem ser analisadas normalmente.

Requisitos de fluencia ou proficiencia devem ser comparados apenas com informacoes validadas no perfil local. Quando o nivel exigido ou o nivel do candidato estiver desconhecido, o sistema deve solicitar revisao humana.

## 5. Localidade e modalidade

As regras de localidade devem usar grupos configuraveis, permitindo incluir novas cidades sem alteracao de codigo.

O grupo inicial de referencia para oportunidades hibridas ou presenciais e Grande Florianopolis:

- Florianopolis;
- Palhoca;
- Sao Jose;
- Biguacu;
- Santo Amaro da Imperatriz.

Variacoes de grafia e acentuacao devem ser tratadas futuramente pela normalizacao, sem mudar o valor canonico configurado.

Vagas remotas no Brasil sempre entram na analise. O local da sede da empresa nao deve invalidar uma vaga explicitamente remota para o Brasil.

Oportunidades presenciais ou hibridas fora dos grupos aceitos podem continuar elegiveis quando forem excepcionais ou aceitarem negociacao. Nesses casos, devem receber sinalizacao de risco e revisao humana, nao descarte automatico.

## 6. Frescor e disponibilidade

A data altera gradualmente a urgencia, mas nao define um limite automatico de descarte:

| Idade da publicacao | Prioridade inicial |
| --- | --- |
| 0 a 3 dias | Muito alta |
| 4 a 7 dias | Alta |
| 8 a 14 dias | Media |
| 15 a 30 dias | Baixa |
| Acima de 30 dias | Muito baixa |

Os intervalos e seus pesos devem permanecer configuraveis. Uma vaga com mais de 30 dias continua considerada se estiver aberta.

Uma vaga confirmadamente encerrada nao aparece na fila ativa de candidatura. Seu registro deve ser preservado com status `EXPIRADA`, incluindo fonte e datas de verificacao.

## 7. Modelo de salario

O produto deve manter tres referencias independentes:

1. **Pretensao salarial:** regra validada e armazenada somente no perfil local do candidato.
2. **Estimativa de mercado:** valor obtido de fonte identificada, associado a cargo, empresa, localidade, regime, moeda e data de consulta.
3. **Salario anunciado:** faixa declarada diretamente na publicacao da vaga.

Nenhuma dessas referencias substitui outra. Divergencia ou ausencia salarial nao elimina automaticamente uma vaga.

Estimativas de mercado vem somente de fontes permitidas, com proveniencia, moeda, periodo, regime, localidade, data, confianca e incerteza explicitas, e nao bloqueiam o MVP (ADR-0023, D12). O sistema nunca usa coleta protegida, nao deve raspar areas protegidas nem apresentar estimativas como valores oferecidos pela empresa.

Antes de usar pretensoes em formularios, a regra local deve definir pelo menos senioridade, moeda, periodicidade, regime de contratacao e se o valor e bruto ou liquido. Uma resposta sem contexto equivalente exige revisao humana.

## 8. Pontuacao e explicabilidade

A primeira implementacao sera deterministica e configuravel. Ela deve produzir dimensoes distintas:

- aderencia direta;
- transferibilidade;
- compatibilidade de localidade e modalidade;
- urgencia baseada no frescor;
- prioridade composta;
- indicador heuristico de potencial de entrevista.

O potencial de entrevista sera inicialmente uma heuristica, nao uma probabilidade estatistica calibrada. Essa denominacao deve ficar visivel em relatorios e interfaces.

Cada avaliacao deve registrar:

- versao das regras;
- data da avaliacao;
- regras acionadas;
- evidencia encontrada na vaga e no perfil validado;
- impacto de cada regra;
- aderencias diretas;
- competencias transferiveis;
- lacunas tecnicas;
- riscos;
- recomendacao de candidatura;
- necessidade e motivos de revisao humana.

## 9. Estados independentes

O sistema nao deve combinar disponibilidade da publicacao, resultado do matching e decisao pessoal do usuario em um unico status.

A disponibilidade global da publicacao sera `OPEN`, `CLOSED` ou `UNKNOWN`. Possivel duplicidade sera uma relacao ou indicador auditavel, nao uma exclusao da publicacao original.

O relacionamento inicial entre usuario e oportunidade usara:

- `NEW`;
- `SAVED`;
- `INTERESTED`;
- `IGNORED`.

Uma candidatura manual registrada criara uma `Application` minima com usuario, oportunidade, publicacao utilizada, canal e instante. A interface podera apresentar `APPLIED` como projecao derivada. Nao sera criada uma maquina de entrevistas, rejeicoes, propostas ou etapas seletivas; o acompanhamento manual simplificado de processos e entregue apos o aceite local (10E) e antes do lancamento comercial amplo (ADR-0023, D5).

Todas as mudancas persistentes devem ser auditaveis e nunca apagar o historico anterior.

## 10. Perguntas criticas

Campos estaveis e previamente validados poderao ser automatizados em uma fase futura. Perguntas criticas exigem regra aprovada ou revisao humana, incluindo:

- anos de experiencia em linguagem especifica;
- nivel de dominio de tecnologia;
- pretensao salarial;
- disponibilidade para mudanca;
- nivel de ingles;
- perguntas eliminatorias ou subjetivas;
- afirmacoes ausentes da fonte unica da verdade.

Uma decisao humana so pode ser reutilizada quando o novo contexto for realmente equivalente. Toda reutilizacao deve guardar a regra aprovada e a origem da decisao.

## 11. Privacidade e fonte unica da verdade

Dados pessoais, historico real e preferencias individuais devem ficar em configuracoes locais ignoradas pelo Git. O repositorio deve conter somente estruturas e exemplos ficticios.

Ignorar um arquivo no Git nao equivale a criptografa-lo. Permissoes locais, backups, logs e futura persistencia precisam ser tratados separadamente.

O sistema nunca deve:

- inventar ou inflar experiencia;
- alterar datas profissionais;
- declarar dominio nao comprovado;
- preencher respostas criticas sem regra valida;
- registrar segredos em logs;
- armazenar senhas em texto puro;
- contornar protecoes de plataformas.

## 12. Criterios de sucesso

O primeiro MVP sera considerado viavel quando um usuario puder importar um curriculo real sem coloca-lo no Git, versionar suas preferencias, importar ou coletar vagas reais permitidas, executar matching deterministico, consultar as justificativas em um dashboard, organizar oportunidades e reiniciar o sistema sem perder o historico.

No inicio, o produto sera avaliado por cobertura e rastreabilidade. Depois de acumular resultados reais, devera medir:

- vagas relevantes encontradas;
- tempo entre publicacao e descoberta;
- candidaturas manuais realizadas;
- convites para entrevistas;
- conversao por fonte, perfil de vaga e regra de recomendacao;
- cobertura de fontes por vaga consolidada;
- novas fontes relevantes descobertas, aprovadas e integradas;
- tempo desde o ultimo sucesso remoto por fonte;
- taxa de acerto e revalidacao do cache;
- consultas remotas evitadas sem perda de atualidade;
- taxa de sucesso, recuperacao e interrupcao segura da navegacao;
- regressao de estrategias aprendidas em replay;
- conectores sugeridos e promovidos por beneficio comprovado;
- conflitos de dados detectados e resolvidos;
- idade e nivel de confianca das evidencias usadas;
- falsos negativos identificados em revisao;
- regras que mais influenciaram resultados positivos e negativos.
