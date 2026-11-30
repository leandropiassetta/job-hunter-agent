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
3. **Entregas de valor**: Discovery (10B a 10E, descoberta real e
   acompanhamento manual), Intelligence (Etapa 11, personalizacao e
   aprendizado), Agent (Etapas 12 a 14) e Pro (Live View, estimativa salarial
   avancada e inteligencia de carreira). Sao agrupamentos de etapas existentes,
   sem duplicar incrementos nem criar produtos separados.
4. **Navegador e candidaturas**: Playwright local na Etapa 12 (D3) mede
   estabilidade e custo; a ADR do navegador remoto vem depois dessas medicoes e
   exige aprovacao especifica de alternativa e custo; a preparacao assistida
   (Etapa 13) funciona com o navegador local e nunca envia; a submissao (Etapa
   14) exige autorizacao especifica vinculada ao payload exato (D8) e para em
   CAPTCHA, MFA ou login (D9); Live View depende do navegador remoto e e
   evolucao (D4).
5. **Beta experimental e lancamento comercial amplo**: beta experimental e o
   uso por usuarios convidados apos 10E, sem cobranca; lancamento comercial
   amplo exige 10F, 10G (com aprovacao de infraestrutura e custo), o
   acompanhamento manual (D5) e decisao de preco apoiada na pesquisa comercial
   (D10).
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

## Criterios de aceite

1. ADR-0023 com D1 a D12, sequencia, entregas de valor, beta e lancamento,
   dependencias do navegador e gates preservados.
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
