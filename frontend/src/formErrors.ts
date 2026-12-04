/**
 * Field-level validation messages for the local forms (F22A-003). Each message
 * belongs to one control, so the control can be marked invalid and linked to
 * its message; the form-level alert only summarizes.
 */
export type FieldErrors = Record<string, string>;

export function jobFieldErrors(form: { title: string; company: string; description: string }): FieldErrors {
  const errors: FieldErrors = {};
  if (!form.title.trim()) errors.title = "Informe o título da vaga.";
  if (!form.company.trim()) errors.company = "Informe a empresa.";
  if (!form.description.trim()) errors.description = "Informe a descrição da vaga.";
  return errors;
}

interface ExperienceFields {
  key: string;
  employer: string;
  role: string;
  startYear: string;
}

/** Row errors are keyed `<row key>:<field>`; a row left blank is ignored. */
export function profileFieldErrors(draft: {
  candidateName: string;
  experiences: readonly ExperienceFields[];
  skills: readonly { key: string; skill: string; evidence_type: string }[];
}): FieldErrors {
  const errors: FieldErrors = {};
  if (!draft.candidateName.trim()) {
    errors.candidateName = "Informe seu nome como aparece no currículo.";
  }
  // Correction 1: professional experience is never assumed.
  for (const skill of draft.skills) {
    if (skill.skill.trim() && !skill.evidence_type) {
      errors[`${skill.key}:evidence`] = "Escolha onde você usou esta competência.";
    }
  }
  for (const experience of draft.experiences) {
    const employer = experience.employer.trim();
    const role = experience.role.trim();
    if (!employer && !role) continue;
    if (!employer) errors[`${experience.key}:employer`] = "Informe a empresa desta experiência.";
    if (!role) errors[`${experience.key}:role`] = "Informe o cargo desta experiência.";
    if (!experience.startYear) {
      errors[`${experience.key}:startYear`] = "Informe o ano de início desta experiência.";
    }
  }
  return errors;
}

export function errorId(prefix: string, field: string): string {
  return `${prefix}-${field.replace(/[^A-Za-z0-9_-]/g, "-")}-error`;
}

/** ARIA attributes that mark a control invalid and link it to its message. */
export function errorProps(
  errors: FieldErrors,
  field: string,
  prefix: string,
  describedBy?: string,
): { "aria-invalid"?: true; "aria-describedby"?: string } {
  const ids = describedBy ? [describedBy] : [];
  if (!errors[field]) return ids.length ? { "aria-describedby": ids.join(" ") } : {};
  return { "aria-invalid": true, "aria-describedby": [...ids, errorId(prefix, field)].join(" ") };
}
