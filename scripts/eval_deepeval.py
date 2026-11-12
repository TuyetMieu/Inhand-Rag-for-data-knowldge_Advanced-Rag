"""Chấm pipeline bằng DeepEval, giám khảo là chính Granite 4.2 chạy trong tiến trình (không API ngoài, không mở cổng).

Bước 1: chạy pipeline trên 12 câu vàng (eval/golden.jsonl) + 3 câu kịch bản a1-a3, lưu câu trả lời và đúng phần
        tài liệu đã đưa cho Granite vào eval/results/deepeval_cases.json (--reuse để bỏ qua bước này lần sau).
Bước 2: chấm 4 chỉ số (thang 0-1):
  faithfulness         câu trả lời có bám tài liệu đã tìm không (mỗi ý trong câu trả lời có tài liệu đỡ không)
  answer_relevancy     câu trả lời có đúng trọng tâm câu hỏi không
  contextual_precision tài liệu đúng có được xếp lên đầu không (cần đáp án mẫu: chỉ câu vàng)
  contextual_recall    tài liệu tìm về có đủ để ra đáp án mẫu không (chỉ câu vàng)
Bỏ contextual_relevancy: chỉ số này bắt giám khảo chép lại từng đoạn tài liệu, với Granite mất ~80 s mỗi đoạn và
hay bị cắt giữa chừng; bước tìm đã có precision và recall đo. Thêm --all để vẫn chấm nó.
Mỗi câu khoảng 2-3 phút (~7 lượt gọi giám khảo, có grammar JSON nên ~15 token/s).

Lưu ý: giám khảo 8B tự chấm chính nó nên điểm dễ dãi hơn giám khảo lớn; dùng để so các phiên bản pipeline với nhau,
không phải điểm tuyệt đối. Đọc thêm lý do từng điểm trong file kết quả.

DeepEval mặc định gửi telemetry và ghi vào thư mục người dùng: script tắt telemetry, không đọc .env, và để mọi file
của DeepEval trong .cache/deepeval của repo.

Cách chạy (từ gốc repo, đóng app trước vì cần GPU cho Granite):
    .venv\\Scripts\\python -W ignore scripts\\eval_deepeval.py
    .venv\\Scripts\\python -W ignore scripts\\eval_deepeval.py --reuse          chấm lại, không chạy lại pipeline
    .venv\\Scripts\\python -W ignore scripts\\eval_deepeval.py --only g01,a1    vài câu
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

_DE = ROOT / ".cache" / "deepeval"
for k, v in {
    "DEEPEVAL_TELEMETRY_OPT_OUT": "1",
    "DEEPEVAL_DISABLE_DOTENV": "1",
    "DEEPEVAL_HOME": str(_DE),
    "DEEPEVAL_CACHE_FOLDER": str(_DE),
    "DEEPEVAL_RESULTS_FOLDER": str(_DE / "results"),
    "DEEPEVAL_EVAL_MODE": "llm",  # chỉ dùng LLM giám khảo, không gọi model System One bên ngoài
    "DEEPEVAL_DISABLE_TIMEOUTS": "1",  # model chạy máy nhà, có lượt chấm lâu hơn timeout mặc định
    "LLM_NUM_CTX": os.environ.get("LLM_NUM_CTX", "8192"),  # prompt chấm dài hơn prompt trả lời
    "HF_HOME": str(ROOT / ".cache" / "huggingface"),
    "HF_HUB_OFFLINE": "1",
}.items():
    os.environ[k] = v
_DE.mkdir(parents=True, exist_ok=True)

from deepeval.metrics import (  # noqa: E402
    AnswerRelevancyMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
)
from deepeval.models import DeepEvalBaseLLM  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402

from inhand_rag import llm  # noqa: E402

CASES_FILE = ROOT / "eval" / "results" / "deepeval_cases.json"
DISCLAIMER = "_Gợi ý pháp lý"
JUDGE_MAX_TOKENS = 2500
TRUTHS_LIMIT = 10  # faithfulness: số "sự thật" rút từ tài liệu; không giới hạn thì Granite chép gần hết tài liệu


class GraniteJudge(DeepEvalBaseLLM):
    """Granite trong tiến trình làm giám khảo. Có schema thì ép JSON đúng khuôn bằng grammar của llama.cpp."""

    def __init__(self):
        self.calls, self.seconds, self.errors, self.cut = 0, 0.0, 0, 0
        super().__init__(llm.LLM_MODEL)

    def load_model(self):
        return self

    def get_model_name(self) -> str:
        return "Granite 4.2 8B (llama.cpp, trong tiến trình)"

    def generate(self, prompt: str, schema=None):
        t = time.perf_counter()
        try:
            r = llm.chat([{"role": "user", "content": prompt}], max_tokens=JUDGE_MAX_TOKENS,
                         fmt=schema.model_json_schema() if schema is not None else None)
        except llm.LLMError:
            self.errors += 1
            raise
        finally:
            self.calls += 1
            self.seconds += time.perf_counter() - t
        if r.done_reason == "length":
            self.cut += 1  # chạm trần token: JSON bị cắt, DeepEval sẽ báo lỗi chỉ số này
        if schema is None:
            return r.text
        try:
            return schema.model_validate_json(r.text)
        except Exception:  # noqa: BLE001 - để DeepEval tự gỡ JSON từ chữ
            return r.text

    async def a_generate(self, prompt: str, schema=None):
        return self.generate(prompt, schema=schema)


def questions() -> list[dict]:
    from check_graph import EXTRA

    out = []
    for line in (ROOT / "eval" / "golden.jsonl").open(encoding="utf-8"):
        g = json.loads(line)
        out.append({"id": g["id"], "cau_hoi": g["cau_hoi"], "expected": "; ".join(g["y_chinh"])})
    for qid, q, _ in EXTRA:
        out.append({"id": qid, "cau_hoi": q, "expected": None})
    return out


def run_pipeline(qs: list[dict]) -> list[dict]:
    from inhand_rag.graph import ask
    from inhand_rag.graph.nodes import resources

    resources()
    rows = []
    for q in qs:
        t = time.perf_counter()
        st = ask(q["cau_hoi"])
        answer = "\n".join(l for l in st.get("answer", "").splitlines() if not l.strip().startswith(DISCLAIMER))
        ctx = ["[%s] %s\n%s" % (c["key"], c["label"], c["text"]) for c in st.get("contexts", [])]
        rows.append({**q, "answer": answer.strip(), "contexts": ctx, "pipeline_s": round(time.perf_counter() - t, 1)})
        print("  %-4s %5.1fs, %d đoạn tài liệu | %s" % (q["id"], rows[-1]["pipeline_s"], len(ctx), q["cau_hoi"][:70]),
              flush=True)
    CASES_FILE.parent.mkdir(parents=True, exist_ok=True)
    CASES_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows


def metrics_for(row: dict, judge: GraniteJudge, all_metrics: bool = False) -> dict:
    # include_reason=False: bớt một lượt gọi mỗi chỉ số; lý do từng ý vẫn có trong verdicts (lưu ra file)
    kw = {"model": judge, "async_mode": False, "include_reason": False, "eval_mode": "llm"}
    ms = {
        "faithfulness": FaithfulnessMetric(truths_extraction_limit=TRUTHS_LIMIT, **kw),
        "answer_relevancy": AnswerRelevancyMetric(**kw),
    }
    if all_metrics:
        ms["contextual_relevancy"] = ContextualRelevancyMetric(**kw)
    if row["expected"]:
        ms["contextual_precision"] = ContextualPrecisionMetric(**kw)
        ms["contextual_recall"] = ContextualRecallMetric(**kw)
    return ms


def _verdicts(m) -> list:
    """Verdict từng ý (yes/no/idk + lý do) để đọc vì sao bị trừ điểm."""
    out = []
    for v in getattr(m, "verdicts", None) or []:
        d = v.model_dump() if hasattr(v, "model_dump") else dict(v) if isinstance(v, dict) else {"v": str(v)}
        out.append({k: x for k, x in d.items() if x not in (None, "")})
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--reuse", action="store_true", help="dùng lại câu trả lời đã lưu, chỉ chấm")
    ap.add_argument("--only", default="", help="vd g01,a1")
    ap.add_argument("--all", action="store_true", help="chấm thêm contextual_relevancy (rất chậm)")
    args = ap.parse_args()
    from deepeval.config.settings import get_settings

    if not get_settings().DEEPEVAL_TELEMETRY_OPT_OUT:
        print("Không tắt được telemetry của DeepEval, dừng.")
        return 1

    qs = questions()
    if args.only:
        keep = set(args.only.split(","))
        qs = [q for q in qs if q["id"] in keep]
    if args.reuse and CASES_FILE.exists():
        saved = {r["id"]: r for r in json.loads(CASES_FILE.read_text(encoding="utf-8"))}
        rows = [saved[q["id"]] for q in qs if q["id"] in saved]
        print("Dùng lại %d câu trả lời đã lưu trong %s" % (len(rows), CASES_FILE.relative_to(ROOT)))
    else:
        print("Bước 1: chạy pipeline trên %d câu" % len(qs))
        rows = run_pipeline(qs)

    print("\nBước 2: chấm bằng Granite (ngữ cảnh %s token)" % llm.LLM_NUM_CTX)
    judge = GraniteJudge()
    results = []
    for row in rows:
        tc = LLMTestCase(input=row["cau_hoi"], actual_output=row["answer"], retrieval_context=row["contexts"] or [""],
                         expected_output=row["expected"])
        scores, reasons = {}, {}
        t = time.perf_counter()
        for name, m in metrics_for(row, judge, args.all).items():
            try:
                m.measure(tc, _show_indicator=False)
                scores[name], reasons[name] = round(m.score, 3), _verdicts(m)
            except Exception as e:  # noqa: BLE001 - một chỉ số lỗi không làm hỏng cả lượt
                scores[name], reasons[name] = None, "LỖI %s: %s" % (type(e).__name__, str(e)[:200])
        results.append({"id": row["id"], "cau_hoi": row["cau_hoi"], "scores": scores, "reasons": reasons})
        print("  %-4s %5.0fs  " % (row["id"], time.perf_counter() - t)
              + "  ".join("%s %s" % (k[:12], "lỗi" if v is None else "%.2f" % v) for k, v in scores.items()),
              flush=True)

    names = ["faithfulness", "answer_relevancy", "contextual_relevancy", "contextual_precision", "contextual_recall"]
    print("\n== TRUNG BÌNH (0-1; số câu chấm được)")
    summary = {}
    for n in names:
        vals = [r["scores"][n] for r in results if r["scores"].get(n) is not None]
        if vals:
            summary[n] = round(statistics.mean(vals), 3)
            print("  %-22s %.2f  (%d câu)" % (n, summary[n], len(vals)))
    print("Giám khảo: %d lượt gọi, %.0fs, %d lượt quá ngữ cảnh, %d lượt bị cắt vì hết token"
          % (judge.calls, judge.seconds, judge.errors, judge.cut))
    out = ROOT / "eval" / "results" / ("deepeval_%s.json" % datetime.now().strftime("%Y%m%d_%H%M"))
    out.write_text(json.dumps({"judge": judge.get_model_name(), "num_ctx": llm.LLM_NUM_CTX, "summary": summary,
                               "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Chi tiết và lý do từng điểm: %s" % out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
