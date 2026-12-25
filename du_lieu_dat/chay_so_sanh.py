import argparse
import json
import sys
import time

from du_lieu_dat import tro_ly
from du_lieu_dat.cham import cham
from du_lieu_dat.nap_du_lieu import DAY
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, chat, doc_json

RA = DAY / "ket_qua"


def bang():
    for f in sorted(RA.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        n = len(d)
        g = [x["giay"] for x in d.values() if x.get("giay")]
        print(f"{f.stem:22} đúng cả ba nhóm {sum(x['dung'] for x in d.values())}/{n} | đúng nhóm khớp {sum(x['khop_dung'] for x in d.values())}/{n} | gọi model {sum(x['luot'] for x in d.values())} lượt"
              + (f" | giây mỗi lượt: giữa {sorted(g)[len(g) // 2]}, lâu nhất {max(g)}" if g else ""))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("model", nargs="?", default="luat")
    p.add_argument("--ghep", action="store_true")
    p.add_argument("--cho", type=float, default=4)
    p.add_argument("--cau")
    p.add_argument("--bang", action="store_true")
    p.add_argument("--cham-lai", action="store_true")
    a = p.parse_args()
    RA.mkdir(exist_ok=True)
    if a.bang:
        return bang()
    f = RA / (a.model + ("_ghep" if a.ghep else "") + ".json")
    xong = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    cuoi = [0.0]
    for c in json.loads((DAY / "bo_thu.json").read_text(encoding="utf-8")):
        cu = xong.get(c["id"])
        if (not (cu and cu["chu"]) if a.cham_lai else cu) or a.cau and c["id"] not in a.cau.split(","):
            continue
        goi_xong = []

        def goi(*x, **k):
            if a.cham_lai:
                goi_xong.append({"giay": cu["giay"], "chu": cu["chu"], "json": doc_json(cu["chu"])})
                return goi_xong[-1]
            time.sleep(max(0, cuoi[0] + a.cho - time.time()))
            cuoi[0] = time.time()
            goi_xong.append({"giay": None})
            r = chat(*x, **{**k, "so_lan": 1})
            goi_xong[-1] = r
            return r
        yc = {"hom_nay": "2026-12-24", "phien": f"{a.model}-{a.ghep}-{c['id']}", "model": None if a.model == "luat" else a.model}
        for t in c["truoc"]:
            tro_ly.tra_loi({**yc, "tin": t, "che_do": "luat"})
        try:
            r = tro_ly.tra_loi({**yc, "tin": c["tin"], "che_do": "luat" if a.model == "luat" else None if a.ghep else "model"}, goi)
            k = cham(c, r)
            k["doc"] = r["them"]["doc_cau"]
        except HetMienPhi as e:
            print(f"Dừng ở {c['id']}: {e}. Đã lưu {len(xong)} câu, chạy lại lệnh này để đi tiếp.")
            sys.exit(2)
        except LoiModel as e:
            k = {"dung": False, "khop_dung": False, "sai": f"lỗi gọi model: {e}"}
            if goi_xong and "chu" not in goi_xong[-1]:
                print(c["id"], k["sai"])
                continue
        k.update(tin=c["tin"], luot=len(goi_xong), giay=goi_xong[-1]["giay"] if goi_xong else None, chu=goi_xong[-1].get("chu") if goi_xong else None)
        xong[c["id"]] = k
        f.write_text(json.dumps(xong, ensure_ascii=False, indent=1), encoding="utf-8")
        print(c["id"], "ĐÚNG" if k["dung"] else "SAI ", c["tin"], "" if k["dung"] else "-> " + k["sai"][:300])
    bang()


if __name__ == "__main__":
    main()
