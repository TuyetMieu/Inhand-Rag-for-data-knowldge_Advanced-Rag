import json
import os
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import LLM_BASE_URL, QDRANT_URL


def _get(url, timeout=3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def dich_vu():
    out = []
    try:
        st, body = _get(LLM_BASE_URL.rsplit("/v1", 1)[0] + "/health")
        out.append({"ten": "LLM (llama-server)", "ok": st == 200, "chi_tiet": body.strip()[:60]})
    except Exception as e:
        out.append({"ten": "LLM (llama-server)", "ok": False, "chi_tiet": type(e).__name__})
    try:
        st, _ = _get(QDRANT_URL.rstrip("/") + "/healthz")
        cols = {}
        for c in ("luat", "hoso"):
            _, b = _get(f"{QDRANT_URL.rstrip('/')}/collections/{c}")
            cols[c] = json.loads(b)["result"]["points_count"]
        out.append({"ten": "Qdrant", "ok": st == 200, "chi_tiet": ", ".join(f"{k}: {v:,} điểm".replace(",", ".")
                                                                           for k, v in cols.items())})
    except Exception as e:
        out.append({"ten": "Qdrant", "ok": False, "chi_tiet": type(e).__name__})
    try:
        from db import truy_van as q
        n = q._q("SELECT count(*) AS n FROM khach_hang")[0]["n"]
        out.append({"ten": "PostgreSQL", "ok": True, "chi_tiet": f"{n} khách"})
    except Exception as e:
        out.append({"ten": "PostgreSQL", "ok": False, "chi_tiet": type(e).__name__})
    return out


def tai_nguyen():
    import psutil
    vm = psutil.virtual_memory()
    kq = {"ram_trong_gb": round(vm.available / 2**30, 1), "ram_tong_gb": round(vm.total / 2**30, 1),
          "gpu_dung_mb": None, "gpu_tong_mb": None}
    try:
        s = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=5,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip().split(",")
        kq["gpu_dung_mb"], kq["gpu_tong_mb"] = int(s[0]), int(s[1])
    except Exception:
        pass
    return kq
