import os

BASE_DIR = os.path.dirname(__file__)
STORAGE_DIR = os.path.join(BASE_DIR, "storage")
UPLOAD_DIR = os.path.join(STORAGE_DIR, "uploads")
SQLITE_PATH = os.path.join(STORAGE_DIR, "sqlite", "knowviz.db")
FAISS_DIR = os.path.join(STORAGE_DIR, "faiss_index")

EMBED_MODEL = os.environ.get("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.dirname(SQLITE_PATH), exist_ok=True)
os.makedirs(FAISS_DIR, exist_ok=True)
