// Guards of the contract generator: it fails instead of emitting a weaker
// contract, and its output never depends on Ajv at runtime.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { IGNORED_FORMATS, SPA_OPERATIONS, compileValidators, operationsOf } from "./generate-contracts.mjs";

const document = JSON.parse(readFileSync(new URL("../openapi.json", import.meta.url), "utf8"));

function withFormat(format) {
  const copy = structuredClone(document);
  copy.components.schemas.JobImportResponse.properties.opportunity_id.format = format;
  return copy;
}

describe("contract generator", () => {
  it("finds every SPA operation with exactly one success status", () => {
    const operations = operationsOf(document);
    expect(operations.map((operation) => operation.id)).toEqual(SPA_OPERATIONS);
    expect(operations.find((operation) => operation.id === "logout")).toMatchObject({ status: 204, schemaName: null });
  });

  it("fails when an SPA operation is missing", () => {
    expect(() => operationsOf(document, ["missing_operation"])).toThrow(/not in the OpenAPI document/);
  });

  it("fails on a string format outside the registered list", () => {
    const operations = operationsOf(document);
    expect(() => compileValidators(withFormat("email"), operations)).toThrow(/unknown format/);
    expect(() => compileValidators(withFormat(IGNORED_FORMATS[0]), operations)).not.toThrow();
  });

  it("emits code without imports or requires", () => {
    const code = compileValidators(document, operationsOf(document));
    expect(code).not.toMatch(/\brequire\s*\(|^\s*import\b|\bimport\s*\(/m);
  });
});
