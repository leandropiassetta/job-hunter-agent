/// <reference types="vite/client" />
import { describe, expect, it } from "vitest";

// 22A: every text the SPA shows is written in Brazilian Portuguese with its
// accents. These words never appear unaccented in correct Portuguese and are
// not code values, so finding one in a source file is a copy defect.
const UNACCENTED = [
  "nao", "voce", "curriculo", "avaliacao", "avaliacoes", "preferencias", "experiencia",
  "experiencias", "decisao", "descricao", "sessao", "possivel", "pagina", "paginas",
  "competencia", "competencias", "identificacao", "regiao", "nivel", "hibrido", "revisao",
  "aderencia", "confianca", "importacao", "operacao", "extraido", "memoria", "invalido",
  "autenticacao", "evidencia", "evidencias", "formacao",
  "exibicao", "periodo", "estagio", "temporario", "indisponivel", "informacao",
  "publicacao", "atualizacao", "comunicacao", "conteudo", "observacao", "criterio",
  "secao", "secoes", "obrigatorio", "validacao", "titulo", "codigo",
];
const PATTERN = new RegExp(`\\b(${UNACCENTED.join("|")})\\b`, "i");

// Every source file the SPA ships, read as text at test time.
const SOURCES = import.meta.glob(["./**/*.{ts,tsx}", "!./**/*.test.ts", "!./generated/**", "!./testing/**"], {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

function visibleText(source: string): string[] {
  const withoutComments = source.replace(/\/\*[\s\S]*?\*\//g, "").replace(/^\s*\/\/.*$/gm, "");
  const literals = [...withoutComments.matchAll(/"([^"\n]*)"|`([^`]*)`|'([^'\n]*)'/g)].map(
    (match) => match[1] ?? match[2] ?? match[3] ?? "",
  );
  const jsxText = [...withoutComments.matchAll(/>([^<>{}]*[A-Za-z][^<>{}]*)</g)].map((m) => m[1] ?? "");
  return [...literals, ...jsxText];
}

describe("Brazilian Portuguese copy", () => {
  it("has no unaccented words in any text the SPA can show", () => {
    expect(Object.keys(SOURCES).length).toBeGreaterThan(10);
    const offenders = Object.entries(SOURCES).flatMap(([path, source]) =>
      visibleText(source)
        .filter((text) => PATTERN.test(text))
        .map((text) => `${path}: ${text.trim()}`),
    );
    expect(offenders).toEqual([]);
  });
});
