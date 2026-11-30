// Decisions of the dashboard flows, kept free of React so they can be tested.
import { type ApiClient, ApiError, TransportError, UnauthorizedError } from "./api";
import type { JobContent, JobImportResponse } from "./types";

export type SignOutOutcome = "signed_out" | "failed";

/**
 * Revoke the server session. The local state may only be cleared when the
 * server confirmed the logout or the session is already invalid (401);
 * any other failure leaves the HttpOnly session cookie valid.
 */
export async function revokeSession(client: Pick<ApiClient, "logout">): Promise<SignOutOutcome> {
  try {
    await client.logout();
    return "signed_out";
  } catch (error) {
    return error instanceof UnauthorizedError ? "signed_out" : "failed";
  }
}

export type EvaluationOutcome =
  | { kind: "evaluated" }
  | { kind: "skipped" }
  | { kind: "failed"; message: string };

export interface ImportOutcome {
  job: JobImportResponse;
  evaluation: EvaluationOutcome;
}

/**
 * Import a pasted job and, when the profile exists, evaluate it. Once the
 * import is confirmed, a failed evaluation (HTTP or transport) is a partial
 * result reported to the caller, never hidden; only an expired session
 * propagates.
 */
export async function importAndEvaluate(
  client: Pick<ApiClient, "importJob" | "evaluate">,
  payload: { original_url: string | null; job: JobContent },
  profileReady: boolean,
): Promise<ImportOutcome> {
  const job = await client.importJob(payload);
  if (!profileReady) return { job, evaluation: { kind: "skipped" } };
  try {
    await client.evaluate(job.opportunity_id);
    return { job, evaluation: { kind: "evaluated" } };
  } catch (error) {
    if (error instanceof UnauthorizedError) throw error;
    const message =
      error instanceof ApiError || error instanceof TransportError
        ? error.message
        : "falha de comunicacao com o servidor";
    return { job, evaluation: { kind: "failed", message } };
  }
}

export function importMessage(outcome: ImportOutcome): { text: string; tone: "info" | "error" } {
  const imported = outcome.job.created ? "Vaga importada" : "Vaga ja importada com este conteudo";
  switch (outcome.evaluation.kind) {
    case "evaluated":
      return { text: `${imported} e avaliada.`, tone: "info" };
    case "skipped":
      return { text: `${imported}. Crie o perfil para avalia-la.`, tone: "info" };
    case "failed":
      return {
        text: `${imported}, mas a avaliacao falhou: ${outcome.evaluation.message.replace(/\.$/, "")}. Use "Avaliar agora" no detalhe para tentar novamente.`,
        tone: "error",
      };
  }
}

const AUTH_ERRORS: Record<string, string> = {
  denied: "O login foi cancelado ou negado pelo provedor de identidade.",
  authentication_failed: "Nao foi possivel concluir a autenticacao. Tente novamente.",
};

/** Read the OIDC callback error from the query string and return the URL without it. */
export function consumeAuthError(search: string): { message: string | null; search: string } {
  const params = new URLSearchParams(search);
  const code = params.get("auth_error");
  if (code === null) return { message: null, search };
  params.delete("auth_error");
  const rest = params.toString();
  return {
    message: AUTH_ERRORS[code] ?? "Nao foi possivel concluir a autenticacao.",
    search: rest ? `?${rest}` : "",
  };
}
