import argparse
import datetime as dt
import json
import statistics
import time

from luat_rag import tro_ly
from luat_rag.cham import bo_cau, cham
from luat_rag.kho import THU_MUC
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, chat, mo_hinh

NGAY = "2026-12-24"


def tong_ket(ds, vb, bo):
    theo = {c["ma"]: c for c in bo}
    for nhom, ten in (("T", "tình huống"), ("K", "ca rắc rối"), ("B", "50 câu của repo")):
        x = [(theo[d["ma"]], d) for d in ds if d["ma"][0] == nhom and d["ma"] in theo and d.get("ket_qua")]
        if not x:
            continue
        c = [cham(d["ket_qua"], q, vb) for q, d in x]
        g = [d["ket_qua"]["them"]["giay_model"] for _, d in x if d["ket_qua"]["them"].get("giay_model")]
        print(f"{ten}: đạt {sum(a['dat'] for a in c)}/{len(c)}; đúng trạng thái {sum(a['trang_thai'] for a in c)}; đủ căn cứ {sum(a['can_cu'] == a['can_cu_tong'] for a in c)}; "
              f"đủ ý {sum(a['y'] == a['y_tong'] for a in c)}; ý bị bỏ vì không khớp nguồn {sum(a['bo'] for a in c)}" + (f"; model trung vị {statistics.median(g):.1f}s ({len(g)} lượt)" if g else ""))
        for (q, d), a in zip(x, c):
            if not a["dat"]:
                print("  chưa đạt", q["ma"], {k: a[k] for k in ("trang_thai", "can_cu", "can_cu_tong", "y", "y_tong", "cam", "bo")})


def main():
    a = argparse.ArgumentParser()
    a.add_argument("model")
    a.add_argument("--cau", default="")
    a.add_argument("--toi_da", type=int, default=10 ** 6)
    a.add_argument("--cho", type=float)
    a.add_argument("--cham_lai", action="store_true")
    a = a.parse_args()
    m = mo_hinh(a.model)
    cho = a.cho if a.cho is not None else 60 / m["luot_moi_phut"]
    tep = THU_MUC / "ket_qua" / f"so_sanh_{a.model}.jsonl"
    tep.parent.mkdir(exist_ok=True)
    co = {d["ma"]: d for d in map(json.loads, open(tep, encoding="utf-8"))} if tep.exists() else {}
    bo = bo_cau()
    vb = {v["so_hieu"]: k for k, v in tro_ly.kho().vb.items()}
    luu = lambda: tep.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in co.values()), encoding="utf-8", newline="\n")
    luot, cuoi, hong = 0, 0.0, 0
    for c in bo:
        cu = co.get(c["ma"])
        if a.cham_lai and not cu or not a.cham_lai and cu or a.cau and not any(c["ma"] == x or len(x) == 1 and c["ma"][0] == x for x in a.cau.split(",")):
            continue
        tho, lai = [], list((cu or {}).get("tho") or [])

        def goi(*x, **k):
            nonlocal luot, cuoi
            if a.cham_lai:
                if not lai:
                    raise LoiModel("chưa có câu trả lời đã lưu")
                return lai.pop(0)
            if luot >= a.toi_da:
                raise KeyboardInterrupt
            time.sleep(max(0, cho - (time.time() - cuoi)))
            cuoi = time.time()
            luot += 1
            tho.append(chat(*x, **k, so_lan=1))
            return tho[-1]
        try:
            r = tro_ly.tra_loi({"tin": c["tin"], "hom_nay": NGAY, "phien": "do", "phieu": c["phieu"], "model": a.model}, goi)
            hong = 0
        except KeyboardInterrupt:
            print(f"Đủ {a.toi_da} lượt, dừng. Chạy lại lệnh để làm tiếp.")
            break
        except HetMienPhi as e:
            print(f"{e}" + (f". Có lượt lại lúc {dt.datetime.fromtimestamp(e.den):%H:%M %d/%m}" if e.den else "") + ". Đã lưu các câu xong.")
            break
        except LoiModel as e:
            hong += 1
            print(c["ma"], "lỗi model:", e)
            if hong == 3:
                print("Ba câu liền không gọi được, dừng.")
                break
            continue
        co[c["ma"]] = {"ma": c["ma"], "tin": c["tin"], "tho": tho or (cu or {}).get("tho"), "ket_qua": r}
        luu()
        d = cham(r, c, vb)
        print(c["ma"], "đạt" if d["dat"] else "CHƯA", r["trang_thai"], r["them"].get("giay_model"), "s,", r["them"].get("token_vao"), "token vào", flush=True)
    print(f"\n{m['ten']}: đã có {len(co)}/{len(bo)} câu, lần này gọi {luot} lượt")
    tong_ket(list(co.values()), vb, bo)


if __name__ == "__main__":
    main()
