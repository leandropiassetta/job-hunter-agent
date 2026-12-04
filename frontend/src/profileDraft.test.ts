import { describe, expect, it } from "vitest";
import {
  confirmProfessional,
  emptyDraft,
  isDirty,
  newSkill,
  setEvidenceType,
  toDraft,
  toPayload,
} from "./profileDraft";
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

// F22B-003: a field the person did not edit goes back exactly as loaded.
describe("exact preservation", () => {
  const loadedResume: ResumeContent = { ...resume, professional_summary: "  Resumo com espacos nas bordas  " };
  const loadedPreferences: PreferenceContent = {
    ...preferences,
    accepted_location_group_ids: ["grupo,com-virgula", " grupo-com-espaco"],
    preferred_job_languages: ["pt-BR", "xx-FICT"],
    role_targets: [{ role: "Backend Engineer", priority: "very_high" }],
  };
  const baseline = toDraft("Pessoa Ficticia", loadedResume, loadedPreferences);

  it("sends the loaded content unchanged when nothing was edited", () => {
    const payload = toPayload(baseline, baseline);
    expect(payload.resume).toEqual(loadedResume);
    expect(payload.preferences).toEqual(loadedPreferences);
    expect(isDirty(baseline, baseline)).toBe(false);
  });

  it("changes only the edited field", () => {
    const draft = { ...baseline, candidateName: "  Outra Pessoa Ficticia " };
    const payload = toPayload(draft, baseline);
    expect(payload.resume).toEqual({ ...loadedResume, candidate_name: "Outra Pessoa Ficticia" });
    expect(payload.preferences).toEqual(loadedPreferences);
    expect(isDirty(draft, baseline)).toBe(true);
  });

  it("normalizes a field only when it was edited", () => {
    const draft = { ...baseline, summary: "  Novo resumo  " };
    expect(toPayload(draft, baseline).resume.professional_summary).toBe("Novo resumo");
  });

  it("counts the display name, sent outside the versioned content", () => {
    const fresh = emptyDraft("");
    expect(isDirty({ ...fresh, displayName: "Pessoa Ficticia" }, fresh)).toBe(true);
  });

  it("is clean again when an edit is undone", () => {
    const edited = { ...baseline, city: "Outra Cidade" };
    expect(isDirty(edited, baseline)).toBe(true);
    expect(isDirty({ ...edited, city: baseline.city }, baseline)).toBe(false);
  });

  it("keeps job language codes outside the list and adds new ones", () => {
    const draft = { ...baseline, jobLanguages: [...baseline.jobLanguages, "en"] };
    expect(toPayload(draft, baseline).preferences.preferred_job_languages).toEqual(["pt-BR", "xx-FICT", "en"]);
  });

  it("sends location group ids as loaded until edited, then exactly as chosen", () => {
    expect(baseline.locationGroups).toEqual(["grupo,com-virgula", " grupo-com-espaco"]);
    const removed = { ...baseline, locationGroups: [" grupo-com-espaco"] };
    expect(toPayload(removed, baseline).preferences.accepted_location_group_ids).toEqual([" grupo-com-espaco"]);
    expect(isDirty(removed, baseline)).toBe(true);
    const added = { ...baseline, locationGroups: [...baseline.locationGroups, "greater-recife"] };
    expect(toPayload(added, baseline).preferences.accepted_location_group_ids).toEqual([
      "grupo,com-virgula",
      " grupo-com-espaco",
      "greater-recife",
    ]);
  });

  it("ignores a row added and left blank", () => {
    const draft = { ...baseline, skills: [...baseline.skills, newSkill()] };
    expect(isDirty(draft, baseline)).toBe(false);
    expect(toPayload(draft, baseline).resume.skills).toEqual(loadedResume.skills);
  });
});

// F22B-003 (call 4): preservation is per item and per field inside collections.
describe("exact preservation inside collections", () => {
  // Loaded values the form would normalize, plus keys the form does not know.
  const loadedResume = {
    ...resume,
    experiences: [
      {
        ...resume.experiences[0]!,
        employer: "  Empresa Ficticia  ",
        role: " Backend Engineer",
        summary: "  Resumo da experiencia  ",
        achievements: ["  Resultado ficticio  "],
        skills: [" Python "],
        extra_fict: "chave desconhecida",
      },
      {
        ...resume.experiences[0]!,
        experience_id: "fictional-2",
        employer: "Outra Empresa Ficticia ",
        current: false,
        ended_at: { year: 2020, month: null },
      },
    ],
    skills: [
      { skill: " Python ", evidence_type: "professional", professionally_validated: true, years_of_experience: 3, extra_fict: 1 },
      { skill: "Kotlin ", evidence_type: "study", professionally_validated: false, years_of_experience: null },
    ],
    languages: [
      { language: " Ingles", proficiency: "conversational", validated: false, extra_fict: true },
      { language: "Espanhol ", proficiency: "basic", validated: false },
    ],
  } as unknown as ResumeContent;
  const loadedPreferences = {
    ...preferences,
    role_targets: [
      { role: " Backend Engineer ", priority: "very_high", extra_fict: "x" },
      { role: "Platform Engineer ", priority: "medium" },
    ],
    technology_targets: [
      { technology: " Python", priority: "medium", extra_fict: "y" },
      { technology: "Go ", priority: "high" },
    ],
  } as unknown as PreferenceContent;
  const baseline = toDraft("Pessoa Ficticia", loadedResume, loadedPreferences);
  const loadedExperience = loadedResume.experiences[0]!;

  it("sends every collection unchanged when nothing was edited", () => {
    const payload = toPayload(baseline, baseline);
    expect(payload.resume).toEqual(loadedResume);
    expect(payload.preferences).toEqual(loadedPreferences);
  });

  it("changes only the edited field of one experience", () => {
    const draft = {
      ...baseline,
      experiences: baseline.experiences.map((item, index) =>
        index === 0 ? { ...item, summary: "  Novo resumo  " } : item,
      ),
    };
    const payload = toPayload(draft, baseline);
    expect(payload.resume.experiences).toEqual([
      { ...loadedExperience, summary: "Novo resumo" },
      loadedResume.experiences[1],
    ]);
    expect(payload.resume.skills).toEqual(loadedResume.skills);
  });

  it("changes only the edited dates of one experience", () => {
    const draft = {
      ...baseline,
      experiences: baseline.experiences.map((item, index) =>
        index === 0 ? { ...item, startMonth: "4" } : item,
      ),
    };
    expect(toPayload(draft, baseline).resume.experiences?.[0]).toEqual({
      ...loadedExperience,
      started_at: { year: 2021, month: 4 },
    });
  });

  it("changes only the edited field of one skill", () => {
    const draft = {
      ...baseline,
      skills: baseline.skills.map((item, index) => (index === 0 ? { ...item, years: "4" } : item)),
    };
    expect(toPayload(draft, baseline).resume.skills).toEqual([
      { ...loadedResume.skills[0], years_of_experience: 4 },
      loadedResume.skills[1],
    ]);
  });

  it("changes only the edited field of one language", () => {
    const draft = {
      ...baseline,
      languages: baseline.languages.map((item, index) => (index === 0 ? { ...item, validated: true } : item)),
    };
    expect(toPayload(draft, baseline).resume.languages).toEqual([
      { ...loadedResume.languages[0], validated: true },
      loadedResume.languages[1],
    ]);
  });

  it("changes only the edited field of one objective", () => {
    const draft = {
      ...baseline,
      technologies: baseline.technologies.map((item, index) =>
        index === 0 ? { ...item, priority: "high" as const } : item,
      ),
    };
    const payload = toPayload(draft, baseline);
    expect(payload.preferences.technology_targets).toEqual([
      { ...loadedPreferences.technology_targets[0], priority: "high" },
      loadedPreferences.technology_targets[1],
    ]);
    expect(payload.preferences.role_targets).toEqual(loadedPreferences.role_targets);
  });

  it("keeps loaded items when another is removed and normalizes only a new one", () => {
    const draft = {
      ...baseline,
      skills: [baseline.skills[1]!, { ...newSkill(), skill: "  Rust  ", evidence_type: "study" as const }],
    };
    expect(toPayload(draft, baseline).resume.skills).toEqual([
      loadedResume.skills[1],
      { skill: "Rust", evidence_type: "study", professionally_validated: false, years_of_experience: null },
    ]);
  });

  it("is clean again when an edit inside a collection is undone", () => {
    const edited = {
      ...baseline,
      languages: baseline.languages.map((item, index) => (index === 1 ? { ...item, proficiency: "fluent" } : item)),
    };
    expect(isDirty(edited, baseline)).toBe(true);
    expect(isDirty({ ...edited, languages: baseline.languages }, baseline)).toBe(false);
  });
});

// Correction 1: professional experience is never assumed.
describe("skill evidence", () => {
  it("starts without an answer", () => {
    expect(newSkill()).toMatchObject({ evidence_type: "", professionally_validated: false });
  });

  it("refuses to serialize a named skill without an answer", () => {
    const draft = { ...emptyDraft(""), candidateName: "Pessoa Ficticia", skills: [{ ...newSkill(), skill: "Go" }] };
    expect(() => toPayload(draft)).toThrow(/Onde/);
  });

  it("saves Trabalho without confirmation as not professionally validated", () => {
    const skill = setEvidenceType({ ...newSkill(), skill: "Go" }, "professional");
    expect(skill).toMatchObject({ evidence_type: "professional", professionally_validated: false });
    expect(confirmProfessional(skill, true).professionally_validated).toBe(true);
  });

  it("only confirms professional validation for Trabalho", () => {
    const study = setEvidenceType({ ...newSkill(), skill: "Go" }, "study");
    expect(confirmProfessional(study, true).professionally_validated).toBe(false);
  });

  it("clears the validation when the type changes, and keeps it while it does not", () => {
    const loaded = toDraft("Pessoa Ficticia", resume, preferences).skills[0]!;
    expect(loaded).toMatchObject({ evidence_type: "professional", professionally_validated: true });
    expect(setEvidenceType(loaded, "professional").professionally_validated).toBe(true);
    const changed = setEvidenceType(loaded, "project");
    expect(changed.professionally_validated).toBe(false);
    expect(setEvidenceType(changed, "professional").professionally_validated).toBe(false);
  });
});
