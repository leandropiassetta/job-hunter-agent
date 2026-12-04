import { type ChangeEvent, useState } from "react";
import { type ApiClient, UnauthorizedError } from "../api";
import { RESUME_FILE_ACCEPT, resumeRequest } from "../resumeUpload";
import type { ResumeTextResponse } from "../types";

interface Props {
  client: ApiClient;
  currentText: string;
  onUse: (text: string) => void;
  onError: (error: unknown) => void;
}

/**
 * Sends a PDF or DOCX to the local text extraction and shows the result for
 * review. Nothing is saved here: the text only replaces the resume text field
 * when the user chooses so, and the profile is saved by the form.
 */
export function ResumeUpload({ client, currentText, onUse, onError }: Props) {
  const [busy, setBusy] = useState(false);
  const [preview, setPreview] = useState<ResumeTextResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const choose = async (event: ChangeEvent<HTMLInputElement>) => {
    const input = event.currentTarget;
    const file = input.files?.[0];
    input.value = "";
    if (!file) return;
    setPreview(null);
    setMessage(null);
    const request = await resumeRequest(file);
    if (request === null) {
      setMessage("Envie um arquivo PDF ou DOCX.");
      return;
    }
    setBusy(true);
    try {
      setPreview(await client.extractResumeText(request));
    } catch (error) {
      if (error instanceof UnauthorizedError) onError(error);
      setMessage(error instanceof Error ? error.message : "Não foi possível extrair o texto.");
    } finally {
      setBusy(false);
    }
  };

  const use = () => {
    if (!preview) return;
    if (
      currentText.trim() &&
      !window.confirm("Substituir o texto atual do currículo pelo texto extraído?")
    ) {
      return;
    }
    onUse(preview.text);
    setPreview(null);
    setMessage("Texto aplicado ao currículo. Confira, corrija e salve o perfil.");
  };

  return (
    <div className="resume-upload">
      <label className="field">
        <span>
          Enviar currículo <span className="optional">PDF ou DOCX, até 2 MB</span>
        </span>
        <input
          type="file"
          accept={RESUME_FILE_ACCEPT}
          disabled={busy}
          onChange={(event) => void choose(event)}
          aria-describedby="resume-upload-help"
        />
        <small id="resume-upload-help">
          O texto é extraído nesta máquina, sem IA. Confira e corrija o texto antes de salvar. O
          arquivo não é guardado.
        </small>
      </label>
      {busy && <p role="status">Extraindo o texto…</p>}
      {message && <p role="status">{message}</p>}
      {preview && (
        <div className="resume-preview">
          <label className="field">
            <span>
              Texto extraído ({preview.media_type === "application/pdf" ? "PDF" : "DOCX"}
              {preview.page_count !== null
                ? `, ${preview.page_count} ${preview.page_count === 1 ? "página" : "páginas"}`
                : ""}
              )
            </span>
            <textarea readOnly rows={8} value={preview.text} />
          </label>
          <div className="form-actions">
            <button type="button" className="button button-primary" onClick={use}>
              Usar este texto
            </button>
            <button type="button" className="button button-quiet" onClick={() => setPreview(null)}>
              Descartar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
