import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from config import NGAY_CHOT_DU_LIEU

NGAN_SACH = 24000
TOI_DA_DOAN = 1800
TOI_DA_DB = 4000


def vn(d):
    try:
        return dt.date.fromisoformat(str(d)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(d)


def _gon(x):
    if isinstance(x, dict):
        return {k: _gon(v) for k, v in x.items() if k != "nguon" and v not in (None, "", [], {})}
    if isinstance(x, list):
        return [_gon(v) for v in x]
    if isinstance(x, str) and len(x) == 10 and x[4] == "-" and x[7] == "-":
        return vn(x)
    return x


def _nhan_luat(d):
    k = f" khoản {d['khoan']}" if d.get("khoan") else ""
    dieu = f" – Điều {d['dieu']}{k}" if d.get("dieu") else ""
    return f"{d.get('ten_van_ban')} {d.get('so_hieu')}{dieu}"


def _nhan_hoso(d):
    return f"{d.get('ma_kh')} – {d.get('ten_giay')} (giai đoạn {d.get('stage')}" + (
        f", đợt {d['tranche']}" if d.get("tranche") else "") + ")"


def xep_doan(docs):
    goc = [d for d in docs if not d.get("lien_ke_cua")]
    ke = {}
    for d in docs:
        if d.get("lien_ke_cua"):
            ke.setdefault(d["lien_ke_cua"], []).append(d)
    nhom = {}
    for d in goc:
        nhom.setdefault(d.get("sq_id"), []).append(d)
    for v in nhom.values():
        v.sort(key=lambda d: -d.get("diem_gop", 0))
    out = []
    for i in range(max((len(v) for v in nhom.values()), default=0)):
        for v in nhom.values():
            if i < len(v):
                d = v[i]
                truoc = [x for x in ke.get(d["id"], []) if x.get("stt", 0) < d.get("stt", 0)]
                sau = [x for x in ke.get(d["id"], []) if x.get("stt", 0) > d.get("stt", 0)]
                out += truoc + [d] + sau
    return out


def _sap_den_han(kq):
    d = lambda x: vn(x) if x else "?"
    dong = [f"Ngày tham chiếu {d(kq.get('ngay_tham_chieu'))}, xét đến {d(kq.get('den_ngay'))}."]
    theo_buoc = {}
    for m in kq.get("moc_sap_toi") or []:
        theo_buoc.setdefault(m["ten_buoc"], []).append(m)
    dong.append("A. Mốc tiến độ rơi vào khoảng này, theo từng bước:")
    if not theo_buoc:
        dong.append("- (không có)")
    for buoc, ds in theo_buoc.items():
        dong.append(f"- {buoc} – {len(ds)} khách: " + "; ".join(
            f"{m['ma_kh']} {m['ho_ten']} {d(m['ngay'])} ({m['loai_ngay']})" for m in ds))
    han = kq.get("han_nop_ho_so_sang_ten") or []
    sap = [h for h in han if not h.get("qua_han")]
    qua = [h for h in han if h.get("qua_han")]
    dong.append("B. Hạn nộp hồ sơ sang tên theo luật (ngày bàn giao + 50 ngày), khách chưa nộp:")
    dong.append(f"- Sắp đến hạn – {len(sap)} khách: " + ("; ".join(
        f"{h['ma_kh']} {h['ho_ten']} hạn {d(h['han_nop'])} (còn {h['so_ngay_con_lai']} ngày)" for h in sap) or "(không có)"))
    dong.append(f"- ĐÃ QUÁ HẠN – {len(qua)} khách: " + ("; ".join(
        f"{h['ma_kh']} {h['ho_ten']} hạn {d(h['han_nop'])} (quá {-h['so_ngay_con_lai']} ngày)" for h in qua) or "(không có)"))
    dong.append(f"C. Hạn thanh toán từng đợt: {kq.get('han_thanh_toan_tung_dot') or '[chưa có dữ liệu]'}")
    return "\n".join(dong)


def dung(state):
    bang, phan, dai = {}, [], 0
    for i, t in enumerate(state.get("tai_lieu_tam") or [], 1):
        ma = f"T{i}"
        nhan = f"Giấy vừa tải lên, CHƯA DUYỆT – {t.get('ten')}"
        txt = t.get("text", "")[:TOI_DA_DOAN * 2] + (" …[cắt bớt]" if len(t.get("text", "")) > TOI_DA_DOAN * 2 else "")
        s = f"[{ma}] {nhan}:\n{txt}"
        bang[ma] = {"loai": "tam", "nhan": nhan, "ten": t.get("ten"), "viec_id": t.get("viec_id")}
        phan.append(s)
        dai += len(s)
    for i, r in enumerate(state.get("db_results") or [], 1):
        ma = f"D{i}"
        if "ket_qua" not in r:
            noi_dung = f"LỖI: {r.get('loi')}"
        elif r["ham"] == "ds_sap_den_han" and isinstance(r["ket_qua"], dict):
            noi_dung = _sap_den_han(r["ket_qua"])
        else:
            noi_dung = json.dumps(_gon(r.get("ket_qua")), ensure_ascii=False)
        noi_dung = noi_dung[:TOI_DA_DB] + (" …[cắt bớt]" if len(noi_dung) > TOI_DA_DB else "")
        args = ", ".join(f"{k}={v}" for k, v in (r.get("args") or {}).items())
        s = f"[{ma}] CSDL tiến độ – {r['ham']}({args}):\n{noi_dung}"
        bang[ma] = {"loai": "db", "ham": r["ham"], "args": r.get("args"), "nguon": _nguon_db(r.get("ket_qua"))}
        phan.append(s)
        dai += len(s)
    nl = nh = 0
    for d in xep_doan(state.get("docs") or []):
        luat = d.get("collection") == "luat"
        if luat:
            nl += 1
            ma = f"L{nl}"
            nhan = _nhan_luat(d)
        else:
            nh += 1
            ma = f"H{nh}"
            nhan = _nhan_hoso(d)
        txt = d["text"][:TOI_DA_DOAN] + (" …[cắt bớt]" if len(d["text"]) > TOI_DA_DOAN else "")
        s = f"[{ma}] {nhan}:\n{txt}"
        if dai + len(s) > NGAN_SACH:
            if luat:
                nl -= 1
            else:
                nh -= 1
            continue
        bang[ma] = {"loai": "luat" if luat else "hoso", "id": d["id"], "nhan": nhan, "doan": d}
        phan.append(s)
        dai += len(s)
    chua_co = _chua_co(state)
    if chua_co:
        phan.append("VĂN BẢN CHƯA CÓ TRONG KHO (đang có hiệu lực tại ngày áp dụng của câu hỏi nhưng hệ thống chưa có nội "
                    "dung; không có mã trích dẫn):\n" + "\n".join(f"- {x}" for x in chua_co))
    dau = (f"NGUỒN (ngày chốt dữ liệu = hôm nay = {vn(state.get('ngay_tham_chieu') or NGAY_CHOT_DU_LIEU)}; "
           f"{len(bang)} nguồn):")
    return dau + "\n\n" + "\n\n".join(phan) if phan else dau + "\n(không có nguồn nào)", bang


def _chua_co(state):
    from rag.tim_kiem import van_ban_chua_co
    out = []
    for s in state.get("tat_ca_cau_con") or []:
        if s.get("tool") == "luat":
            out += van_ban_chua_co((s.get("filters") or {}).get("ngay_ap_dung"))
    return list(dict.fromkeys(out))


def _nguon_db(x, out=None):
    out = set() if out is None else out
    if isinstance(x, dict):
        if isinstance(x.get("nguon"), str):
            out.add(x["nguon"])
        for v in x.values():
            _nguon_db(v, out)
    elif isinstance(x, list):
        for v in x:
            _nguon_db(v, out)
    return sorted(out)
