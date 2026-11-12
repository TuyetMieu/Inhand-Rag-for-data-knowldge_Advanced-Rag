"""Chạy toàn bộ quy tắc trong schemas/legal_rules.yaml trên một hồ sơ (kịch bản C, không cần LLM).

So kết quả với giá trị mong đợi `kh002` ghi trong file quy tắc, in giấy tờ bổ sung theo case.

    .venv\\Scripts\\python scripts/legal_check.py            (mặc định KH002)
    .venv\\Scripts\\python scripts/legal_check.py KH002 --json
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from inhand_rag.rules.legal_checks import KET_QUA_VI, checklist_bo_sung, rules_doc, run  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("ma", nargs="?", default="KH002")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    results = run(a.ma)
    if a.json:
        print(json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=1))
        return 0
    expected = {r["id"]: r.get("kh002", {}) for r in rules_doc()["quy_tac"]}
    khop = so_sanh = 0
    for r in results:
        exp = expected.get(r.id, {}).get("ket_qua")
        mark = ""
        if a.ma == "KH002" and exp and r.ket_qua != "chua_kiem":
            so_sanh += 1
            khop += r.ket_qua == exp
            mark = "  [khớp mong đợi]" if r.ket_qua == exp else "  [KHÁC mong đợi: %s]" % exp
        print("%s %-17s %s%s" % (r.id, KET_QUA_VI[r.ket_qua], r.ten, mark))
        print("    " + r.chi_tiet)
        for c in r.can_cu:
            print("    căn cứ: %s (%s)" % (c["label"], c["trang_thai"]))
    print("\nGiấy tờ bổ sung theo case:")
    for x in checklist_bo_sung(a.ma):
        print("  - giai đoạn %s: %s (%s)" % (x["giai_doan"], x["ten"], x["quy_tac"]))
    if so_sanh:
        print("\nKẾT QUẢ: %d/%d quy tắc tự kiểm khớp kết quả mong đợi; %d quy tắc chưa kiểm tự động" % (
            khop, so_sanh, sum(r.ket_qua == "chua_kiem" for r in results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
