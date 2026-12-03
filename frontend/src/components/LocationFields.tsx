import { type KeyboardEvent, useEffect, useId, useMemo, useState } from "react";
import { comboboxKey } from "../combobox";
import {
  type LocalityCatalog,
  loadCatalog,
  municipalitiesOf,
  searchMunicipalities,
} from "../localities";
import { countryOptions } from "../options";
import { Field } from "./Field";

export interface LocationValue {
  countryCode: string;
  stateCode: string;
  city: string;
}

interface Props extends LocationValue {
  onChange: (patch: Partial<LocationValue>) => void;
}

/**
 * Country, state and city with names on screen and the same stored values as
 * before (ISO code, state abbreviation, city name). States and municipalities
 * come from the static IBGE catalog, loaded from this server; values outside
 * the catalog are kept as they are.
 */
export function LocationFields({ countryCode, stateCode, city, onChange }: Props) {
  const [catalog, setCatalog] = useState<LocalityCatalog | null>(null);
  const [failed, setFailed] = useState(false);
  const brazil = countryCode.toUpperCase() === "BR";

  useEffect(() => {
    let active = true;
    loadCatalog()
      .then((loaded) => active && setCatalog(loaded))
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, []);

  const countries = useMemo(() => countryOptions(countryCode), [countryCode]);
  const states = catalog?.states ?? [];
  const knownState = states.some((state) => state.sigla === stateCode.toUpperCase());

  return (
    <>
      <Field
        label={
          <>
            País <span className="optional">opcional</span>
          </>
        }
      >
        <select
          value={countryCode}
          onChange={(event) =>
            onChange(
              event.target.value === countryCode
                ? {}
                : { countryCode: event.target.value, stateCode: "", city: "" },
            )
          }
        >
          <option value="">Não informado</option>
          {countries.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </Field>
      {brazil || stateCode ? (
        <Field
          label={
            <>
              Estado <span className="optional">opcional</span>
            </>
          }
        >
          <select
            value={stateCode}
            onChange={(event) => onChange({ stateCode: event.target.value, city: "" })}
          >
            <option value="">{catalog || failed ? "Não informado" : "Carregando estados…"}</option>
            {stateCode && !knownState && <option value={stateCode}>{stateCode}</option>}
            {states.map((state) => (
              <option key={state.id} value={state.sigla}>
                {state.nome}
              </option>
            ))}
          </select>
        </Field>
      ) : (
        <span aria-hidden="true" />
      )}
      <CityField
        catalog={brazil ? catalog : null}
        stateCode={stateCode}
        value={city}
        onChange={(value) => onChange({ city: value })}
      />
    </>
  );
}

function CityField({
  catalog,
  stateCode,
  value,
  onChange,
}: {
  catalog: LocalityCatalog | null;
  stateCode: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const id = useId();
  const listId = `${id}-list`;
  const hintId = `${id}-hint`;
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const municipalities = useMemo(
    () => (catalog ? municipalitiesOf(catalog, stateCode) : []),
    [catalog, stateCode],
  );
  const suggestions = useMemo(() => searchMunicipalities(municipalities, value, 50), [municipalities, value]);
  const listed = municipalities.length > 0;
  const expanded = listed && open && suggestions.length > 0;
  const optionId = (index: number) => `${id}-option-${index}`;

  const choose = (name: string) => {
    onChange(name);
    setOpen(false);
    setActive(-1);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (!listed) return;
    const next = comboboxKey({ open: expanded, active }, event.key, suggestions.length);
    if (!next) return;
    if (!next.passThrough) event.preventDefault();
    setOpen(next.open);
    setActive(next.active);
    if (next.select !== undefined) choose(suggestions[next.select]!.name);
  };

  return (
    <div className="field combobox">
      <label htmlFor={id}>
        Cidade <span className="optional">opcional</span>
      </label>
      <div className="combobox-control">
      <input
        id={id}
        value={value}
        autoComplete="off"
        role={listed ? "combobox" : undefined}
        aria-autocomplete={listed ? "list" : undefined}
        aria-expanded={listed ? expanded : undefined}
        aria-controls={listed ? listId : undefined}
        aria-activedescendant={expanded && active >= 0 ? optionId(active) : undefined}
        aria-describedby={hintId}
        onChange={(event) => {
          onChange(event.target.value);
          setOpen(true);
          setActive(-1);
        }}
        onFocus={() => listed && setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      {listed && (
        <ul id={listId} role="listbox" aria-label="Municípios" className="combobox-list" hidden={!expanded}>
          {expanded &&
            suggestions.map((item, index) => (
              <li
                key={item.id}
                id={optionId(index)}
                role="option"
                aria-selected={index === active}
                // Keep the focus in the input while the pointer selects.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => choose(item.name)}
              >
                {item.name}
              </li>
            ))}
        </ul>
      )}
      </div>
      <small id={hintId}>
        {listed
          ? "Digite para buscar os municípios do estado, com ou sem acentos; setas e Enter escolhem."
          : "Escolha o estado para buscar na lista de municípios, ou digite o nome."}
      </small>
    </div>
  );
}
