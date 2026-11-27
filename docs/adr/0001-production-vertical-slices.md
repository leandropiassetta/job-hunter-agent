# ADR-0001: Evolucao por fluxos verticais de producao

- Status: Aceito
- Data: 2026-07-25

## Contexto

O produto deve evoluir para um SaaS multiusuario sem manter um MVP paralelo ou
descartavel. Ao mesmo tempo, modelar antecipadamente todos os agregados, eventos,
agentes e integracoes criaria abstracoes baseadas em possibilidades ainda nao
validadas.

## Decisao

O Job Hunter Agent sera inicialmente um monolito modular. Dominio e casos de uso
permanecem independentes de frameworks e adaptadores externos.

A evolucao ocorrera por fluxos verticais verificaveis. Cada incremento implementa
somente o necessario para o proximo resultado observavel, com invariantes,
isolamento, auditoria e caminho de migracao compativeis com a visao final.

Uma abstracao sera criada quando proteger uma fronteira, variacao, risco ou
necessidade identificada. A mera possibilidade de uma implementacao futura nao e
motivo suficiente.

Antes de cada incremento, a revisao deve responder:

1. Esta implementacao continuara valida em producao?
2. Existe acoplamento desnecessario?
3. Alguma simplificacao obrigara reescrita ou migracao insegura?
4. Existe uma abstracao sem necessidade atual ou previsivel demonstravel?

Implementacoes em memoria, mocks e adaptadores locais podem existir como
ferramentas permanentes de teste e desenvolvimento, mas nao representam o estado
operacional de producao.

## Consequencias

- o MVP sera o primeiro fluxo habilitado da arquitetura final;
- modulos poderao ser separados em servicos somente quando metricas e limites
  operacionais justificarem;
- eventos de dominio e processamento assincrono serao adicionados quando houver
  consumidores, transacoes ou resiliencia que os exijam;
- uma solucao simples pode ser aceita quando preservar as invariantes e possuir
  evolucao segura;
- codigo experimental deve ser identificado e nao pode se tornar contrato de
  persistencia por acidente.

## Alternativas consideradas

### Construir toda a fundacao antes do primeiro fluxo

Rejeitada porque posterga validacao e incentiva modelagem especulativa.

### Criar um MVP independente

Rejeitada porque duplicaria dominio, contratos e persistencia.

### Iniciar com microservicos

Rejeitada porque adicionaria distribuicao, consistencia eventual e operacao sem
uma necessidade comprovada.
