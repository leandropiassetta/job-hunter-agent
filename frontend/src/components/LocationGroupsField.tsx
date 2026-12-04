import { locationGroupOptions } from "../overview";
import type { LocationGroupCatalog } from "../types";

interface Props {
  catalog: LocationGroupCatalog | null;
  failed: boolean;
  selected: readonly string[];
  onChange: (values: string[]) => void;
}

/**
 * Location groups of the policy the matching uses, chosen by name (22C).
 * Stored ids the policy no longer has stay selected until the person removes
 * them; while the policy cannot be read, the choices are kept untouched.
 */
export function LocationGroupsField({ catalog, failed, selected, onChange }: Props) {
  const toggle = (value: string, checked: boolean) =>
    onChange(checked ? [...selected, value] : selected.filter((item) => item !== value));

  return (
    <fieldset className="nested">
      <legend>
        Regiões aceitas para vagas híbridas e presenciais <span className="optional">opcional</span>
      </legend>
      <p className="hint">Vagas remotas no Brasil continuam na análise independentemente desta escolha.</p>
      {catalog === null && !failed && <p className="muted">Carregando regiões…</p>}
      {catalog === null && failed && (
        <p className="hint">Não foi possível carregar as regiões; suas escolhas atuais são mantidas.</p>
      )}
      {catalog && <Choices catalog={catalog} selected={selected} toggle={toggle} />}
    </fieldset>
  );
}

function Choices({
  catalog,
  selected,
  toggle,
}: {
  catalog: LocationGroupCatalog;
  selected: readonly string[];
  toggle: (value: string, checked: boolean) => void;
}) {
  const { options, outside } = locationGroupOptions(catalog, selected);
  return (
    <>
      <div className="check-group">
        {options.map((option) => (
          <label className="check" key={option.value}>
            <input
              type="checkbox"
              checked={selected.includes(option.value)}
              onChange={(event) => toggle(option.value, event.target.checked)}
            />
            <span>{option.label}</span>
          </label>
        ))}
        {outside.map((id, index) => (
          <label className="check" key={`outside-${id}`}>
            <input type="checkbox" checked onChange={() => toggle(id, false)} />
            <span>
              Região fora da política atual{outside.length > 1 ? ` ${index + 1}` : ""}
            </span>
          </label>
        ))}
      </div>
      {outside.length > 0 && (
        <details className="tech-details">
          <summary>Detalhes técnicos</summary>
          <p className="hint">Identificadores gravados que a política atual não contém: {outside.join(", ")}</p>
        </details>
      )}
    </>
  );
}
