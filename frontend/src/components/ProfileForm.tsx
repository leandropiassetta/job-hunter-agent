import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { ApiError, type ApiClient } from "../api";
import type { Notify } from "../App";
import { Field } from "./Field";
import { FieldError } from "./FieldError";
import { ChipInput } from "./ChipInput";
import { LocationFields } from "./LocationFields";
import { LocationGroupsField } from "./LocationGroupsField";
import { ResumeUpload } from "./ResumeUpload";
import { type FieldErrors, errorProps, profileFieldErrors } from "../formErrors";
import { CONTRACT_TYPES, SENIORITIES, blankToNull, label } from "../labels";
import {
  jobLanguageOptions,
  monthOptions,
  spokenLanguageOptions,
  targetPriorityOptions,
} from "../options";
import {
  type Draft,
  type ExperienceDraft,
  type LanguageDraft,
  type SkillDraft,
  type TargetDraft,
  PROFICIENCIES,
  PROFICIENCY_LABELS,
  confirmProfessional,
  emptyDraft,
  isDirty,
  key,
  newSkill,
  setEvidenceType,
  toDraft,
  toPayload,
} from "../profileDraft";
import type {
  ContractType,
  EvidenceType,
  LocationGroupCatalog,
  PriorityLevel,
  Seniority,
  Session,
} from "../types";

interface Props {
  client: ApiClient;
  session: Session | null;
  notify: Notify;
  onError: (error: unknown) => void;
  onSaved: () => void;
  /** Reports whether the in-memory draft differs from the saved profile. */
  onDirtyChange: (dirty: boolean) => void;
}

const STEPS = [
  "Currículo e identificação",
  "Experiência, competências e idiomas",
  "Objetivos e preferências",
] as const;

// "Onde você usou?" (correction 1): no answer is assumed.
const EVIDENCE_CHOICES: Array<[EvidenceType, string]> = [
  ["professional", "Trabalho"],
  ["project", "Projeto pessoal"],
  ["study", "Estudo"],
  ["education", "Formação"],
];

const MONTHS = monthOptions();

/** Step that holds a field with a validation error. */
function stepOf(field: string): number {
  return field === "candidateName" ? 0 : 1;
}

export function ProfileForm({ client, session, notify, onError, onSaved, onDirtyChange }: Props) {
  const [draft, setDraft] = useState<Draft | null>(null);
  const [baseline, setBaseline] = useState<Draft | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [exists, setExists] = useState(false);
  const [step, setStep] = useState(0);
  const [attempted, setAttempted] = useState(false);
  const [focusRequest, setFocusRequest] = useState(0);
  const formRef = useRef<HTMLFormElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);
  const prefix = useId();
  const [groups, setGroups] = useState<LocationGroupCatalog | null>(null);
  const [groupsFailed, setGroupsFailed] = useState(false);

  // Location groups of the policy, by name (22C); a failure keeps the choices.
  useEffect(() => {
    let active = true;
    client
      .locationGroups()
      .then((loaded) => active && setGroups(loaded))
      .catch(() => active && setGroupsFailed(true));
    return () => {
      active = false;
    };
  }, [client]);

  useEffect(() => {
    let active = true;
    client
      .profile()
      .then((profile) => {
        if (!active) return;
        const loaded = toDraft(profile.display_name, profile.resume, profile.preferences);
        setExists(true);
        setDraft(loaded);
        setBaseline(loaded);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && error.status === 404) {
          const empty = emptyDraft(session?.display_name ?? "");
          setDraft(empty);
          setBaseline(empty);
        } else {
          setLoadError(error instanceof Error ? error.message : "Não foi possível carregar o perfil.");
          onError(error);
        }
      });
    return () => {
      active = false;
    };
  }, [client, session?.display_name, onError]);

  const dirty = draft !== null && baseline !== null && isDirty(draft, baseline);

  useEffect(() => {
    onDirtyChange(dirty);
  }, [dirty, onDirtyChange]);
  useEffect(() => () => onDirtyChange(false), [onDirtyChange]);

  // Leaving the page with unsaved changes asks the browser to confirm.
  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  useEffect(() => {
    if (focusRequest) formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [focusRequest]);

  useEffect(() => {
    if (moved.current) headingRef.current?.focus();
  }, [step]);

  if (loadError) {
    return (
      <section className="panel" role="alert">
        <h1>Perfil</h1>
        <p>{loadError}</p>
      </section>
    );
  }
  if (!draft || !baseline) {
    return (
      <section className="panel" aria-busy="true">
        <p className="muted">Carregando perfil…</p>
      </section>
    );
  }

  const update = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch });
  const nameLocked = exists || session !== null;
  const fieldErrors = attempted ? profileFieldErrors(draft) : {};
  const invalid = Object.keys(fieldErrors).length;
  const goTo = (next: number) => {
    moved.current = true;
    setStep(next);
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setFormError(null);
    const errors = profileFieldErrors(draft);
    const first = Object.keys(errors)[0];
    if (first) {
      setAttempted(true);
      setStep(stepOf(first));
      setFocusRequest((value) => value + 1);
      return;
    }
    setSaving(true);
    try {
      const result = await client.saveProfile({
        display_name: nameLocked ? null : blankToNull(draft.displayName),
        ...toPayload(draft, baseline),
      });
      setAttempted(false);
      notify(
        result.resume_created || result.preference_created
          ? "Perfil salvo. As vagas serão avaliadas com o novo perfil no próximo ciclo do feed."
          : "Nada mudou: o perfil salvo já tem este conteúdo.",
      );
      // The saved version becomes the new reference, exactly as the server keeps it.
      const profile = await client.profile();
      const saved = toDraft(profile.display_name, profile.resume, profile.preferences);
      setExists(true);
      setDraft(saved);
      setBaseline(saved);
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
            Informe somente fatos reais. Cada gravação com mudanças guarda uma nova versão do perfil;
            as vagas são avaliadas com ela no próximo ciclo.
          </p>
        </div>
        <p className={`draft-state ${dirty ? "draft-dirty" : ""}`} role="status">
          {dirty ? "Alterações não salvas" : "Sem alterações"}
        </p>
      </div>

      <nav aria-label="Etapas do perfil">
        <ol className="stepper">
          {STEPS.map((title, index) => (
            <li key={title}>
              <button
                type="button"
                className="step-button"
                aria-current={index === step ? "step" : undefined}
                onClick={() => goTo(index)}
              >
                <span className="step-number" aria-hidden="true">
                  {index + 1}
                </span>
                <span>
                  <span className="visually-hidden">Etapa {index + 1} de 3: </span>
                  {title}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </nav>

      <h2 ref={headingRef} tabIndex={-1} className="step-title">
        Etapa {step + 1} de 3 · {STEPS[step]}
      </h2>

      {step === 0 && (
        <StepResume
          draft={draft}
          update={update}
          client={client}
          onError={onError}
          nameLocked={nameLocked}
          errors={fieldErrors}
          prefix={prefix}
        />
      )}
      {step === 1 && <StepExperience draft={draft} update={update} errors={fieldErrors} prefix={prefix} />}
      {step === 2 && <StepGoals draft={draft} update={update} groups={groups} groupsFailed={groupsFailed} />}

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
      <div className="form-actions step-actions">
        {step > 0 && (
          <button type="button" className="button button-secondary" onClick={() => goTo(step - 1)}>
            Voltar
          </button>
        )}
        {step < STEPS.length - 1 && (
          <button type="button" className="button button-secondary" onClick={() => goTo(step + 1)}>
            Avançar
          </button>
        )}
        <button type="submit" className="button button-primary" disabled={saving}>
          {saving ? "Salvando…" : "Salvar perfil"}
        </button>
      </div>
      <p className="muted draft-note">
        As alterações ficam somente nesta página até você salvar; nada é guardado no navegador.
      </p>
    </form>
  );
}

interface StepProps {
  draft: Draft;
  update: (patch: Partial<Draft>) => void;
}

function StepResume({
  draft,
  update,
  client,
  onError,
  nameLocked,
  errors,
  prefix,
}: StepProps & {
  client: ApiClient;
  onError: (error: unknown) => void;
  nameLocked: boolean;
  errors: FieldErrors;
  prefix: string;
}) {
  return (
    <>
      <fieldset className="panel">
        <legend>Currículo</legend>
        <ResumeUpload
          client={client}
          currentText={draft.resumeText}
          onUse={(text) => update({ resumeText: text })}
          onError={onError}
        />
        <label className="field">
          <span>
            Texto do currículo <span className="optional">opcional, colado ou extraído</span>
          </span>
          <textarea
            rows={8}
            value={draft.resumeText}
            onChange={(event) => update({ resumeText: event.target.value })}
            aria-describedby="resume-text-help"
          />
          <small id="resume-text-help">
            O texto é guardado como referência. As competências da etapa 2, confirmadas por você,
            são as evidências usadas na avaliação.
          </small>
        </label>
        <label className="field">
          <span>
            Resumo profissional <span className="optional">opcional</span>
          </span>
          <textarea rows={3} value={draft.summary} onChange={(event) => update({ summary: event.target.value })} />
        </label>
      </fieldset>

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
            after={<FieldError errors={errors} field="candidateName" prefix={prefix} />}
          >
            <input
              required
              value={draft.candidateName}
              {...errorProps(errors, "candidateName", prefix)}
              onChange={(event) => update({ candidateName: event.target.value })}
            />
          </Field>
          <LocationFields
            countryCode={draft.countryCode}
            stateCode={draft.stateCode}
            city={draft.city}
            onChange={(patch) => update(patch)}
          />
          <label className="field">
            <span>
              Região <span className="optional">opcional</span>
            </span>
            <input value={draft.region} onChange={(event) => update({ region: event.target.value })} />
          </label>
        </div>
      </fieldset>
    </>
  );
}

function StepExperience({
  draft,
  update,
  errors,
  prefix,
}: StepProps & { errors: FieldErrors; prefix: string }) {
  return (
    <>
      <fieldset className="panel">
        <legend>Competências</legend>
        <p className="muted">
          Para cada competência, diga onde você a usou. Só “Trabalho” com a confirmação conta como
          experiência profissional validada.
        </p>
        {draft.skills.length === 0 && <p className="muted">Nenhuma competência informada.</p>}
        {draft.skills.map((skill, index) => (
          <SkillRow
            key={skill.key}
            skill={skill}
            index={index}
            errors={errors}
            prefix={prefix}
            onChange={(next) =>
              update({ skills: draft.skills.map((item) => (item.key === skill.key ? next : item)) })
            }
            onRemove={() => update({ skills: draft.skills.filter((item) => item.key !== skill.key) })}
          />
        ))}
        <button
          type="button"
          className="button button-secondary"
          onClick={() => update({ skills: [...draft.skills, newSkill()] })}
        >
          Adicionar competência
        </button>
      </fieldset>

      <fieldset className="panel">
        <legend>Experiências profissionais</legend>
        {draft.experiences.length === 0 && <p className="muted">Nenhuma experiência informada.</p>}
        {draft.experiences.map((experience, index) => (
          <ExperienceEditor
            key={experience.key}
            experience={experience}
            index={index}
            errors={errors}
            prefix={prefix}
            onChange={(patch) =>
              update({
                experiences: draft.experiences.map((item) =>
                  item.key === experience.key ? { ...item, ...patch } : item,
                ),
              })
            }
            onRemove={() =>
              update({ experiences: draft.experiences.filter((item) => item.key !== experience.key) })
            }
          />
        ))}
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
                  skills: [],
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
        <legend>Idiomas que você domina</legend>
        {draft.languages.length === 0 && <p className="muted">Nenhum idioma informado.</p>}
        {draft.languages.map((language, index) => (
          <LanguageRow
            key={language.key}
            language={language}
            index={index}
            onChange={(patch) =>
              update({
                languages: draft.languages.map((item) =>
                  item.key === language.key ? { ...item, ...patch } : item,
                ),
              })
            }
            onRemove={() =>
              update({ languages: draft.languages.filter((item) => item.key !== language.key) })
            }
          />
        ))}
        <button
          type="button"
          className="button button-secondary"
          onClick={() =>
            update({
              languages: [...draft.languages, { key: key(), language: "", proficiency: "unknown", validated: false }],
            })
          }
        >
          Adicionar idioma
        </button>
      </fieldset>
    </>
  );
}

function SkillRow({
  skill,
  index,
  errors,
  prefix,
  onChange,
  onRemove,
}: {
  skill: SkillDraft;
  index: number;
  errors: FieldErrors;
  prefix: string;
  onChange: (skill: SkillDraft) => void;
  onRemove: () => void;
}) {
  const evidenceField = `${skill.key}:evidence`;
  const choices: Array<[string, string]> =
    skill.evidence_type === "validated_statement"
      ? [...EVIDENCE_CHOICES, ["validated_statement", label("validated_statement")]]
      : EVIDENCE_CHOICES;
  return (
    <div className="row-editor skill-row">
      <label className="field">
        <span>Competência {index + 1}</span>
        <input value={skill.skill} onChange={(event) => onChange({ ...skill, skill: event.target.value })} />
      </label>
      <Field
        label="Onde você usou?"
        after={<FieldError errors={errors} field={evidenceField} prefix={prefix} />}
      >
        <select
          value={skill.evidence_type}
          {...errorProps(errors, evidenceField, prefix)}
          onChange={(event) => onChange(setEvidenceType(skill, event.target.value as EvidenceType | ""))}
        >
          <option value="">Escolha uma opção</option>
          {choices.map(([value, text]) => (
            <option key={value} value={value}>
              {text}
            </option>
          ))}
        </select>
      </Field>
      <label className="field field-small">
        <span>
          Anos <span className="optional">opcional</span>
        </span>
        <input
          type="number"
          min={0}
          step={0.5}
          value={skill.years}
          onChange={(event) => onChange({ ...skill, years: event.target.value })}
        />
      </label>
      <button
        type="button"
        className="button button-quiet"
        aria-label={`Remover competência ${index + 1}`}
        onClick={onRemove}
      >
        Remover
      </button>
      {skill.evidence_type === "professional" && (
        <label className="check row-full">
          <input
            type="checkbox"
            checked={skill.professionally_validated}
            onChange={(event) => onChange(confirmProfessional(skill, event.target.checked))}
          />
          <span>Usei em trabalho profissional e posso comprovar</span>
        </label>
      )}
    </div>
  );
}

function ExperienceEditor({
  experience,
  index,
  errors,
  prefix,
  onChange,
  onRemove,
}: {
  experience: ExperienceDraft;
  index: number;
  errors: FieldErrors;
  prefix: string;
  onChange: (patch: Partial<ExperienceDraft>) => void;
  onRemove: () => void;
}) {
  const field = (name: string) => `${experience.key}:${name}`;
  const errorAfter = (name: string) => <FieldError errors={errors} field={field(name)} prefix={prefix} />;
  return (
    <div className="experience-editor">
      <p className="experience-title">Experiência {index + 1}</p>
      <div className="grid-2">
        <Field label="Empresa" after={errorAfter("employer")}>
          <input
            value={experience.employer}
            {...errorProps(errors, field("employer"), prefix)}
            onChange={(event) => onChange({ employer: event.target.value })}
          />
        </Field>
        <Field label="Cargo" after={errorAfter("role")}>
          <input
            value={experience.role}
            {...errorProps(errors, field("role"), prefix)}
            onChange={(event) => onChange({ role: event.target.value })}
          />
        </Field>
      </div>
      <div className="grid-4">
        <Field
          label={
            <>
              Mês de início <span className="optional">opcional</span>
            </>
          }
        >
          <MonthSelect value={experience.startMonth} onChange={(startMonth) => onChange({ startMonth })} />
        </Field>
        <Field label="Ano de início" after={errorAfter("startYear")}>
          <input
            type="number"
            inputMode="numeric"
            min={1900}
            max={2200}
            value={experience.startYear}
            {...errorProps(errors, field("startYear"), prefix)}
            onChange={(event) => onChange({ startYear: event.target.value })}
          />
        </Field>
        <Field
          label={
            <>
              Mês de fim <span className="optional">opcional</span>
            </>
          }
        >
          <MonthSelect
            value={experience.endMonth}
            disabled={experience.current}
            onChange={(endMonth) => onChange({ endMonth })}
          />
        </Field>
        <Field
          label={
            <>
              Ano de fim <span className="optional">opcional</span>
            </>
          }
        >
          <input
            type="number"
            inputMode="numeric"
            min={1900}
            max={2200}
            disabled={experience.current}
            value={experience.endYear}
            onChange={(event) => onChange({ endYear: event.target.value })}
          />
        </Field>
      </div>
      <label className="check">
        <input
          type="checkbox"
          checked={experience.current}
          onChange={(event) => onChange({ current: event.target.checked })}
        />
        <span>Trabalho aqui atualmente</span>
      </label>
      <ChipInput
        legend="Tecnologias usadas"
        itemLabel="tecnologia"
        values={experience.skills}
        onChange={(skills) => onChange({ skills })}
      />
      <label className="field">
        <span>
          Resumo <span className="optional">opcional</span>
        </span>
        <textarea rows={2} value={experience.summary} onChange={(event) => onChange({ summary: event.target.value })} />
      </label>
      <button
        type="button"
        className="button button-quiet"
        aria-label={`Remover experiência ${index + 1}`}
        onClick={onRemove}
      >
        Remover experiência
      </button>
    </div>
  );
}

function MonthSelect({
  value,
  disabled = false,
  id,
  onChange,
}: {
  value: string;
  disabled?: boolean;
  id?: string;
  onChange: (value: string) => void;
}) {
  return (
    <select id={id} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
      <option value="">Não informado</option>
      {MONTHS.map((month) => (
        <option key={month.value} value={month.value}>
          {month.label}
        </option>
      ))}
    </select>
  );
}

function LanguageRow({
  language,
  index,
  onChange,
  onRemove,
}: {
  language: LanguageDraft;
  index: number;
  onChange: (patch: Partial<LanguageDraft>) => void;
  onRemove: () => void;
}) {
  return (
    <div className="row-editor language-row">
      <Field label={`Idioma ${index + 1}`}>
        <select value={language.language} onChange={(event) => onChange({ language: event.target.value })}>
          <option value="">Escolha um idioma</option>
          {spokenLanguageOptions(language.language).map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </Field>
      <Field label="Nível">
        <select value={language.proficiency} onChange={(event) => onChange({ proficiency: event.target.value })}>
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
      <button
        type="button"
        className="button button-quiet"
        aria-label={`Remover idioma ${index + 1}`}
        onClick={onRemove}
      >
        Remover
      </button>
    </div>
  );
}

function StepGoals({
  draft,
  update,
  groups,
  groupsFailed,
}: StepProps & { groups: LocationGroupCatalog | null; groupsFailed: boolean }) {
  return (
    <>
      <fieldset className="panel">
        <legend>Objetivos</legend>
        <p className="muted">
          Os objetivos ajustam a prioridade das vagas; nenhum deles elimina uma vaga automaticamente.
        </p>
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

      <fieldset className="panel">
        <legend>Preferências de vaga</legend>
        <fieldset className="nested">
          <legend>Modalidades</legend>
          <div className="check-group">
            <label className="check">
              <input
                type="checkbox"
                checked={draft.remoteBrazil}
                onChange={(event) => update({ remoteBrazil: event.target.checked })}
              />
              <span>Remoto no Brasil</span>
            </label>
            <label className="check">
              <input type="checkbox" checked={draft.hybrid} onChange={(event) => update({ hybrid: event.target.checked })} />
              <span>Híbrido</span>
            </label>
            <label className="check">
              <input type="checkbox" checked={draft.onsite} onChange={(event) => update({ onsite: event.target.checked })} />
              <span>Presencial</span>
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={draft.otherLocationsReview}
                onChange={(event) => update({ otherLocationsReview: event.target.checked })}
              />
              <span>Vagas em outras localidades pedem revisão</span>
            </label>
          </div>
        </fieldset>
        <LocationGroupsField
          catalog={groups}
          failed={groupsFailed}
          selected={draft.locationGroups}
          onChange={(locationGroups) => update({ locationGroups })}
        />
        <CheckList
          legend="Idiomas aceitos nas vagas"
          hint="Separados dos idiomas que você domina; vagas em outros idiomas continuam na análise."
          options={jobLanguageOptions(draft.jobLanguages)}
          selected={draft.jobLanguages}
          onChange={(jobLanguages) => update({ jobLanguages })}
        />
        <CheckList
          legend="Senioridades aceitas"
          options={SENIORITIES.filter((value) => value !== "unknown").map((value) => ({ value, label: label(value) }))}
          selected={draft.seniorities}
          onChange={(values) => update({ seniorities: values as Seniority[] })}
        />
        <CheckList
          legend="Contratações aceitas"
          options={CONTRACT_TYPES.filter((value) => value !== "unknown").map((value) => ({
            value,
            label: label(value),
          }))}
          selected={draft.contracts}
          onChange={(values) => update({ contracts: values as ContractType[] })}
        />
      </fieldset>
    </>
  );
}

function CheckList({
  legend,
  hint,
  options,
  selected,
  onChange,
}: {
  legend: string;
  hint?: string;
  options: Array<{ value: string; label: string }>;
  selected: readonly string[];
  onChange: (values: string[]) => void;
}) {
  return (
    <fieldset className="nested">
      <legend>{legend}</legend>
      {hint && <p className="hint">{hint}</p>}
      <div className="check-group">
        {options.map((option) => (
          <label className="check" key={option.value}>
            <input
              type="checkbox"
              checked={selected.includes(option.value)}
              onChange={(event) =>
                onChange(
                  event.target.checked
                    ? [...selected, option.value]
                    : selected.filter((item) => item !== option.value),
                )
              }
            />
            <span>{option.label}</span>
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
          <div className="row-editor target-row" key={item.key}>
            <label className="field">
              <span>
                {itemLabel} {index + 1}
              </span>
              <input value={item.value} onChange={(event) => set({ value: event.target.value })} />
            </label>
            <Field label="Importância">
              <select value={item.priority} onChange={(event) => set({ priority: event.target.value as PriorityLevel })}>
                {targetPriorityOptions(item.priority).map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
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
        onClick={() => onChange([...items, { key: key(), value: "", priority: "high" }])}
      >
        Adicionar {itemLabel.toLowerCase()}
      </button>
    </fieldset>
  );
}
