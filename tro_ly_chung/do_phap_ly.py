import json
import sys
import time
from pathlib import Path

from tro_ly_chung.dieu_phoi import DieuPhoi
from tro_ly_chung.goi_api import LoiModel, chat
from tro_ly_chung.hop_dong import ket_qua


def do(dung_model=False, bo="cau"):
    ra = []
    for c in json.loads((Path(__file__).parent / "bo_thu_phap_ly.json").read_text(encoding="utf-8"))[bo]:
        nk = {"goi": 0, "loi": ""}

        def goi(*a, **k):
            nk["goi"] += 1
            try:
                if not dung_model:
                    raise LoiModel("không dùng model")
                time.sleep(6)
                return chat(*a, **k)
            except LoiModel as e:
                nk["loi"] = str(e)
                raise
        gia = lambda t: lambda yc, g=None: ket_qua(t, "x")
        d = DieuPhoi({t: gia(t) for t in ("dat", "luat", "ho_so")}, goi)
        r = d.gui(c["tin"], "x", "2026-12-24")
        co = [m for p in r["phan"] for m in p["them"].get("dau_hieu", [])]
        luat = any(p["tro_ly"] == "luat" and not p["them"].get("dau_hieu") for p in r["phan"])
        ra.append({**c, "ra": co, "luat": luat, "chon": r["chon"], **nk})
    return ra


def cham(kq):
    sot = [x for x in kq if x["can"] and not set(x["can"]) & set(x["ra"]) and not x["luat"]]
    thua = [x for x in kq if not x["can"] and (x["ra"] or x["luat"])]
    lech = [x for x in kq if x["can"] and x not in sot and set(x["ra"]) != set(x["can"])]
    return sot, thua, lech


if __name__ == "__main__":
    bo = "cau_2" if "--bo2" in sys.argv else "cau"
    kq = do("--model" in sys.argv, bo)
    sot, thua, lech = cham(kq)
    co, im = sum(bool(x["can"]) for x in kq), sum(not x["can"] for x in kq)
    print(f"Câu cần nêu luật: {co}, sót {len(sot)}. Câu phải im lặng: {im}, nhắc thừa {len(thua)}. Gọi model {sum(x['goi'] for x in kq)} lượt, lỗi {sum(bool(x['loi']) for x in kq)}.")
    for ten, ds in (("SÓT", sot), ("THỪA", thua), ("khác danh sách", lech)):
        for x in ds:
            print(f"  {ten}: {x['tin']} | cần {x['can']} | ra {x['ra']}{' + trợ lý Luật' if x['luat'] else ''} | {x['chon']}")
