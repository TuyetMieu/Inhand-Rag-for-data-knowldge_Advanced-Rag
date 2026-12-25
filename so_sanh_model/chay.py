import json
import re
import sys
import time
from pathlib import Path

GOC = Path(__file__).resolve().parent
KQ = GOC / "ket_qua"
sys.path.insert(0, str(GOC.parent))
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, chat, lay_khoa, ten_khoa


def goi(ten, he, vao):
    r = chat("ho_so", [{"role": "system", "content": he}, {"role": "user", "content": vao}], ten, json_out=True, max_tokens=700, timeout=120)
    return r["chu"], r["giay"], {"prompt_tokens": r["vao"], "completion_tokens": r["ra"]}


def doc_json(s):
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s.strip())
    try:
        d = json.loads(s)
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) else None


def main():
    ds = json.loads((GOC / "mo_hinh.json").read_text(encoding="utf-8"))
    ten = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    if ten not in ds:
        raise SystemExit("Chọn một model: " + ", ".join(ds))
    m = ds[ten]
    try:
        lay_khoa(ten_khoa(m))
    except LoiModel as e:
        raise SystemExit(str(e)) from None
    he = (GOC / "loi_nhac.md").read_text(encoding="utf-8")
    bo = json.loads((GOC / "bo_thu.json").read_text(encoding="utf-8"))
    KQ.mkdir(exist_ok=True)
    tep = KQ / f"{ten}.jsonl"
    cu = {}
    if tep.exists() and "--lai" not in sys.argv:
        cu = {x["id"]: x for x in map(json.loads, tep.read_text(encoding="utf-8").splitlines()) if not x["loi"]}
    nghi = 60 / m["luot_moi_phut"] if m["luot_moi_phut"] else 0
    for c in bo:
        if c["id"] in cu:
            continue
        t0 = time.time()
        x = {"id": c["id"], "tho": None, "json": None, "giay": None, "vao": None, "ra": None, "loi": None}
        try:
            x["tho"], x["giay"], u = goi(ten, he, c["vao"])
            x.update(json=doc_json(x["tho"]), vao=u.get("prompt_tokens"), ra=u.get("completion_tokens"))
        except HetMienPhi as e:
            print(f"Hết lượt miễn phí, có lại lúc {time.strftime('%H:%M ngày %d/%m/%Y', time.localtime(e.den))}; lúc đó chạy lại để làm tiếp." if e.den else str(e))
            break
        except Exception as e:
            x["loi"] = f"{type(e).__name__}: {e}"[:400]
        cu[c["id"]] = x
        tep.write_text("\n".join(json.dumps(cu[b["id"]], ensure_ascii=False) for b in bo if b["id"] in cu) + "\n", encoding="utf-8")
        print(c["id"], x["loi"] or f"{x['giay']}s", flush=True)
        if x["loi"] and ("Không kết nối" in x["loi"] or "khóa" in x["loi"]):
            print("Dừng: " + x["loi"])
            break
        time.sleep(max(0, nghi - (time.time() - t0)))
    print(f"{m['ten']}: {sum(not x['loi'] for x in cu.values())}/{len(bo)} câu đã có kết quả -> {tep}")


if __name__ == "__main__":
    main()
