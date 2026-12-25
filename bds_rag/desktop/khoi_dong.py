import json
import os
import subprocess
import time
import urllib.request

KHONG_CUA_SO = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DOCKER_DESKTOP = [os.path.expandvars(r"%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"),
                  r"C:\Program Files\Docker\Docker\Docker Desktop.exe"]
TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _chay(lenh, timeout=20):
    try:
        r = subprocess.run(lenh, capture_output=True, text=True, timeout=timeout, creationflags=KHONG_CUA_SO)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, type(e).__name__


def _qdrant():
    try:
        with urllib.request.urlopen("http://127.0.0.1:6333/collections", timeout=3) as r:
            return [c["name"] for c in json.loads(r.read())["result"]["collections"]]
    except Exception:
        return None


def bat_qdrant(bao):
    if _qdrant() is None:
        if _chay(["docker", "info"])[0] != 0:
            exe = next((p for p in DOCKER_DESKTOP if os.path.exists(p)), None)
            if not exe:
                bao("Qdrant", False, "không thấy Docker Desktop")
                return
            bao("Qdrant", None, "đang mở Docker Desktop (1–3 phút)…")
            subprocess.Popen([exe], creationflags=KHONG_CUA_SO)
            for _ in range(60):
                time.sleep(5)
                if _chay(["docker", "info"])[0] == 0:
                    break
        bao("Qdrant", None, "đang bật container bds_qdrant…")
        _chay(["docker", "start", "bds_qdrant"], timeout=60)
        for _ in range(30):
            if _qdrant() is not None:
                break
            time.sleep(2)
    c = _qdrant()
    bao("Qdrant", c is not None, ", ".join(c) if c else "không lên – mở Docker Desktop xem container bds_qdrant")


def kiem_postgres(bao):
    ma, ra = _chay(["sc", "query", "postgresql-x64-19"])
    chay = ma == 0 and "RUNNING" in ra
    bao("PostgreSQL", chay, "đang chạy" if chay else
        "chưa chạy – mở PowerShell quyền Admin: Start-Service postgresql-x64-19")


def kiem_tesseract(bao):
    co = os.path.exists(TESSERACT)
    bao("Tesseract OCR", co, "có" if co else f"không thấy {TESSERACT}")


def bat_llm(bao):
    from tools import chay_llm as L
    if not L.song():
        bao("LLM (llama-server)", None, "đang nạp model cấu hình E (1–3 phút)…")
        try:
            L.bat()
        except SystemExit as e:
            bao("LLM (llama-server)", False, str(e).splitlines()[0])
            return
    bao("LLM (llama-server)", L.song(), "cấu hình E, sẵn sàng" if L.song() else "không lên – xem data\\llm\\llama_server.log")


def bat_tat_ca(bao):
    for f in (bat_qdrant, kiem_postgres, kiem_tesseract, bat_llm):
        try:
            f(bao)
        except Exception as e:
            bao(f.__name__, False, f"{type(e).__name__}: {e}")
