import { type FormEvent, useState } from "react";
import { ApiError, type ApiClient } from "../api";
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
      setError("Titulo, empresa e descricao sao obrigatorios.");
      return;
    }
    setBusy(true);
    try {
      const result = await client.importJob({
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
      });
      let evaluated = false;
      if (profileReady) {
        try {
          await client.evaluate(result.opportunity_id);
          evaluated = true;
        } catch (evaluationError) {
          if (!(evaluationError instanceof ApiError)) throw evaluationError;
        }
      }
      notify(
        `${result.created ? "Vaga importada" : "Vaga ja importada com este conteudo"}${
          evaluated ? " e avaliada." : ". Avalie quando o perfil estiver pronto."
        }`,
      );
      setForm(EMPTY);
      onImported(result.opportunity_id);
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
            Cole o conteudo de uma vaga. A importacao e privada; campos nao informados ficam como
            desconhecidos e nao contam como incompatibilidade.
          </p>
        </div>
      </div>
      <fieldset className="panel">
        <legend>Dados da vaga</legend>
        <div className="grid-2">
          <label className="field">
<span>Titulo *</span>
            <input required value={form.title} onChange={(event) => update({ title: event.target.value })} />
          </label>
          <label className="field">
            <span>Empresa *</span>
            <input
              required
              value={form.company}
              onChange={(event) => update({ company: event.target.value })}
            />
          </label>
          <label className="field">
            <span>URL original (opcional)</span>
            <input
              type="url"
              inputMode="url"
              value={form.url}
              onChange={(event) => update({ url: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Idioma da vaga (ex.: pt-BR, en)</span>
            <input
              value={form.jobLanguage}
              onChange={(event) => update({ jobLanguage: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Pais (codigo ISO)</span>
            <input
              maxLength={2}
              value={form.countryCode}
              onChange={(event) => update({ countryCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Estado (sigla)</span>
            <input
              maxLength={3}
              value={form.stateCode}
              onChange={(event) => update({ stateCode: event.target.value })}
            />
          </label>
          <label className="field">
            <span>Cidade</span>
            <input value={form.city} onChange={(event) => update({ city: event.target.value })} />
          </label>
          <Select
            title="Modalidade"
            value={form.workMode}
            options={WORK_MODES}
            onChange={(value) => update({ workMode: value as WorkMode })}
          />
          <Select
            title="Contrato"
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
          <span>Descricao *</span>
          <textarea
            required
            rows={10}
            value={form.description}
            onChange={(event) => update({ description: event.target.value })}
          />
        </label>
        <label className="field">
          <span>Requisitos (um por linha)</span>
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
          {busy ? "Importando..." : profileReady ? "Importar e avaliar" : "Importar"}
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
