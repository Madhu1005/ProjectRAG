import ReactMarkdown from "react-markdown";

export default function Answer({ answer, citations }: {
  answer?: string; citations?: Array<Record<string, any>>;
}) {
  if (!answer) return null;
  return (
    <div className="card">
      <h3>Answer</h3>
      <ReactMarkdown>{answer}</ReactMarkdown>
      {citations && citations.length > 0 && (
        <div style={{ marginTop: 8 }}>
          {citations.map((c, i) => (
            <span key={i} className="badge">[{c.tag}] {c.doc_id}</span>
          ))}
        </div>
      )}
    </div>
  );
}
