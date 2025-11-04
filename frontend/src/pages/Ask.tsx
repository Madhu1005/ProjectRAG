import { useState } from "react";
import Sidebar from "../components/Sidebar";
import UploadDropzone from "../components/UploadDropzone";
import QueryBox from "../components/QueryBox";
import EmptyState from "../components/EmptyState";
import Answer from "../components/Answer";
import EvidenceTable from "../components/EvidenceTable";
import GraphView from "../components/GraphView";
import StageTimings from "../components/StageTimings";
import TracePanel from "../components/TracePanel";
import { api } from "../lib/api";
import { AskReq, AskResp, Domain, LatencyBand } from "../types";

export default function AskPage() {
  const [resp, setResp] = useState<AskResp | null>(null);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(true);
  const [refreshKey, setRefreshKey] = useState(0);

  const onAsk = async (q: string, domain: Domain, band: LatencyBand) => {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const body: AskReq = { q, domain, latency_band: band, locale: "en-IN" };
      const r = await api.post<AskResp>("/ask", body);
      setResp(r.data);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="layout">
      <Sidebar
        expanded={expanded}
        onToggle={() => setExpanded((e) => !e)}
        refreshKey={refreshKey}
      />

      <div className="main">
        {/* uploader + query box row (full width) */}
        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <UploadDropzone onUploaded={() => setRefreshKey((x) => x + 1)} />
        </div>
        <div className="card" style={{ gridColumn: "1 / -1" }}>
          <QueryBox onAsk={onAsk} />
          {loading && <div className="muted" style={{ marginTop: 8 }}>Thinking...</div>}
        </div>

        {/* before first answer, show a classy empty state */}
        {!resp && <div className="card" style={{ gridColumn: "1 / -1" }}><EmptyState onPick={(s) => onAsk(s, "general", "balanced")} /></div>}

        {/* after answer, show the panels */}
        {resp && (
          <>
            <Answer answer={resp.answer} citations={resp.citations} />
            <EvidenceTable items={resp.candidates || []} />
            <GraphView evidence={resp.evidence} />
            <StageTimings t={resp.timings_ms} />
            <TracePanel trace={resp.trace_md} />
          </>
        )}
      </div>
    </div>
  );
}
