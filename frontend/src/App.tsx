import { useCallback, useEffect, useState } from "react";
import { ApiClient, ApiError, UnauthorizedError, authMode } from "./api";
import { AuthScreen } from "./components/AuthScreen";
import { Icon, type IconName } from "./components/Icon";
import { JobForm } from "./components/JobForm";
import { type FixedFilters, Opportunities } from "./components/Opportunities";
import { OverviewPanel } from "./components/OverviewPanel";
import { ProfileForm } from "./components/ProfileForm";
import { Settings } from "./components/Settings";
import { consumeAuthError, revokeSession } from "./flows";
import { currentVisit } from "./lastVisit";
import { navCount } from "./overview";
import type { AuthMode, Overview, Session, SourceStatus } from "./types";

type View =
  | "opportunities"
  | "recommended"
  | "saved"
  | "interested"
  | "applications"
  | "import"
  | "profile"
  | "settings";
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
      { view: "recommended", title: "Recomendadas", icon: "recommended" },
      { view: "saved", title: "Salvas", icon: "saved" },
      { view: "interested", title: "Tenho interesse", icon: "interested" },
      { view: "applications", title: "Candidaturas", icon: "applications" },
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

// Lists with fixed filters; their counts come from the real overview (22C).
const LIST_VIEWS: Partial<Record<View, { fixed: FixedFilters; title: string; empty: string }>> = {
  recommended: {
    fixed: { recommendation: "recommended" },
    title: "Recomendadas",
    empty: "As vagas que a avaliação recomenda para o seu perfil aparecem aqui.",
  },
  saved: {
    fixed: { decision: "saved" },
    title: "Salvas",
    empty: "Use “Salvar” no detalhe de uma vaga para guardá-la aqui.",
  },
  interested: {
    fixed: { decision: "interested" },
    title: "Tenho interesse",
    empty: "Use “Tenho interesse” no detalhe de uma vaga para encontrá-la aqui.",
  },
  applications: {
    fixed: { applied: true },
    title: "Candidaturas",
    empty: "Registre uma candidatura no detalhe de uma vaga para encontrá-la aqui.",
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
  const [overview, setOverview] = useState<Overview | null>(null);
  const [overviewFailed, setOverviewFailed] = useState(false);
  const [sources, setSources] = useState<SourceStatus[] | null>(null);
  const [sourcesFailed, setSourcesFailed] = useState(false);
  const [countsRevision, setCountsRevision] = useState(0);
  const refreshCounts = useCallback(() => setCountsRevision((value) => value + 1), []);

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

  // Real counts and collection state (22C). A failure clears them, so the
  // screen never shows an old or presumed number; the lists keep working.
  useEffect(() => {
    if (!client) return;
    let active = true;
    client
      .overview(currentVisit().previous())
      .then((loaded) => {
        if (!active) return;
        setOverview(loaded);
        setOverviewFailed(false);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setOverview(null);
        setOverviewFailed(true);
        if (error instanceof UnauthorizedError) setClient(null);
      });
    client
      .sources()
      .then((loaded) => {
        if (!active) return;
        setSources([...loaded.items]);
        setSourcesFailed(false);
      })
      .catch(() => {
        if (!active) return;
        setSources(null);
        setSourcesFailed(true);
      });
    return () => {
      active = false;
    };
  }, [client, countsRevision]);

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
  const listView = LIST_VIEWS[view];
  const go = (next: View) => {
    if (next !== view && view === "profile" && !leaveProfile()) return;
    setSelected(null);
    setView(next);
    refreshCounts();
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
                  <NavCount count={navCount(item.view, overview)} />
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
          {(view === "opportunities" || listView) && (
            <Opportunities
              key={view}
              client={client}
              title={listView?.title ?? "Oportunidades"}
              fixed={listView?.fixed ?? {}}
              emptyHint={listView?.empty ?? null}
              selected={selected}
              onSelect={setSelected}
              notify={notify}
              onError={handleError}
              onChanged={refreshCounts}
              summary={
                view === "opportunities" ? (
                  <OverviewPanel
                    overview={overview}
                    overviewFailed={overviewFailed}
                    sources={sources}
                    sourcesFailed={sourcesFailed}
                    knownPreviousVisit={currentVisit().previous() !== null}
                  />
                ) : undefined
              }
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
                refreshCounts();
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

/** The real count of a list; nothing while it is unknown. */
function NavCount({ count }: { count: number | null }) {
  if (count === null) return null;
  return (
    <span className="nav-count">
      {count}
      <span className="visually-hidden"> {count === 1 ? "vaga" : "vagas"}</span>
    </span>
  );
}
