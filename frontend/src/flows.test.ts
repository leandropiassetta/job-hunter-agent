import { describe, expect, it } from "vitest";
import { ApiError, TransportError, UnauthorizedError } from "./api";
import { consumeAuthError, importAndEvaluate, importMessage, revokeSession } from "./flows";
import type { JobContent } from "./types";

const job: JobContent = {
  availability: "open",
  title: "Pessoa Desenvolvedora Ficticia",
  company: "Empresa Ficticia",
  work_mode: "remote",
  contract_type: "unknown",
  seniority: "unknown",
  description: "Vaga inteiramente ficticia.",
  requirements: [],
};
const imported = { opportunity_id: "opportunity-1", source_posting_id: "posting-1", created: true };

describe("revokeSession", () => {
  it("signs out after the server confirms the logout", async () => {
    expect(await revokeSession({ logout: async () => null })).toBe("signed_out");
  });

  it("treats an already invalid session as signed out", async () => {
    const logout = async () => {
      throw new UnauthorizedError(401, "expired");
    };
    expect(await revokeSession({ logout })).toBe("signed_out");
  });

  it.each([
    new ApiError(403, "valid CSRF token required"),
    new ApiError(503, "operational store is unavailable"),
    new TypeError("Failed to fetch"),
  ])("keeps the session when the logout is rejected: %s", async (failure) => {
    const logout = async () => {
      throw failure;
    };
    expect(await revokeSession({ logout })).toBe("failed");
  });
});

describe("importAndEvaluate", () => {
  it("evaluates the imported job when the profile exists", async () => {
    const evaluated: string[] = [];
    const outcome = await importAndEvaluate(
      {
        importJob: async () => imported,
        evaluate: async (id) => {
          evaluated.push(id);
          return null;
        },
      },
      { original_url: null, job },
      true,
    );
    expect(evaluated).toEqual(["opportunity-1"]);
    expect(outcome.evaluation).toEqual({ kind: "evaluated" });
    expect(importMessage(outcome).tone).toBe("info");
  });

  it("skips the evaluation without a profile", async () => {
    const outcome = await importAndEvaluate(
      {
        importJob: async () => imported,
        evaluate: async () => {
          throw new Error("must not evaluate");
        },
      },
      { original_url: null, job },
      false,
    );
    expect(outcome.evaluation).toEqual({ kind: "skipped" });
  });

  it("reports a failed evaluation as a partial result with retry guidance", async () => {
    const outcome = await importAndEvaluate(
      {
        importJob: async () => imported,
        evaluate: async () => {
          throw new ApiError(503, "operational store is unavailable");
        },
      },
      { original_url: null, job },
      true,
    );
    expect(outcome.job).toEqual(imported);
    expect(outcome.evaluation).toEqual({
      kind: "failed",
      message: "operational store is unavailable",
    });
    const message = importMessage(outcome);
    expect(message.tone).toBe("error");
    expect(message.text).toContain("a avaliacao falhou: operational store is unavailable");
    expect(message.text).toContain("Avaliar agora");
  });

  it("reports a transport failure of the evaluation as a partial result", async () => {
    const outcome = await importAndEvaluate(
      {
        importJob: async () => imported,
        evaluate: async () => {
          throw new TypeError("Failed to fetch");
        },
      },
      { original_url: null, job },
      true,
    );
    expect(outcome.job).toEqual(imported);
    expect(outcome.evaluation).toEqual({
      kind: "failed",
      message: "falha de comunicacao com o servidor",
    });
    expect(importMessage(outcome).text).toContain("Avaliar agora");
  });

  it("reports an unknown evaluation outcome with safe retry guidance", async () => {
    const outcome = await importAndEvaluate(
      {
        importJob: async () => imported,
        evaluate: async () => {
          throw new TransportError(true);
        },
      },
      { original_url: null, job },
      true,
    );
    expect(outcome.evaluation.kind).toBe("failed");
    const text = importMessage(outcome).text;
    expect(text).toContain("o resultado da operacao e desconhecido");
    expect(text).toContain("Avaliar agora");
    expect(text).not.toContain("..");
  });

  it("propagates an import failure because nothing was imported", async () => {
    await expect(
      importAndEvaluate(
        {
          importJob: async () => {
            throw new TypeError("Failed to fetch");
          },
          evaluate: async () => null,
        },
        { original_url: null, job },
        true,
      ),
    ).rejects.toBeInstanceOf(TypeError);
  });

  it("propagates an expired session during the evaluation", async () => {
    await expect(
      importAndEvaluate(
        {
          importJob: async () => imported,
          evaluate: async () => {
            throw new UnauthorizedError(401, "expired");
          },
        },
        { original_url: null, job },
        true,
      ),
    ).rejects.toBeInstanceOf(UnauthorizedError);
  });
});

describe("consumeAuthError", () => {
  it("maps the OIDC callback errors and removes them from the URL", () => {
    expect(consumeAuthError("?auth_error=denied")).toEqual({
      message: "O login foi cancelado ou negado pelo provedor de identidade.",
      search: "",
    });
    const failed = consumeAuthError("?auth_error=authentication_failed&view=1");
    expect(failed.message).toContain("Nao foi possivel concluir a autenticacao");
    expect(failed.search).toBe("?view=1");
    expect(consumeAuthError("?auth_error=other").message).toBe(
      "Nao foi possivel concluir a autenticacao.",
    );
  });

  it("leaves URLs without an error untouched", () => {
    expect(consumeAuthError("")).toEqual({ message: null, search: "" });
  });
});
