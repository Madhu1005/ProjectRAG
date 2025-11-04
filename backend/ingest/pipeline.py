import os, uuid, json, time, sqlite3, re
from typing import List, Tuple, Dict
import numpy as np
from tqdm import tqdm

from sentence_transformers import SentenceTransformer
import faiss
from pypdf import PdfReader
from docx import Document

from ..config import SQLITE_PATH, UPLOAD_DIR, FAISS_DIR, EMBED_MODEL


# ---------- DB bootstrap ----------

def _connect():
    conn = sqlite3.connect(SQLITE_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    return conn

def ensure_schema():
    conn = _connect()
    cur = conn.cursor()
    # docs catalogue
    cur.execute("""
    CREATE TABLE IF NOT EXISTS docs(
        doc_id TEXT PRIMARY KEY,
        filename TEXT,
        pages INTEGER,
        status TEXT,
        created_at REAL
    );
    """)
    # chunks store (for metadata); text is duplicated in FTS for simplicity
    cur.execute("""
    CREATE TABLE IF NOT EXISTS chunks(
        id TEXT PRIMARY KEY,
        doc_id TEXT,
        title TEXT,
        section TEXT,
        tokens INTEGER,
        FOREIGN KEY(doc_id) REFERENCES docs(doc_id)
    );
    """)
    # FTS5 index holding the actual text; 'id' and 'doc_id' unindexed metadata
    cur.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
        id UNINDEXED,
        doc_id UNINDEXED,
        text,
        tokenize = 'porter'
    );
    """)
    # simple flag that we built FAISS against which rowcount
    cur.execute("""
    CREATE TABLE IF NOT EXISTS faiss_meta(
        key TEXT PRIMARY KEY,
        value TEXT
    );
    """)
    conn.commit()
    conn.close()

# ---------- FAISS I/O helpers ----------

def faiss_paths():
    os.makedirs(FAISS_DIR, exist_ok=True)
    return (
        os.path.join(FAISS_DIR, "index.faiss"),
        os.path.join(FAISS_DIR, "ids.json"),
    )

def load_faiss():
    idx_path, ids_path = faiss_paths()
    if not os.path.exists(idx_path) or not os.path.exists(ids_path):
        return None, []
    index = faiss.read_index(idx_path)
    with open(ids_path, "r", encoding="utf-8") as f:
        ids = json.load(f)
    return index, ids

def save_faiss(index, ids):
    idx_path, ids_path = faiss_paths()
    faiss.write_index(index, idx_path)
    with open(ids_path, "w", encoding="utf-8") as f:
        json.dump(ids, f)

# ---------- Parsers ----------

def parse_txt(path: str) -> Tuple[str, int]:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    return text, 1

def parse_pdf(path: str) -> Tuple[str, int]:
    reader = PdfReader(path)
    pages = len(reader.pages)
    text = []
    for p in reader.pages:
        try:
            text.append(p.extract_text() or "")
        except Exception:
            text.append("")
    return "\n\n".join(text), pages

def parse_docx(path: str) -> Tuple[str, int]:
    doc = Document(path)
    paras = [p.text for p in doc.paragraphs]
    return "\n".join(paras), 1

def load_text(path: str) -> Tuple[str, int]:
    low = path.lower()
    if low.endswith(".pdf"):
        return parse_pdf(path)
    if low.endswith(".docx"):
        return parse_docx(path)
    return parse_txt(path)

# ---------- Chunking (dynamic-ish) ----------

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
def approx_tokens(s: str) -> int:
    # very light token proxy
    return max(1, int(len(s.split()) * 1.0))

def chunk_text(text: str, target_tokens=180, max_tokens=240, overlap_tokens=40) -> List[str]:
    # split paragraphs, then sentences; build windows near target size
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    chunks = []
    buf, buf_tok = [], 0

    def flush(buf):
        if not buf: return
        s = " ".join(buf).strip()
        if s: chunks.append(s)

    for para in paras:
        sents = _SENT_SPLIT.split(para)
        for s in sents:
            t = approx_tokens(s)
            if buf_tok + t <= target_tokens:
                buf.append(s); buf_tok += t
            else:
                # flush current
                flush(buf)
                # start new with overlap from tail
                if chunks and overlap_tokens > 0:
                    tail = " ".join(buf)[-overlap_tokens*6:]  # approx chars for overlap
                    if tail:
                        chunks[-1] = (chunks[-1] + " " + tail).strip()
                buf, buf_tok = [s], t
            if buf_tok >= max_tokens:
                flush(buf)
                buf, buf_tok = [], 0
    flush(buf)
    return chunks

# ---------- Embedding + FAISS ----------

class Embedder:
    _model = None

    @classmethod
    def get(cls):
        if cls._model is None:
            cls._model = SentenceTransformer(EMBED_MODEL)
        return cls._model

# (Optional/legacy; now unused)
def build_faiss(vectors: np.ndarray, ids: List[str]):
    dim = vectors.shape[1]
    index = faiss.IndexHNSWFlat(dim, 32)  # HNSW default; fast + good recall
    index.hnsw.efConstruction = 200
    index.add(vectors.astype("float32"))
    faiss.write_index(index, os.path.join(FAISS_DIR, "index.faiss"))
    with open(os.path.join(FAISS_DIR, "ids.json"), "w", encoding="utf-8") as f:
        json.dump(ids, f)
    return index

# ---------- Ingest pipeline ----------

def _already_registered(conn, doc_id: str) -> bool:
    row = conn.execute("SELECT 1 FROM docs WHERE doc_id=?", (doc_id,)).fetchone()
    return row is not None

def scan_uploads() -> List[Tuple[str, str]]:
    items = []
    for name in os.listdir(UPLOAD_DIR):
        path = os.path.join(UPLOAD_DIR, name)
        if not os.path.isfile(path): 
            continue
        parts = name.split("_", 1)
        if len(parts) < 2:
            # old or unexpected naming; skip
            continue
        doc_id, filename = parts[0], parts[1]
        items.append((doc_id, path))
    return items

def ingest_commit() -> Dict:
    ensure_schema()
    conn = _connect()
    cur = conn.cursor()

    to_process = []
    for doc_id, path in scan_uploads():
        if not _already_registered(conn, doc_id):
            to_process.append((doc_id, path))

    if not to_process:
        conn.close()
        return {"added_docs": 0, "added_chunks": 0, "built_faiss": False}

    # parse + chunk + store
    all_texts, all_ids = [], []
    added_docs, added_chunks = 0, 0

    for doc_id, path in tqdm(to_process, desc="Ingest"):
        try:
            text, pages = load_text(path)
        except Exception as e:
            print(f"[WARN] Failed to parse {path}: {e}")
            continue

        chunks = chunk_text(text)

        # Set status to "indexing" when inserting the doc
        base = os.path.basename(path)
        orig_filename = base.split("_", 1)[1] if "_" in base else base
        cur.execute(
            "INSERT INTO docs(doc_id, filename, pages, status, created_at) VALUES (?,?,?,?,?)",
            (doc_id, orig_filename, pages, "indexing", time.time())
        )
        added_docs += 1

        for i, ch in enumerate(chunks):
            chunk_id = f"{doc_id}-{i+1}"
            toks = approx_tokens(ch)
            cur.execute("INSERT INTO chunks(id, doc_id, title, section, tokens) VALUES (?,?,?,?,?)",
                        (chunk_id, doc_id, None, None, toks))
            cur.execute("INSERT INTO chunks_fts(id, doc_id, text) VALUES (?,?,?)",
                        (chunk_id, doc_id, ch))
            all_texts.append(ch)
            all_ids.append(chunk_id)
            added_chunks += 1

        # Flip status to "indexed" after chunk loop for this doc
        cur.execute("UPDATE docs SET status=? WHERE doc_id=?", ("indexed", doc_id))

    conn.commit()

    # embed + update FAISS incrementally
    if all_texts:
        model = Embedder.get()
        vecs = model.encode(
            all_texts,
            batch_size=64,
            show_progress_bar=True,
            convert_to_numpy=True,
            normalize_embeddings=True
        ).astype("float32")

        index, existing_ids = load_faiss()
        dim = vecs.shape[1]

        if index is None:
            # cold start
            index = faiss.IndexHNSWFlat(dim, 32)
            index.hnsw.efConstruction = 200
            index.add(vecs)
            new_ids = all_ids
        else:
            if index.d != dim:
                raise RuntimeError(
                    f"Embedding dimension changed (existing={index.d}, new={dim}). "
                    "Delete faiss_index/ and re-ingest."
                )
            index.add(vecs)
            new_ids = existing_ids + all_ids

        save_faiss(index, new_ids)
        conn.execute(
            "INSERT OR REPLACE INTO faiss_meta(key, value) VALUES (?, ?)",
            ("last_count", str(len(new_ids)))
        )
        conn.commit()

    conn.close()
    return {"added_docs": added_docs, "added_chunks": added_chunks, "built_faiss": bool(all_texts)}
