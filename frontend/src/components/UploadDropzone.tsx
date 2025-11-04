import { useRef, useState } from "react";
import { api } from "../lib/api";
import { UploadResp } from "../types";

export default function UploadDropzone({ onUploaded }: { onUploaded?: () => void }) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [status, setStatus] = useState<string>("");

  const onFiles = async (files: FileList | null) => {
    if (!files || !files.length) return;

    try {
      const form = new FormData();
      Array.from(files).forEach((f) => form.append("files", f));

      setStatus("Uploading…");
      const res = await api.post<UploadResp[]>("/upload", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setStatus(`Uploaded ${res.data.length} file(s). Indexing…`);

      // 1) kick off ingest/commit (builds FAISS incrementally + flips statuses)
      await api.post("/ingest/commit");

      // 2) notify parent to refresh UI (sidebar, lists, etc.)
      onUploaded?.();

      setStatus("Indexed ✓");
    } catch (err: any) {
      console.error(err);
      setStatus(err?.response?.data?.detail || "Upload or indexing failed");
    }
  };

  return (
    <div className="card">
      <div
        className="drop"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); onFiles(e.dataTransfer.files); }}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          style={{ display: "none" }}
          onChange={(e) => onFiles(e.target.files)}
        />
        <div>Click to upload or drop files</div>
        <div className="muted">PDF, DOCX, TXT for demo</div>
        {status && <div className="status">{status}</div>}
      </div>
    </div>
  );
}
