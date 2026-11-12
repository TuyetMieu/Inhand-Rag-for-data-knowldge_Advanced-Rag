"""Kiểm Granite chạy trong tiến trình bằng llama-cpp-python (không cần Ollama, không mở cổng).

Tắt Ollama trước khi chạy để GPU trống. In: thời gian nạp, VRAM, tốc độ sinh chữ, một câu trả lời
tiếng Việt và một lượt JSON theo schema (bước understand của pipeline dùng cách này).

Cách chạy (từ gốc repo):
    .venv\\Scripts\\python scripts/check_llamacpp.py
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ["LLM_BACKEND"] = "llamacpp"

from inhand_rag import llm  # noqa: E402


def vram_used_mb() -> int:
    out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                         capture_output=True, text=True).stdout
    return int(out.strip().splitlines()[0]) if out.strip() else -1


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    print("GGUF:", llm.gguf_path())
    before = vram_used_mb()
    t = time.perf_counter()
    info = llm.warm_up()
    print("Nạp: %.1fs | ngữ cảnh %d | VRAM trước %d MB, sau %d MB" % (
        time.perf_counter() - t, info["context_length"], before, vram_used_mb()))

    r = llm.chat([{"role": "system", "content": "Bạn là trợ lý bất động sản. Trả lời tiếng Việt, ngắn gọn."},
                  {"role": "user", "content": "Nhà ở hình thành trong tương lai là gì? Trả lời trong 3 câu."}],
                 max_tokens=300, on_token=lambda s: print(s, end="", flush=True))
    print("\n-> %d token prompt, %d token ra, %.1fs, %.1f token/s, kết thúc: %s" % (
        r.prompt_tokens, r.output_tokens, r.total_seconds, r.tokens_per_second, r.done_reason))

    schema = {"type": "object", "properties": {"nguon": {"type": "string", "enum": ["hoso", "luat", "ca_hai"]},
                                               "ly_do": {"type": "string"}},
              "required": ["nguon", "ly_do"]}
    r = llm.chat([{"role": "user", "content": "Phân loại câu hỏi: 'Tiền đặt cọc của KH002 có đúng luật không?' "
                                              "Trả về JSON."}], fmt=schema, max_tokens=150)
    print("JSON:", r.text, "| %.1fs" % r.total_seconds)
    return 0


if __name__ == "__main__":
    sys.exit(main())
