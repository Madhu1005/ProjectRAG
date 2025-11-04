import CytoscapeComponent from "react-cytoscapejs";
import cytoscape from "cytoscape";
import dagre from "cytoscape-dagre";
import { EvidencePack } from "../types";
import { useMemo } from "react";

cytoscape.use(dagre as any);

export default function GraphView({ evidence }: { evidence?: EvidencePack }) {
  const elements = useMemo(() => {
    if (!evidence) return [];
    const nodes = evidence.nodes.map(n => ({ data: { id: n.id, label: n.label, type: n.type } }));
    const edges = evidence.edges.map(e => ({ data: { id: `${e.src}-${e.dst}`, source: e.src, target: e.dst, type: e.type, w: e.w } }));
    return [...nodes, ...edges];
  }, [evidence]);

  if (!evidence) return null;

  const stylesheet = [
    { selector: "node[type='chunk']",  style: { "background-color": "#60a5fa", label: "data(label)", color: "#0f172a", "font-size": 10 } },
    { selector: "node[type='entity']", style: { "background-color": "#34d399", label: "data(label)", color: "#0f172a", "font-size": 10 } },
    { selector: "node[type='claim']",  style: { "background-color": "#f59e0b", label: "data(label)", color: "#0f172a", "font-size": 10 } },
    { selector: "edge", style: { "line-color": "#94a3b8", "target-arrow-shape": "triangle", "target-arrow-color": "#94a3b8", "curve-style": "bezier" } },
  ] as any;

  return (
    <div className="card">
      <h3>Graph Trace</h3>
      <CytoscapeComponent
        elements={elements as any}
        style={{ width: "100%", height: "360px" }}
        layout={{ name: "dagre" }}
        stylesheet={stylesheet}
      />
    </div>
  );
}
