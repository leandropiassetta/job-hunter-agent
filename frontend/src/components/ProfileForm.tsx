import { type FormEvent, useEffect, useState } from "react";
import { ApiError, type ApiClient } from "../api";
import type { Notify } from "../App";
import { Field } from "./Field";
import {
  CONTRACT_TYPES,
  EVIDENCE_TYPES,
  PRIORITIES,
  SENIORITIES,
  blankToNull,
  label,
  splitList,
} from "../labels";
import type {
  ContractType,
  EvidenceType,
  PreferenceContent,
  PriorityLevel,
  ResumeContent,
  Seniority,
  Session,
} from "../types";

interface SkillDraft {
  key: string;
  skill: string;
  evidence_type: EvidenceType;
  professionally_validated: boolean;
  years: string;
}

interface ExperienceDraft {
  key: string;
  experience_id: string;
  employer: string;
  role: string;
  startYear: string;
  startMonth: string;
  endYear: string;
  endMonth: string;
  current: boolean;
  summary: string;
  skills: string;
  achievements: string[];
}

interface LanguageDraft {
  key: string;
  language: string;
  proficiency: string;
  validated: boolean;
}

interface TargetDraft {
  key: string;
  value: string;
  priority: PriorityLevel;
}

interface Draft {
  displayName: string;
  candidateName: string;
  countryCode: string;
  stateCode: string;
  city: string;
  summary: string;
  resumeText: string;
  skills: SkillDraft[];
  experiences: ExperienceDraft[];
  languages: LanguageDraft[];
  education: unknown[];
  remoteBrazil: boolean;
  hybrid: boolean;
  onsite: boolean;
  locationGroups: string;
  otherLocationsReview: boolean;
  jobLanguages: string;
  roles: TargetDraft[];
  technologies: TargetDraft[];
  seniorities: Seniority[];
  contracts: ContractType[];
  preserved: PreferenceContent | null;
}

const PROFICIENCIES = ["unknown", "basic", "intermediate", "advanced", "fluent", "native"];
const PROFICIENCY_LABELS: Record<string, string> = {
  unknown: "Desconhecido",
  basic: "Basico",
  intermediate: "Intermediario",
  advanced: "Avancado",
  fluent: "Fluente",
  native: "Nativo",
};

let sequence = 0;
const key = () => `row-${++sequence}`;

function emptyDraft(displayName: string): Draft {
  return {
    displayName,
    candidateName: "",
    countryCode: "BR",
    stateCode: "",
    city: "",
    summary: "",
    resumeText: "",
    skills: [],
    experiences: [],
    languages: [],
    education: [],
    remoteBrazil: true,
    hybrid: true,
    onsite: true,
    locationGroups: "",
    otherLocationsReview: true,
    jobLanguages: "pt-BR",
    roles: [],
    technologies: [],
    seniorities: [],
    contracts: [],
    preserved: null,
  };
}

function toDraft(displayName: string, resume: ResumeContent, prefs: PreferenceContent): Draft {
  return {
    displayName,
    candidateName: resume.candidate_name,
    countryCode: resume.location.country_code ?? "",
    stateCode: resume.location.state_code ?? "",
    city: resume.location.city ?? "",
    summary: resume.professional_summary ?? "",
    resumeText: resume.normalized_text ?? "",
    skills: resume.skills.map((skill) => ({
      key: key(),
      skill: skill.skill,
      evidence_type: skill.evidence_type,
      professionally_validated: skill.professionally_validated,
      years: skill.years_of_experience == null ? "" : String(skill.years_of_experience),
    })),
    experiences: resume.experiences.map((experience) => ({
      key: key(),
      experience_id: experience.experience_id,
      employer: experience.employer,
      role: experience.role,
      startYear: String(experience.started_at.year),
      startMonth: experience.started_at.month ? String(experience.started_at.month) : "",
      endYear: experience.ended_at ? String(experience.ended_at.year) : "",
      endMonth: experience.ended_at?.month ? String(experience.ended_at.month) : "",
      current: experience.current,
      summary: experience.summary ?? "",
      skills: experience.skills.join(", "),
      achievements: experience.achievements,
    })),
    languages: resume.languages.map((language) => ({ key: key(), ...language })),
    education: resume.education,
    remoteBrazil: prefs.remote_brazil,
    hybrid: prefs.hybrid_enabled,
    onsite: prefs.onsite_enabled,
    locationGroups: prefs.accepted_location_group_ids.join(", "),
    otherLocationsReview: prefs.other_locations_require_review,
    jobLanguages: prefs.preferred_job_languages.join(", "),
    roles: prefs.role_targets.map((target) => ({
      key: key(),
      value: target.role,
      priority: target.priority,
    })),
    technologies: prefs.technology_targets.map((target) => ({
      key: key(),
      value: target.technology,
      priority: target.priority,
    })),
    seniorities: prefs.accepted_seniorities,
    contracts: prefs.accepted_contract_types,
    preserved: prefs,
  };
}

function yearMonth(year: string, month: string) {
  return { year: Number(year), month: month ? Number(month) : null };
}

function toPayload(draft: Draft): { resume: ResumeContent; preferences: PreferenceContent } {
  const resume: ResumeContent = {
    candidate_name: draft.candidateName.trim(),
    location: {
      country_code: blankToNull(draft.countryCode),
      state_code: blankToNull(draft.stateCode),
      city: blankToNull(draft.city),
    },
    professional_summary: blankToNull(draft.summary),
    normalized_text: blankToNull(draft.resumeText),
    skills: draft.skills
      .filter((skill) => skill.skill.trim())
      .map((skill) => ({
        skill: skill.skill.trim(),
        evidence_type: skill.evidence_type,
        professionally_validated: skill.professionally_validated,
        years_of_experience: skill.years.trim() ? Number(skill.years) : null,
      })),
    experiences: draft.experiences
      .filter((experience) => experience.employer.trim() || experience.role.trim())
      .map((experience) => ({
        experience_id: experience.experience_id,
        employer: experience.employer.trim(),
        role: experience.role.trim(),
        started_at: yearMonth(experience.startYear, experience.startMonth),
        ended_at:
          experience.current || !experience.endYear
            ? null
            : yearMonth(experience.endYear, experience.endMonth),
        current: experience.current,
        summary: blankToNull(experience.summary),
        achievements: experience.achievements,
        skills: splitList(experience.skills),
      })),
    languages: draft.languages
      .filter((language) => language.language.trim())
      .map(({ language, proficiency, validated }) => ({
        language: language.trim(),
        proficiency,
        validated,
      })),
    education: draft.education,
  };
  const preferences: PreferenceContent = {
    ...(draft.preserved ?? {}),
    remote_brazil: draft.remoteBrazil,
    hybrid_enabled: draft.hybrid,
    onsite_enabled: draft.onsite,
    accepted_location_group_ids: splitList(draft.locationGroups),
    other_locations_require_review: draft.otherLocationsReview,
    preferred_job_languages: splitList(draft.jobLanguages),
    other_job_languages_auto_exclude: draft.preserved?.other_job_languages_auto_exclude ?? false,
    role_targets: draft.roles
      .filter((target) => target.value.trim())
      .map((target) => ({ role: target.value.trim(), priority: target.priority })),
    technology_targets: draft.technologies
      .filter((target) => target.value.trim())
      .map((target) => ({ technology: target.value.trim(), priority: target.priority })),
    accepted_seniorities: draft.seniorities,
    accepted_contract_types: draft.contracts,
  };
  return { resume, preferences };
}

interface Props {
  client: ApiClient;
  session: Session | null;
  notify: Notify;
  onError: (error: unknown) => void;
  onSaved: () => void;
}

export function ProfileForm({ client, session, notify, onError, onSaved }: Props) {
  const [draft, setDraft] = useState<Draft | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [exists, setExists] = useState(false);

  useEffect(() => {
    let active = true;
    client
      .profile()
      .then((profile) => {
        if (!active) return;
        setExists(true);
        setDraft(toDraft(profile.display_name, profile.resume, profile.preferences));
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && error.status === 404) {
          setDraft(emptyDraft(session?.display_name ?? ""));
        } else {
          setLoadError(error instanceof Error ? error.message : "Falha ao carregar o perfil.");
          onError(error);
        }
      });
    return () => {
      active = false;
    };
  }, [client, session?.display_name, onError]);

  if (loadError) {
    return (
      <section className="panel" role="alert">
        <h1>Perfil</h1>
        <p>{loadError}</p>
      </section>
    );
  }
  if (!draft) {
    return (
      <section className="panel" aria-busy="true">
        <p className="muted">Carregando perfil...</p>
      </section>
    );
  }

  const update = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch });
  const nameLocked = exists || session !== null;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    if (!draft.candidateName.trim()) {
      setFormError("Informe o nome no curriculo.");
      return;
    }
    const incomplete = draft.experiences.find(
      (experience) =>
        (experience.employer.trim() || experience.role.trim()) &&
        (!experience.employer.trim() || !experience.role.trim() || !experience.startYear),
    );
    if (incomplete) {
      setFormError("Cada experiencia precisa de empresa, cargo e ano de inicio.");
      return;
    }
    setSaving(true);
    try {
      const result = await client.saveProfile({
        display_name: nameLocked ? null : blankToNull(draft.displayName),
        ...toPayload(draft),
      });
      setExists(true);
      notify(
        result.resume_created || result.preference_created
          ? `Perfil salvo: curriculo v${result.resume_version}, preferencias v${result.preference_version}.`
          : "Nenhuma mudanca: o perfil ativo ja tem este conteudo.",
      );
      onSaved();
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Falha ao salvar.");
      onError(error);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="profile-form" onSubmit={(event) => void submit(event)} noValidate>
      <div className="section-heading">
        <div>
          <h1>Perfil e preferencias</h1>
          <p>
            Cada gravacao com mudancas cria uma nova versao auditavel. Informe somente fatos reais:
            o tipo de evidencia separa experiencia profissional de estudo ou projeto.
          </p>
        </div>
      </div>

      <fieldset className="panel">
        <legend>Identificacao</legend>
        <div className="grid-2">
          <label className="field">
<span>Nome de exibicao</span>
            <input
              value={draft.displayName}
              readOnly={nameLocked}
              aria-describedby="display-name-help"
              onChange={(event) => update({ displayName: event.target.value })}
            />
            <small id="display-name-help">
              {nameLocked
                ? "Definido pela sua conta; nao muda por este formulario."
                : "Usado somente na criacao do perfil."}
            </small>
          </label>
          <label className="field">
            <span>Nome no curriculo *</span>
            <input
              required
              value={draft.candidateName}
              onChange={(event) => update({ candidateName: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Pais (codigo ISO)</span>
            <input
              maxLength={2}
              value={draft.countryCode}
              onChange={(event) => update({ countryCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Estado (sigla)</span>
            <input
              maxLength={3}
              value={draft.stateCode}
              onChange={(event) => update({ stateCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Cidade</span>
            <input value={draft.city} onChange={(event) => update({ city: event.target.value })} />
          </label>
        </div>
      </fieldset>

      <fieldset className="panel">
        <legend>Curriculo</legend>
        <label className="field">
          <span>Resumo profissional</span>
          <textarea
            rows={3}
            value={draft.summary}
            onChange={(event) => update({ summary: event.target.value })}
          />
        </label>
        <label className="field">
          <span>Texto do curriculo (colado)</span>
          <textarea
            rows={8}
            value={draft.resumeText}
            onChange={(event) => update({ resumeText: event.target.value })}
            aria-describedby="resume-text-help"
          />
          <small id="resume-text-help">
            O texto e guardado como referencia. As competencias abaixo, confirmadas por voce, sao as
            evidencias usadas na avaliacao.
          </small>
        </label>
      </fieldset>

      <fieldset className="panel">
        <legend>Competencias confirmadas</legend>
        {draft.skills.length === 0 && <p className="muted">Nenhuma competencia informada.</p>}
        {draft.skills.map((skill, index) => {
          const set = (patch: Partial<SkillDraft>) =>
            update({
              skills: draft.skills.map((item) => (item.key === skill.key ? { ...item, ...patch } : item)),
            });
          return (
            <div className="row-editor" key={skill.key}>
              <label className="field">
                <span>Competencia {index + 1}</span>
                <input value={skill.skill} onChange={(event) => set({ skill: event.target.value })} />
              </label>
              <Field label="Tipo de evidencia">
                <select
                  value={skill.evidence_type}
                  onChange={(event) => set({ evidence_type: event.target.value as EvidenceType })}
                >
                  {EVIDENCE_TYPES.map((value) => (
                    <option key={value} value={value}>
                      {label(value)}
                    </option>
                  ))}
                </select>
              </Field>
              <label className="field field-small">
<span>Anos (opcional)</span>
                <input
                  type="number"
                  min={0}
                  step={0.5}
                  value={skill.years}
                  onChange={(event) => set({ years: event.target.value })}
                />
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={skill.professionally_validated}
                  onChange={(event) => set({ professionally_validated: event.target.checked })}
                />
                <span>Validada profissionalmente</span>
              </label>
              <button
                type="button"
                className="button button-quiet"
                aria-label={`Remover competencia ${index + 1}`}
                onClick={() => update({ skills: draft.skills.filter((item) => item.key !== skill.key) })}
              >
                Remover
              </button>
            </div>
          );
        })}
        <button
          type="button"
          className="button button-secondary"
          onClick={() =>
            update({
              skills: [
                ...draft.skills,
                {
                  key: key(),
                  skill: "",
                  evidence_type: "professional",
                  professionally_validated: false,
                  years: "",
                },
              ],
            })
          }
        >
          Adicionar competencia
        </button>
      </fieldset>

      <fieldset className="panel">
        <legend>Experiencias profissionais</legend>
        {draft.experiences.length === 0 && <p className="muted">Nenhuma experiencia informada.</p>}
        {draft.experiences.map((experience, index) => {
          const set = (patch: Partial<ExperienceDraft>) =>
            update({
              experiences: draft.experiences.map((item) =>
                item.key === experience.key ? { ...item, ...patch } : item,
              ),
            });
          return (
            <div className="experience-editor" key={experience.key}>
              <div className="grid-2">
                <label className="field">
                  <span>Empresa</span>
                  <input
                    value={experience.employer}
                    onChange={(event) => set({ employer: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Cargo</span>
                  <input value={experience.role} onChange={(event) => set({ role: event.target.value })} />
                </label>
              </div>
              <div className="grid-4">
                <label className="field">
                  <span>Ano de inicio</span>
                  <input
                    type="number"
                    min={1900}
                    max={2200}
                    value={experience.startYear}
                    onChange={(event) => set({ startYear: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Mes de inicio</span>
                  <input
                    type="number"
                    min={1}
                    max={12}
                    value={experience.startMonth}
                    onChange={(event) => set({ startMonth: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Ano de fim</span>
                  <input
                    type="number"
                    min={1900}
                    max={2200}
                    disabled={experience.current}
                    value={experience.endYear}
                    onChange={(event) => set({ endYear: event.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Mes de fim</span>
                  <input
                    type="number"
                    min={1}
                    max={12}
                    disabled={experience.current}
                    value={experience.endMonth}
                    onChange={(event) => set({ endMonth: event.target.value })}
                  />
                </label>
              </div>
              <label className="check">
                <input
                  type="checkbox"
                  checked={experience.current}
                  onChange={(event) => set({ current: event.target.checked })}
                />
                <span>Experiencia atual</span>
              </label>
              <label className="field">
                <span>Tecnologias usadas (separadas por virgula)</span>
                <input value={experience.skills} onChange={(event) => set({ skills: event.target.value })} />
              </label>
              <label className="field">
                <span>Resumo</span>
                <textarea
                  rows={2}
                  value={experience.summary}
                  onChange={(event) => set({ summary: event.target.value })}
                />
              </label>
              <button
                type="button"
                className="button button-quiet"
                aria-label={`Remover experiencia ${index + 1}`}
                onClick={() =>
                  update({
                    experiences: draft.experiences.filter((item) => item.key !== experience.key),
                  })
                }
              >
                Remover experiencia
              </button>
            </div>
          );
        })}
        <button
          type="button"
          className="button button-secondary"
          onClick={() =>
            update({
              experiences: [
                ...draft.experiences,
                {
                  key: key(),
                  experience_id: `experience-${crypto.randomUUID()}`,
                  employer: "",
                  role: "",
                  startYear: "",
                  startMonth: "",
                  endYear: "",
                  endMonth: "",
                  current: false,
                  summary: "",
                  skills: "",
                  achievements: [],
                },
              ],
            })
          }
        >
          Adicionar experiencia
        </button>
      </fieldset>

      <fieldset className="panel">
        <legend>Idiomas</legend>
        {draft.languages.map((language, index) => {
          const set = (patch: Partial<LanguageDraft>) =>
            update({
              languages: draft.languages.map((item) =>
                item.key === language.key ? { ...item, ...patch } : item,
              ),
            });
          return (
            <div className="row-editor" key={language.key}>
              <label className="field">
                <span>Idioma {index + 1}</span>
                <input
                  value={language.language}
                  onChange={(event) => set({ language: event.target.value })}
                />
              </label>
              <Field label="Nivel">
                <select
                  value={language.proficiency}
                  onChange={(event) => set({ proficiency: event.target.value })}
                >
                  {(PROFICIENCIES.includes(language.proficiency)
                    ? PROFICIENCIES
                    : [language.proficiency, ...PROFICIENCIES]
                  ).map((value) => (
                    <option key={value} value={value}>
                      {PROFICIENCY_LABELS[value] ?? value}
                    </option>
                  ))}
                </select>
              </Field>
              <label className="check">
                <input
                  type="checkbox"
                  checked={language.validated}
                  onChange={(event) => set({ validated: event.target.checked })}
                />
                <span>Nivel comprovado</span>
              </label>
              <button
                type="button"
                className="button button-quiet"
                aria-label={`Remover idioma ${index + 1}`}
                onClick={() =>
                  update({ languages: draft.languages.filter((item) => item.key !== language.key) })
                }
              >
                Remover
              </button>
            </div>
          );
        })}
        <button
          type="button"
          className="button button-secondary"
          onClick={() =>
            update({
              languages: [
                ...draft.languages,
                { key: key(), language: "", proficiency: "unknown", validated: false },
              ],
            })
          }
        >
          Adicionar idioma
        </button>
      </fieldset>

      <fieldset className="panel">
        <legend>Preferencias de vaga</legend>
        <p className="muted">
          Preferencias ajustam a prioridade; nenhuma delas elimina uma vaga automaticamente.
        </p>
        <div className="check-group" role="group" aria-label="Modalidades">
          <label className="check">
            <input
              type="checkbox"
              checked={draft.remoteBrazil}
              onChange={(event) => update({ remoteBrazil: event.target.checked })}
            />
            <span>Remoto no Brasil</span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={draft.hybrid}
              onChange={(event) => update({ hybrid: event.target.checked })}
            />
            <span>Hibrido</span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={draft.onsite}
              onChange={(event) => update({ onsite: event.target.checked })}
            />
            <span>Presencial</span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={draft.otherLocationsReview}
              onChange={(event) => update({ otherLocationsReview: event.target.checked })}
            />
            <span>Outras localidades pedem revisao</span>
          </label>
        </div>
        <div className="grid-2">
          <label className="field">
<span>Grupos de localidade aceitos (ids das regras, separados por virgula)</span>
            <input
              value={draft.locationGroups}
              onChange={(event) => update({ locationGroups: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Idiomas de vaga preferidos (ex.: pt-BR, en)</span>
            <input
              value={draft.jobLanguages}
              onChange={(event) => update({ jobLanguages: event.target.value })}
            />
          </label>
        </div>
        <CheckList
          legend="Senioridades aceitas"
          options={SENIORITIES.filter((value) => value !== "unknown")}
          selected={draft.seniorities}
          onChange={(values) => update({ seniorities: values as Seniority[] })}
        />
        <CheckList
          legend="Contratos aceitos"
          options={CONTRACT_TYPES.filter((value) => value !== "unknown")}
          selected={draft.contracts}
          onChange={(values) => update({ contracts: values as ContractType[] })}
        />
        <TargetList
          legend="Cargos alvo"
          itemLabel="Cargo"
          items={draft.roles}
          onChange={(roles) => update({ roles })}
        />
        <TargetList
          legend="Tecnologias alvo"
          itemLabel="Tecnologia"
          items={draft.technologies}
          onChange={(technologies) => update({ technologies })}
        />
      </fieldset>

      {formError && (
        <p className="form-error" role="alert">
          {formError}
        </p>
      )}
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={saving}>
          {saving ? "Salvando..." : "Salvar perfil"}
        </button>
      </div>
    </form>
  );
}

function CheckList({
  legend,
  options,
  selected,
  onChange,
}: {
  legend: string;
  options: readonly string[];
  selected: readonly string[];
  onChange: (values: string[]) => void;
}) {
  return (
    <fieldset className="nested">
      <legend>{legend}</legend>
      <div className="check-group">
        {options.map((value) => (
          <label className="check" key={value}>
            <input
              type="checkbox"
              checked={selected.includes(value)}
              onChange={(event) =>
                onChange(
                  event.target.checked
                    ? [...selected, value]
                    : selected.filter((item) => item !== value),
                )
              }
            />
            <span>{label(value)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function TargetList({
  legend,
  itemLabel,
  items,
  onChange,
}: {
  legend: string;
  itemLabel: string;
  items: TargetDraft[];
  onChange: (items: TargetDraft[]) => void;
}) {
  return (
    <fieldset className="nested">
      <legend>{legend}</legend>
      {items.map((item, index) => {
        const set = (patch: Partial<TargetDraft>) =>
          onChange(items.map((entry) => (entry.key === item.key ? { ...entry, ...patch } : entry)));
        return (
          <div className="row-editor" key={item.key}>
            <label className="field">
              <span>
                {itemLabel} {index + 1}
              </span>
              <input value={item.value} onChange={(event) => set({ value: event.target.value })} />
            </label>
            <Field label="Prioridade">
              <select
                value={item.priority}
                onChange={(event) => set({ priority: event.target.value as PriorityLevel })}
              >
                {PRIORITIES.map((value) => (
                  <option key={value} value={value}>
                    {label(value)}
                  </option>
                ))}
              </select>
            </Field>
            <button
              type="button"
              className="button button-quiet"
              aria-label={`Remover ${itemLabel.toLowerCase()} ${index + 1}`}
              onClick={() => onChange(items.filter((entry) => entry.key !== item.key))}
            >
              Remover
            </button>
          </div>
        );
      })}
      <button
        type="button"
        className="button button-secondary"
        onClick={() => onChange([...items, { key: key(), value: "", priority: "medium" }])}
      >
        Adicionar {itemLabel.toLowerCase()}
      </button>
    </fieldset>
  );
}
