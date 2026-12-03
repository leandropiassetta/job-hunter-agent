import { useId, useState } from "react";

interface Props {
  legend: string;
  itemLabel: string;
  values: string[];
  onChange: (values: string[]) => void;
}

/** A list of short values entered one at a time; each one has its own remove button. */
export function ChipInput({ legend, itemLabel, values, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const add = () => {
    const value = text.trim();
    if (value && !values.includes(value)) onChange([...values, value]);
    setText("");
  };
  return (
    <fieldset className="nested">
      <legend>
        {legend} <span className="optional">opcional</span>
      </legend>
      {values.length > 0 && (
        <ul className="chip-list">
          {values.map((value) => (
            <li key={value} className="chip">
              <span>{value}</span>
              <button
                type="button"
                className="chip-remove"
                aria-label={`Remover ${value}`}
                onClick={() => onChange(values.filter((item) => item !== value))}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="chip-add">
        <label className="visually-hidden" htmlFor={id}>
          Adicionar {itemLabel}
        </label>
        <input
          id={id}
          value={text}
          placeholder={`Adicionar ${itemLabel}`}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === ",") {
              event.preventDefault();
              add();
            }
          }}
        />
        <button type="button" className="button button-secondary" onClick={add}>
          Adicionar
        </button>
      </div>
    </fieldset>
  );
}
