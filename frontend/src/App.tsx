import { useCallback, useEffect, useState } from "react";
import { ApiClient, ApiError, UnauthorizedError, authMode } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { Icon, type IconName } from "./components/Icon";
import { JobForm } from "./components/JobForm";
import { Opportunities } from "./components/Opportunities";
import { ProfileForm } from "./components/ProfileForm";
import { Settings } from "./components/Settings";
import { consumeAuthError, revokeSession } from "./flows";
import type { AuthMode, Decision, Session } from "./types";

type View = "opportunities" | "saved" | "interested" | "import" | "profile" | "settings";
export type Notify = (message: string, tone?: "info" | "error") => void;

interface NavItem {
  view: View;
  title: string;
  icon: IconName;
}

// Only destinations the API already supports; future areas stay out of the menu.
const NAV_GROUPS: Array<[string, NavItem[]]> = [
  [
    "Vagas",
    [
      { view: "opportunities", title: "Oportunidades", icon: "jobs" },
      { view: "saved", title: "Salvas", icon: "saved" },
      { view: "interested", title: "Tenho interesse", icon: "interested" },
      { view: "import", title: "Importar vaga", icon: "add" },
    ],
  ],
  [
    "Você",
    [
      { view: "profile", title: "Perfil", icon: "user" },
      { view: "settings", title: "Configurações", icon: "settings" },
    ],
  ],
];

const DECISION_VIEWS: Partial<Record<View, { decision: Decision; title: string; empty: string }>> = {
  saved: {
    decision: "saved",
    title: "Salvas",
    empty: "Use “Salvar” no detalhe de uma vaga para guardá-la aqui.",
  },
  interested: {
    decision: "interested",
    title: "Tenho interesse",
    empty: "Use “Tenho interesse” no detalhe de uma vaga para encontrá-la aqui.",
  },
};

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
  const [profileDirty, setProfileDirty] = useState(false);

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
        if (candidate.mode === "local") setAuthError("Token inválido.");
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
        notify("Sessão encerrada. Entre novamente.", "error");
        return;
      }
      notify(error instanceof Error ? error.message : "Falha inesperada.", "error");
    },
    [notify],
  );

  // The profile draft lives only in memory: leaving it asks first.
  const leaveProfile = () =>
    !profileDirty || window.confirm("Há alterações não salvas no perfil. Sair sem salvar?");

  const signOut = async () => {
    if (!leaveProfile()) return;
    if (client?.mode === "oidc" && (await revokeSession(client)) === "failed") {
      notify("Não foi possível encerrar a sessão no servidor. Tente novamente.", "error");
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
          <h1>Job Hunter indisponível</h1>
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
  const decisionView = DECISION_VIEWS[view];
  const go = (next: View) => {
    if (next !== view && view === "profile" && !leaveProfile()) return;
    setSelected(null);
    setView(next);
  };

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Ir para o conteúdo
      </a>
      <aside className="sidebar">
        <div className="side-brand">
          <p className="product-name">Job Hunter</p>
          <p className="product-context">{session ? session.display_name : "Perfil ainda não criado"}</p>
        </div>
        <nav aria-label="Seções" className="side-nav">
          {NAV_GROUPS.map(([group, items]) => (
            <div key={group} style={{ display: "contents" }}>
              <p className="side-group" aria-hidden="true">
                {group}
              </p>
              {items.map((item) => (
                <button
                  key={item.view}
                  type="button"
                  className="side-link"
                  aria-current={view === item.view ? "page" : undefined}
                  onClick={() => go(item.view)}
                >
                  <Icon name={item.icon} />
                  <span>{item.title}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>
      </aside>

      <div className="main-area">
        <div
          className={`status-message ${message?.tone === "error" ? "status-error" : ""}`}
          role="status"
          aria-live="polite"
        >
          {message?.text}
        </div>

        <main id="main" tabIndex={-1}>
          {!profileReady && view !== "profile" && view !== "settings" && (
            <div className="notice">
              Crie seu perfil para que as vagas possam ser avaliadas.{" "}
              <button type="button" className="link-button" onClick={() => go("profile")}>
                Abrir perfil
              </button>
            </div>
          )}
          {(view === "opportunities" || decisionView) && (
            <Opportunities
              key={view}
              client={client}
              title={decisionView?.title ?? "Oportunidades"}
              decision={decisionView?.decision ?? null}
              emptyHint={decisionView?.empty ?? null}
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
              onDirtyChange={setProfileDirty}
            />
          )}
          {view === "import" && (
            <JobForm
              client={client}
              profileReady={profileReady}
              notify={notify}
              onError={handleError}
              onImported={(id) => {
                setView("opportunities");
                setSelected(id);
              }}
            />
          )}
          {view === "settings" && mode && (
            <Settings mode={client.mode} session={session} onSignOut={() => void signOut()} />
          )}
        </main>
      </div>
    </div>
  );
}
