type Props = { onPick: (sample: string) => void };

export default function EmptyState({ onPick }: Props) {
  const samples = [
    "Summarize key policy differences between A and B.",
    "Find the dosage thresholds mentioned across all docs.",
    "Which case cites Concept X and what is the outcome?",
    "Build a comparison table of methods and datasets."
  ];
  return (
    <div className="card">
      <h3>Welcome to KnowViz</h3>
      <p className="muted" style={{ marginTop: 6 }}>
        Upload PDFs/DOCs, then ask a question. You’ll get a grounded answer with citations and a graph trace of the evidence.
      </p>
      <div className="chip-row">
        {samples.map((s, i) => (
          <button key={i} className="chip" onClick={() => onPick(s)}>{s}</button>
        ))}
      </div>
      <div className="stat-row">
        <div className="stat">
          <div className="stat-num">Top-K</div>
          <div className="stat-cap">Calibrated fusion</div>
        </div>
        <div className="stat">
          <div className="stat-num">A*</div>
          <div className="stat-cap">Budgeted multi-hop</div>
        </div>
        <div className="stat">
          <div className="stat-num">✓</div>
          <div className="stat-cap">Evidence-only decoding</div>
        </div>
      </div>
    </div>
  );
}
