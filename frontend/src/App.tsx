import { useCallback, useEffect, useState } from "react";
import { ApiClient, ApiError, UnauthorizedError, authMode } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { JobForm } from "./components/JobForm";
import { Opportunities } from "./components/Opportunities";
import { ProfileForm } from "./components/ProfileForm";
import { consumeAuthError, revokeSession } from "./flows";
import type { AuthMode, Session } from "./types";

type View = "opportunities" | "profile" | "import";
export type Notify = (message: string, tone?: "info" | "error") => void;

const VIEWS: Array<[View, string]> = [
  ["opportunities", "Oportunidades"],
  ["profile", "Perfil e preferencias"],
  ["import", "Importar vaga"],
];

export function App() {
  const [mode, setMode] = useState<AuthMode | null>(null);
  const [client, setClient] = useState<ApiClient | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [view, setView] = useState<View>("opportunities");
  const [selected, setSelected] = useState<string | null>(null);
  const [message, setMessage] = useState<{ text: string; tone: "info" | "error" } | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [connecting, setConnecting] = useState(false);

  const notify = useCallback<Notify>((text, tone = "info") => setMessage({ text, tone }), []);

  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => setMessage(null), 6000);
    return () => window.clearTimeout(timer);
  }, [message]);

  const connect = useCallback(async (candidate: ApiClient) => {
    setConnecting(true);
    try {
      const current = await candidate.session();
      setAuthError(null);
      setSession(current);
      setClient(candidate);
      if (current.active_resume_version === null) setView("profile");
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setAuthError(null);
        setSession(null);
        setClient(candidate);
        setView("profile");
      } else if (error instanceof UnauthorizedError) {
        setClient(null);
        if (candidate.mode === "local") setAuthError("Token invalido.");
      } else {
        setAuthError(error instanceof Error ? error.message : "Falha ao conectar.");
      }
    } finally {
      setConnecting(false);
    }
  }, []);

  useEffect(() => {
    const callback = consumeAuthError(window.location.search);
    if (callback.message) {
      setAuthError(callback.message);
      window.history.replaceState(null, "", `${window.location.pathname}${callback.search}`);
    }
    authMode()
      .then((resolved) => {
        setMode(resolved);
        if (resolved === "oidc") void connect(new ApiClient("oidc", null));
      })
      .catch((error: unknown) =>
        setBootError(error instanceof Error ? error.message : "Falha ao carregar."),
      );
  }, [connect]);

  const refreshSession = useCallback(async () => {
    if (!client) return;
    try {
      setSession(await client.session());
    } catch (error) {
      if (error instanceof UnauthorizedError) setClient(null);
    }
  }, [client]);

  const handleError = useCallback(
    (error: unknown) => {
      if (error instanceof UnauthorizedError) {
        setClient(null);
        setSession(null);
        notify("Sessao encerrada. Entre novamente.", "error");
        return;
      }
      notify(error instanceof Error ? error.message : "Falha inesperada.", "error");
    },
    [notify],
  );

  const signOut = async () => {
    if (client?.mode === "oidc" && (await revokeSession(client)) === "failed") {
      notify("Nao foi possivel encerrar a sessao no servidor. Tente novamente.", "error");
      return;
    }
    setClient(null);
    setSession(null);
    setSelected(null);
  };

  if (bootError) {
    return (
      <main className="center-screen">
        <div className="panel" role="alert">
          <h1>Job Hunter indisponivel</h1>
          <p>{bootError}</p>
          <button
            type="button"
            className="button button-primary"
            onClick={() => window.location.reload()}
          >
            Tentar novamente
          </button>
        </div>
      </main>
    );
  }

  if (!mode || (mode === "oidc" && connecting && !client)) {
    return (
      <main className="center-screen" aria-busy="true">
        <p className="muted">Carregando...</p>
      </main>
    );
  }

  if (!client) {
    return (
      <AuthScreen
        mode={mode}
        busy={connecting}
        error={authError}
        onToken={(token) => void connect(new ApiClient("local", token))}
      />
    );
  }

  const profileReady = session?.active_resume_version != null;

  return (
    <>
      <a className="skip-link" href="#main">
        Ir para o conteudo
      </a>
      <header className="app-header">
        <div>
          <p className="product-name">Job Hunter</p>
          <p className="product-context">
            {session
              ? `${session.display_name} | Curriculo v${session.active_resume_version ?? "-"} | Preferencias v${session.active_preference_version ?? "-"}`
              : "Perfil ainda nao criado"}
          </p>
        </div>
        <nav aria-label="Secoes" className="main-nav">
          {VIEWS.map(([value, title]) => (
            <button
              key={value}
              type="button"
              className="nav-button"
              aria-current={view === value ? "page" : undefined}
              onClick={() => setView(value)}
            >
              {title}
            </button>
          ))}
        </nav>
        <button type="button" className="button button-on-dark" onClick={() => void signOut()}>
          {client.mode === "oidc" ? "Sair" : "Trocar token"}
        </button>
      </header>

      <div
        className={`status-message ${message?.tone === "error" ? "status-error" : ""}`}
        role="status"
        aria-live="polite"
      >
        {message?.text}
      </div>

      <main id="main" tabIndex={-1}>
        {!profileReady && view !== "profile" && (
          <div className="notice">
            Crie seu perfil para que as vagas possam ser avaliadas.{" "}
            <button type="button" className="link-button" onClick={() => setView("profile")}>
              Abrir perfil
            </button>
          </div>
        )}
        {view === "opportunities" && (
          <Opportunities
            client={client}
            selected={selected}
            onSelect={setSelected}
            notify={notify}
            onError={handleError}
          />
        )}
        {view === "profile" && (
          <ProfileForm
            client={client}
            session={session}
            notify={notify}
            onError={handleError}
            onSaved={() => void refreshSession()}
          />
        )}
        {view === "import" && (
          <JobForm
            client={client}
            profileReady={profileReady}
            notify={notify}
            onError={handleError}
            onImported={(id) => {
              setSelected(id);
              setView("opportunities");
            }}
          />
        )}
      </main>
    </>
  );
}
