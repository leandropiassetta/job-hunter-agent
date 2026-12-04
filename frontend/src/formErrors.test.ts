import { describe, expect, it } from "vitest";
import { errorProps, jobFieldErrors, profileFieldErrors } from "./formErrors";

describe("jobFieldErrors", () => {
  it("names each missing required field of the pasted job", () => {
    expect(jobFieldErrors({ title: " ", company: "Empresa Exemplo", description: "" })).toEqual({
      title: "Informe o título da vaga.",
      description: "Informe a descrição da vaga.",
    });
  });

  it("is empty when the required fields are filled", () => {
    expect(jobFieldErrors({ title: "Dev", company: "Empresa Exemplo", description: "Texto" })).toEqual({});
  });
});

describe("profileFieldErrors", () => {
  const experience = { key: "row-a", employer: "", role: "", startYear: "" };

  it("requires the resume name", () => {
    expect(profileFieldErrors({ candidateName: "  ", experiences: [], skills: [] })).toEqual({
      candidateName: "Informe seu nome como aparece no currículo.",
    });
  });

  it("ignores an experience row that is still blank", () => {
    expect(profileFieldErrors({ candidateName: "Pessoa Ficticia", experiences: [experience], skills: [] })).toEqual({});
  });

  it("names each missing field of a started experience by its row", () => {
    expect(
      profileFieldErrors({
        candidateName: "Pessoa Ficticia",
        experiences: [{ ...experience, employer: "Empresa Exemplo" }],
        skills: [],
      }),
    ).toEqual({
      "row-a:role": "Informe o cargo desta experiência.",
      "row-a:startYear": "Informe o ano de início desta experiência.",
    });
  });
});

describe("skill evidence errors", () => {
  it("asks where each named skill was used, ignoring blank rows", () => {
    expect(
      profileFieldErrors({
        candidateName: "Pessoa Ficticia",
        experiences: [],
        skills: [
          { key: "s1", skill: "Go", evidence_type: "" },
          { key: "s2", skill: "  ", evidence_type: "" },
          { key: "s3", skill: "Python", evidence_type: "study" },
        ],
      }),
    ).toEqual({ "s1:evidence": "Escolha onde você usou esta competência." });
  });
});

describe("errorProps", () => {
  it("marks the control invalid and links it to its message", () => {
    expect(errorProps({ title: "Informe o título da vaga." }, "title", "f1")).toEqual({
      "aria-invalid": true,
      "aria-describedby": "f1-title-error",
    });
  });

  it("keeps an existing description and adds nothing for a valid field", () => {
    expect(errorProps({}, "title", "f1", "help")).toEqual({ "aria-describedby": "help" });
    expect(errorProps({ title: "x" }, "title", "f1", "help")).toEqual({
      "aria-invalid": true,
      "aria-describedby": "help f1-title-error",
    });
  });
});
