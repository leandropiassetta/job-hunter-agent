# Aceite local do MVP

## Objetivo

Provar, sem hospedagem paga e sem enviar dados pessoais a provedores externos,
que o sistema ajuda o usuario a encontrar, entender e priorizar vagas reais.
Este gate valida produto e fluxo; nao valida cloud, OIDC externo ou IA.

## Limites

- executar somente em loopback e PostgreSQL local;
- manter curriculo, preferencias, vagas importadas e relatorios em caminhos
  ignorados pelo Git;
- nao habilitar Render, Google OIDC, modelos de IA ou candidatura automatica;
- nao registrar conteudo pessoal em issues, commits, screenshots ou logs
  compartilhados;
- qualquer coleta remota usa somente fontes habilitadas e aprovadas para o
  piloto, pelos conectores previstos na Etapa 10D.

## Preparacao

1. Confirmar que Docker e Python 3.12 estao disponiveis.
2. Criar `config/local/profile.toml` a partir do exemplo ficticio, sem alterar o
   exemplo versionado.
3. Definir no mesmo arquivo o curriculo e as preferencias reais revisadas pelo
   usuario.
4. Criar uma configuracao local de ambiente com `user_id` e token gerados para
   esta execucao, sem comita-los.
5. Iniciar o PostgreSQL local e aplicar migrations.

## Validacao inicial com importacao manual

1. Importar o Profile real e confirmar as versoes ativas de curriculo e
   preferencias.
2. Importar manualmente pelo menos tres vagas reais: uma de stack direta, uma
   de stack diferente com fundamentos transferiveis e uma pouco aderente.
3. Executar o matching deterministico para as tres vagas.
4. Conferir score, aderencia direta, competencias transferiveis, lacunas,
   riscos, urgencia e recomendacao.
5. Confirmar que stack ou idioma diferente nao elimina isoladamente a vaga.
6. Marcar oportunidades como salva, interessada ou ignorada e registrar uma
   candidatura manual somente se ela realmente ocorreu.
7. Reiniciar API e PostgreSQL e confirmar que Profile, vagas, matches, decisoes
   e historico permanecem disponiveis.
8. Registrar falsos positivos, falsos negativos, justificativas confusas e
   informacoes que o dashboard ainda nao permite corrigir.

## Piloto local do feed automatico

Com o feed e o worker da 10C e o registro curado de fontes da 10D disponiveis
localmente, execute o piloto por duas semanas. Antes de iniciar, registre o
recorte da busca, as fontes aprovadas e o criterio de relevancia. Inclua vagas
de engenharia de software remotas no Brasil e considere vagas de outra stack
quando houver competencias transferiveis sustentadas pelo perfil.

Em cada dia de busca, registre primeiro o resultado e o tempo da sua busca
habitual. Depois, consulte o feed para o mesmo perfil e periodo. Meca o tempo
para revisar o feed e selecionar vagas para uma eventual candidatura.
Verifique que vagas novas aparecem avaliadas no feed, sem sincronizacao,
importacao ou avaliacao manual por vaga.

Em um registro local ignorado pelo Git, anote:

- vagas relevantes que apareceram apenas no feed, apenas na busca habitual e
  em ambos, contando cada oportunidade uma vez;
- vagas relevantes da busca habitual que o feed deixou passar e causas
  observadas, como fonte fora da cobertura, falha de coleta ou baixa posicao;
- vagas priorizadas pelo feed que foram descartadas e os motivos;
- tempo de busca e triagem por metodo, junto com a quantidade de vagas uteis
  obtidas em cada um;
- vagas sugeridas como abertas que ja estavam encerradas, casos de
  disponibilidade incerta e duplicidades, preservando as URLs de cada fonte;
- separadamente, vagas relevantes de outra stack e se a justificativa distingue
  competencias comprovadas, transferibilidade e lacunas reais.

Ao fim do piloto, use esses registros para decidir se o feed acrescentou vagas
uteis e reduziu tempo de busca e triagem. Convites para entrevista podem ser
acompanhados depois em relacao as candidaturas que ocorreram. O piloto local
mede utilidade na busca. Ganho em entrevistas e disposicao a pagar precisam
de evidencia propria.

## Criterios de conclusao

- o usuario consegue completar o fluxo sem editar banco ou codigo;
- nenhum dado profissional e inventado ou completado automaticamente;
- toda recomendacao mostra motivos e evidencia reconstruivel;
- divergencia de stack permanece como lacuna pontuada, nao filtro eliminatorio;
- dados persistem depois de reinicio;
- vagas novas das fontes aprovadas aparecem avaliadas no feed durante o piloto;
- o usuario revisa os resultados comparados com a busca habitual e registra o
  aceite ou as pendencias que impedem o aceite;
- problemas encontrados viram backlog priorizado antes de discutir deploy.

## Decisao posterior

Somente apos o aceite serao comparados, em conjunto:

- execucao local, VPS gerenciada, Render, Cloud Run e outras alternativas;
- PostgreSQL gerenciado, backup, regiao e residencia de dados;
- autenticacao, dominio, TLS e onboarding;
- custo minimo, custo por usuario e limites de crescimento;
- necessidade real de IA, modelos candidatos, qualidade, privacidade e custo.

O resultado dessa comparacao sera uma nova ADR. Nenhuma alternativa parte como
escolhida por padrao.
