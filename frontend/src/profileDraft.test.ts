import { describe, expect, it } from "vitest";
import { emptyDraft, toDraft, toPayload } from "./profileDraft";
import type { PreferenceContent, ResumeContent } from "./types";

const resume: ResumeContent = {
  candidate_name: "Pessoa Ficticia",
  location: { country_code: "BR", state_code: "SP", city: "Cidade Exemplo", region: "Regiao Exemplo" },
  normalized_text: "Curriculo ficticio.",
  professional_summary: null,
  experiences: [
    {
      experience_id: "fictional-1",
      employer: "Empresa Ficticia",
      role: "Backend Engineer",
      started_at: { year: 2021, month: 3 },
      ended_at: null,
      current: true,
      summary: null,
      achievements: ["Resultado ficticio"],
      skills: ["Python"],
    },
  ],
  education: [
    {
      education_id: "fictional-education",
      institution: "Instituicao",
      program: "Curso",
      started_at: null,
      ended_at: null,
      completed: null,
    },
  ],
  skills: [
    { skill: "Python", evidence_type: "professional", professionally_validated: true, years_of_experience: 3 },
    { skill: "Kotlin", evidence_type: "study", professionally_validated: false, years_of_experience: null },
  ],
  languages: [{ language: "Ingles", proficiency: "intermediate", validated: false }],
};

const preferences: PreferenceContent = {
  remote_brazil: true,
  hybrid_enabled: true,
  onsite_enabled: false,
  accepted_location_group_ids: ["example-region"],
  other_locations_require_review: true,
  preferred_job_languages: ["pt-BR"],
  other_job_languages_auto_exclude: false,
  role_targets: [{ role: "Backend Engineer", priority: "high" }],
  technology_targets: [{ technology: "Python", priority: "medium" }],
  accepted_seniorities: ["mid", "senior"],
  accepted_contract_types: ["clt"],
  required_criteria: [{ criterion_id: "fictional", description: "Criterio ficticio" }],
  preferred_criteria: [],
  exclusion_criteria: [],
  salary_expectation: { configured: false, ranges: [] },
};

describe("profile draft round trip", () => {
  it("keeps every loaded field, including the region, when nothing changes", () => {
    const payload = toPayload(toDraft("Pessoa Ficticia", resume, preferences));
    expect(payload.resume.location).toEqual(resume.location);
    expect(payload.resume.education).toEqual(resume.education);
    expect(payload.resume.experiences?.[0]?.achievements).toEqual(["Resultado ficticio"]);
    expect(payload.resume.skills?.map((skill) => skill.evidence_type)).toEqual([
      "professional",
      "study",
    ]);
    expect(payload.preferences.required_criteria).toEqual(preferences.required_criteria);
    expect(payload.preferences.salary_expectation).toEqual(preferences.salary_expectation);
    expect(payload.preferences.onsite_enabled).toBe(false);
  });

  it("applies edits to the region and leaves unknown values empty", () => {
    const draft = { ...toDraft("Pessoa Ficticia", resume, preferences), region: "  " };
    expect(toPayload(draft).resume.location.region).toBeNull();
    const fresh = toPayload({ ...emptyDraft(""), candidateName: "Pessoa Ficticia" });
    expect(fresh.resume.location).toEqual({
      country_code: "BR",
      state_code: null,
      city: null,
      region: null,
    });
    expect(fresh.resume.skills).toEqual([]);
  });
});
