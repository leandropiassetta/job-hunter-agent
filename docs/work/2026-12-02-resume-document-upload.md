# Upload de curriculo PDF e DOCX (20C, Etapa 10B2)

- Status: `PLAN_REVIEW` (chamada 2, delta do plano)
- Branch: `agent/saas-mvp`
- Base: `ac9dc6db879ece6c97461068a49c7c538a9a30c4` (20B publicada com CI verde)
- Candidato atual: informado no handoff
- Ultimo SHA aprovado: nenhum neste incremento

## Objetivo e autorizacao

Implementar a Etapa 10B2: envio de curriculo PDF ou DOCX com extracao local do
texto, sem IA externa, e confirmacao e correcao pelo usuario antes de criar uma
`ResumeVersion`, com a ADR exigida pelo ADR-0023 (D6).

- 2026-11-30 (Missao 20): lote autorizado pelo Product Owner (secao 14), com a
  20C "upload de PDF/DOCX com uma ADR, extracao local e confirmacao do
  usuario", ate 4 chamadas; push e CI autorizados apos `APPROVED`; sem IA
  externa com dados pessoais e sem inventar informacoes profissionais.
- 2026-12-02: o limite total do lote passou a 31 chamadas (ampliacao da 20B);
  a 20C mantem 4.

## Especificacao

[Plano e criterios de aceite](../superpowers/plans/2026-12-02-resume-document-upload.md);
[ADR-0025](../adr/0025-resume-document-extraction.md).

## Validacao previa do plano

Prototipo fora do repositorio com `pypdf` 7.2.0 (BSD-3-Clause, sem dependencias
em Python 3.12): texto extraido de um PDF minimo gerado no proprio teste,
`is_encrypted` verdadeiro para PDF cifrado pelo `PdfWriter`, texto vazio para
pagina em branco; processo filho com `-I`, ambiente vazio e raiz `src`
inserida pelo bootstrap importa o pacote.

## Candidatos e pareceres

| Chamada | Intervalo | Modelo e esforco | Resultado |
|---|---|---|---|
| 1 (plano e ADR-0025) | `ac9dc6db879ece6c97461068a49c7c538a9a30c4..2d13a69c76549df0bc610f0af04cc891f70075c5` | `gpt-5.6-sol`, `high` | `CHANGES_REQUESTED`: F20C-001 a F20C-006; 321 s; 107.049 tokens; ledger `ledger-missao-20c` |
| 2 (delta do plano) | `2d13a69c76549df0bc610f0af04cc891f70075c5..<candidato do handoff>` | `gpt-5.6-sol`, `medium` | pendente |

## Findings

| ID | Severidade | Resumo | Tratamento |
|---|---|---|---|
| F20C-001 | IMPORTANT | erros de validacao padrao podem ecoar `content_base64` no 422 | handler global de `RequestValidationError` sem `input` nem `ctx` para toda a API; testes com marcador ficticio na nova rota e no perfil |
| F20C-002 | IMPORTANT | `subprocess.run` com `capture_output` acumula a saida inteira | `Popen` com leitura limitada a limite + 1 por prazo unico, stderr descartado, `kill` e `wait`; limite derivado do texto maximo; teste de saida ilimitada |
| F20C-003 | IMPORTANT | espera pelo semaforo ocupa threads da API | aquisicao sem espera e 503 imediato; rota sincrona no threadpool; teste com duas extracoes retidas, terceira recusada e health responsivo |
| F20C-004 | IMPORTANT | macros detectadas so pelo tipo principal | exame do pacote inteiro (partes VBA, content types e relacoes de macro, nomes duplicados); fixtures adversariais |
| F20C-005 | IMPORTANT | faltam fronteiras n e n+1 e provas de CPU e memoria | matriz de fronteiras derivada das constantes, corpo maximo por `Content-Length` e chunks, testes Linux de CPU e memoria com limites reduzidos |
| F20C-006 | IMPORTANT | `python -I -m` da ADR nao funciona na imagem | ADR alinhada ao bootstrap `-I -c` com raiz `src` derivada do `__file__`; extracao executada na imagem como evidencia; passo de CI proposto ao Product Owner |

## Consumo

| Chamada | Escopo | Esforco | Tokens | Duracao | Comandos | Findings validos |
|---|---|---|---|---|---|---|
| 1 | plano e ADR-0025 | `high` | 107.049 | 321 s | 16 | 6 (F20C-001 a F20C-006) |

## Proxima acao

Revisao do delta do plano (chamada 2).
