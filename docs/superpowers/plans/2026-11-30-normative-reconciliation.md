# Reconciliacao normativa da V2 (20A) - Plano

Formaliza as decisoes D1 a D12 aprovadas pelo Product Owner em 2026-11-30
(Missao 20) sobre a [proposta aprovada](2026-11-30-v2-reconciliation-proposal.md)
e a sequencia do lote 20A a 20F. Cria ADR e altera a sequencia do roadmap, logo
este plano passa pelo Codex antes da implementacao (secao 5 do workflow).

## Decisoes

1. **ADR-0023 "Reconciliacao V2, entregas de valor e sequencia"**: registra
   D1 a D12 como decisoes aceitas, a sequencia do lote e as dependencias da
   decisao 4 abaixo. Complementa o ADR-0021 (o perfil passa a aceitar upload
   PDF/DOCX com extracao local, D6) e preserva integralmente o ADR-0020 (sem
   infraestrutura, provedor ou IA antes do aceite 10E). Nao substitui ADR
   vigente; o ADR-0021 recebe a marca "Complementado pelo ADR-0023".
2. **Sequencia (D1)**: 10B API JSON e SPA; 10B2 upload de curriculo (D6);
   10B3 calibracao do matching (F19A-001, F19A-002 e restante de V2-01); 10C
   feed automatico; 10D Lever, Ashby e registro curado; 10E aceite local (gate
   humano). 10F, 10G e as Etapas 11 a 14 mantem a ordem. Depois de 10E e antes
   do lancamento comercial amplo: acompanhamento manual simplificado (D5).
3. **Entregas de valor** (F20A-001): rotulos sobre etapas canonicas do
   roadmap; cada etapa aparece em exatamente um rotulo e nenhum rotulo cria
   etapa, produto ou sequencia:

   | Rotulo | Etapas canonicas, em ordem |
   |---|---|
   | Discovery | 10B, 10B2, 10B3, 10C, 10D, 10E, 10F, 10G, descoberta real de fontes (gate D11), acompanhamento manual (D5, apos 10E e antes do lancamento comercial amplo) |
   | Intelligence | Etapa 11 (IA em shadow mode, D7), estimativa de mercado salarial (D12) |
   | Agent | Etapa 12 (Playwright local, D2 e D3), ADR do navegador remoto (D3), Etapa 13 (preparacao assistida), Etapa 14 (submissao, D8 e D9) |
   | Pro | Live View (D4), monetizacao (D10) |
4. **Navegador e candidaturas**: Playwright local na Etapa 12 (D3) mede
   estabilidade e custo; a ADR do navegador remoto vem depois dessas medicoes e
   exige aprovacao especifica de alternativa e custo; a preparacao assistida
   (Etapa 13) funciona com o navegador local e nunca envia; a submissao (Etapa
   14) exige autorizacao especifica vinculada ao payload exato (D8) e para em
   CAPTCHA, MFA ou login (D9); Live View depende do navegador remoto e e
   evolucao (D4).
5. **Beta experimental e lancamento comercial amplo** (F20A-002):
   - beta experimental local: apos 10E, somente na maquina do proprio usuario
     em loopback, sem hospedagem, sem cobranca e sem dados de terceiros;
   - beta hospedado com convidados: exige antes 10F (isolamento, cotas,
     retencao e observabilidade sem dados pessoais) e uma ADR de infraestrutura
     com aprovacao especifica da alternativa, do provedor e dos custos
     (ADR-0020); sem cobranca;
   - lancamento comercial amplo: exige adicionalmente 10G, o acompanhamento
     manual (D5), decisao de preco apoiada na pesquisa comercial (D10) e
     aprovacao especifica para pagamentos e cobranca.
6. **`AGENTS.md`**: a ordem de estrategia passa a ser API ou feed oficial,
   extracao deterministica e recipes validadas, e somente entao exploracao por
   IA (D2); a regra de acompanhamento passa a permitir o registro manual
   simplificado depois de 10E, mantendo proibida a maquina detalhada de etapas
   seletivas (D5); acrescenta proveniencia e incerteza explicitas para
   estimativas salariais (D12). Nenhuma garantia de seguranca e removida.
7. **`PRODUCT_SPEC`**: secao 3.5 alinhada a D2; onboarding com upload (D6);
   estimativa salarial (D12); acompanhamento (D5).
8. **`ARCHITECTURE`, plano V2 e registros**: referencias de estado e versoes
   obsoletas atualizadas ou removidas (o estado fica somente no roadmap); o plano
   V2 recebe cabecalho indicando que foi reconciliado pelo ADR-0023 e permanece
   como referencia historica.
9. **`README`**: reescrito com apresentacao, funcionalidades atuais e
   planejadas, arquitetura, stack, quickstart e links; sem runbooks duplicados
   nem estado, que ficam no roadmap e nos documentos especializados.

## Conteudo normativo de D1 a D12 (F20A-003)

| Decisao | Conteudo a formalizar | Destino |
|---|---|---|
| D1 | sequencia 10B, 10B2, 10B3, 10C, 10D, 10E; validacao manual autorizada pode ser antecipada | ADR-0023, ROADMAP |
| D2 | ordem de estrategia: API ou feed oficial, extracao deterministica, recipes validadas, e so entao exploracao por IA | ADR-0023, `AGENTS.md`, `PRODUCT_SPEC` 3.5 |
| D3 | Playwright e Chromium no backend, inicialmente locais; infraestrutura remota somente apos medicoes da Etapa 12 e ADR com aprovacao especifica de alternativa e custo | ADR-0023, ROADMAP |
| D4 | Live View e evolucao posterior ao MVP, dependente do navegador remoto | ADR-0023, ROADMAP |
| D5 | acompanhamento manual simplificado apos 10E e antes do lancamento comercial amplo; maquina detalhada de etapas seletivas continua proibida | ADR-0023, `AGENTS.md`, `PRODUCT_SPEC` |
| D6 | upload PDF/DOCX apos 10B com extracao local e confirmacao do usuario; exige ADR propria (biblioteca e licenca, limites de tamanho, tipo e recursos, privacidade e retencao) antes da implementacao | ADR-0023 (complementa ADR-0021), ROADMAP 10B2 |
| D7 | modelo de IA escolhido por benchmarks de qualidade, privacidade, orcamento e custo, apos 10E; a ADR da Etapa 11 define orcamento, cache versionado e consentimento antes de enviar dados pessoais | ADR-0023, ROADMAP Etapa 11 |
| D8 | submissao somente com autorizacao especifica vinculada ao payload exato, revalidada antes do envio; envio incerto nunca e repetido | ADR-0023, ROADMAP Etapa 14 |
| D9 | nunca contornar CAPTCHA, MFA ou controles de acesso; parar e devolver ao usuario | ADR-0023 (reafirma `AGENTS.md`) |
| D10 | pesquisa comercial autorizada desde ja, sem cobranca e sem contato externo nao autorizado; pagamentos, contratacao e cobranca exigem aprovacao especifica | ADR-0023, ROADMAP |
| D11 | provedor de busca para descoberta escolhido por cobertura, permissoes, licenca, qualidade e custo, em ADR da etapa de descoberta real; descoberta nunca aprova fonte | ADR-0023, ROADMAP |
| D12 | estimativa de mercado salarial somente de fontes permitidas, com proveniencia, moeda, periodo, regime, localidade, data, confianca e incerteza explicitas; pretensao, estimativa e salario anunciado independentes; nunca coleta protegida; nao bloqueia o MVP | ADR-0023, `AGENTS.md`, `PRODUCT_SPEC` |

## Criterios de aceite

1. ADR-0023 com cada linha da tabela "Conteudo normativo de D1 a D12", a
   sequencia, a tabela de entregas de valor (cada etapa em um unico rotulo), as
   tres fases de beta e lancamento com seus gates e as dependencias do
   navegador; cada destino da tabela recebe o conteudo indicado.
2. `ROADMAP.md` com a sequencia do lote, as entregas de valor sem duplicar
   etapas e o lote 20 inscrito na "Execucao atual".
3. `AGENTS.md`, `PRODUCT_SPEC`, `ARCHITECTURE`, plano V2 e `README` coerentes
   entre si e com o ADR-0023; nenhuma referencia a versao de scoring anterior a
   `deterministic-scorer-4` como vigente.
4. Gates preservados: ADR-0020, aprovacao especifica para infraestrutura,
   provedores, despesas e submissoes reais, parada em CAPTCHA, MFA e login,
   isolamento por `user_id`.
5. Validacao deterministica antes da revisao: links, SHAs, ASCII nos arquivos
   normativos alterados, tabelas com colunas consistentes, referencias a etapas
   e decisoes existentes em todas as colunas, ausencia de estado duplicado no
   `README`.
6. Somente documentos alterados; nenhum codigo.
