// Reading a resume file for the text extraction of ADR-0025. The server
// enforces every limit; the browser only maps the extension and encodes bytes.
import type { ResumeMediaType, ResumeTextRequest } from "./types";

const MEDIA_TYPES: Record<string, ResumeMediaType> = {
  ".pdf": "application/pdf",
  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
};

export const RESUME_FILE_ACCEPT = Object.keys(MEDIA_TYPES).join(",");

export function mediaTypeOf(fileName: string): ResumeMediaType | null {
  const dot = fileName.lastIndexOf(".");
  return dot < 0 ? null : (MEDIA_TYPES[fileName.slice(dot).toLowerCase()] ?? null);
}

// Standard base64 in blocks, without spreading the whole file into arguments.
export function toBase64(bytes: Uint8Array): string {
  const BLOCK = 0x8000;
  let binary = "";
  for (let start = 0; start < bytes.length; start += BLOCK) {
    binary += String.fromCharCode(...bytes.subarray(start, start + BLOCK));
  }
  return btoa(binary);
}

export async function resumeRequest(file: File): Promise<ResumeTextRequest | null> {
  const mediaType = mediaTypeOf(file.name);
  if (mediaType === null) return null;
  const bytes = new Uint8Array(await file.arrayBuffer());
  return { media_type: mediaType, content_base64: toBase64(bytes) };
}
