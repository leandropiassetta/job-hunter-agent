# ADR-0020: Aceite local antes da escolha de infraestrutura e IA

- Status: Aceito
- Data: 2026-09-29
- Substitui: ADR-0019

## Contexto

O projeto preparou runtime OCI, backup, autenticacao e uma avaliacao do Render
antes de o usuario concluir um teste de aceite com seu curriculo e vagas reais.
Essa ordem otimiza a publicacao antes de comprovar a utilidade do produto e
antecipa custo, conta externa e decisoes de provedor sem evidencia de uso.

Render, Google Cloud Run e um host Docker foram comparados, mas a comparacao nao
constitui aceite do produto nem escolha conjunta de infraestrutura. Da mesma
forma, a existencia de uma porta futura de IA nao autoriza selecionar modelo,
provedor ou enviar dados pessoais.

## Decisao

O proximo gate do produto e o aceite local do MVP pessoal. Ate sua conclusao:

- nao existe provedor de hospedagem, banco gerenciado, IdP ou modelo de IA
  selecionado;
- nenhum manifesto de cloud provisionavel permanece ativo no repositorio;
- nenhum login, recurso pago ou integracao externa nova sera criado sem
  aprovacao humana especifica e informada;
- dados reais permanecem em arquivos locais ignorados pelo Git e no PostgreSQL
  local;
- scoring e matching permanecem deterministas; nenhum dado pessoal sera enviado
  a um modelo externo.

O aceite local deve demonstrar o fluxo:

```text
curriculo + preferencias -> vagas reais -> matching -> justificativas
-> decisao pessoal -> reinicio -> historico preservado
```

Depois do aceite, infraestrutura e IA serao decisoes separadas. Cada decisao
devera comparar alternativas, custo recorrente e variavel, regiao, privacidade,
seguranca, operacao, portabilidade, recuperacao e experiencia do usuario. Uma
nova ADR registrara a opcao aprovada antes de qualquer provisionamento.

## Consequencias

### Positivas

- valida valor antes de assumir custo e operacao de cloud;
- produz evidencia real para dimensionar compute, banco e observabilidade;
- permite avaliar se IA melhora o matching antes de escolher modelos;
- preserva a portabilidade ja criada no dominio e nos adaptadores;
- torna custo e compartilhamento de dados decisoes conscientes do usuario.

### Negativas e limites

- TLS, OIDC real, latencia externa e comportamento do ambiente gerenciado ficam
  sem validacao ate o gate local terminar;
- o MVP local exige que o PostgreSQL e a aplicacao sejam iniciados na maquina;
- artefatos especificos do Render permanecem apenas como referencia e podem
  envelhecer antes de uma nova avaliacao.

## Artefatos preservados

A imagem OCI por digest, o workflow de release, migrations separadas, health
checks, backup e restore continuam validos e independentes de provedor. A
candidata `private-v0.1.0-rc.3` permanece como evidencia de que a imagem pode ser
construida e verificada, nao como autorizacao de deploy.
