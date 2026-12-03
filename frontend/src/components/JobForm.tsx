import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import type { ApiClient } from "../api";
import { importAndEvaluate, importMessage } from "../flows";
import type { Notify } from "../App";
import { Field } from "./Field";
import { FieldError } from "./FieldError";
import { errorProps, jobFieldErrors } from "../formErrors";
import {
  AVAILABILITIES,
  CONTRACT_TYPES,
  SENIORITIES,
  WORK_MODES,
  blankToNull,
  label,
  splitLines,
} from "../labels";
import type { Availability, ContractType, Seniority, WorkMode } from "../types";

interface Props {
  client: ApiClient;
  profileReady: boolean;
  notify: Notify;
  onError: (error: unknown) => void;
  onImported: (opportunityId: string) => void;
}

const EMPTY = {
  url: "",
  title: "",
  company: "",
  countryCode: "",
  stateCode: "",
  city: "",
  workMode: "unknown" as WorkMode,
  contractType: "unknown" as ContractType,
  seniority: "unknown" as Seniority,
  availability: "unknown" as Availability,
  jobLanguage: "",
  description: "",
  requirements: "",
};

export function JobForm({ client, profileReady, notify, onError, onImported }: Props) {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attempted, setAttempted] = useState(false);
  const [focusRequest, setFocusRequest] = useState(0);
  const formRef = useRef<HTMLFormElement>(null);
  const prefix = useId();
  const update = (patch: Partial<typeof EMPTY>) => setForm({ ...form, ...patch });
  // Messages follow the current values once a submit was attempted.
  const fieldErrors = attempted ? jobFieldErrors(form) : {};
  const invalid = Object.keys(fieldErrors).length;

  useEffect(() => {
    if (focusRequest) formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }, [focusRequest]);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (Object.keys(jobFieldErrors(form)).length) {
      setAttempted(true);
      setFocusRequest((value) => value + 1);
      return;
    }
    setBusy(true);
    try {
      const outcome = await importAndEvaluate(
        client,
        {
          original_url: blankToNull(form.url),
          job: {
            title: form.title.trim(),
            company: form.company.trim(),
            country_code: blankToNull(form.countryCode),
            state_code: blankToNull(form.stateCode),
            city: blankToNull(form.city),
            work_mode: form.workMode,
            contract_type: form.contractType,
            seniority: form.seniority,
            availability: form.availability,
            job_language: blankToNull(form.jobLanguage),
            description: form.description.trim(),
            requirements: splitLines(form.requirements),
          },
        },
        profileReady,
      );
      const message = importMessage(outcome);
      notify(message.text, message.tone);
      setForm(EMPTY);
      setAttempted(false);
      onImported(outcome.job.opportunity_id);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Falha ao importar.");
      onError(submitError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form ref={formRef} className="job-form" onSubmit={(event) => void submit(event)} noValidate>
      <div className="section-heading">
        <div>
          <h1>Importar vaga</h1>
          <p>
            Cole o conteúdo de uma vaga que você encontrou fora das fontes monitoradas. A
            importação é privada; campos não informados ficam como desconhecidos e não contam
            como incompatibilidade.
          </p>
        </div>
      </div>
      <fieldset className="panel">
        <legend>Dados da vaga</legend>
        <div className="grid-2">
          <Field
            label={
              <>
                Título <span className="required">obrigatório</span>
              </>
            }
            after={<FieldError errors={fieldErrors} field="title" prefix={prefix} />}
          >
            <input
              required
              value={form.title}
              {...errorProps(fieldErrors, "title", prefix)}
              onChange={(event) => update({ title: event.target.value })}
            />
          </Field>
          <Field
            label={
              <>
                Empresa <span className="required">obrigatório</span>
              </>
            }
            after={<FieldError errors={fieldErrors} field="company" prefix={prefix} />}
          >
            <input
              required
              value={form.company}
              {...errorProps(fieldErrors, "company", prefix)}
              onChange={(event) => update({ company: event.target.value })}
            />
          </Field>
          <label className="field">
            <span>
              Link da vaga original <span className="optional">opcional</span>
            </span>
            <input
              type="url"
              inputMode="url"
              value={form.url}
              onChange={(event) => update({ url: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Idioma da vaga <span className="optional">opcional, ex.: pt-BR, en</span>
            </span>
            <input
              value={form.jobLanguage}
              onChange={(event) => update({ jobLanguage: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              País <span className="optional">opcional, sigla de 2 letras: BR</span>
            </span>
            <input
              maxLength={2}
              value={form.countryCode}
              onChange={(event) => update({ countryCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Estado <span className="optional">opcional, sigla: SC</span>
            </span>
            <input
              maxLength={3}
              value={form.stateCode}
              onChange={(event) => update({ stateCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Cidade <span className="optional">opcional</span>
            </span>
            <input value={form.city} onChange={(event) => update({ city: event.target.value })} />
          </label>
          <Select
            title="Modalidade"
            value={form.workMode}
            options={WORK_MODES}
            onChange={(value) => update({ workMode: value as WorkMode })}
          />
          <Select
            title="Contratação"
            value={form.contractType}
            options={CONTRACT_TYPES}
            onChange={(value) => update({ contractType: value as ContractType })}
          />
          <Select
            title="Senioridade"
            value={form.seniority}
            options={SENIORITIES}
            onChange={(value) => update({ seniority: value as Seniority })}
          />
          <Select
            title="Disponibilidade"
            value={form.availability}
            options={AVAILABILITIES}
            onChange={(value) => update({ availability: value as Availability })}
          />
        </div>
        <Field
          label={
            <>
              Descrição <span className="required">obrigatório</span>
            </>
          }
          after={<FieldError errors={fieldErrors} field="description" prefix={prefix} />}
        >
          <textarea
            required
            rows={10}
            value={form.description}
            {...errorProps(fieldErrors, "description", prefix)}
            onChange={(event) => update({ description: event.target.value })}
          />
        </Field>
        <label className="field">
          <span>
            Requisitos <span className="optional">opcional, um por linha</span>
          </span>
          <textarea
            rows={6}
            value={form.requirements}
            onChange={(event) => update({ requirements: event.target.value })}
          />
        </label>
      </fieldset>
      {invalid > 0 && (
        <p className="form-error" role="alert">
          {invalid === 1 ? "Revise o campo indicado." : `Revise os ${invalid} campos indicados.`}
        </p>
      )}
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={busy}>
          {busy ? "Importando…" : profileReady ? "Importar e avaliar" : "Importar"}
        </button>
      </div>
    </form>
  );
}

function Select({
  title,
  value,
  options,
  onChange,
}: {
  title: string;
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
}) {
  return (
    <Field label={title}>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => (
          <option key={option} value={option}>
            {label(option)}
          </option>
        ))}
      </select>
    </Field>
  );
}
