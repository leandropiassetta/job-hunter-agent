# Upload de curriculo PDF e DOCX (20C, Etapa 10B2)

- Status: `PLAN_REVIEW` (chamada 1)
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
| 1 (plano e ADR-0025) | `ac9dc6db879ece6c97461068a49c7c538a9a30c4..<candidato do handoff>` | `gpt-5.6-sol`, `high` | pendente |

## Proxima acao

Revisao do plano e da ADR-0025 (chamada 1).
