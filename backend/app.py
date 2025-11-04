import os
import uuid
import time
from typing import List, Dict, Any
import sqlite3
from fastapi import FastAPI, UploadFile, File, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .ingest.pipeline import _connect
from fastapi.responses import FileResponse
from .retriever.search import fused_topk
import re
# ✅ use relative imports inside the package
from .config import UPLOAD_DIR
from .models import UploadResp, AskReq, AskResp, CandidateItem, EvidencePack, GraphNode, GraphEdge
from .ingest.pipeline import ingest_commit

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "storage", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
APP_TITLE = "KnowViz Demo API"

app = FastAPI(title=APP_TITLE)

@app.get("/uploads/{doc_id}/download")
def download_upload(doc_id: str):
    # find "{doc_id}_<original name>"
    try_names = [n for n in os.listdir(UPLOAD_DIR) if n.startswith(f"{doc_id}_")]
    if not try_names:
        raise HTTPException(status_code=404, detail="File not found")

    fname = try_names[0]
    fpath = os.path.join(UPLOAD_DIR, fname)
    if not os.path.isfile(fpath):
        raise HTTPException(status_code=404, detail="File not found")

    # strip prefix for download name
    orig = fname.split("_", 1)[1] if "_" in fname else fname
    return FileResponse(
        fpath,
        media_type="application/octet-stream",
        filename=orig,
    )
@app.delete("/uploads/{doc_id}")
def delete_upload(doc_id: str):
    # 1) remove file on disk
    removed = False
    for n in os.listdir(UPLOAD_DIR):
        if n.startswith(f"{doc_id}_"):
            try:
                os.remove(os.path.join(UPLOAD_DIR, n))
                removed = True
            except FileNotFoundError:
                pass

    # 2) remove DB rows for this doc
    conn = _connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM chunks_fts WHERE doc_id=?", (doc_id,))
    cur.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
    cur.execute("DELETE FROM docs WHERE doc_id=?", (doc_id,))
    conn.commit()
    conn.close()

    # NOTE: FAISS index isn’t compacted here (HNSW delete is non-trivial).
    # Stale vectors won’t be returned because we no longer have metadata hits.

    if not removed:
        # keep 200 to make client UX simple, but signal not found
        return {"ok": True, "note": "no file on disk; DB rows removed if present"}

    return {"ok": True}

# CORS: allow your React dev server
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173","http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz():
    return {"status": "ok", "service": APP_TITLE}

@app.post("/upload", response_model=List[UploadResp])
async def upload(files: List[UploadFile] = File(...)):
    """
    Accepts one or more files, saves them, and returns doc_ids.
    Pages is mocked for now.
    """
    results: List[UploadResp] = []
    for f in files:
        doc_id = str(uuid.uuid4())
        save_path = os.path.join(UPLOAD_DIR, f"{doc_id}_{f.filename}")
        content = await f.read()
        with open(save_path, "wb") as out:
            out.write(content)

        # Mock pages; later replace with real PDF page count
        results.append(UploadResp(doc_id=doc_id, pages=1))
    return results

@app.post("/ask", response_model=AskResp)
async def ask(req: AskReq, request: Request):
    """
    Real retrieval + fusion. Generation is still stubbed for now.
    """
    t0 = time.time()

    # K and weights by latency band (tune freely)
    K = 8 if req.latency_band == "fast" else 12 if req.latency_band == "balanced" else 16
    # dynamic weighting by query length and domain
    qlen = len(re.findall(r"[A-Za-z0-9_]+", req.q))
    if qlen <= 2:
        base_alpha = 0.40   # shorter queries: rely more on sparse
    elif qlen <= 6:
        base_alpha = 0.55
    else:
        base_alpha = 0.62

    if req.domain in ("health", "research"):
        base_alpha += 0.03  # semantic-heavy domains

    alpha = max(0.30, min(0.70, base_alpha))
    beta = 1.0 - alpha


    candidates_raw = fused_topk(req.q, K=K, alpha=alpha, beta=beta)

    # Build EvidencePack skeleton: just connect top-2 as a line (we'll replace in Step-5)
    nodes, edges, paths = [], [], []
    for it in candidates_raw[:2]:
        nodes.append(GraphNode(id=it["chunk_id"], type="chunk", label=f"{it['title']}: {it['chunk_id'].split('-')[-1]}"))
    if len(nodes) == 2:
        edges.append(GraphEdge(src=nodes[0].id, dst=nodes[1].id, type="co_occurs", w=0.5))
        paths.append([nodes[0].id, nodes[1].id])

    evidence = EvidencePack(nodes=nodes, edges=edges, paths=paths, coverage=0.0, diversity=0.0)

    # Lightweight grounded "answer": stitch top snippets (placeholder until decoder step)
    bullets = "\n".join([f"- {i+1}. {it['snippet']}" for i, it in enumerate(candidates_raw[:3])])
    answer = (
        f"Here are the most relevant passages I found for your query:\n\n{bullets}\n\n"
        "These are ranked by a calibrated fusion of dense and sparse scores."
    )

    citations = [{"tag": i+1, "node_id": it["chunk_id"], "doc_id": it["doc_id"], "span": [0, 0]}
                 for i, it in enumerate(candidates_raw[:3])]

    timings_ms = {
        "router": 5,
        "retrieval": 0,    # optional: fill from fine-grained timers if you add them
        "fusion": 0,
        "reasoner": 0,
        "decoder": 0,
        "auditors": 0,
        "total": int((time.time() - t0) * 1000),
    }
    plan = {
        "strategy": "hybrid",
        "latency_band": req.latency_band,
        "K_budget": K,
        "alpha": round(alpha, 2),
        "beta": round(beta, 2),
        "index_choice": "FAISS+FTS5",
    }

    # Convert dicts to pydantic model for response
    cand_models = [CandidateItem(**it) for it in candidates_raw]

    return AskResp(
        answer=answer,
        citations=citations,
        candidates=cand_models,
        evidence=evidence,
        timings_ms=timings_ms,
        plan=plan,
        trace_md="# Trace\n- Retrieval: FAISS (dense) + FTS5 (sparse)\n- Fusion: alpha*dense + beta*sparse\n",
    )

from fastapi import HTTPException

@app.get("/uploads")
def list_uploads():
    items = []
    for name in os.listdir(UPLOAD_DIR):
        path = os.path.join(UPLOAD_DIR, name)
        if os.path.isfile(path):
            size = os.path.getsize(path)
            # files are saved as "{doc_id}_{filename}"
            parts = name.split("_", 1)
            doc_id = parts[0]
            filename = parts[1] if len(parts) > 1 else name
            items.append({"doc_id": doc_id, "filename": filename, "size": size})
    # newest first
    items.sort(key=lambda x: x["filename"], reverse=True)
    return {"items": items}

@app.delete("/uploads/{doc_id}")
def delete_upload(doc_id: str):
    found = False
    for name in os.listdir(UPLOAD_DIR):
        if name.startswith(doc_id + "_"):
            os.remove(os.path.join(UPLOAD_DIR, name))
            found = True
    if not found:
        raise HTTPException(status_code=404, detail="doc_id not found")
    return {"ok": True}


@app.post("/ingest/commit")
def ingest_commit_endpoint():
    """
    Scan new uploads, parse→chunk→embed, update SQLite FTS5 and FAISS.
    Returns counts so UI can show a toast.
    """
    stats = ingest_commit()
    return {"ok": True, "stats": stats}

from sqlite3 import Row
from .ingest.pipeline import _connect   # reuse the connector

@app.get("/ingest/status")
def ingest_status():
    conn = _connect()
    conn.row_factory = sqlite3.Row  # add: import sqlite3 at top
    rows = conn.execute("SELECT doc_id, filename, pages, status, created_at FROM docs ORDER BY created_at DESC").fetchall()
    conn.close()
    items = [dict(r) for r in rows]
    return {"items": items}

@app.get("/ingest/status")
def ingest_status():
    conn = _connect()
    rows = conn.execute(
        "SELECT doc_id, filename, status FROM docs ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return {
        "items": [
            {"doc_id": r[0], "filename": r[1], "status": r[2]}
            for r in rows
        ]
    }

