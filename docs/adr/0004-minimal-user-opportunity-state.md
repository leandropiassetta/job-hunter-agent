# ADR-0004: Estado minimo entre usuario e oportunidade

- Status: Aceito
- Data: 2026-07-25

## Contexto

O primeiro fluxo precisa permitir que o usuario organize oportunidades e
registre uma candidatura manual. Uma maquina completa de candidatura e processo
seletivo anteciparia estados, transicoes e automacoes ainda nao validados.

O modelo em memoria criado no Incremento 3.2 explora uma maquina mais ampla. Ele
nao sera usado como contrato de persistencia do MVP.

## Decisao

O relacionamento inicial tera um `UserOpportunityState` com:

- `NEW`: oportunidade ainda nao tratada pelo usuario;
- `SAVED`: oportunidade guardada para consulta posterior;
- `INTERESTED`: usuario pretende avaliar ou candidatar-se;
- `IGNORED`: usuario decidiu remove-la da fila ativa pessoal.

Quando o usuario registrar uma candidatura realizada, sera criada uma
`Application` minima contendo:

- `application_id`;
- `user_id`;
- `opportunity_id`;
- `source_posting_id`, quando conhecido;
- `applied_at`;
- `channel`.

`APPLIED` sera uma projecao do dashboard derivada da existencia da candidatura,
nao um segundo estado gravado separadamente. A disponibilidade global da vaga e
o resultado do matching continuam independentes do estado escolhido pelo
usuario.

Nao sera implementada agora uma maquina de entrevistas, rejeicoes, propostas ou
etapas seletivas.

## Consequencias

- o MVP permite organizar vagas e registrar candidaturas manuais;
- nao existem duas fontes de verdade para `APPLIED`;
- a futura maquina de candidatura podera evoluir a partir de registros reais;
- o modelo detalhado existente permanece isolado e devera ser reavaliado antes
  de qualquer uso operacional ou migration.

## Alternativas consideradas

### Persistir `APPLIED` e tambem uma `Application`

Rejeitada porque os dois registros poderiam divergir.

### Implementar agora toda a maquina de processo seletivo

Rejeitada por nao agregar valor ao primeiro fluxo testavel.
