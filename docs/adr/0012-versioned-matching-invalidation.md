# ADR-0012: Invalidacao versionada e reavaliacao orientada por matches

- Status: Aceito
- Data: 2026-07-28

## Contexto

O matching persistente preserva entradas e resultados exatos, mas uma avaliacao
pode deixar de representar o estado atual quando curriculo, preferencias,
evidencias da vaga, regras, algoritmo ou urgencia mudam. Reavaliar o produto
cartesiano entre usuarios e oportunidades criaria custo, latencia e isolamento
dificeis de controlar.

Eventos completos de dominio ainda nao possuem consumidores transacionais em
todos os contextos. Acoplar Profile e Catalog diretamente a uma fila de
Matching faria uma falha operacional bloquear escritas canonicas.

## Decisao

Criar um `MatchDependencySnapshot` canonico, reconstruivel e enderecado por
SHA-256. O snapshot contem somente dependencias que podem invalidar o resultado:

- versoes ativas de curriculo e preferencias;
- versao imutavel da politica de scoring;
- versao do algoritmo;
- observacoes atuais usadas como evidencia;
- regra de frescor aplicavel no instante da verificacao.

O instante da avaliacao nao faz parte do hash. A passagem do tempo invalida uma
avaliacao somente quando altera a faixa configurada de frescor.
Novas avaliacoes registram `freshness_rule_id` diretamente no input canonico.
Avaliacoes anteriores a este ADR continuam legiveis por um fallback restrito
ao motivo de frescor historico, sem reescrever seu hash original.

O scheduler recebe um usuario explicito, pagina apenas seus `UserJobMatch`
existentes e compara cada avaliacao atual com o snapshot desejado. Ele nao cria
relacionamentos para vagas nunca avaliadas e nao lista todos os usuarios.

Uma diferenca gera um job de reavaliacao com:

- usuario, oportunidade e escopo;
- avaliacao anterior;
- snapshot esperado e causas explicitas;
- chave idempotente derivada da identidade e do hash;
- configuracao de retry e lease.

No maximo um job nao terminal existe por usuario e oportunidade. Se as
dependencias mudarem novamente enquanto houver trabalho ativo, o worker
reconstrui o estado mais recente antes de avaliar. O caso de uso de Matching
confirma o hash novamente sob seu lock de identidade e mantem locks
compartilhados no usuario, publicacoes e oportunidade durante a pontuacao.
Leituras concorrentes continuam permitidas, enquanto escritores aguardam o
commit. Uma mudanca na composicao da oportunidade durante a aquisicao dos locks
gera falha transitoria, nunca uma avaliacao atribuida ao snapshot errado.

O `evaluation_request_id` do worker e deterministico por usuario, oportunidade
e snapshot. Se o processo cair depois do commit da avaliacao e antes de concluir
o job, o retry recupera a avaliacao existente em vez de duplicar o historico.

## Consequencias

### Positivas

- custo proporcional aos matches existentes do usuario solicitado;
- nenhuma varredura cartesiana ou global;
- causas de reavaliacao explicitas e reproduziveis;
- retries preservam o historico append-only;
- Profile e Catalog nao dependem da fila;
- uma mudanca de faixa de frescor invalida somente quando altera o score.
- avaliacoes usam uma combinacao consistente de versoes canonicas mesmo diante
  de escritas concorrentes.

### Negativas

- o scheduler faz leitura paginada e comparacao periodica;
- mudancas nao sao enfileiradas instantaneamente nesta etapa;
- uma nova vaga compartilhada ainda exige avaliacao inicial explicita;
- regras com o mesmo identificador e revisao nao podem mudar silenciosamente;
- o worker precisa ter acesso a mesma politica versionada usada pelo scheduler.
- a avaliacao mantem locks compartilhados nas dependencias ate o commit, o que
  pode atrasar brevemente uma escrita concorrente no mesmo perfil ou vaga.

## Alternativas consideradas

### Reavaliar todos os usuarios para toda vaga nova

Rejeitada. O custo cresce como produto cartesiano e ignora demanda, atividade e
preferencias de cobertura.

### Publicar job dentro das transacoes de Profile e Catalog

Adiada. Um outbox podera reduzir latencia quando houver gatilhos e consumidores
estaveis. Antecipar isso agora acoplaria agregados canonicos ao fluxo
operacional ainda em validacao.

### Usar apenas tempo desde a ultima avaliacao

Rejeitada. Criaria trabalho recorrente mesmo quando nenhuma dependencia capaz de
alterar a pontuacao mudou.

### Sobrescrever a avaliacao existente

Rejeitada. Apagaria as regras, evidencias e justificativas que sustentaram
decisoes anteriores.
