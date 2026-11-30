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
              Acesso local de desenvolvimento. Informe o token definido em
              <code> JOB_HUNTER_LOCAL_API_TOKEN</code>; ele fica somente na memoria desta aba.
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
              {busy ? "Conectando..." : "Conectar"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
