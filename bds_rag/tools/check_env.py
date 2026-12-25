import importlib
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ok_all = True


def show(name, ok, detail=""):
    global ok_all
    ok_all &= ok
    print(f"[{'OK ' if ok else 'LỖI'}] {name}" + (f" - {detail}" if detail else ""))


show("Python 3.12", sys.version_info[:2] == (3, 12), sys.version.split()[0])

for mod in ["langgraph", "langchain_core", "FlagEmbedding", "transformers", "qdrant_client",
            "docx", "pymupdf", "openpyxl", "pandas", "yaml", "streamlit", "dotenv"]:
    try:
        m = importlib.import_module(mod)
        show(f"import {mod}", True, getattr(m, "__version__", ""))
    except Exception as e:
        show(f"import {mod}", False, str(e)[:80])

try:
    import torch
    cuda = torch.cuda.is_available()
    detail = f"torch {torch.__version__}"
    if cuda:
        detail += f", {torch.cuda.get_device_name(0)}, sm_{''.join(map(str, torch.cuda.get_device_capability(0)))}"
        x = torch.randn(256, 256, device="cuda")
        _ = (x @ x).sum().item()
    show("CUDA dùng được", cuda, detail)
except Exception as e:
    show("CUDA dùng được", False, str(e)[:120])

try:
    from config import QDRANT_URL
    with urllib.request.urlopen(QDRANT_URL, timeout=3) as r:
        body = r.read().decode()
    show("Qdrant", r.status == 200, f"{QDRANT_URL} {re.search(r'\"version\":\"([^\"]+)', body).group(1)}")
except Exception as e:
    show("Qdrant", False, str(e)[:100])

pat = re.compile(r"(gsk_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{30,}|sk-[A-Za-z0-9]{20,}|AQ\.[A-Za-z0-9_\-]{30,}"
                 r"|environ\[[\"'][A-Z_]*(KEY|TOKEN)[\"']\]\s*=\s*[\"'][^\"']{12,})")
hits = []
for base in [ROOT, ROOT.parent / "dataset" / "RAGdemo"]:
    for f in [*base.rglob("*.py"), *base.rglob("*.ipynb"), *base.rglob("*.pyc")]:
        if ".venv" in f.parts:
            continue
        if pat.search(f.read_bytes().decode("latin-1")):
            hits.append(str(f.relative_to(ROOT.parent)))
show("Không còn API key trong file .py", not hits, ", ".join(hits))

print("\nPHẦN 0:", "ĐẠT" if ok_all else "CHƯA ĐẠT")
sys.exit(0 if ok_all else 1)
