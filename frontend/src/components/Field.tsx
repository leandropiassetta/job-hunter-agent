import { cloneElement, type ReactElement, type ReactNode, useId } from "react";

interface Props {
  label: ReactNode;
  className?: string;
  children: ReactElement<{ id?: string }>;
}

/**
 * Associates the label explicitly with its control. Wrapping a select inside
 * its label makes browsers compute the accessible name from the label plus
 * every option text; an explicit htmlFor keeps the name to the label alone.
 */
export function Field({ label, className = "", children }: Props) {
  const id = useId();
  return (
    <div className={`field ${className}`.trim()}>
      <label htmlFor={id}>{label}</label>
      {cloneElement(children, { id })}
    </div>
  );
}
