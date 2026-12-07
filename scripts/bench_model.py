"""Thử một model LLM đang chạy trên llama-server (hoặc máy chủ kiểu OpenAI khác) theo quy trình thử model của nhóm.

Chạy các bước đo được tự động:
  1. Ghi môi trường: GPU, driver, VRAM đang dùng trước khi đo, RAM trống, phiên bản máy chủ.
  4. Mẫu chat: câu trả lời không lộ thẻ <think>, không sinh phần suy luận khi đã tắt, viết tiếng Việt có dấu.
  5. Đầu ra JSON: gọi N lần với đúng prompt và schema của bước `understand`, đếm số lần ra JSON hợp lệ.
  6. Bài thử tiếng Việt 10 câu (eval/llm_vi_test.jsonl, cách chấm của scripts/eval_llm_vi.py).
  7. Tốc độ với prompt dài (~4.500 token) và VRAM đỉnh trong lúc chạy.
Bước 2, 3 (tải file, đọc log nạp lớp) làm tay; bước 8, 9 dùng scripts/check_graph.py.

Cách chạy (llama-server đã chạy, xem tài liệu chọn LLM):
    set LLM_BACKEND=openai
    set OPENAI_BASE_URL=http://127.0.0.1:8080/v1
    .venv\\Scripts\\python scripts\\bench_model.py --label granite-switch-4.1-8b --quant Q4_K_S
Với Ollama thay cho llama-server: OPENAI_BASE_URL=http://127.0.0.1:11434/v1 và
    set LLM_EXTRA_PARAMS={"reasoning_effort":"none"}
Kết quả lưu ở eval/results/models/<label>_<quant>_<ngày giờ>.json.
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from inhand_rag import llm  # noqa: E402
from inhand_rag.graph import prompts as P  # noqa: E402

# Ngưỡng đạt, khớp mục "Quy trình thử model" trong tài liệu chọn LLM.
VRAM_BASE_MAX_MIB = 800
JSON_PASS_RATE = 1.0
VI_PASS = 8
GEN_TPS_MIN = 15.0
LONG_SECONDS_MAX = 15.0
# ~4.500 token tài liệu. Đo 06/12/2026 với Granite: tài liệu KH002 dày số liệu chỉ ~1,46 ký tự/token
# (9.000 ký tự thành 6.162 token), thấp hơn mức ~2 ký tự/token README ghi cho chunk hồ sơ thường.
LONG_PROMPT_CHARS = int(os.environ.get("BENCH_PROMPT_CHARS", "6500"))


def _load_eval_vi():
    spec = importlib.util.spec_from_file_location("eval_llm_vi", ROOT / "scripts" / "eval_llm_vi.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def gpu_status() -> list[dict]:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.used,memory.total",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows = []
    for line in out.strip().splitlines():
        name, driver, used, total = [x.strip() for x in line.split(",")]
        rows.append({"name": name, "driver": driver, "used_mib": int(used), "total_mib": int(total)})
    return rows


def ram_free_gib() -> float | None:
    if os.name != "nt":
        return None

    class MemStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    st = MemStatus()
    st.dwLength = ctypes.sizeof(MemStatus)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
    return round(st.ullAvailPhys / 2**30, 1)


class VramPeak:
    """Lấy mẫu nvidia-smi mỗi 0,5 s trong khi chạy, giữ giá trị lớn nhất (MiB, GPU đầu tiên)."""

    def __init__(self) -> None:
        self.peak = 0
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            g = gpu_status()
            if g:
                self.peak = max(self.peak, g[0]["used_mib"])
            self._stop.wait(0.5)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join()


def step_template() -> dict:
    r = llm.chat([{"role": "user", "content": "Giới thiệu ngắn gọn trong hai câu: hợp đồng đặt cọc mua nhà là gì?"}],
                 max_tokens=200)
    marks = sum(c in _load_eval_vi().VI_MARKS for c in r.text.lower())
    problems = []
    if "<think" in r.text or "</think>" in r.text:
        problems.append("lộ thẻ <think> trong câu trả lời")
    if r.thinking:
        problems.append("vẫn sinh phần suy luận (%d ký tự) dù đã tắt" % len(r.thinking))
    if marks < 5:
        problems.append("không phải tiếng Việt có dấu")
    if not r.text.strip():
        problems.append("câu trả lời trống")
    return {"pass": not problems, "problems": problems, "answer": r.text[:300], "done_reason": r.done_reason}


def step_json(n: int) -> dict:
    questions = ["Đợt 2 KH002 bao nhiêu là vốn tự có, bao nhiêu là vốn vay?",
                 "Khoản 5 Điều 23 Luật Kinh doanh bất động sản quy định gì?",
                 "Tiền đặt cọc của KH002 có đúng quy định không?",
                 "Hôm nay thời tiết Hà Nội thế nào?"]
    ok, bad = 0, []
    for i in range(n):
        q = questions[i % len(questions)]
        r = llm.chat([{"role": "system", "content": P.SYSTEM},
                      {"role": "user", "content": P.UNDERSTAND + "\nCÂU HỎI MỚI: " + q}],
                     fmt=P.UNDERSTAND_SCHEMA, max_tokens=300)
        try:
            d = json.loads(r.text)
            missing = [k for k in P.UNDERSTAND_SCHEMA.get("required", []) if k not in d]
            if isinstance(d, dict) and not missing:
                ok += 1
                continue
            bad.append("thiếu %s" % missing)
        except json.JSONDecodeError:
            bad.append(r.text[:120])
    return {"pass": ok / n >= JSON_PASS_RATE, "ok": ok, "total": n, "bad_samples": bad[:3]}


def step_vi() -> dict:
    ev = _load_eval_vi()
    items = [json.loads(l) for l in (ROOT / "eval" / "llm_vi_test.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    passed, fails = 0, []
    for item in items:
        res = llm.answer_with_context(item["question"], item["docs"])
        ok, reasons = ev.grade(item, res.text)
        passed += ok
        if not ok:
            fails.append({"id": item["id"], "reasons": reasons, "answer": res.text[:200]})
    return {"pass": passed >= VI_PASS, "passed": passed, "total": len(items), "fails": fails}


def step_long() -> dict:
    items = [json.loads(l) for l in (ROOT / "eval" / "llm_vi_test.jsonl").read_text(encoding="utf-8").splitlines()
             if l.strip()]
    pool = [d for item in items for d in item["docs"]]
    docs, chars, i = [], 0, 0
    while chars < LONG_PROMPT_CHARS:  # tiếng Việt ~2 ký tự/token với Granite: ~4.500 token
        d = pool[i % len(pool)]
        d = {"id": d["id"], "text": d["text"][:LONG_PROMPT_CHARS - chars]}
        docs.append(d)
        chars += len(d["text"])
        i += 1
    question = ("Tóm tắt đầy đủ các khoản tiền, mốc thời gian và bên liên quan trong tài liệu, "
                "mỗi ý một dòng kèm mã nguồn.")
    with VramPeak() as vp:
        res = llm.answer_with_context(question, docs, max_tokens=300)
    gen_tps = res.output_tokens / res.total_seconds if res.total_seconds else 0.0
    problems = []
    if res.total_seconds > LONG_SECONDS_MAX:
        problems.append("cả câu %.1f s > %.0f s" % (res.total_seconds, LONG_SECONDS_MAX))
    if gen_tps < GEN_TPS_MIN:
        problems.append("%.1f token/s (tính cả thời gian đọc prompt) < %.0f" % (gen_tps, GEN_TPS_MIN))
    return {"pass": not problems, "problems": problems, "prompt_tokens": res.prompt_tokens,
            "output_tokens": res.output_tokens, "seconds": round(res.total_seconds, 2),
            "tokens_per_second_overall": round(gen_tps, 1), "vram_peak_mib": vp.peak}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="tên model để ghi kết quả, ví dụ granite-switch-4.1-8b")
    ap.add_argument("--quant", default="", help="bản lượng tử, ví dụ Q4_K_S")
    ap.add_argument("--json-runs", type=int, default=20)
    ap.add_argument("--skip", default="", help="bỏ bước, ví dụ --skip vi,long")
    args = ap.parse_args()
    if llm.LLM_BACKEND not in ("openai", "ollama"):
        print("Đặt LLM_BACKEND=openai (llama-server) trước khi chạy; hiện là %s." % llm.LLM_BACKEND)
        return 2
    skip = {s.strip() for s in args.skip.split(",") if s.strip()}

    gpus = gpu_status()
    env = {"server": llm.server_version(), "served_model": [m["name"] for m in llm.loaded_models()],
           "base_url": llm.OPENAI_BASE_URL, "extra_params": llm.LLM_EXTRA_PARAMS,
           "template_kwargs": llm.LLM_TEMPLATE_KWARGS, "gpus": gpus, "ram_free_gib": ram_free_gib()}
    print("Máy chủ:", env["server"], "| model:", ", ".join(env["served_model"]))
    for g in gpus:
        # llama-server nạp model khi khởi động nên số này đã gồm model; Ollama nạp khi có câu hỏi đầu tiên.
        print("GPU: %s, driver %s, đang dùng %d/%d MiB lúc bắt đầu" % (g["name"], g["driver"], g["used_mib"],
                                                                   g["total_mib"]))
    print("RAM trống: %s GiB" % env["ram_free_gib"])

    steps = {}
    plan = [("template", "4. Mẫu chat", step_template), ("json", "5. Đầu ra JSON", lambda: step_json(args.json_runs)),
            ("vi", "6. Tiếng Việt 10 câu", step_vi), ("long", "7. Prompt dài, VRAM đỉnh", step_long)]
    for key, title, fn in plan:
        if key in skip:
            continue
        t = time.perf_counter()
        try:
            steps[key] = fn()
        except llm.LLMError as e:
            steps[key] = {"pass": False, "problems": [str(e)]}
        steps[key]["step_seconds"] = round(time.perf_counter() - t, 1)
        s = steps[key]
        detail = {"json": lambda: "%d/%d JSON hợp lệ" % (s.get("ok", 0), s.get("total", 0)),
                  "vi": lambda: "%d/%d câu" % (s.get("passed", 0), s.get("total", 0)),
                  "long": lambda: "%s token vào, %s token ra, %s s, VRAM đỉnh %s MiB" % (
                      s.get("prompt_tokens"), s.get("output_tokens"), s.get("seconds"), s.get("vram_peak_mib")),
                  }.get(key, lambda: "")()
        print("[%s] %s  %s" % ("ĐẠT " if s["pass"] else "TRƯỢT", title, detail))
        for p in s.get("problems", []) + ["%s: %s" % (f["id"], "; ".join(f["reasons"])) for f in s.get("fails", [])]:
            print("       - " + p)

    verdict = all(s["pass"] for s in steps.values())
    print("\nKẾT LUẬN: %s" % ("ĐẠT các bước tự động, chuyển sang check_graph.py" if verdict else "KHÔNG ĐẠT, dừng ở đây"))
    out_dir = ROOT / "eval" / "results" / "models"
    out_dir.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", "%s_%s_%s" % (args.label, args.quant or "na", time.strftime("%Y%m%d_%H%M")))
    path = out_dir / (name + ".json")
    path.write_text(json.dumps({"label": args.label, "quant": args.quant, "env": env, "steps": steps,
                                "pass": verdict}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã lưu", path.relative_to(ROOT))
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
