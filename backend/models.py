from pydantic import BaseModel
from typing import List, Optional, Literal, Dict, Any

class UploadResp(BaseModel):
    doc_id: str
    pages: int

class AskReq(BaseModel):
    q: str
    domain: Literal["general","legal","health","research"] = "general"
    latency_band: Literal["fast","balanced","thorough"] = "balanced"
    locale: str = "en-IN"

class CandidateItem(BaseModel):
    doc_id: str
    chunk_id: str
    score_s: float = 0.0
    score_d: float = 0.0
    fused: float = 0.0
    title: Optional[str] = None
    snippet: Optional[str] = None

class GraphNode(BaseModel):
    id: str
    type: Literal["chunk","entity","claim"]
    label: str

class GraphEdge(BaseModel):
    src: str
    dst: str
    type: Literal["mentions","cites","co_occurs","entails"]
    w: float

class EvidencePack(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    paths: List[List[str]]
    coverage: float
    diversity: float

class AskResp(BaseModel):
    answer: str
    citations: List[Dict[str, Any]]
    candidates: List[CandidateItem]
    evidence: EvidencePack
    timings_ms: Dict[str, int]
    plan: Dict[str, Any]
    trace_md: str
