import json
import re

from langgraph.types import Send

from config import NGAY_CHOT_DU_LIEU
from db import truy_van as q
from rag.nodes.chung import goi_llm, prompt
from rag.ngu_canh import vn
from rag.state import XOA

HAM_DB = {"get_tien_do", "get_thanh_toan", "get_hop_dong", "get_khoan_vay", "ds_sap_den_han", "tim_khach"}
TOI_DA_CAU_CON = 4
SO_LUOT_NHO = 3

VIET_TAT = {
    "HĐMB": "hợp đồng mua bán", "HĐC": "hợp đồng đặt cọc", "HĐĐC": "hợp đồng đặt cọc",
    "GCN": "giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở", "CĐT": "chủ đầu tư",
    "LPTB": "lệ phí trước bạ", "KDBĐS": "kinh doanh bất động sản", "BĐS": "bất động sản",
    "TNCN": "thu nhập cá nhân", "QSDĐ": "quyền sử dụng đất", "KPBT": "kinh phí bảo trì",
    "UNC": "ủy nhiệm chi", "ĐKBĐ": "đăng ký biến động", "DKBD": "đăng ký biến động",
    "NĐ": "nghị định", "TT": "thông tư", "HTTL": "hình thành trong tương lai",
}
_RE_VT = re.compile(r"(?<![\w/-])(" + "|".join(sorted(map(re.escape, VIET_TAT), key=len, reverse=True)) + r")(?![\w/-])")
RE_MA_KH = re.compile(r"\bKH\s?0*(\d{1,3})\b", re.I)


def mo_rong_viet_tat(s):
    da = set()

    def thay(m):
        k = m.group(1)
        if k in da:
            return k
        da.add(k)
        return f"{k} ({VIET_TAT[k]})"
    return _RE_VT.sub(thay, s)


def bat_dau(state):
    return {"ung_vien": XOA, "db_results": XOA, "docs": XOA, "trace": XOA, "tat_ca_cau_con": XOA,
            "plan": [], "missing": [], "grade": "", "answer": "", "citations": [], "check": {}, "clarify": None,
            "retrieval_loops": 0, "answer_loops": 0, "lan_tim": 0, "khach": [], "final": "",
            "ngay_tham_chieu": state.get("ngay_tham_chieu") or NGAY_CHOT_DU_LIEU,
            "che_do": state.get("che_do") or "day_du"}


def rewrite(state):
    hoi = state["question"].strip()
    lich_su = (state.get("history") or [])[-SO_LUOT_NHO:]
    loi = (state.get("check") or {}).get("loi") if state.get("answer_loops") else None
    if not lich_su and not loi:
        moi = mo_rong_viet_tat(hoi)
        return {"rewritten": moi, "trace": [f"rewrite: không có lịch sử, chỉ mở rộng viết tắt -> {moi}"]}
    ls = "\n".join(f"- Hỏi: {x['hoi']}\n  Đáp (tóm tắt): {x['dap'][:300]}" for x in lich_su) or "(không có)"
    lt = ("\nLẦN TRẢ LỜI TRƯỚC BỊ LỖI (cần làm rõ câu hỏi để tra cứu lại đúng hơn): " + "; ".join(loi) + "\n") if loi else ""
    kq, vet = goi_llm("rewrite", "Bạn viết lại câu hỏi cho rõ nghĩa. Chỉ trả về câu hỏi.",
                      prompt("rewrite", LICH_SU=ls, CAU_HOI=hoi, LOI_TRUOC=lt), max_tokens=200)
    moi = mo_rong_viet_tat(kq.strip().strip('"').splitlines()[0] if kq.strip() else hoi)
    return {"rewritten": moi, "trace": [f"{vet} -> {moi}"]}


def the_khach(ma):
    t = q.get_tien_do(ma)
    moc = "; ".join(f"{m['ten_buoc']}: " + (vn(m["ngay_thuc_te"]) if m["ngay_thuc_te"] != q.NA else
                                             ("dự kiến " + vn(m["ngay_du_kien"]) if m.get("ngay_du_kien") else "chưa có"))
                    for m in t["moc"])
    tt = t["tinh_trang_tai_ngay_chot"]
    return (f"- {ma}: {t['ho_ten']}, căn {t['ma_can']}. Mốc: {moc}. Tại ngày chốt: {tt.get('trang_thai_ho_so')}"
            + (f", vướng: {tt['ly_do_vuong']}" if tt.get("ly_do_vuong") else "") + ".")


def _chuan_ma(x):
    m = RE_MA_KH.search(str(x or "")) or re.match(r"^\s*0*(\d{1,3})\s*$", str(x or ""))
    return f"KH{int(m.group(1)):03d}" if m else None


def _lam_sach(sq, i, lan, ma_mac_dinh):
    tool = str(sq.get("tool", "")).strip().lower()
    if tool not in ("db", "hoso", "luat"):
        return None
    out = {"id": f"q{lan}_{i}", "tool": tool, "text": str(sq.get("text") or "").strip()}
    f = dict(sq.get("filters") or {})
    if tool == "db":
        ham = sq.get("ham")
        if ham not in HAM_DB:
            return None
        args = {k: v for k, v in dict(sq.get("args") or {}).items() if v not in (None, "")}
        if ham in ("get_tien_do", "get_thanh_toan", "get_hop_dong", "get_khoan_vay"):
            args["ma_kh"] = _chuan_ma(args.get("ma_kh")) or ma_mac_dinh
            if not args["ma_kh"]:
                return None
            args = {k: v for k, v in args.items() if k in ("ma_kh", "ngay_tham_chieu")}
        elif ham == "ds_sap_den_han":
            args = {"so_ngay": int(args.get("so_ngay") or 30), **({"ngay_tham_chieu": args["ngay_tham_chieu"]}
                                                                    if args.get("ngay_tham_chieu") else {})}
        else:
            args = {"tu_khoa": str(args.get("tu_khoa") or out["text"])}
        out.update(ham=ham, args=args, text=out["text"] or ham)
    elif tool == "hoso":
        ma = _chuan_ma(f.get("ma_kh")) or ma_mac_dinh
        st = f.get("stage")
        out["filters"] = {"ma_kh": ma, "stage": int(st) if str(st).isdigit() and 1 <= int(st) <= 5 else None,
                          "tranche": str(f.get("tranche")) if str(f.get("tranche")) in {"1", "2", "3", "4", "5"} else None,
                          "du_kien": bool(f.get("du_kien"))}
    else:
        nad = str(f.get("ngay_ap_dung") or "")
        out["filters"] = {"ngay_ap_dung": nad if re.match(r"^\d{4}-\d{2}-\d{2}$", nad) else None}
    if not out["text"]:
        return None
    return out


def plan(state):
    cau = state["rewritten"]
    lan = (state.get("lan_tim") or 0) + 1
    vet = []
    khach = sorted({_chuan_ma(m.group(0)) for m in RE_MA_KH.finditer(cau)} | set(state.get("khach") or []))
    the = []
    for ma in khach:
        try:
            the.append(the_khach(ma))
        except LookupError:
            return {"clarify": f"Không có khách {ma} trong dữ liệu (chỉ có KH001–KH050). Anh/chị kiểm tra lại mã khách giúp.",
                    "trace": [f"plan: không có khách {ma} -> clarify"]}
    the_s = ("THẺ KHÁCH (từ CSDL, dùng để chọn bộ lọc và ngày áp dụng):\n" + "\n".join(the) + "\n") if the else ""
    lan_truoc = ""
    if state.get("missing"):
        lan_truoc = ("LẦN TÌM TRƯỚC CÒN THIẾU (chỉ lập câu hỏi con cho phần còn thiếu, dùng câu tìm mới, khác lần trước):\n"
                     + "\n".join(f"- {m}" for m in state["missing"])
                     + "\nCÁC CÂU HỎI CON ĐÃ CHẠY:\n"
                     + "\n".join(f"- {s['tool']}: {s['text']}" for s in state.get("tat_ca_cau_con") or []) + "\n")
    he = "Bạn lập kế hoạch tra cứu. Chỉ trả về JSON hợp lệ."
    try:
        kq, v = goi_llm("plan", he, prompt("plan", THE_KHACH=the_s, LAN_TRUOC=lan_truoc, CAU_HOI=cau),
                        json_out=True, max_tokens=700)
        vet.append(v)
    except Exception as e:
        kq = {}
        vet.append(f"plan: LLM lỗi ({type(e).__name__}) -> dùng kế hoạch dự phòng")
    ma_mac_dinh = khach[0] if len(khach) == 1 else None
    for ten in kq.get("ten_khach") or []:
        if khach:
            break
        ds = q.tim_khach(ten)
        if not ds:
            return {"clarify": f"Không tìm thấy khách nào tên \"{ten}\". Anh/chị cho xin mã khách (KH…) hoặc họ tên đầy đủ.",
                    "trace": vet + [f"plan: tim_khach({ten}) = 0 -> clarify"]}
        if len(ds) > 1:
            lst = "; ".join(f"{x['ma_kh']} – {x['ho_ten']} (căn {x['ma_can']})" for x in ds)
            return {"clarify": f"Có {len(ds)} khách khớp tên \"{ten}\": {lst}. Anh/chị hỏi khách nào?",
                    "trace": vet + [f"plan: tim_khach({ten}) = {len(ds)} -> clarify"]}
        ma_mac_dinh = ds[0]["ma_kh"]
        khach = [ma_mac_dinh]
        vet.append(f"plan: tên \"{ten}\" -> {ma_mac_dinh} ({ds[0]['ho_ten']})")
    ds_cau = []
    for i, sq in enumerate(kq.get("cau_hoi_con") or [], 1):
        x = _lam_sach(sq, i, lan, ma_mac_dinh) if isinstance(sq, dict) else None
        if x:
            ds_cau.append(x)
        else:
            vet.append(f"plan: bỏ câu hỏi con không hợp lệ {json.dumps(sq, ensure_ascii=False)[:150]}")
    ds_cau = ds_cau[:TOI_DA_CAU_CON]
    if not ds_cau:
        ds_cau = [{"id": f"q{lan}_1", "tool": "hoso", "text": cau,
                   "filters": {"ma_kh": ma_mac_dinh, "stage": None, "tranche": None, "du_kien": False}}
                  if ma_mac_dinh else {"id": f"q{lan}_1", "tool": "luat", "text": cau, "filters": {"ngay_ap_dung": None}}]
        if ma_mac_dinh:
            ds_cau.append({"id": f"q{lan}_2", "tool": "db", "ham": "get_tien_do", "args": {"ma_kh": ma_mac_dinh},
                           "text": "tiến độ của khách"})
        vet.append("plan: không có câu hỏi con hợp lệ -> kế hoạch dự phòng")
    vet.append("plan: " + " | ".join(
        f"{s['id']} {s['tool']}" + (f" {s['ham']}({s['args']})" if s["tool"] == "db" else f" {s['filters']}")
        + f" «{s['text']}»" for s in ds_cau))
    return {"plan": ds_cau, "tat_ca_cau_con": ds_cau, "lan_tim": lan, "khach": khach, "clarify": None, "trace": vet}


def clarify(state):
    return {"final": state["clarify"], "answer": state["clarify"],
            "history": [{"hoi": state["question"], "dap": state["clarify"]}], "trace": ["clarify: hỏi lại người dùng"]}


def dieu_phoi(state):
    if state.get("clarify"):
        return "clarify"
    return [Send("tool_" + sq["tool"], {"sq": sq, "lan_tim": state["lan_tim"],
                                        "ngay_tham_chieu": state.get("ngay_tham_chieu")}) for sq in state["plan"]]
