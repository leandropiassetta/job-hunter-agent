import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { ApiError, type ApiClient } from "../api";
import type { Notify } from "../App";
import { Field } from "./Field";
import { FieldError } from "./FieldError";
import { errorProps, profileFieldErrors } from "../formErrors";
import { ResumeUpload } from "./ResumeUpload";
import { CONTRACT_TYPES, EVIDENCE_TYPES, PRIORITIES, SENIORITIES, blankToNull, label } from "../labels";
import {
  type Draft,
  type ExperienceDraft,
  type LanguageDraft,
  type SkillDraft,
  type TargetDraft,
  PROFICIENCIES,
  PROFICIENCY_LABELS,
  emptyDraft,
  key,
  toDraft,
  toPayload,
} from "../profileDraft";
import type { ContractType, EvidenceType, PriorityLevel, Seniority, Session } from "../types";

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
  const [attempted, setAttempted] = useState(false);
  const [focusRequest, setFocusRequest] = useState(0);
  const formRef = useRef<HTMLFormElement>(null);
  const prefix = useId();

  useEffect(() => {
    if (focusRequest) formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [focusRequest]);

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
          setLoadError(error instanceof Error ? error.message : "Não foi possível carregar o perfil.");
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
        <p className="muted">Carregando perfil…</p>
      </section>
    );
  }

  const update = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch });
  const nameLocked = exists || session !== null;
  // Messages follow the current values once a save was attempted.
  const fieldErrors = attempted ? profileFieldErrors(draft) : {};
  const invalid = Object.keys(fieldErrors).length;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    if (Object.keys(profileFieldErrors(draft)).length) {
      setAttempted(true);
      setFocusRequest((value) => value + 1);
      return;
    }
    setSaving(true);
    try {
      const result = await client.saveProfile({
        display_name: nameLocked ? null : blankToNull(draft.displayName),
        ...toPayload(draft),
      });
      setExists(true);
      setAttempted(false);
      notify(
        result.resume_created || result.preference_created
          ? "Perfil salvo. As vagas serão avaliadas com o novo perfil no próximo ciclo do feed."
          : "Nada mudou: o perfil salvo já tem este conteúdo.",
      );
      onSaved();
    } catch (error) {
      setFormError(error instanceof Error ? error.message : "Não foi possível salvar.");
      onError(error);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form ref={formRef} className="profile-form" onSubmit={(event) => void submit(event)} noValidate>
      <div className="section-heading">
        <div>
          <h1>Perfil e preferências</h1>
          <p>
            Informe somente fatos reais. O tipo de evidência separa experiência profissional de
            estudo ou projeto. Cada gravação com mudanças guarda uma nova versão do perfil.
          </p>
        </div>
      </div>

      <fieldset className="panel">
        <legend>Identificação</legend>
        <div className="grid-2">
          <label className="field">
            <span>Nome de exibição</span>
            <input
              value={draft.displayName}
              readOnly={nameLocked}
              aria-describedby="display-name-help"
              onChange={(event) => update({ displayName: event.target.value })}
            />
            <small id="display-name-help">
              {nameLocked
                ? "Definido pela sua conta; não muda por este formulário."
                : "Usado somente na criação do perfil."}
            </small>
          </label>
          <Field
            label={
              <>
                Nome no currículo <span className="required">obrigatório</span>
              </>
            }
            after={<FieldError errors={fieldErrors} field="candidateName" prefix={prefix} />}
          >
            <input
              required
              value={draft.candidateName}
              {...errorProps(fieldErrors, "candidateName", prefix)}
              onChange={(event) => update({ candidateName: event.target.value })}
            />
          </Field>
          <label className="field">
            <span>
              País <span className="optional">opcional, sigla de 2 letras: BR</span>
            </span>
            <input
              maxLength={2}
              value={draft.countryCode}
              onChange={(event) => update({ countryCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Estado <span className="optional">opcional, sigla: SC</span>
            </span>
            <input
              maxLength={3}
              value={draft.stateCode}
              onChange={(event) => update({ stateCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Cidade <span className="optional">opcional</span>
            </span>
            <input value={draft.city} onChange={(event) => update({ city: event.target.value })} />
          </label>
          <label className="field">
            <span>
              Região <span className="optional">opcional</span>
            </span>
            <input value={draft.region} onChange={(event) => update({ region: event.target.value })} />
          </label>
        </div>
      </fieldset>

      <fieldset className="panel">
        <legend>Currículo</legend>
        <label className="field">
          <span>
            Resumo profissional <span className="optional">opcional</span>
          </span>
          <textarea
            rows={3}
            value={draft.summary}
            onChange={(event) => update({ summary: event.target.value })}
          />
        </label>
        <ResumeUpload
          client={client}
          currentText={draft.resumeText}
          onUse={(text) => update({ resumeText: text })}
          onError={onError}
        />
        <label className="field">
          <span>
            Texto do currículo <span className="optional">colado ou extraído</span>
          </span>
          <textarea
            rows={8}
            value={draft.resumeText}
            onChange={(event) => update({ resumeText: event.target.value })}
            aria-describedby="resume-text-help"
          />
          <small id="resume-text-help">
            O texto é guardado como referência. As competências abaixo, confirmadas por você, são
            as evidências usadas na avaliação.
          </small>
        </label>
      </fieldset>

      <fieldset className="panel">
        <legend>Competências confirmadas</legend>
        {draft.skills.length === 0 && <p className="muted">Nenhuma competência informada.</p>}
        {draft.skills.map((skill, index) => {
          const set = (patch: Partial<SkillDraft>) =>
            update({
              skills: draft.skills.map((item) => (item.key === skill.key ? { ...item, ...patch } : item)),
            });
          return (
            <div className="row-editor" key={skill.key}>
              <label className="field">
                <span>Competência {index + 1}</span>
                <input value={skill.skill} onChange={(event) => set({ skill: event.target.value })} />
              </label>
              <Field label="Tipo de evidência">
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
                aria-label={`Remover competência ${index + 1}`}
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
          Adicionar competência
        </button>
      </fieldset>

      <fieldset className="panel">
        <legend>Experiências profissionais</legend>
        {draft.experiences.length === 0 && <p className="muted">Nenhuma experiência informada.</p>}
        {draft.experiences.map((experience, index) => {
          const set = (patch: Partial<ExperienceDraft>) =>
            update({
              experiences: draft.experiences.map((item) =>
                item.key === experience.key ? { ...item, ...patch } : item,
              ),
            });
          const field = (name: string) => `${experience.key}:${name}`;
          const errorAfter = (name: string) => (
            <FieldError errors={fieldErrors} field={field(name)} prefix={prefix} />
          );
          return (
            <div className="experience-editor" key={experience.key}>
              <div className="grid-2">
                <Field label="Empresa" after={errorAfter("employer")}>
                  <input
                    value={experience.employer}
                    {...errorProps(fieldErrors, field("employer"), prefix)}
                    onChange={(event) => set({ employer: event.target.value })}
                  />
                </Field>
                <Field label="Cargo" after={errorAfter("role")}>
                  <input
                    value={experience.role}
                    {...errorProps(fieldErrors, field("role"), prefix)}
                    onChange={(event) => set({ role: event.target.value })}
                  />
                </Field>
              </div>
              <div className="grid-4">
                <Field label="Ano de início" after={errorAfter("startYear")}>
                  <input
                    type="number"
                    min={1900}
                    max={2200}
                    value={experience.startYear}
                    {...errorProps(fieldErrors, field("startYear"), prefix)}
                    onChange={(event) => set({ startYear: event.target.value })}
                  />
                </Field>
                <label className="field">
                  <span>Mês de início</span>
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
                  <span>Mês de fim</span>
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
                <span>Experiência atual</span>
              </label>
              <label className="field">
                <span>
                  Tecnologias usadas <span className="optional">separadas por vírgula</span>
                </span>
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
                aria-label={`Remover experiência ${index + 1}`}
                onClick={() =>
                  update({
                    experiences: draft.experiences.filter((item) => item.key !== experience.key),
                  })
                }
              >
                Remover experiência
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
          Adicionar experiência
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
              <Field label="Nível">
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
                <span>Nível comprovado</span>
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
        <legend>Preferências de vaga</legend>
        <p className="muted">
          As preferências ajustam a prioridade; nenhuma delas elimina uma vaga automaticamente.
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
            <span>Híbrido</span>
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
            <span>Outras localidades pedem revisão</span>
          </label>
        </div>
        <div className="grid-2">
          <label className="field">
            <span>
              Grupos de localidade aceitos <span className="optional">identificadores, separados por vírgula</span>
            </span>
            <input
              value={draft.locationGroups}
              onChange={(event) => update({ locationGroups: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Idiomas aceitos nas vagas <span className="optional">ex.: pt-BR, en</span>
            </span>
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
          legend="Contratações aceitas"
          options={CONTRACT_TYPES.filter((value) => value !== "unknown")}
          selected={draft.contracts}
          onChange={(values) => update({ contracts: values as ContractType[] })}
        />
        <TargetList
          legend="Cargos de interesse"
          itemLabel="Cargo"
          items={draft.roles}
          onChange={(roles) => update({ roles })}
        />
        <TargetList
          legend="Tecnologias de interesse"
          itemLabel="Tecnologia"
          items={draft.technologies}
          onChange={(technologies) => update({ technologies })}
        />
      </fieldset>

      {invalid > 0 && (
        <p className="form-error" role="alert">
          {invalid === 1 ? "Revise o campo indicado." : `Revise os ${invalid} campos indicados.`}
        </p>
      )}
      {formError && (
        <p className="form-error" role="alert">
          {formError}
        </p>
      )}
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={saving}>
          {saving ? "Salvando…" : "Salvar perfil"}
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
