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
- acesso remoto ao Greenhouse e opcional e exige uma fonte ja aprovada.

## Preparacao

1. Confirmar que Docker e Python 3.12 estao disponiveis.
2. Criar `config/local/profile.toml` a partir do exemplo ficticio, sem alterar o
   exemplo versionado.
3. Definir no mesmo arquivo o curriculo e as preferencias reais revisadas pelo
   usuario.
4. Criar uma configuracao local de ambiente com `user_id` e token gerados para
   esta execucao, sem comita-los.
5. Iniciar o PostgreSQL local e aplicar migrations.

## Cenarios de aceite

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

## Criterios de conclusao

- o usuario consegue completar o fluxo sem editar banco ou codigo;
- nenhum dado profissional e inventado ou completado automaticamente;
- toda recomendacao mostra motivos e evidencia reconstruivel;
- divergencia de stack permanece como lacuna pontuada, nao filtro eliminatorio;
- dados persistem depois de reinicio;
- o usuario declara se o resultado ja economiza tempo na busca de vagas;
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
