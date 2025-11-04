import { CandidateItem } from "../types";

export default function EvidenceTable({ items }: { items: CandidateItem[] }) {
  if (!items?.length) return null;
  return (
    <div className="card">
      <h3>Top-K Evidence</h3>
      <table className="table">
        <thead>
          <tr>
            <th>Doc</th><th>Chunk</th><th>BM25</th><th>Dense</th><th>Fused</th>
          </tr>
        </thead>
        <tbody>
          {items.map(r => (
            <tr key={r.chunk_id}>
              <td>{r.title || r.doc_id}</td>
              <td>{r.chunk_id}</td>
              <td>{r.score_s.toFixed(2)}</td>
              <td>{r.score_d.toFixed(2)}</td>
              <td><strong>{r.fused.toFixed(2)}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
