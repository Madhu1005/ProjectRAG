export type LatencyBand = "fast" | "balanced" | "thorough";
export type Domain = "general" | "legal" | "health" | "research";

export interface AskReq {
  q: string;
  domain: Domain;
  latency_band: LatencyBand;
  locale: string;
}

export interface CandidateItem {
  doc_id: string;
  chunk_id: string;
  score_s: number;
  score_d: number;
  fused: number;
  title?: string;
  snippet?: string;
}

export interface GraphNode {
  id: string;
  type: "chunk" | "entity" | "claim";
  label: string;
}

export interface GraphEdge {
  src: string;
  dst: string;
  type: "mentions" | "cites" | "co_occurs" | "entails";
  w: number;
}

export interface EvidencePack {
  nodes: GraphNode[];
  edges: GraphEdge[];
  paths: string[][];
  coverage: number;
  diversity: number;
}

export interface AskResp {
  answer: string;
  citations: Array<Record<string, any>>;
  candidates: CandidateItem[];
  evidence: EvidencePack;
  timings_ms: Record<string, number>;
  plan: Record<string, any>;
  trace_md: string;
}

export interface UploadResp {
  doc_id: string;
  pages: number;
}

export interface UploadItem {
  doc_id: string;
  filename: string;
  size: number;
}
export interface UploadListResp {
  items: UploadItem[];
}
