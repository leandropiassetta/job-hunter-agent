# ADR-0021: Escopo e sequencia do MVP SaaS

- Status: Aceito
- Complementado por: ADR-0023 (upload de curriculo, sequencia 10B2 e 10B3, entregas de valor)
- Data: 2026-11-27
- Complementa: ADR-0020

## Contexto

O produto funciona como MVP pessoal local: Profile, catalogo, matching
deterministico auditavel, conector Greenhouse, fila operacional e identidade
OIDC. O objetivo agora e transforma-lo em um MVP SaaS publico, no qual qualquer
pessoa consiga cadastrar seu perfil e receber vagas ranqueadas e justificadas
sem operar comandos locais.

Esse objetivo exige decisoes de publico, fontes, interface, custo e ordem de
entrega. O ADR-0020 continua em vigor: aceite local antes de escolher
infraestrutura e IA. Este ADR define o que entra no MVP e em que sequencia, sem
autorizar nenhuma conta ou recurso externo.

## Decisao

- Publico: cadastro aberto, com teto configuravel de contas e cotas por usuario.
- Foco: vagas de engenharia de software no Brasil.
- Vagas: Greenhouse, Lever e Ashby a partir de uma lista curada e revisada de
  empresas, mais "colar vaga". Gupy (API oficial somente para clientes
  Enterprise), LinkedIn e Indeed ficam fora do MVP.
- Perfil: formulario com o texto do curriculo colado, sem IA.
- Interface: SPA React + TypeScript + Vite servida pelo FastAPI na mesma origem.
- Custo alvo: ate US$ 15 por mes.

Sequencia da Etapa 10:

- 10A: scoring v2;
- 10B: API JSON e SPA;
- 10C: feed automatico e worker continuo;
- 10D: Lever, Ashby e registro curado de fontes;
- 10E: aceite local (gate humano);
- 10F: endurecimento para cadastro aberto;
- 10G: infraestrutura e lancamento (gate humano).

Gates:

- o ADR-0020 continua valendo: o aceite local (10E) precede a escolha de
  hospedagem, IdP e modelos de IA;
- nenhuma conta externa e criada antes da aprovacao humana da 10G;
- a porta de IA passa a ser a Etapa 11.

## Consequencias

- O roadmap ganha a Etapa 10 (MVP SaaS) com subetapas 10A a 10G; a porta de IA
  vira Etapa 11 e o segundo conector real e absorvido pela 10D.
- Os itens restantes da Etapa 9 (observabilidade, retencao, exportacao e
  liberacao externa) passam a ser tratados na Etapa 10.
- Cadastro aberto exige cotas, teto de contas, limites de uso e revisao de
  seguranca e privacidade antes do lancamento (10F).
- A lista curada de empresas torna a cobertura previsivel e revisavel, mas
  limita o volume de vagas ao que as tres plataformas expoem publicamente.
- O texto do curriculo colado e a extracao sem IA limitam a riqueza do Profile
  inicial; a IA permanece uma evolucao separada.
- A SPA na mesma origem evita CORS e um segundo processo em producao, ao custo
  de acoplar o empacotamento do frontend ao da API.

## Alternativas consideradas

- Publicar antes do aceite local: rejeitada, pois contraria o ADR-0020 e
  anteciparia custo e exposicao sem evidencia de utilidade.
- Next.js com servidor Node: rejeitada; exige processo extra, proxy, revisao de
  CSP e cookies e aumenta o custo.
- IA para extrair o perfil: adiada para a Etapa 11, depois do aceite e de
  politica de dados.
- Segundo conector somente depois da IA: rejeitada, porque fontes automaticas
  sao requisito do MVP.
