export default function TracePanel({ trace }: { trace?: string }) {
  if (!trace) return null;
  return (
    <div className="card">
      <h3>Trace</h3>
      <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{trace}</pre>
    </div>
  );
}
