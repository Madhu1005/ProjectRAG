import { useState } from "react";
import { Domain, LatencyBand } from "../types";

export default function QueryBox({ onAsk }: {
  onAsk: (q: string, domain: Domain, band: LatencyBand) => void;
}) {
  const [q, setQ] = useState("");
  const [domain, setDomain] = useState<Domain>("general");
  const [band, setBand] = useState<LatencyBand>("balanced");

  return (
    <div className="card">
      <div className="row" style={{ marginBottom: 8 }}>
        <input
          className="input"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Ask about your documents..."
        />
        <button className="btn" onClick={() => onAsk(q, domain, band)}>Ask</button>
      </div>
      <div className="row">
        <select className="select" value={domain} onChange={(e) => setDomain(e.target.value as Domain)}>
          <option value="general">General</option>
          <option value="legal">Legal</option>
          <option value="health">Health</option>
          <option value="research">Research</option>
        </select>
        <select className="select" value={band} onChange={(e) => setBand(e.target.value as LatencyBand)}>
          <option value="fast">Fast</option>
          <option value="balanced">Balanced</option>
          <option value="thorough">Thorough</option>
        </select>
      </div>
    </div>
  );
}
