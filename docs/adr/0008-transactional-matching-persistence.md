# ADR-0008: Persistencia transacional do matching por identidade

- Status: Aceito
- Data: 2026-07-27

## Contexto

A Etapa 5B precisa persistir uma avaliacao reproduzivel sem bloquear todos os
matches de um usuario, duplicar historico em retries ou aceitar evidencias de
outra oportunidade. O Profile ja usa bloqueio da linha do usuario para alocar
versoes sequenciais, mas aplicar a mesma estrategia ao matching serializaria
o processamento de vagas independentes.

Os modelos usados pelo scorer tambem aceitam campos que uma fonte pode omitir.
Preencher URL, cidade, pais ou exigencia de mudanca apenas para satisfazer a
projecao criaria fatos que nao existem no Catalog.

## Decisao

Uma avaliacao e executada por oportunidade explicita dentro de uma Unit of Work
que oferece Profile, Catalog, politicas e Matching pela mesma transacao.

O adaptador PostgreSQL:

- adquire advisory lock transacional para o par `(user_id, opportunity_id)`;
- usa `(user_id, evaluation_request_id)` como identidade de retry;
- mantem `MatchEvaluation` append-only;
- atualiza em `UserJobMatch` somente o ponteiro para a avaliacao atual;
- persiste uma `ScoringPolicyVersion` imutavel por `(policy_id, revision)`;
- referencia as versoes exatas de curriculo, preferencias e regras;
- protege por FKs compostas o escopo e o pertencimento de cada observacao a
  oportunidade;
- preserva campos ausentes como desconhecidos nas projecoes reconstruiveis.

Uma nova `evaluation_request_id` representa reavaliacao deliberada e cria
historico. Reutilizar a mesma requisicao para a mesma oportunidade retorna a
avaliacao original, mesmo que o estado canonico tenha mudado depois. Reutilizar
a requisicao para outra oportunidade e conflito.

O comando `local-match` e um adaptador permanente de entrada local. Ele importa
Profile e vaga privada, executa o caso de uso e escreve um relatorio ignorado
pelo Git. Migrations continuam sendo uma operacao explicita, nao um efeito
colateral do comando.

## Consequencias

- vagas diferentes do mesmo usuario podem ser processadas em paralelo;
- duas tentativas concorrentes da mesma avaliacao geram apenas um resultado;
- a avaliacao continua reproduzivel depois que perfil, vaga ou regras mudarem;
- o banco rejeita evidencia valida de outra publicacao ou oportunidade;
- arquivos pessoais e relatorios reais continuam fora do repositorio;
- lotes, API e scheduler podem reutilizar o mesmo caso de uso por oportunidade.

O advisory lock e especifico do adaptador PostgreSQL e nao altera o contrato do
dominio. Se o banco mudar, o novo adaptador devera oferecer serializacao
equivalente para a mesma identidade.

## Alternativas consideradas

### Bloquear a linha do usuario

Rejeitada porque impediria paralelismo entre oportunidades independentes do
mesmo usuario.

### Confiar apenas em unicidade e retry apos conflito

Rejeitada nesta etapa porque deixaria a primeira criacao do relacionamento e a
troca do ponteiro atual sujeitas a conflitos evitaveis.

### Persistir a projecao `JobPosting`

Rejeitada porque ela e reconstruivel a partir do Catalog e se tornaria uma
segunda fonte de verdade.

### Aplicar migrations automaticamente na CLI

Rejeitada porque mistura operacao de schema com caso de uso e dificulta
controle de deploy, permissao e rollback.
