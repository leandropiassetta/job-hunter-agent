import { type FieldErrors, errorId } from "../formErrors";

/** The message of one invalid control, referenced by its aria-describedby. */
export function FieldError({ errors, field, prefix }: { errors: FieldErrors; field: string; prefix: string }) {
  const message = errors[field];
  if (!message) return null;
  return (
    <small className="field-error" id={errorId(prefix, field)}>
      {message}
    </small>
  );
}
