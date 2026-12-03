import { type FormEvent, useState } from "react";
import type { ApiClient } from "../api";
import { importAndEvaluate, importMessage } from "../flows";
import type { Notify } from "../App";
import { Field } from "./Field";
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
  const update = (patch: Partial<typeof EMPTY>) => setForm({ ...form, ...patch });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    if (!form.title.trim() || !form.company.trim() || !form.description.trim()) {
      setError("Título, empresa e descrição são obrigatórios.");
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
      onImported(outcome.job.opportunity_id);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Falha ao importar.");
      onError(submitError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="job-form" onSubmit={(event) => void submit(event)} noValidate>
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
          <label className="field">
<span>
              Título <span className="required">obrigatório</span>
            </span>
            <input required value={form.title} onChange={(event) => update({ title: event.target.value })} />
          </label>
          <label className="field">
            <span>
              Empresa <span className="required">obrigatório</span>
            </span>
            <input
              required
              value={form.company}
              onChange={(event) => update({ company: event.target.value })}
            />
          </label>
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
        <label className="field">
          <span>
            Descrição <span className="required">obrigatório</span>
          </span>
          <textarea
            required
            rows={10}
            value={form.description}
            onChange={(event) => update({ description: event.target.value })}
          />
        </label>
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
