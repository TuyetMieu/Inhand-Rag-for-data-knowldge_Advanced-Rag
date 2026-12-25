import datetime as dt
import json
import sys
import tempfile
import time
from pathlib import Path

from dien_ho_so import cau_hinh, dien, tro_ly_ho_so
from dien_ho_so.nhap_tai_lieu import api
from tro_ly_chung.goi_api import HetMienPhi, LoiModel, chat, mo_hinh

KQ = cau_hinh.GOC / "ket_qua_so_sanh"
BO = json.loads((cau_hinh.GOC / "bo_thu.json").read_text(encoding="utf-8"))
GIAY_VAO = ["PHIẾU THÔNG TIN KHÁCH HÀNG", "Mã khách hàng: KH045", "Họ và tên: Bùi Thu Vy", "Email: thu.vy.moi@example.com"]


def chuan_bi():
    import atexit
    import docx
    from dien_ho_so import khach_moi
    thu = khach_moi.dung_thu()
    thu.__enter__()
    atexit.register(thu.__exit__, None, None, None)
    tam = Path(tempfile.mkdtemp(prefix="bo_thu_ho_so_"))
    cau_hinh.KHO_TAI_LIEU, dien.RA = tam / "kho", tam / "xuat"
    hn = dt.date.fromisoformat(BO["hom_nay"])
    cau_hinh.hom_nay = lambda: hn
    d = docx.Document()
    for x in GIAY_VAO:
        d.add_paragraph(x)
    d.save(tam / "phieu KH045.docx")
    ma = api.nhan_file([tam / "phieu KH045.docx"])[0]["ma"]
    for x in api.xem(ma)["muc"]:
        if x["trang_thai"] == "can_hoi":
            api.sua_muc(ma, x["khoa"], x["gia_tri"])
    assert api.duyet(ma)["ok"]


def mot(c, model, goi):
    dem = []

    def g(*a, **k):
        if len(dem) and mo_hinh(model)["luot_moi_phut"] < 12:
            time.sleep(6)
        dem.append(1)
        return goi(*a, **k)
    yc = {"hom_nay": BO["hom_nay"], "phien": f"{model}-{c['id']}", "phieu": {"bds": c["bds"]} if c.get("bds") else {}, "model": model}
    t0 = time.time()
    for t in c.get("truoc", []):
        tro_ly_ho_so.tra_loi({**yc, "tin": t}, g)
    try:
        r = tro_ly_ho_so.tra_loi({**yc, "tin": c["tin"]}, g)
    except HetMienPhi:
        raise
    except LoiModel as e:
        return {"id": c["id"], "loi": str(e)[:200], "luot": len(dem), "giay": round(time.time() - t0, 1)}
    t = r["them"]
    return {"id": c["id"], "trang_thai": r["trang_thai"], "viec": t["viec"], "tra_loi": r["tra_loi"], "ma_kh": r["phieu"].get("ma_kh"), "giay_soan": r["phieu"].get("giay") or [], "duyet": t["cho_duyet"], "tep": len(r["tep"]),
            "muc": {x["khoa"]: x["gia_tri"] for p in t["phieu_soan"] for x in p["muc"] if x["gia_tri"] is not None}, "luot": len(dem), "giay": round(time.time() - t0, 1)}


def cham(c, r):
    if "loi" in r:
        return ["không trả lời: " + r["loi"]]
    s = []
    for k in ("viec", "trang_thai", "ma_kh", "duyet"):
        if k in c and c[k] != r[k]:
            s.append(f"{k}: cần {c[k]}, được {r[k]}")
    if "giay" in c and c["giay"] != r["giay_soan"]:
        s.append(f"giấy: cần {c['giay']}, được {r['giay_soan']}")
    if "tep" in c and c["tep"] != bool(r["tep"]):
        s.append(f"file: cần {c['tep']}, được {r['tep']}")
    s += [f"thiếu chữ “{x}”" for x in c.get("can", []) if x.lower() not in r["tra_loi"].lower()] + [f"có chữ cấm “{x}”" for x in c.get("cam", []) if x.lower() in r["tra_loi"].lower()]
    return s + [f"{k}: cần {v}, được {r['muc'].get(k)}" for k, v in c.get("phieu", {}).items() if r["muc"].get(k) != v]


def doc(model):
    f = KQ / f"{model}.jsonl"
    return {x["id"]: x for x in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else {}


def bang(ten, kq):
    ds = [(c, cham(c, kq[c["id"]])) for c in BO["cau"] if c["id"] in kq]
    dat = sum(not s for _, s in ds)
    can_model = [c["id"] for c, _ in ds if kq[c["id"]]["luot"]]
    print(f"{ten}: {dat}/{len(ds)} đạt (bộ thử {len(BO['cau'])} câu); {len(can_model)} câu dùng model, {sum(kq[c['id']]['luot'] for c, _ in ds)} lượt; "
          f"trong đó đạt {sum(not s for c, s in ds if kq[c['id']]['luot'])}/{len(can_model)}; câu chậm nhất {max((kq[c['id']]['giay'] for c, _ in ds), default=0)} giây")
    for c, s in ds:
        if s:
            print(f"  {c['id']} “{c['tin']}”: " + "; ".join(s))
    return dat == len(BO["cau"])


def chay(model, goi=chat, luu=True):
    kq = {k: v for k, v in doc(model).items() if "loi" not in v} if luu and "--lai" not in sys.argv else {}
    KQ.mkdir(exist_ok=True)
    for c in BO["cau"]:
        if c["id"] in kq:
            continue
        try:
            kq[c["id"]] = mot(c, model, goi)
        except HetMienPhi as e:
            print(f"Dừng: {e}. Chạy lại lệnh này để làm tiếp từ câu {c['id']}.")
            break
        if luu:
            (KQ / f"{model}.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in kq.values()), encoding="utf-8")
    return kq


def main():
    ten = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--cham" in sys.argv:
        for f in sorted(KQ.glob("*.jsonl")):
            bang(f.stem, doc(f.stem))
        return
    chuan_bi()
    if "--chi-luat" in sys.argv:
        def khong(*a, **k):
            raise LoiModel("câu này cần model")
        bang("chỉ quy tắc", chay("nemotron", khong, False))
        return
    for m in ten or ["nemotron"]:
        mo_hinh(m)
        bang(m, chay(m))


if __name__ == "__main__":
    main()
