import { useEffect, useState } from "react";
import { api } from "../lib/api";

type Props = {
  expanded: boolean;
  onToggle: () => void;
  refreshKey: number;
  onSelect?: (doc_id: string) => void; // kept for compatibility but not used on click anymore
};

type StatusItem = {
  doc_id: string;
  filename: string; // now shows the clean original filename
  status: "indexing" | "indexed" | "error" | string;
};

export default function Sidebar({ expanded, onToggle, refreshKey }: Props) {
  const [items, setItems] = useState<StatusItem[]>([]);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get<{ items: StatusItem[] }>("/ingest/status");
      setItems(res.data.items || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 2000);
    return () => clearInterval(t);
  }, [refreshKey]);

  const onDelete = async (doc_id: string) => {
    await api.delete(`/uploads/${doc_id}`);
    load();
  };

  const onClickItem = async (it: StatusItem) => {
    const ok = window.confirm(`Download "${it.filename}" to your device?`);
    if (!ok) return;

    // important: responseType 'blob'
    const resp = await api.get(`/uploads/${it.doc_id}/download`, { responseType: "blob" });

    // create a file from the blob and trigger save
    const url = window.URL.createObjectURL(new Blob([resp.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = it.filename || "download";
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
    };


  const dotColor = (s: StatusItem["status"]) =>
    s === "indexed" ? "#22c55e" :
    s === "indexing" ? "#3b82f6" :
    s === "error" ? "#ef4444" : "#7c3aed";

  return (
    <aside className={`sidebar ${expanded ? "" : "collapsed"}`}>
      <div className="sidebar-header">
        <strong>Docs</strong>
        <button className="sidebar-toggle" onClick={onToggle}>{expanded ? "‹" : "›"}</button>
      </div>

      {expanded && (
        <>
          <div className="muted" style={{ marginTop: 6 }}>
            {loading ? "Loading..." : `${items.length} file(s)`}
          </div>
          <div className="list">
            {items.map((it) => (
              <div
                className="doc-item"
                key={it.doc_id}
                onClick={() => onClickItem(it)}
                title={`Click to download ${it.filename}`}
                style={{ cursor: "pointer" }}
              >
                <div className="doc-dot" style={{ background: dotColor(it.status) }} />
                <div className="doc-title" title={it.filename}>{it.filename}</div>
                <span className="muted" style={{ marginLeft: 6 }}>{it.status}</span>
                <button
                  className="doc-x"
                  title="Remove"
                  onClick={(e) => { e.stopPropagation(); onDelete(it.doc_id); }}
                >
                  ×
                </button>
              </div>
            ))}
            {!items.length && (
              <div className="muted" style={{ marginTop: 8 }}>
                No files yet. Upload above.
              </div>
            )}
          </div>
        </>
      )}
    </aside>
  );
}
