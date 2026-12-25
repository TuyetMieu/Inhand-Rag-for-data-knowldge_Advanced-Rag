import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _p(key: str, default: str) -> Path:
    p = Path(os.getenv(key, default))
    return p if p.is_absolute() else ROOT / p


DATASET_DIR = _p("DATASET_DIR", str(ROOT.parent / "dataset"))
SQLITE_PATH = _p("SQLITE_PATH", "data/bds.sqlite")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-m3")
RERANK_MODEL = os.getenv("RERANK_MODEL", "AITeamVN/Vietnamese_Reranker")
DEVICE = os.getenv("DEVICE", "cuda")
LLM_PROVIDER = os.getenv("LLM_PROVIDER") or "llama_cpp"
LLM_MODEL = os.getenv("LLM_MODEL") or "q4"
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or "http://127.0.0.1:8080/v1"
LLM_GGUF = os.getenv("LLM_GGUF") or "D:/models/Qwen4-35B-A3B-GGUF/UD-IQ4_XS/Qwen4-35B-A3B-UD-IQ4_XS-00001-of-00002.gguf"
LLAMA_EXE = os.getenv("LLAMA_EXE") or "D:/tools/llama.cpp-cuda/llama-server.exe"
NGAY_CHOT_DU_LIEU = os.getenv("NGAY_CHOT_DU_LIEU", "2028-06-30")
POSTGRES_URL = os.getenv("POSTGRES_URL", "")
POSTGRES_URL_DOC = os.getenv("POSTGRES_URL_DOC", "")


def long_path(p) -> str:
    s = str(Path(p).resolve())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s
