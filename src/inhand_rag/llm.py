"""Gọi LLM chạy local (mặc định IBM Granite 4.2 8B).

Ba cách chạy, chọn bằng LLM_BACKEND:
- "llamacpp" (mặc định): nạp file GGUF ngay trong tiến trình Python bằng llama-cpp-python, không mở cổng
  mạng nào. File GGUF lấy thẳng từ thư mục model Ollama đã tải (models/), không tải lại.
- "ollama": gọi máy chủ Ollama qua HTTP 127.0.0.1 như trước (để so sánh).
- "openai": gọi máy chủ kiểu OpenAI (/v1/chat/completions), mặc định llama-server của llama.cpp ở
  OPENAI_BASE_URL. Dùng để thử model mới mà llama-cpp-python chưa hỗ trợ, hoặc LLM chạy trên máy khác trong LAN.
  LLM_EXTRA_PARAMS (JSON) thêm tham số sinh theo model card, ví dụ {"top_p":0.8,"top_k":20};
  LLM_TEMPLATE_KWARGS (JSON) thêm biến cho mẫu chat, ví dụ {"reasoning_effort":"off"}.
Cấu hình đọc từ biến môi trường hoặc file .env ở gốc repo.
"""
from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    env = REPO_ROOT / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


_load_env()
LLM_BACKEND = os.environ.get("LLM_BACKEND", "llamacpp")
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "granite4.2:8b")
MODELS_DIR = Path(os.environ.get("OLLAMA_MODELS", REPO_ROOT / "models"))
# 6144 thay vì 8192: RTX 5070 Laptop 8 GB, Windows giữ ~1 GB; Granite 8B ở 8192 cần ~6,9 GB và bị
# đẩy một phần sang CPU (đo 12/11/2026 với Ollama: bước trả lời từ ~9 s lên ~100 s).
LLM_NUM_CTX = int(os.environ.get("LLM_NUM_CTX", "6144"))
# Giữ model trong VRAM lâu hơn mặc định của Ollama, tránh nạp lại giữa buổi demo (chỉ dùng với Ollama).
LLM_KEEP_ALIVE = os.environ.get("LLM_KEEP_ALIVE", "2h")
LLM_GPU_LAYERS = int(os.environ.get("LLM_GPU_LAYERS", "-1"))  # -1: đưa toàn bộ lớp lên GPU
# Backend "openai" (llama-server). Ngữ cảnh do máy chủ quyết định (-c khi chạy llama-server), không phải LLM_NUM_CTX.
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "600"))


def _json_env(name: str) -> dict:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError("%s không phải JSON hợp lệ: %s" % (name, e)) from e
    if not isinstance(value, dict):
        raise RuntimeError("%s phải là một object JSON" % name)
    return value


LLM_EXTRA_PARAMS = _json_env("LLM_EXTRA_PARAMS")
LLM_TEMPLATE_KWARGS = _json_env("LLM_TEMPLATE_KWARGS")


class LLMError(RuntimeError):
    pass


@dataclass
class LLMResult:
    text: str
    thinking: str
    model: str
    prompt_tokens: int
    output_tokens: int
    load_seconds: float
    total_seconds: float
    done_reason: str = ""  # "stop" hoặc "length" (hết max_tokens)

    @property
    def tokens_per_second(self) -> float:
        gen = self.total_seconds - self.load_seconds
        return self.output_tokens / gen if gen > 0 else 0.0


# llama.cpp trong tiến trình -----------------------------------------------------------------------
def gguf_path(model: str = LLM_MODEL) -> Path:
    """File GGUF của model trong kho Ollama: manifests/<registry>/library/<tên>/<tag> chỉ tới blob."""
    if os.environ.get("LLM_GGUF"):
        return Path(os.environ["LLM_GGUF"])
    name, tag = (model.split(":", 1) + ["latest"])[:2]
    manifest = MODELS_DIR / "manifests" / "registry.ollama.ai" / "library" / name / tag
    if not manifest.is_file():
        raise LLMError("Không thấy model %s trong %s (đặt LLM_GGUF tới file .gguf)." % (model, MODELS_DIR))
    layers = json.loads(manifest.read_text(encoding="utf-8"))["layers"]
    digest = next(l["digest"] for l in layers if l["mediaType"] == "application/vnd.ollama.image.model")
    return MODELS_DIR / "blobs" / digest.replace(":", "-")


def _cuda_runtime() -> None:
    """Bản wheel cu130 cần cudart/cublas CUDA 13 nhưng không kèm theo. Torch đã có sẵn đúng các DLL đó trong
    torch/lib, nên nạp chúng trước theo đường dẫn đầy đủ thay vì bắt cài CUDA Toolkit."""
    if os.name != "nt" or os.environ.get("CUDA_PATH"):
        return
    import ctypes
    import importlib.util

    spec = importlib.util.find_spec("torch")
    if spec is None or not spec.origin:
        return
    lib = Path(spec.origin).parent / "lib"
    if not lib.is_dir():
        return
    os.add_dll_directory(str(lib))
    os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")
    for name in ("cudart64_13.dll", "cublasLt64_13.dll", "cublas64_13.dll"):
        if (lib / name).exists():
            ctypes.WinDLL(str(lib / name))


def _import_llama():
    _cuda_runtime()
    import llama_cpp
    return llama_cpp


class _Local:
    """Một bản model dùng chung; khóa để hai luồng không sinh chữ cùng lúc trên một context."""

    def __init__(self) -> None:
        self.llm = None
        self.template = None
        self.lock = threading.Lock()
        self.info: dict = {}

    def load(self, model: str) -> None:
        if self.llm is not None:
            return
        try:
            Llama = _import_llama().Llama
        except ImportError as e:
            raise LLMError("Chưa cài llama-cpp-python (xem README, mục Chạy app).") from e
        import jinja2

        path = gguf_path(model)
        t = time.perf_counter()
        self.llm = Llama(model_path=str(path), n_ctx=LLM_NUM_CTX, n_gpu_layers=LLM_GPU_LAYERS, flash_attn=True,
                         verbose=False)
        env = jinja2.Environment(trim_blocks=True, lstrip_blocks=True)
        self.template = env.from_string(self.llm.metadata["tokenizer.chat_template"])
        self.info = {"name": model, "file": str(path), "size": path.stat().st_size,
                     "size_vram": path.stat().st_size if LLM_GPU_LAYERS < 0 else 0,
                     "context_length": LLM_NUM_CTX, "load_seconds": time.perf_counter() - t}

    def prompt(self, messages: list[dict], think: bool) -> str:
        # Mẫu chat của Granite 4.2 bật suy luận mặc định; tắt bằng enable_thinking=False như Ollama think=False.
        return self.template.render(messages=messages, add_generation_prompt=True, enable_thinking=think)


_local = _Local()


def _chat_local(messages, model, temperature, think, max_tokens, fmt, on_token) -> LLMResult:
    _local.load(model)
    from llama_cpp import LlamaGrammar

    prompt = _local.prompt(messages, think)
    grammar = None
    if fmt is not None:
        grammar = LlamaGrammar.from_json_schema(json.dumps(fmt if isinstance(fmt, dict) else {"type": "object"}),
                                                verbose=False)
    n_prompt = len(_local.llm.tokenize(prompt.encode("utf-8"), special=True))
    if n_prompt + max_tokens > LLM_NUM_CTX:
        if n_prompt >= LLM_NUM_CTX:
            raise LLMError("context size exceeded: %d token > %d" % (n_prompt, LLM_NUM_CTX))
        max_tokens = LLM_NUM_CTX - n_prompt
    start = time.perf_counter()
    parts, reason, n_out = [], "", 0
    with _local.lock:
        for chunk in _local.llm.create_completion(prompt, max_tokens=max_tokens, temperature=temperature,
                                                  stop=["<|im_end|>"], grammar=grammar, stream=True):
            ch = chunk["choices"][0]
            if ch.get("text"):
                parts.append(ch["text"])
                n_out += 1
                if on_token:
                    on_token(ch["text"])
            if ch.get("finish_reason"):
                reason = ch["finish_reason"]
    text = "".join(parts)
    thinking = ""
    if "</think>" in text:
        thinking, text = text.split("</think>", 1)
        thinking = thinking.replace("<think>", "")
    return LLMResult(text=text.strip(), thinking=thinking.strip(), model=model, prompt_tokens=n_prompt,
                     output_tokens=n_out, load_seconds=0.0, total_seconds=time.perf_counter() - start,
                     done_reason=reason)


# Ollama qua HTTP ----------------------------------------------------------------------------------
def _request(path: str, payload: dict | None = None, timeout: float = 600) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        OLLAMA_HOST + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise LLMError("Ollama trả lỗi %s: %s" % (e.code, e.read().decode("utf-8", "replace"))) from e
    except urllib.error.URLError as e:
        raise LLMError("Không kết nối được Ollama tại %s. Đã chạy `ollama serve` chưa?" % OLLAMA_HOST) from e


def _chat_ollama(messages, model, temperature, think, num_ctx, max_tokens, fmt) -> LLMResult:
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "think": think,
        "keep_alive": LLM_KEEP_ALIVE,
        "options": {"temperature": temperature, "num_ctx": num_ctx, "num_predict": max_tokens},
    }
    if fmt is not None:
        payload["format"] = fmt
    start = time.perf_counter()
    out = _request("/api/chat", payload)
    total = time.perf_counter() - start
    message = out.get("message", {})
    return LLMResult(
        text=message.get("content", "").strip(),
        thinking=(message.get("thinking") or "").strip(),
        model=out.get("model", model),
        prompt_tokens=out.get("prompt_eval_count", 0),
        output_tokens=out.get("eval_count", 0),
        load_seconds=out.get("load_duration", 0) / 1e9,
        total_seconds=total,
        done_reason=out.get("done_reason", ""),
    )


# Máy chủ kiểu OpenAI (llama-server) ---------------------------------------------------------------
def _openai_open(path: str, payload: dict | None = None, timeout: float = LLM_TIMEOUT):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = "Bearer " + LLM_API_KEY
    req = urllib.request.Request(OPENAI_BASE_URL + path, data=data, headers=headers,
                                 method="POST" if data is not None else "GET")
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        if "context" in body.lower() and ("exceed" in body.lower() or "too long" in body.lower()):
            raise LLMError("context size exceeded: %s" % body) from e
        raise LLMError("Máy chủ LLM trả lỗi %s: %s" % (e.code, body)) from e
    except urllib.error.URLError as e:
        raise LLMError("Không kết nối được máy chủ LLM tại %s. Đã chạy llama-server chưa?" % OPENAI_BASE_URL) from e


def _openai_json(path: str, payload: dict | None = None, timeout: float = LLM_TIMEOUT) -> dict:
    with _openai_open(path, payload, timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _split_think(text: str, thinking: str) -> tuple[str, str]:
    # Phòng khi máy chủ không tách phần suy luận (thiếu --reasoning-format) và trả cả thẻ <think> trong content.
    if "</think>" in text:
        head, text = text.split("</think>", 1)
        thinking = (thinking + "\n" + head.replace("<think>", "")).strip()
    return text.strip(), thinking.strip()


def _chat_openai(messages, model, temperature, think, max_tokens, fmt, on_token) -> LLMResult:
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": on_token is not None,
        # Granite, Qwen dùng enable_thinking; model khác thêm biến qua LLM_TEMPLATE_KWARGS.
        "chat_template_kwargs": {"enable_thinking": think, **LLM_TEMPLATE_KWARGS},
    }
    payload.update(LLM_EXTRA_PARAMS)
    if fmt is not None:
        if isinstance(fmt, dict):
            payload["response_format"] = {"type": "json_schema",
                                          "json_schema": {"name": "output", "strict": True, "schema": fmt}}
        else:
            payload["response_format"] = {"type": "json_object"}
    start = time.perf_counter()
    if on_token is None:
        out = _openai_json("/chat/completions", payload)
        choice = (out.get("choices") or [{}])[0]
        message = choice.get("message", {})
        # llama-server trả phần suy luận ở reasoning_content, Ollama ở reasoning.
        text, thinking = _split_think(message.get("content") or "",
                                      message.get("reasoning_content") or message.get("reasoning") or "")
        usage = out.get("usage", {})
        return LLMResult(text=text, thinking=thinking, model=out.get("model", model),
                         prompt_tokens=usage.get("prompt_tokens", 0), output_tokens=usage.get("completion_tokens", 0),
                         load_seconds=0.0, total_seconds=time.perf_counter() - start,
                         done_reason=choice.get("finish_reason") or "")

    payload["stream_options"] = {"include_usage": True}
    parts, think_parts, reason, usage, served = [], [], "", {}, model
    with _openai_open("/chat/completions", payload) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            served = chunk.get("model", served)
            usage = chunk.get("usage") or usage
            for ch in chunk.get("choices") or []:
                delta = ch.get("delta") or {}
                reasoning = delta.get("reasoning_content") or delta.get("reasoning")
                if reasoning:
                    think_parts.append(reasoning)
                if delta.get("content"):
                    parts.append(delta["content"])
                    on_token(delta["content"])
                if ch.get("finish_reason"):
                    reason = ch["finish_reason"]
    text, thinking = _split_think("".join(parts), "".join(think_parts))
    return LLMResult(text=text, thinking=thinking, model=served, prompt_tokens=usage.get("prompt_tokens", 0),
                     output_tokens=usage.get("completion_tokens", len(parts)), load_seconds=0.0,
                     total_seconds=time.perf_counter() - start, done_reason=reason)


# API chung ----------------------------------------------------------------------------------------
def server_version() -> str:
    if LLM_BACKEND == "llamacpp":
        return "llama-cpp-python " + _import_llama().__version__
    if LLM_BACKEND == "openai":
        # Riêng llama-server: /props nằm ở gốc máy chủ, ngoài /v1, và có số build.
        root = OPENAI_BASE_URL[:-3] if OPENAI_BASE_URL.endswith("/v1") else OPENAI_BASE_URL
        try:
            with urllib.request.urlopen(root + "/props", timeout=5) as resp:
                props = json.loads(resp.read().decode("utf-8"))
            return "llama-server %s" % props.get("build_info", "?")
        except (urllib.error.URLError, ValueError):
            _openai_json("/models", timeout=5)  # báo lỗi kết nối rõ ràng nếu máy chủ không chạy
            return "máy chủ OpenAI-compatible tại " + OPENAI_BASE_URL
    return _request("/api/version", timeout=5)["version"]


def loaded_models() -> list[dict]:
    """Model đang nằm trong bộ nhớ: name, size, size_vram (byte), context_length."""
    if LLM_BACKEND == "llamacpp":
        return [_local.info] if _local.info else []
    if LLM_BACKEND == "openai":
        # llama-server không báo VRAM; dùng nvidia-smi để đo. Chỉ trả tên model máy chủ đang phục vụ.
        return [{"name": m.get("id", "")} for m in _openai_json("/models", timeout=10).get("data", [])]
    return _request("/api/ps", timeout=5).get("models", [])


def warm_up(model: str = LLM_MODEL) -> dict:
    """Nạp model vào VRAM trước khi nạp model khác lên GPU; trả về thông tin nạp (size, size_vram)."""
    chat([{"role": "user", "content": "ok"}], model=model, max_tokens=1)
    models = loaded_models()
    if LLM_BACKEND == "openai":
        # llama-server phục vụ đúng một model, tên của nó là đường dẫn file hoặc --alias, không trùng LLM_MODEL.
        return {"name": model, "server_model": models[0]["name"] if models else ""}
    return next((m for m in models if m["name"] == model), {})


def installed_models() -> list[str]:
    if LLM_BACKEND == "llamacpp":
        root = MODELS_DIR / "manifests" / "registry.ollama.ai" / "library"
        return ["%s:%s" % (p.parent.name, p.name) for p in root.glob("*/*")] if root.is_dir() else []
    if LLM_BACKEND == "openai":
        return [m["name"] for m in loaded_models()]
    return [m["name"] for m in _request("/api/tags", timeout=10).get("models", [])]


def chat(
    messages: list[dict],
    model: str = LLM_MODEL,
    temperature: float = 0.0,
    think: bool = False,
    num_ctx: int = LLM_NUM_CTX,
    max_tokens: int | None = None,
    fmt: dict | str | None = None,
    on_token: Callable[[str], None] | None = None,
) -> LLMResult:
    """Gửi hội thoại, trả về câu trả lời và số liệu tốc độ.

    think=False tắt chế độ suy luận của Granite 4.2 để trả lời nhanh;
    bật lên khi cần câu trả lời cẩn thận hơn (chậm hơn đáng kể).
    max_tokens tính cả phần suy luận, nên khi bật suy luận mặc định cho nhiều hơn.
    fmt: JSON schema (hoặc "json") để ép đầu ra đúng cấu trúc.
    on_token: gọi với từng mẩu chữ khi đang sinh (chỉ với llamacpp), để giao diện hiện chữ dần.
    """
    if max_tokens is None:
        max_tokens = 4096 if think else 1024
    if LLM_BACKEND == "llamacpp":
        return _chat_local(messages, model, temperature, think, max_tokens, fmt, on_token)
    if LLM_BACKEND == "openai":
        return _chat_openai(messages, model, temperature, think, max_tokens, fmt, on_token)
    return _chat_ollama(messages, model, temperature, think, num_ctx, max_tokens, fmt)


SYSTEM_PROMPT_VI = (
    "Bạn là trợ lý hồ sơ cho nhân viên kinh doanh bất động sản. "
    "Chỉ trả lời bằng thông tin trong phần TÀI LIỆU được cung cấp, viết bằng tiếng Việt có dấu, ngắn gọn. "
    "Trả lời thẳng vào câu hỏi, không nhắc lại câu hỏi. "
    "Nếu tài liệu nêu một tổng số và các khoản thành phần, câu trả lời chính là tổng số theo đúng điều khoản; "
    "các khoản thành phần chỉ nêu thêm để giải thích. "
    "Sau mỗi ý, ghi mã tài liệu làm nguồn trong ngoặc vuông, ví dụ [KH002-G1-011]. "
    "Nếu tài liệu không có thông tin để trả lời, chỉ trả lời đúng câu: "
    "\"Không đủ căn cứ trong tài liệu được cung cấp.\" Không suy đoán, không bịa số liệu."
)


def answer_with_context(question: str, docs: list[dict], **kwargs) -> LLMResult:
    """docs: danh sách {"id": mã tài liệu, "text": nội dung}."""
    context = "\n\n".join("[%s]\n%s" % (d["id"], d["text"].strip()) for d in docs)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_VI},
        {"role": "user", "content": "TÀI LIỆU:\n%s\n\nCÂU HỎI: %s" % (context, question)},
    ]
    return chat(messages, **kwargs)
