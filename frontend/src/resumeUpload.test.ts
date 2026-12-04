import { describe, expect, it } from "vitest";
import { RESUME_FILE_ACCEPT, mediaTypeOf, resumeRequest, toBase64 } from "./resumeUpload";

describe("resume file reading", () => {
  it("maps only PDF and DOCX extensions, case-insensitively", () => {
    expect(mediaTypeOf("curriculo.PDF")).toBe("application/pdf");
    expect(mediaTypeOf("cv.ficticio.docx")).toBe(
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    );
    expect(mediaTypeOf("curriculo.doc")).toBeNull();
    expect(mediaTypeOf("curriculo.docm")).toBeNull();
    expect(mediaTypeOf("curriculo")).toBeNull();
    expect(RESUME_FILE_ACCEPT).toBe(".pdf,.docx");
  });

  it("encodes standard base64 across block boundaries", () => {
    for (const size of [0, 1, 2, 3, 0x8000 - 1, 0x8000, 0x8000 + 1, 3 * 0x8000 + 7]) {
      const bytes = Uint8Array.from({ length: size }, (_, index) => (index * 31 + 7) % 256);
      // Reference: one byte at a time, without blocks.
      const reference = btoa(Array.from(bytes, (byte) => String.fromCharCode(byte)).join(""));
      expect(toBase64(bytes)).toBe(reference);
    }
  });

  it("builds the request from the file content and refuses other types", async () => {
    const pdf = new File([new Uint8Array([37, 80, 68, 70, 45])], "curriculo.pdf");
    const text = new File(["Pessoa Ficticia"], "curriculo.txt");

    expect(await resumeRequest(pdf)).toEqual({ media_type: "application/pdf", content_base64: "JVBERi0=" });
    expect(await resumeRequest(text)).toBeNull();
  });
});
