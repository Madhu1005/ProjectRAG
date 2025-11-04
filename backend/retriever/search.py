# backend/retriever/search.py
from __future__ import annotations
import os, re, json, sqlite3
from typing import Dict, List, Tuple

import numpy as np
import faiss

from ..ingest.pipeline import _connect, Embedder, load_faiss
from ..config import FAISS_DIR

# ---------- helpers ----------

def _normalize(score_map: Dict[str, float]) -> Dict[str, float]:
    if not score_map:
        return {}
    v = np.array(list(score_map.values()), dtype=float)
    lo, hi = float(v.min()), float(v.max())
    if hi - lo < 1e-9:
        return {k: 0.5 for k in score_map}
    return {k: (s - lo) / (hi - lo) for k, s in score_map.items()}

def _fts_query(q: str) -> str:
    # tokens joined by AND; very light sanitization
    toks = re.findall(r"[A-Za-z0-9_]+", q.lower())
    return " AND ".join(toks) if toks else q

# ---------- sparse (FTS5) ----------

def _tokset(text: str) -> set:
    return set(re.findall(r"[a-z0-9]+", text.lower()))

def search_sparse(q: str, topn: int = 50) -> List[Tuple[str, str, float, str]]:
    conn = _connect()
    cur = conn.cursor()
    fts_q = _fts_query(q)
    out: List[Tuple[str, str, float, str]] = []

    try:
        # Try native bm25 if present
        rows = cur.execute(
            """
            SELECT id, doc_id, bm25(chunks_fts) AS bm,
                   snippet(chunks_fts, 0, '[', ']', ' … ', 8) AS snip
            FROM chunks_fts
            WHERE chunks_fts MATCH ?
            ORDER BY bm
            LIMIT ?;
            """,
            (fts_q, topn),
        ).fetchall()
        out = [(rid, did, 1.0 / (1.0 + float(bm)), snip) for rid, did, bm, snip in rows]
        conn.close()
        return out
    except sqlite3.OperationalError:
        # No bm25() available – fall back to keyword overlap
        pass

    # Fallback path: rank by overlap of query tokens with chunk text
    rows = cur.execute(
        """
        SELECT id, doc_id, text
        FROM chunks_fts
        WHERE chunks_fts MATCH ?
        LIMIT ?;
        """,
        (fts_q, topn * 3),  # overfetch, we’ll rank in Python
    ).fetchall()
    conn.close()

    qset = _tokset(q)
    scored = []
    for rid, did, text in rows:
        tset = _tokset(text or "")
        if not tset:
            continue
        overlaps = len(qset & tset)
        denom = (len(tset) ** 0.5)  # light length norm
        score = overlaps / max(1.0, denom)
        snip = (text or "")[:240]
        scored.append((rid, did, float(score), snip))

    scored.sort(key=lambda x: x[2], reverse=True)
    return scored[:topn]


# ---------- dense (FAISS) ----------

def _cos_from_l2(dist_sq: float) -> float:
    # For unit-norm vectors: ||a-b||^2 = 2 - 2*cos
    return max(0.0, min(1.0, 1.0 - float(dist_sq) / 2.0))

def search_dense(q: str, topn: int = 50) -> List[Tuple[str, float]]:
    index, ids = load_faiss()
    if index is None:
        return []
    emb = Embedder.get().encode([q], convert_to_numpy=True, normalize_embeddings=True).astype("float32")
    D, I = index.search(emb, topn)
    res: List[Tuple[str, float]] = []
    for d, i in zip(D[0], I[0]):
        if int(i) < 0:
            continue
        res.append((ids[int(i)], _cos_from_l2(float(d))))
    return res

# ---------- meta (title/snippet) ----------

def fetch_meta(chunk_ids: List[str]) -> Dict[str, Tuple[str, str, str]]:
    if not chunk_ids:
        return {}
    conn = _connect()
    qmarks = ",".join("?" * len(chunk_ids))
    rows = conn.execute(
        f"""
        SELECT c.id,
               COALESCE(c.doc_id, '')        AS doc_id,
               COALESCE(d.filename, c.doc_id) AS filename,
               COALESCE(substr(f.text, 1, 240), '') AS snip
        FROM chunks c
        LEFT JOIN chunks_fts f ON f.id = c.id
        LEFT JOIN docs d       ON d.doc_id = c.doc_id
        WHERE c.id IN ({qmarks});
        """,
        chunk_ids,
    ).fetchall()
    conn.close()
    out: Dict[str, Tuple[str, str, str]] = {}
    for cid, did, fn, snip in rows:
        out[cid] = (did, fn, snip)
    return out


# ---------- fusion ----------

def fused_topk(q: str, K: int = 8, alpha: float = 0.55, beta: float = 0.45):
    """
    alpha weights dense, beta weights sparse (alpha + beta = 1).
    """
    s_rows = search_sparse(q, topn=max(50, K * 4))
    d_rows = search_dense(q, topn=max(50, K * 4))

    s_map = {cid: sc for cid, _, sc, _ in s_rows}
    d_map = {cid: sc for cid, sc in d_rows}

    s_norm = _normalize(s_map)
    d_norm = _normalize(d_map)

    all_ids = list(set(list(s_norm.keys()) + list(d_norm.keys())))
    fused = {cid: alpha * d_norm.get(cid, 0.0) + beta * s_norm.get(cid, 0.0) for cid in all_ids}
    top = sorted(fused.items(), key=lambda x: x[1], reverse=True)[:K]

    meta = fetch_meta([cid for cid, _ in top])
    items = []
    for cid, fz in top:
        did, filename, snip = meta.get(cid, ("?", "?", ""))
        items.append({
            "doc_id": did,
            "chunk_id": cid,
            "score_s": s_norm.get(cid, 0.0),
            "score_d": d_norm.get(cid, 0.0),
            "fused": fz,
            "title": filename,
            "snippet": snip,
        })
    return items

