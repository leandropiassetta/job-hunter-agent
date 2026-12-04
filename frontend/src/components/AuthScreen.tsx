import { useState } from "react";
import type { AuthMode } from "../types";

interface Props {
  mode: AuthMode;
  busy: boolean;
  error: string | null;
  onToken: (token: string) => void;
}

export function AuthScreen({ mode, busy, error, onToken }: Props) {
  const [token, setToken] = useState("");

  return (
    <main className="center-screen">
      <div className="panel auth-panel">
        <h1>Job Hunter</h1>
        {mode === "oidc" ? (
          <>
            <p>Entre com o provedor de identidade configurado.</p>
            {error && (
              <p className="form-error" role="alert">
                {error}
              </p>
            )}
            <a className="button button-primary" href="/auth/login">
              Entrar
            </a>
          </>
        ) : (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (token.trim()) onToken(token.trim());
            }}
          >
            <p>
              Acesso local nesta máquina. Cole o token de acesso local; ele fica somente na
              memória desta aba e não é salvo.
            </p>
            <label className="field">
              <span>Token de acesso local</span>
              <input
                type="password"
                autoComplete="off"
                minLength={24}
                required
                value={token}
                onChange={(event) => setToken(event.target.value)}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? "auth-error" : undefined}
              />
            </label>
            {error && (
              <p className="form-error" id="auth-error" role="alert">
                {error}
              </p>
            )}
            <button className="button button-primary" type="submit" disabled={busy}>
              {busy ? "Conectando…" : "Entrar"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
