export default function StageTimings({ t }: { t?: Record<string, number> }) {
  if (!t) return null;
  const keys = ["router","retrieval","fusion","reasoner","decoder","auditors","total"];
  return (
    <div className="card">
      <h3>Timings (ms)</h3>
      <div className="row" style={{ flexWrap: "wrap", gap: 12 }}>
        {keys.map(k => (
          <div key={k} style={{ textAlign: "center" }}>
            <div className="muted">{k}</div>
            <div style={{ fontWeight: 600 }}>{t[k]}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
