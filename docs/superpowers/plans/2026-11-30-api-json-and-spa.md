# API JSON e SPA (20B, Etapa 10B) - Plano

Implementa a Etapa 10B (ADR-0021 e ADR-0023). Introduz dependencias (frontend) e
endpoints privados, logo passa pelo Codex antes da implementacao (secao 5).

## Decisoes

1. **Endpoints JSON** sobre os casos de uso existentes, sem mudar dominio nem
   persistencia; o `user_id` sempre vem do principal autenticado e nunca do
   corpo da requisicao:
   - `GET /api/v1/profile`: versoes ativas de curriculo e preferencias do
     principal; `404` quando ainda nao ha perfil;
   - `PUT /api/v1/profile`: corpo JSON com nome de exibicao, curriculo
     (`ResumeContent`: nome, localidade, resumo, texto colado, experiencias,
     competencias com tipo de evidencia, idiomas) e preferencias
     (`PreferenceContent`); cria versoes por `ImportProfileCommand` com fonte
     `MANUAL_ENTRY`, idempotente para o mesmo conteudo, fonte e ator;
   - `POST /api/v1/opportunities/manual`: vaga colada em JSON
     (`SourcePostingContent` mais URL opcional); chave de idempotencia derivada
     do hash do conteudo e do usuario; a importacao continua privada.
   Os endpoints TOML existentes permanecem. Limite de tamanho do corpo igual ao
   das importacoes atuais. Mutacoes continuam exigindo CSRF no modo de sessao.
2. **SPA** React + TypeScript + Vite em `frontend/`, com o build gerado em
   `src/job_hunter/api/static/` e servido pelo FastAPI na mesma origem; nao ha
   servidor Node em producao nem na imagem. O bundle gerado e versionado; o CI
   instala Node somente para verificar que o build reproduz exatamente o bundle
   versionado e executar a verificacao de tipos. A CSP atual
   (`script-src 'self'`, `style-src 'self'`) e mantida: nenhum script ou estilo
   inline.
3. **Telas**: autenticacao (token local ou login OIDC), perfil e preferencias
   (formulario; curriculo por texto colado; competencias confirmadas pelo
   usuario com tipo de evidencia), importar vaga, lista de oportunidades com
   filtros e paginacao, detalhe com score, componentes, regras aplicadas, pontos
   fortes, competencias transferiveis, lacunas, riscos, revisao humana e
   recomendacao, avaliar, decisao pessoal e candidatura manual. Estados de
   carregamento, erro e vazio; layout responsivo; acessibilidade (rotulos,
   foco visivel, navegacao por teclado, contraste, `aria-live` para mensagens).
   O score e exibido como prioridade de aderencia, nunca como probabilidade de
   entrevista.
4. **Dependencias**: `react`, `react-dom`; desenvolvimento: `vite`,
   `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom`, com
   `package-lock.json` versionado; nenhuma biblioteca de UI ou estado adicional.
5. **Validacao ponta a ponta** em navegador local com dados ficticios, por
   ferramenta fora do repositorio, com screenshots locais; sem Playwright no
   produto.

## Criterios de aceite

1. Testes de API (PostgreSQL): perfil por JSON cria e le versoes, repetir o
   mesmo conteudo e idempotente, vaga colada e importada e avaliada, o
   `user_id` do corpo nunca define ownership, outro usuario nao le nem altera
   perfil ou vaga, mutacoes sem CSRF falham no modo de sessao, corpo acima do
   limite retorna `413`.
2. SPA servida em `/` com as rotas de assets; CSP sem excecoes novas.
3. `tsc --noEmit` e `vite build` sem erros; bundle versionado identico ao
   gerado; CI verifica.
4. Fluxo ponta a ponta no navegador local: login local, salvar perfil, colar
   vaga, avaliar, ver justificativas, decidir e registrar candidatura manual,
   com screenshots.
5. Gates Python completos e documentacao (`README` com o quickstart do
   dashboard e o build do frontend).
