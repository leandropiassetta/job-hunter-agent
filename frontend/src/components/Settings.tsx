import type { AuthMode, Session } from "../types";

interface Props {
  mode: AuthMode;
  session: Session | null;
  onSignOut: () => void;
}

/** Account and session details that used to crowd the header. */
export function Settings({ mode, session, onSignOut }: Props) {
  return (
    <section className="settings" aria-labelledby="settings-title">
      <div>
        <h1 id="settings-title">Configurações</h1>
        <p className="muted">Dados da sua sessão e do histórico do perfil.</p>
      </div>
      <div className="panel">
        <dl>
          <dt>Nome</dt>
          <dd>{session?.display_name ?? "Perfil ainda não criado"}</dd>
          <dt>Versão do currículo</dt>
          <dd>{session?.active_resume_version ?? "Nenhuma"}</dd>
          <dt>Versão das preferências</dt>
          <dd>{session?.active_preference_version ?? "Nenhuma"}</dd>
          <dt>Acesso</dt>
          <dd>{mode === "oidc" ? "Conta do provedor de identidade" : "Token local desta máquina"}</dd>
        </dl>
      </div>
      <div>
        <button type="button" className="button button-secondary" onClick={onSignOut}>
          {mode === "oidc" ? "Sair" : "Trocar token"}
        </button>
      </div>
    </section>
  );
}
