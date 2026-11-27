"use strict";

const state = {
  authMode: null,
  token: "",
  items: [],
  nextCursor: null,
  selected: null,
  importKind: null,
};

const labels = {
  remote: "Remoto",
  hybrid: "Hibrido",
  onsite: "Presencial",
  unknown: "Desconhecido",
  junior: "Junior",
  mid: "Pleno",
  senior: "Senior",
  specialist: "Especialista",
  tech_lead: "Tech Lead",
  new: "Nova",
  saved: "Salva",
  interested: "Interessante",
  ignored: "Ignorada",
  open: "Aberta",
  closed: "Encerrada",
  possibly_closed: "Possivelmente encerrada",
  unavailable: "Indisponivel",
  very_high: "Muito alta",
  high: "Alta",
  medium: "Media",
  low: "Baixa",
  very_low: "Muito baixa",
  recommended: "Candidatura recomendada",
  review_required: "Revisao necessaria",
  low_priority: "Baixa prioridade",
  not_recommended: "Nao recomendada",
};

const elements = {
  tokenDialog: document.querySelector("#token-dialog"),
  tokenForm: document.querySelector("#token-form"),
  tokenInput: document.querySelector("#token-input"),
  tokenError: document.querySelector("#token-error"),
  tokenField: document.querySelector("#token-field"),
  authDialogTitle: document.querySelector("#auth-dialog-title"),
  authDialogDescription: document.querySelector("#auth-dialog-description"),
  authSubmit: document.querySelector("#auth-submit"),
  profileContext: document.querySelector("#profile-context"),
  connectionState: document.querySelector("#connection-state"),
  rows: document.querySelector("#opportunity-rows"),
  detail: document.querySelector("#detail-pane"),
  visibleCount: document.querySelector("#visible-count"),
  evaluatedCount: document.querySelector("#evaluated-count"),
  appliedCount: document.querySelector("#applied-count"),
  loadMore: document.querySelector("#load-more"),
  importDialog: document.querySelector("#import-dialog"),
  importForm: document.querySelector("#import-form"),
  importTitle: document.querySelector("#import-title"),
  importDescription: document.querySelector("#import-description"),
  importFile: document.querySelector("#import-file"),
  importError: document.querySelector("#import-error"),
  applicationDialog: document.querySelector("#application-dialog"),
  applicationForm: document.querySelector("#application-form"),
  applicationError: document.querySelector("#application-error"),
  appliedAt: document.querySelector("#applied-at"),
  applicationNote: document.querySelector("#application-note"),
  toast: document.querySelector("#toast"),
};

function textElement(tag, className, value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = value;
  return element;
}

function display(value) {
  return labels[value] || value || "Nao informado";
}

function locationText(item) {
  const parts = [item.city, item.region, item.country_code].filter(Boolean);
  return parts.length ? parts.join(", ") : "Local nao informado";
}

function dateText(value) {
  if (!value) return "Data nao informada";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(new Date(value));
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.authMode === "local") {
    headers.set("Authorization", `Bearer ${state.token}`);
  } else if (options.method && !["GET", "HEAD", "OPTIONS"].includes(options.method)) {
    const csrfToken = document.cookie
      .split("; ")
      .find((entry) => entry.startsWith("__Host-job_hunter_csrf="))
      ?.split("=")[1];
    if (csrfToken) headers.set("X-CSRF-Token", decodeURIComponent(csrfToken));
  }
  if (options.body && !(options.body instanceof Blob) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, {...options, headers, credentials: "same-origin"});
  if (response.status === 401) {
    state.token = "";
    elements.connectionState.textContent = "Desconectado";
    elements.tokenDialog.showModal();
  }
  const payload = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    throw new Error(payload?.detail || `Falha HTTP ${response.status}`);
  }
  return payload;
}

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 3200);
}

async function loadSession() {
  try {
    const session = await api("/api/v1/session");
    elements.profileContext.textContent =
      `${session.display_name} | Curriculo v${session.active_resume_version || "-"} | Preferencias v${session.active_preference_version || "-"}`;
    elements.connectionState.textContent = "Conectado";
    return true;
  } catch (error) {
    if (error.message.includes("profile has not been imported")) {
      elements.profileContext.textContent = "Perfil ainda nao importado";
      elements.connectionState.textContent = "Conectado";
      return false;
    }
    throw error;
  }
}

function filtersQuery(cursor = null) {
  const params = new URLSearchParams();
  const search = document.querySelector("#search").value.trim();
  const decision = document.querySelector("#decision-filter").value;
  const availability = document.querySelector("#availability-filter").value;
  if (search) params.set("search", search);
  if (decision) params.set("decision", decision);
  if (availability) params.set("availability", availability);
  if (cursor) params.set("cursor", cursor);
  return params.toString();
}

async function loadOpportunities({append = false} = {}) {
  elements.rows.setAttribute("aria-busy", "true");
  try {
    const page = await api(`/api/v1/opportunities?${filtersQuery(append ? state.nextCursor : null)}`);
    state.items = append ? state.items.concat(page.items) : page.items;
    state.nextCursor = page.next_cursor;
    renderRows();
  } finally {
    elements.rows.removeAttribute("aria-busy");
  }
}

function renderRows() {
  elements.rows.replaceChildren();
  if (!state.items.length) {
    const empty = textElement("div", "empty-list", "");
    empty.append(
      textElement("p", "empty-title", "Nenhuma oportunidade encontrada"),
      textElement("p", "", "Importe uma vaga ou ajuste os filtros."),
    );
    elements.rows.append(empty);
  }
  for (const item of state.items) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "opportunity-row";
    row.dataset.id = item.opportunity_id;
    row.setAttribute("aria-current", String(state.selected === item.opportunity_id));

    const content = document.createElement("div");
    content.append(
      textElement("div", "row-title", item.title),
      textElement("div", "row-company", item.company),
    );
    const meta = document.createElement("div");
    meta.className = "row-meta";
    meta.append(
      textElement("span", "", locationText(item)),
      textElement("span", "", display(item.work_mode)),
      textElement("span", "", display(item.seniority)),
      textElement("span", "", item.source_published_at ? `Publicada em ${dateText(item.source_published_at)}` : `Encontrada em ${dateText(item.first_discovered_at)}`),
    );
    content.append(meta);
    const tags = document.createElement("div");
    tags.className = "row-tags";
    tags.append(textElement("span", "tag", display(item.decision)));
    if (item.applied) tags.append(textElement("span", "tag tag-applied", "Candidatado"));
    if (item.priority) tags.append(textElement("span", "tag", `Prioridade ${display(item.priority)}`));
    content.append(tags);

    const score = document.createElement("div");
    score.className = "score";
    score.append(
      textElement("strong", "", item.overall_score === null ? "--" : Math.round(item.overall_score)),
      textElement("span", "", item.overall_score === null ? "nao avaliada" : "aderencia"),
    );
    row.append(content, score);
    row.addEventListener("click", () => selectOpportunity(item.opportunity_id));
    elements.rows.append(row);
  }

  elements.visibleCount.textContent = String(state.items.length);
  elements.evaluatedCount.textContent = String(state.items.filter((item) => item.evaluation_id).length);
  elements.appliedCount.textContent = String(state.items.filter((item) => item.applied).length);
  elements.loadMore.hidden = !state.nextCursor;
}

async function selectOpportunity(opportunityId) {
  state.selected = opportunityId;
  renderRows();
  elements.detail.setAttribute("aria-busy", "true");
  try {
    const detail = await api(`/api/v1/opportunities/${opportunityId}`);
    renderDetail(detail);
  } catch (error) {
    showToast(error.message);
  } finally {
    elements.detail.removeAttribute("aria-busy");
  }
}

function detailList(title, values, extraClass = "") {
  if (!values?.length) return null;
  const section = document.createElement("section");
  section.className = `detail-section ${extraClass}`.trim();
  section.append(textElement("h3", "", title));
  const list = document.createElement("ul");
  values.forEach((value) => list.append(textElement("li", "", value)));
  section.append(list);
  return section;
}

function renderDetail(detail) {
  const item = detail.opportunity;
  elements.detail.replaceChildren();
  const header = document.createElement("header");
  header.className = "detail-header";
  header.append(
    textElement("h2", "", item.title),
    textElement("p", "detail-company", item.company),
  );
  const meta = document.createElement("div");
  meta.className = "detail-meta";
  meta.append(
    textElement("span", "", locationText(item)),
    textElement("span", "", display(item.work_mode)),
    textElement("span", "", display(item.contract_type)),
    textElement("span", "", display(item.seniority)),
    textElement("span", "", display(item.availability)),
  );
  header.append(meta);

  const score = document.createElement("div");
  score.className = "detail-score";
  score.append(
    textElement("strong", "", item.overall_score === null ? "--" : item.overall_score.toFixed(0)),
    textElement(
      "div",
      "",
      item.overall_score === null
        ? "Esta oportunidade ainda nao foi avaliada."
        : `${display(item.recommendation)} | prioridade ${display(item.priority)}`,
    ),
  );
  header.append(score);

  const actions = document.createElement("div");
  actions.className = "detail-actions";
  if (!item.evaluation_id) {
    const evaluate = textElement("button", "button button-primary", "Avaliar agora");
    evaluate.type = "button";
    evaluate.addEventListener("click", () => evaluateOpportunity(item.opportunity_id));
    actions.append(evaluate);
  }
  if (item.original_url) {
    const source = textElement("a", "button button-secondary", "Abrir vaga");
    source.href = item.original_url;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    actions.append(source);
  }
  const application = textElement("button", "button button-secondary", "Registrar candidatura");
  application.type = "button";
  application.addEventListener("click", () => openApplication(detail));
  actions.append(application);
  header.append(actions);

  const decisions = document.createElement("div");
  decisions.className = "detail-section";
  decisions.append(textElement("h3", "", "Minha decisao"));
  const decisionActions = document.createElement("div");
  decisionActions.className = "decision-actions";
  [
    ["saved", "Salvar"],
    ["interested", "Tenho interesse"],
    ["ignored", "Ignorar"],
  ].forEach(([value, title]) => {
    const button = textElement("button", "button", title);
    button.type = "button";
    button.disabled = item.decision === value;
    button.addEventListener("click", () => setDecision(detail, value));
    decisionActions.append(button);
  });
  decisions.append(decisionActions);

  const description = document.createElement("section");
  description.className = "detail-section";
  description.append(
    textElement("h3", "", "Descricao original"),
    textElement("p", "", detail.description),
  );
  elements.detail.append(header, decisions);
  if (detail.evaluation_summary) {
    const analysis = document.createElement("section");
    analysis.className = "detail-section";
    analysis.append(
      textElement("h3", "", "Resumo da avaliacao"),
      textElement("p", "", detail.evaluation_summary),
    );
    detail.score_reasons.forEach((reason) => {
      const block = document.createElement("div");
      block.className = "reason";
      block.append(
        textElement("strong", "", reason.explanation),
        textElement("span", "", `${reason.rule_id} | impacto ${reason.impact}`),
      );
      analysis.append(block);
    });
    elements.detail.append(analysis);
  }
  [
    detailList("Pontos fortes", detail.strengths),
    detailList("Competencias transferiveis", detail.transferable_skills),
    detailList("Lacunas", detail.gaps),
    detailList("Riscos e revisoes", [...detail.risks, ...detail.review_reasons], "risk-section"),
    detailList("Requisitos informados", detail.requirements),
  ].filter(Boolean).forEach((section) => elements.detail.append(section));
  elements.detail.append(description);
  if (detail.applications.length) {
    elements.detail.append(
      detailList(
        "Candidaturas registradas",
        detail.applications.map((entry) => `${entry.source_id} em ${dateText(entry.applied_at)}`),
      ),
    );
  }
}

async function evaluateOpportunity(opportunityId) {
  try {
    await api(`/api/v1/opportunities/${opportunityId}/evaluate`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast("Avaliacao concluida.");
    await loadOpportunities();
    await selectOpportunity(opportunityId);
  } catch (error) {
    showToast(error.message);
  }
}

async function setDecision(detail, decision) {
  try {
    await api(`/api/v1/opportunities/${detail.opportunity.opportunity_id}/decision`, {
      method: "PUT",
      body: JSON.stringify({
        decision,
        expected_revision: detail.opportunity.decision_revision,
      }),
    });
    showToast("Decisao registrada.");
    await loadOpportunities();
    await selectOpportunity(detail.opportunity.opportunity_id);
  } catch (error) {
    showToast(error.message);
  }
}

function openImport(kind) {
  state.importKind = kind;
  elements.importForm.reset();
  elements.importError.textContent = "";
  elements.importTitle.textContent = kind === "profile" ? "Importar perfil" : "Importar vaga";
  elements.importDescription.textContent =
    kind === "profile"
      ? "Selecione um perfil TOML local com curriculo e preferencias versionadas."
      : "Selecione uma vaga TOML. A importacao permanecera privada para este usuario.";
  elements.importDialog.showModal();
}

async function submitImport(event) {
  event.preventDefault();
  const file = elements.importFile.files[0];
  if (!file) return;
  elements.importError.textContent = "";
  try {
    const body = await file.arrayBuffer();
    const endpoint =
      state.importKind === "profile" ? "/api/v1/profile/import" : "/api/v1/opportunities/import";
    await api(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/toml",
        "X-Source-Name": file.name,
      },
      body,
    });
    elements.importDialog.close();
    showToast(state.importKind === "profile" ? "Perfil importado." : "Vaga importada.");
    await loadSession();
    await loadOpportunities();
  } catch (error) {
    elements.importError.textContent = error.message;
  }
}

function openApplication(detail) {
  state.applicationDetail = detail;
  elements.applicationForm.reset();
  elements.applicationError.textContent = "";
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  elements.appliedAt.value = now.toISOString().slice(0, 16);
  elements.applicationDialog.showModal();
}

async function submitApplication(event) {
  event.preventDefault();
  const detail = state.applicationDetail;
  if (!detail) return;
  try {
    await api(`/api/v1/opportunities/${detail.opportunity.opportunity_id}/applications/manual`, {
      method: "POST",
      body: JSON.stringify({
        source_posting_id: detail.opportunity.source_posting_id,
        applied_at: new Date(elements.appliedAt.value).toISOString(),
        note: elements.applicationNote.value.trim() || null,
      }),
    });
    elements.applicationDialog.close();
    showToast("Candidatura registrada.");
    await loadOpportunities();
    await selectOpportunity(detail.opportunity.opportunity_id);
  } catch (error) {
    elements.applicationError.textContent = error.message;
  }
}

async function connect(event) {
  event.preventDefault();
  if (state.authMode === "oidc") {
    window.location.assign("/auth/login");
    return;
  }
  state.token = elements.tokenInput.value;
  elements.tokenError.textContent = "";
  try {
    await loadSession();
    elements.tokenDialog.close();
    await loadOpportunities();
  } catch (error) {
    elements.tokenError.textContent = error.message;
  }
}

let searchTimer;
function queueReload() {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => loadOpportunities().catch((error) => showToast(error.message)), 250);
}

elements.tokenForm.addEventListener("submit", connect);
elements.importForm.addEventListener("submit", submitImport);
elements.applicationForm.addEventListener("submit", submitApplication);
elements.loadMore.addEventListener("click", () => loadOpportunities({append: true}));
document.querySelector("#refresh").addEventListener("click", () => loadOpportunities());
document.querySelector("#import-profile").addEventListener("click", () => openImport("profile"));
document.querySelector("#import-job").addEventListener("click", () => openImport("job"));
document.querySelector("#cancel-import").addEventListener("click", () => elements.importDialog.close());
document.querySelector("#cancel-application").addEventListener("click", () => elements.applicationDialog.close());
document.querySelector("#change-token").addEventListener("click", () => {
  if (state.authMode === "oidc") {
    api("/api/v1/auth/logout", {method: "POST"})
      .then(() => {
        elements.connectionState.textContent = "Desconectado";
        elements.tokenDialog.showModal();
      })
      .catch((error) => showToast(error.message));
    return;
  }
  elements.tokenInput.value = "";
  elements.tokenDialog.showModal();
});
document.querySelector("#search").addEventListener("input", queueReload);
document.querySelector("#decision-filter").addEventListener("change", queueReload);
document.querySelector("#availability-filter").addEventListener("change", queueReload);

async function initialize() {
  const response = await fetch("/api/v1/auth/config", {credentials: "same-origin"});
  if (!response.ok) throw new Error("Configuracao de autenticacao indisponivel");
  const config = await response.json();
  state.authMode = config.mode;
  if (state.authMode === "oidc") {
    elements.tokenField.hidden = true;
    elements.tokenInput.required = false;
    elements.authDialogTitle.textContent = "Entrar";
    elements.authDialogDescription.textContent = "Autentique-se para acessar suas oportunidades.";
    elements.authSubmit.textContent = "Entrar";
    document.querySelector("#change-token").textContent = "Sair";
    if (new URLSearchParams(window.location.search).has("auth_error")) {
      elements.tokenError.textContent = "Nao foi possivel concluir a autenticacao.";
      window.history.replaceState({}, "", "/");
    }
    try {
      await loadSession();
      await loadOpportunities();
    } catch (_) {
      elements.tokenDialog.showModal();
    }
    return;
  }
  elements.tokenDialog.showModal();
}

initialize().catch((error) => showToast(error.message));
