import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import LLAMA_EXE, LLM_BASE_URL, LLM_GGUF, LLM_MODEL

OUT = os.path.join(ROOT, "data", "llm")
PID = os.path.join(OUT, "llama_server.pid")
CTX = 16384
ARGS = ["-m", LLM_GGUF, "--device", "CUDA0", "-ngl", "99", "-c", str(CTX), "--reasoning", "off",
        "--host", "127.0.0.1", "--port", LLM_BASE_URL.rsplit(":", 1)[1].split("/")[0], "--alias", LLM_MODEL, "-np", "1",
        "--n-cpu-moe", "99", "--moe-cache-mib", "1500", "--lazy-mode", "on", "-ot", "per_layer_token_embd=CPU",
        "-fa", "off", "--load-mode", "none", "-t", "8"]
RAM_CAN_E_GB = 26


def ram_trong_gb():
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("tpage", ctypes.c_ulonglong), ("apage", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ext", ctypes.c_ulonglong)]
    m = M(); m.l = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return min(m.avail, m.apage) / 2 ** 30


def song():
    try:
        with urllib.request.urlopen(LLM_BASE_URL.rsplit("/v1", 1)[0] + "/health", timeout=3) as r:
            return json.loads(r.read()).get("status") == "ok"
    except Exception:
        return False


def bat(doi=300):
    if song():
        print("llama-server đã chạy sẵn")
        return
    os.makedirs(OUT, exist_ok=True)
    duong_log = os.path.join(OUT, "llama_server.log")
    log = open(duong_log, "w", encoding="utf-8")
    ram = ram_trong_gb()
    print(f"cấu hình E (RAM trống {ram:.1f} GB)")
    if ram < RAM_CAN_E_GB:
        print(f"CẢNH BÁO: RAM trống {ram:.1f} GB < {RAM_CAN_E_GB} GB cấu hình E cần; vẫn bật E (có thể sập hoặc "
              "phải dùng file hoán đổi, chậm hơn)")
    p = subprocess.Popen([LLAMA_EXE] + ARGS, stdout=log, stderr=subprocess.STDOUT,
                         creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                         | getattr(subprocess, "CREATE_NO_WINDOW", 0))
    open(PID, "w").write(str(p.pid))
    t0 = time.time()
    while time.time() - t0 < doi:
        if p.poll() is not None:
            log.close()
            duoi = open(duong_log, encoding="utf-8", errors="replace").read().splitlines()[-20:]
            raise SystemExit(f"llama-server cấu hình E thoát (mã {p.returncode}); 20 dòng cuối {duong_log}:\n"
                             + "\n".join(duoi))
        if song():
            print(f"llama-server sẵn sàng sau {time.time() - t0:.0f}s (pid {p.pid})")
            return
        time.sleep(2)
    raise SystemExit("quá thời gian chờ llama-server")


def tat():
    if os.path.exists(PID):
        pid = int(open(PID).read())
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        os.remove(PID)
        print("đã tắt llama-server pid", pid)


if __name__ == "__main__":
    tat() if "--tat" in sys.argv else bat()
