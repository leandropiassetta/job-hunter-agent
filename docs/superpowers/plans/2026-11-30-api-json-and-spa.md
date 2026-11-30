# API JSON e SPA (20B, Etapa 10B) - Plano

Implementa a Etapa 10B (ADR-0021 e ADR-0023). Introduz dependencias (frontend) e
endpoints privados, logo passa pelo Codex antes da implementacao (secao 5).

## Decisoes

1. **Endpoints JSON** sobre os casos de uso existentes, sem mudar dominio nem
   persistencia; o `user_id` sempre vem do principal autenticado e nunca do
   corpo da requisicao:
   - `GET /api/v1/profile`: versoes ativas de curriculo e preferencias do
     principal; `404` quando ainda nao ha usuario ou versoes
     (`ProfileNotFoundError` e `IncompleteProfileError`);
   - `PUT /api/v1/profile`: corpo JSON com nome de exibicao, curriculo
     (`ResumeContent`: nome, localidade, resumo, texto colado, experiencias,
     competencias com tipo de evidencia, idiomas) e preferencias
     (`PreferenceContent`); cria versoes por `ImportProfileCommand` com fonte
     `MANUAL_ENTRY`, idempotente para o mesmo conteudo, fonte e ator. Nome de
     exibicao (F20B-002): quando o usuario ja existe (criado por OIDC ou por
     importacao anterior), o nome vem do usuario existente e o campo do corpo e
     ignorado; o corpo so define o nome na criacao do primeiro perfil, e a SPA
     exibe o campo como somente leitura depois disso;
   - `POST /api/v1/opportunities/manual`: vaga colada em JSON
     (`SourcePostingContent` mais URL opcional); a importacao continua privada.
     Identidade (F20B-003): a chave de idempotencia e o SHA-256 do JSON
     canonico (chaves ordenadas, valores padrao materializados pelo modelo) de
     `user_id`, URL e conteudo; repetir o mesmo conteudo canonico retorna os
     mesmos IDs sem duplicar; qualquer mudanca de URL ou conteudo cria uma nova
     publicacao e oportunidade privadas, sem sobrescrever a anterior; o mesmo
     conteudo de usuarios diferentes gera publicacoes isoladas.
   Os endpoints TOML existentes permanecem. Mutacoes continuam exigindo CSRF e
   Origin no modo de sessao.
   Limite de corpo (F20B-001): um middleware ASGI limita o corpo das rotas de
   importacao (JSON e TOML) a 2 MiB, o mesmo limite atual
   (`MAX_LOCAL_PROFILE_BYTES` e `MAX_LOCAL_JOB_BYTES`), antes de qualquer parse:
   recusa com `413` quando `Content-Length` excede o limite e interrompe a
   leitura com `413` quando um corpo sem tamanho ou chunked ultrapassa o limite,
   sem materializar o excedente.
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
   perfil ou vaga.
2. Modo OIDC com sessao (F20B-002): `GET /api/v1/profile` antes do perfil
   retorna `404`; `PUT` com Origin e CSRF validos cria o perfil usando o nome do
   usuario OIDC mesmo com nome diferente no corpo; leitura posterior; repeticao
   idempotente; Origin ou CSRF invalidos sao rejeitados.
3. Vaga colada (F20B-003): conteudo canonicamente igual com ordem de chaves e
   valores padrao diferentes retorna os mesmos IDs; mudanca de URL ou conteudo
   cria nova publicacao sem alterar a anterior; o mesmo conteudo de dois
   usuarios gera publicacoes isoladas.
4. Limite de corpo (F20B-001): exatamente 2 MiB e aceito ate o parse;
   2 MiB + 1 byte retorna `413`, tanto com `Content-Length` quanto em corpo
   chunked, para JSON e TOML, sem chegar ao handler.
5. SPA servida em `/` com as rotas de assets; CSP sem excecoes novas.
6. `tsc --noEmit` e `vite build` sem erros; bundle versionado identico ao
   gerado; CI verifica.
7. Fluxo ponta a ponta no navegador local: login local, salvar perfil, colar
   vaga, avaliar, ver justificativas, decidir e registrar candidatura manual,
   com screenshots.
8. Gates Python completos e documentacao (`README` com o quickstart do
   dashboard e o build do frontend).
