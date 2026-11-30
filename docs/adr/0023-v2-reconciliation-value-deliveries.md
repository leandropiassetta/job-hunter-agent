# ADR-0023: Reconciliacao V2, entregas de valor e sequencia

- Status: Aceito
- Data: 2026-11-30
- Complementa: ADR-0020, ADR-0021

## Contexto

O [plano V2](../JOB_HUNTER_ARCHITECTURE_V2_PLAN.md) propunha uma arquitetura
alvo e uma nova ordem de etapas. A
[proposta de reconciliacao](../superpowers/plans/2026-11-30-v2-reconciliation-proposal.md)
comparou o plano com o codigo, os ADRs e o roadmap e listou doze decisoes. O
Product Owner aprovou D1 a D12 em 2026-11-30 (Missao 20). Esta ADR as torna
normativas; o detalhamento operacional fica em `docs/ROADMAP.md`.

## Decisao

| Decisao | Conteudo |
|---|---|
| D1 | Sequencia da Etapa 10: 10B, 10B2, 10B3, 10C, 10D, 10E; validacao manual autorizada pode ser antecipada. 10F, 10G e as Etapas 11 a 14 mantem a ordem. |
| D2 | Ordem de estrategia de acesso: API ou feed oficial permitido, extracao deterministica, recipes validadas e somente entao exploracao por IA. |
| D3 | Playwright e Chromium no backend, inicialmente locais (Etapa 12). Infraestrutura remota de navegador somente apos as medicoes da Etapa 12 e uma ADR com aprovacao especifica de alternativa e custo. |
| D4 | Live View e evolucao posterior ao MVP e depende do navegador remoto. |
| D5 | Acompanhamento manual simplificado de processos apos 10E e antes do lancamento comercial amplo; a maquina detalhada de etapas seletivas continua fora. |
| D6 | Upload de curriculo PDF/DOCX (10B2), apos 10B, com extracao local e confirmacao do usuario; exige ADR propria (biblioteca e licenca, limites de tamanho, tipo e recursos, privacidade e retencao) antes da implementacao. Complementa o perfil por texto colado do ADR-0021. |
| D7 | Modelo de IA escolhido por benchmarks de qualidade, privacidade, orcamento e custo, somente apos 10E (ADR-0020); a ADR da Etapa 11 define orcamento, cache versionado e consentimento antes de enviar dados pessoais. |
| D8 | Submissao somente com autorizacao especifica vinculada ao payload exato, revalidada antes do envio; envio incerto nunca e repetido. |
| D9 | Nunca contornar CAPTCHA, MFA ou controles de acesso; a execucao para e devolve ao usuario. |
| D10 | Pesquisa comercial autorizada desde ja, sem cobranca e sem contato externo nao autorizado; pagamentos, contratacao e cobranca exigem aprovacao especifica. |
| D11 | Provedor de busca para descoberta escolhido por cobertura, permissoes, licenca, qualidade e custo, em ADR da etapa de descoberta real; descoberta nunca aprova fonte. |
| D12 | Estimativa de mercado salarial somente de fontes permitidas, com proveniencia, moeda, periodo, regime, localidade, data, confianca e incerteza explicitas; pretensao, estimativa e salario anunciado independentes; nunca coleta protegida; nao bloqueia o MVP. |

### Entregas de valor

Rotulos sobre as etapas canonicas do roadmap. Cada etapa aparece em um unico
rotulo; nenhum rotulo cria etapa, produto separado ou sequencia propria.

| Rotulo | Etapas canonicas |
|---|---|
| Discovery | 10B, 10B2, 10B3, 10C, 10D, 10E, 10F, 10G, descoberta real de fontes (D11), acompanhamento manual (D5) |
| Intelligence | Etapa 11 (D7), estimativa de mercado salarial (D12) |
| Agent | Etapa 12 (D2, D3), ADR do navegador remoto (D3), Etapa 13, Etapa 14 (D8, D9) |
| Pro | Live View (D4), monetizacao (D10) |

### Beta e lancamento

- Beta experimental local: apos 10E, somente na maquina do proprio usuario em
  loopback, sem hospedagem, sem cobranca e sem dados de terceiros.
- Beta hospedado com convidados: exige antes 10F e uma ADR de infraestrutura
  com aprovacao especifica de alternativa, provedor e custos (ADR-0020); sem
  cobranca.
- Lancamento comercial amplo: exige adicionalmente 10G, o acompanhamento manual
  (D5), decisao de preco apoiada na pesquisa comercial (D10) e aprovacao
  especifica para pagamentos e cobranca.

### Navegador e candidaturas

Etapa 12 (Playwright local, somente leitura) mede estabilidade e custo; a ADR
do navegador remoto vem depois dessas medicoes; a Etapa 13 (preparacao
assistida) usa o navegador local e nunca envia; a Etapa 14 (submissao) depende
da Etapa 13, de revisao de seguranca e de D8 e D9; Live View depende do
navegador remoto e da Etapa 14.

## Consequencias

- `AGENTS.md`, `docs/PRODUCT_SPEC.md`, `docs/ARCHITECTURE.md` e
  `docs/ROADMAP.md` sao atualizados para estas decisoes; o plano V2 passa a ser
  referencia historica.
- Permanecem sem mudanca: o ADR-0020 (nenhuma infraestrutura, provedor ou IA
  antes do aceite 10E), a aprovacao especifica para infraestrutura,
  provedores, despesas e submissoes reais, a parada em CAPTCHA, MFA e login e o
  isolamento por `user_id`.
- Nenhum modulo existente e reescrito por esta decisao.

## Alternativas consideradas

- Antecipar o aceite local (V2-00) antes de 10B a 10D: rejeitada, porque o
  aceite real depende do feed e das fontes.
- Escolher a infraestrutura de navegador em 10G: rejeitada, porque nao ha
  medicoes que a sustentem.
- Implementar ja a maquina detalhada de etapas seletivas: rejeitada; o registro
  manual simplificado atende o MVP.
