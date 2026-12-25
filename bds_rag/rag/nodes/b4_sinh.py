import datetime as dt
import re

from rag import ngu_canh
from rag import tim_kiem as T
from rag.nodes.b3_sau_tim import ds_cau_con, ngu_canh_he_thong
from rag.nodes.chung import goi_llm, prompt

TOI_DA_LAM_LAI = 2


def toi_da_lam_lai():
    from rag.cai_dat import lay
    return int(lay().get("toi_da_sinh_lai", TOI_DA_LAM_LAI))
LUU_Y_PHAP_LY = ("Lưu ý: thông tin pháp lý trên chỉ để tham khảo, dựa trên các văn bản có trong kho; khi có tranh chấp "
                 "cần luật sư xem lại.")

RE_NGAY = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])")
RE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
RE_NGAY_CHU = re.compile(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", re.I)
RE_TIEN = re.compile(r"(?<![\w/.,-])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{4,}(?:,\d+)?)(?![\w/-]|[.,]\d)")
RE_PHAN_TRAM = re.compile(r"(?<![\w/.,])(\d+(?:,\d+)?)\s*%")
RE_SO = re.compile(r"\d+(?:[.,]\d+)*")
SO = r"\d+(?:[.,]\d+)*[ \t]*%?"
DON_VI = r"(?:/(?:ngày|tháng|năm))?(?:[ \t]*(?:ngày|tháng|năm|đồng|VNĐ|VND|đ|m2|m²)(?!\w))?"
RE_DON_VI = re.compile(r"/(?:ngày|tháng|năm)|[ \t]*(?:ngày|tháng|năm|đồng|VNĐ|VND|đ|m2|m²)(?!\w)")
TOAN_TU = r"(?:[ \t]*[×x\*/+−][ \t]*|[ \t]+-[ \t]+|[ \t]+:[ \t]+|:)"
RE_CO_TOAN_TU = re.compile(rf"{SO}{DON_VI}{TOAN_TU}{SO}")
BIEU_THUC = rf"{SO}{DON_VI}(?:{TOAN_TU}{SO}{DON_VI})*"
RE_CHUOI = re.compile(rf"(?<!\d[–-]){BIEU_THUC}(?:[ \t]*(?:=|≈)[ \t]*{BIEU_THUC})+")
RE_MA = re.compile(r"\[([^\]\[]{1,60})\]")
RE_MOT_MA = re.compile(r"^[DLHT]\d+$")


def _gia_tri(tok):
    t = tok.strip()
    pt = t.endswith("%")
    t = t.rstrip("%").strip()
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", t):
        t = t.replace(".", "")
    v = float(t)
    return v / 100 if pt else v


def _khoa_so(tok):
    s = re.sub(r"[.,\s%]", "", tok).lstrip("0")
    return s or "0"


def _tap_nguon(khoi, state):
    so, ngay = set(), set()
    txt = khoi + "\n" + state.get("question", "") + "\n" + state.get("rewritten", "")
    for m in RE_SO.finditer(txt):
        so.add(_khoa_so(m.group(0)))
    for m in RE_NGAY.finditer(txt):
        ngay.add((int(m[3]), int(m[2]), int(m[1])))
    for m in RE_ISO.finditer(txt):
        ngay.add((int(m[1]), int(m[2]), int(m[3])))
    for m in RE_NGAY_CHU.finditer(txt):
        ngay.add((int(m[3]), int(m[2]), int(m[1])))

    def duyet(x):
        if isinstance(x, dict):
            for v in x.values():
                duyet(v)
        elif isinstance(x, list):
            for v in x:
                duyet(v)
        elif isinstance(x, bool):
            pass
        elif isinstance(x, int):
            so.add(str(x))
        elif isinstance(x, float):
            so.add(_khoa_so(f"{x}"))
            if x < 1:
                so.add(_khoa_so(f"{round(x * 100, 4):g}".replace(".", ",")))
        elif isinstance(x, str):
            for m in RE_ISO.finditer(x):
                ngay.add((int(m[1]), int(m[2]), int(m[3])))
    for r in state.get("db_results") or []:
        duyet(r.get("ket_qua"))
    return so, ngay


def bo_dinh_dang(s):
    s = re.sub(r"\*\*|__|`", "", s)
    return re.sub(r"(?m)^\s*>\s?", "", s)


def _bo_ngay(s):
    for r in (RE_NGAY_CHU, RE_NGAY, RE_ISO):
        s = r.sub("‹ngày›", s)
    return s


def _tinh(bt):
    bt = RE_DON_VI.sub("", bt)
    py = ""
    for p in re.split(rf"({SO})", bt):
        if re.fullmatch(SO, p.strip() or "x"):
            py += repr(_gia_tri(p))
        elif p.strip():
            py += {"×": "*", "x": "*", "*": "*", ":": "/", "/": "/", "+": "+", "-": "-", "−": "-"}[p.strip()]
    return eval(py, {"__builtins__": {}}, {})


def _khop(tinh, kq, dau):
    sai_so = max(1.0, abs(kq) * (1e-2 if dau == "≈" else 1e-6)) if abs(kq) >= 1000 else max(abs(kq) * 1e-3, 1e-6)
    return abs(tinh - kq) <= sai_so


def _so_dep(v):
    return f"{round(v):,}".replace(",", ".") if abs(v) >= 1000 else f"{v:.6g}".replace(".", ",")


def la_dong_tinh(x):
    x = _bo_ngay(bo_dinh_dang(x))
    return x.lstrip().startswith(("=", "≈")) or any(RE_CO_TOAN_TU.search(m.group(0)) for m in RE_CHUOI.finditer(x))


def kiem_phep_tinh(tra_loi):
    s = _bo_ngay(bo_dinh_dang(tra_loi))
    s = re.sub(r"[ \t]*\n\s*(?=[=≈])", " ", s)
    dung, loi = [], []
    for m in RE_CHUOI.finditer(s):
        phan = re.split(r"[ \t]*(=|≈)[ \t]*", m.group(0).strip())
        ve, dau = phan[0::2], phan[1::2]
        if len(ve) > 2 and not RE_CO_TOAN_TU.search(ve[0]) and re.search(r"[^\W\d_][ \t]*$", s[:m.start()]):
            ve, dau = ve[1:], dau[1:]
        if not any(RE_CO_TOAN_TU.search(v) for v in ve):
            continue
        try:
            gt = [_tinh(v) for v in ve]
        except (KeyError, ValueError, SyntaxError, ZeroDivisionError):
            continue
        for i in range(len(dau)):
            if _khop(gt[i], gt[i + 1], dau[i]):
                for t in RE_SO.finditer(RE_DON_VI.sub("", ve[i + 1])):
                    dung.append(t.group(0))
                if abs(gt[i + 1]) >= 1000 and gt[i + 1] != round(gt[i + 1]):
                    dung.append(str(round(gt[i + 1])))
            else:
                loi.append(f"Phép tính sai: «{ve[i]} {dau[i]} {ve[i + 1]}» – kết quả đúng là {_so_dep(gt[i])}, "
                           "phải sửa lại")
                break
    return dung, loi


RE_SO_HIEU = re.compile(r"(?<![\w/])\d{1,4}/\d{4}/(?:QH\d{2}|NĐ-CP|ND-CP|TT-[A-ZĐ]+|NQ-[A-ZĐ]+|QĐ-[A-ZĐ]+)")
RE_TEN_NAM = re.compile(r"(Bộ luật|Luật|BLDS)(?:\s+([A-ZĐ][^\d\[\]()\n,;.:]{1,60}?))?\s+(?:năm\s+)?((?:19|20)\d\d)(?![\d/])")
RE_DIEU = re.compile(r"Điều\s+(\d+)")
RE_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
VIET_TAT = {"kdbđs": "kinh doanh bất động sản", "kdbds": "kinh doanh bất động sản", "hngđ": "hôn nhân và gia đình",
            "hngd": "hôn nhân và gia đình", "tncn": "thuế thu nhập cá nhân", "thuế tncn": "thuế thu nhập cá nhân"}


def _ten_chuan(ten):
    t = re.sub(r"\(.*?\)", "", ten).strip().lower()
    t = re.sub(r"^(bộ luật|luật)\s+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    t = VIET_TAT.get(t, t)
    return re.sub(r"(?<!\w)(?:bđs|bds)(?!\w)", "bất động sản", t)


def _van_ban_kho():
    reg = T._registry()
    ten, sh = {}, set()
    for v in reg["van_ban"] + reg.get("chua_co", []):
        nam = v["so_hieu"].split("/")[1]
        ten[(_ten_chuan(v["ten"]), nam)] = v.get("id") or f"chua_co:{v['so_hieu']}"
        if v["ten"].startswith("Bộ luật Dân sự"):
            ten[("blds", nam)] = v["id"]
        sh.add(v["so_hieu"])
    return ten, sh


RE_GIAY_TRUOC = re.compile(r"(?:[Hh]ợp đồng|HĐMB|HĐC|HĐĐC|[Pp]hụ lục|[Bb]iên bản|[Pp]hiếu|[Tt]hông báo|[Gg]iấy|"
                           r"[Tt]hỏa thuận|[Cc]am kết)(?:(?!\b(?:và|theo|tại|Luật|luật)\b)[^.;:\n\[\]]){0,35}[\s(,–-]*$")
RE_LUAT_SAU = re.compile(r"\s*(?:của\s+|tại\s+)?(?:Luật|Bộ luật|BLDS|Nghị định|NĐ|Thông tư)\b")
RE_KHONG_CAN_CU = re.compile(r"chưa có căn cứ|không có đoạn luật|(?:chưa|không) có (?:\S+ )?trong kho", re.I)


def kiem_can_cu_luat(tra_loi, bang):
    loi = []
    ten_kho, sh_kho = _van_ban_kho()
    van_luat = " ".join(b["doan"].get("text", "") for b in bang.values() if b["loai"] == "luat")
    toan_van, tra_loi = tra_loi, "\n".join(x for x in tra_loi.splitlines() if not RE_KHONG_CAN_CU.search(x))
    for m in RE_SO_HIEU.finditer(tra_loi):
        if m.group(0).replace("ND-CP", "NĐ-CP") not in sh_kho and m.group(0) not in van_luat:
            loi.append(f"Văn bản {m.group(0)} không có trong kho luật: không được nêu làm căn cứ")
    for m in RE_TEN_NAM.finditer(tra_loi):
        if m.group(1) == "BLDS":
            k = ("blds", m.group(3))
        elif not m.group(2):
            continue
        else:
            k = (_ten_chuan(m.group(2)), m.group(3))
        if k not in ten_kho and m.group(0) not in van_luat:
            loi.append(f"«{m.group(0).strip()}» không có trong kho luật (kiểm tên và năm văn bản theo NGUỒN); kho "
                       "không có thì nói chưa có căn cứ, không nêu")
    doan = []
    for m in RE_MA.finditer(toan_van):
        for c in re.split(r"[,;]", m.group(1)):
            if c.strip() in bang and bang[c.strip()]["loai"] == "luat":
                doan.append(bang[c.strip()]["doan"])
    for x in tra_loi.splitlines():
        if x.lstrip().startswith("#"):
            continue
        for m in RE_DIEU.finditer(x):
            n, sau = m.group(1), x[m.end():m.end() + 25]
            if re.match(r"\.\d", sau) or re.match(r"\s*(?:của\s+)?(?:[Hh]ợp đồng|HĐMB|HĐ)(?!\w)", sau):
                continue
            if RE_GIAY_TRUOC.search(x[max(0, m.start() - 45):m.start()]) and not RE_LUAT_SAU.match(sau):
                continue
            if not any(str(d.get("dieu")) == n or re.search(rf"Điều\s+{n}(?!\d)", d.get("text", "")) for d in doan):
                loi.append(f"«{x.strip()[:90]}» nêu Điều {n} nhưng câu trả lời không trích đoạn luật [L…] nào của "
                           "Điều đó; căn cứ luật chỉ lấy từ đoạn [L…], không lấy từ hồ sơ/CSDL – NGUỒN không có thì nói "
                           "chưa có căn cứ trong kho")
    if RE_CJK.search(toan_van):
        loi.append(f"Câu trả lời lẫn chữ không phải tiếng Việt: «{''.join(RE_CJK.findall(toan_van))[:20]}» – viết lại "
                   "bằng tiếng Việt")
    return loi


def kiem_code(state, tra_loi, bang, khoi):
    tra_loi = bo_dinh_dang(tra_loi)
    loi = []
    so_nguon, ngay_nguon = _tap_nguon(khoi, state)
    kq_tinh, loi_tinh = kiem_phep_tinh(tra_loi)
    loi += loi_tinh
    so_nguon |= {_khoa_so(x) for x in kq_tinh}
    for m in RE_NGAY.finditer(tra_loi):
        try:
            d = (int(m[3]), int(m[2]), int(m[1]))
            dt.date(*d)
        except ValueError:
            loi.append(f"Ngày không hợp lệ: {m.group(0)}")
            continue
        x = dt.date(*d)
        ke = {(y.year, y.month, y.day) for y in (x - dt.timedelta(days=1), x + dt.timedelta(days=1))}
        if d not in ngay_nguon and not (ke & ngay_nguon):
            loi.append(f"Ngày {m.group(0)} không có trong nguồn")
    for m in RE_TIEN.finditer(tra_loi):
        if _khoa_so(m.group(1)) not in so_nguon and not re.fullmatch(r"(19|20)\d\d", m.group(1)):
            loi.append(f"Số {m.group(1)} không có trong nguồn và không phải kết quả phép tính đã kiểm")
    for m in RE_PHAN_TRAM.finditer(tra_loi):
        if _khoa_so(m.group(1)) not in so_nguon and m.group(1) != "100":
            loi.append(f"Tỷ lệ {m.group(0)} không có trong nguồn")
    da_trich = []
    for m in RE_MA.finditer(tra_loi):
        ma = [x.strip() for x in re.split(r"[,;]", m.group(1))]
        if all(RE_MOT_MA.match(x) for x in ma):
            for x in ma:
                if x not in bang:
                    loi.append(f"Mã nguồn [{x}] không tồn tại")
                elif x not in da_trich:
                    da_trich.append(x)
    if bang and not da_trich:
        loi.append("Câu trả lời không có trích dẫn nguồn nào")
    dong = tra_loi.splitlines()
    co_ma = [bool(re.search(r"\[[DLHT]\d+", x)) for x in dong]
    khoi_so, k = [], 0
    for x in dong:
        if not x.strip():
            k += 1
        khoi_so.append(k)
    khoi_co_ma = {khoi_so[i] for i, c in enumerate(co_ma) if c}

    def so_lieu(x):
        return ({_khoa_so(m.group(1)) for m in RE_TIEN.finditer(x)} | {_khoa_so(m.group(1)) for m in RE_PHAN_TRAM.finditer(x)}
                | {m.group(0) for m in RE_NGAY.finditer(x)})
    da_co_nguon = set().union(*(so_lieu(x) for i, x in enumerate(dong) if co_ma[i])) if any(co_ma) else set()
    da_co_nguon |= {_khoa_so(x) for x in kq_tinh}
    i_cc = khoi.find("VĂN BẢN CHƯA CÓ TRONG KHO")
    if i_cc >= 0:
        da_co_nguon |= so_lieu(khoi[i_cc:])
    da_co_nguon |= so_lieu(khoi.split("\n", 1)[0] + "\n" + (state.get("question") or "") + "\n"
                           + (state.get("rewritten") or ""))
    for i, x in enumerate(dong):
        if x.lstrip().startswith("#") or la_dong_tinh(x):
            continue
        sl = so_lieu(x)
        if sl and not (co_ma[i] or khoi_so[i] in khoi_co_ma or sl <= da_co_nguon):
            loi.append(f"Dòng có số liệu nhưng không có mã nguồn: «{x.strip()[:100]}»")
    sq = {s["id"]: s for s in state.get("tat_ca_cau_con") or []}
    for x in da_trich:
        b = bang.get(x)
        if not b or b["loai"] != "luat":
            continue
        d = b["doan"]
        nad = (sq.get(d.get("sq_id"), {}).get("filters") or {}).get("ngay_ap_dung")
        dung_duoc, ngay = T.van_ban_dung_duoc(nad)
        if d.get("van_ban_id") not in dung_duoc:
            loi.append(f"[{x}] {d.get('so_hieu')} không còn hiệu lực tại {ngay:%d/%m/%Y}")
        for sh in d.get("so_hieu_chua_xac_minh") or []:
            if sh and sh in tra_loi:
                loi.append(f"Số hiệu {sh} trong [{x}] chưa xác minh được, không được nêu như chắc chắn")
    loi += kiem_can_cu_luat(tra_loi, bang)
    return list(dict.fromkeys(loi)), da_trich


def generate(state):
    khoi, bang = ngu_canh.dung(state)
    ck = state.get("check") or {}
    loi = ck.get("loi") if state.get("answer_loops") else None
    lt = ("\nLẦN TRƯỚC CÂU TRẢ LỜI BỊ LỖI, PHẢI SỬA:\n" + "\n".join(f"- {x}" for x in loi) + "\n") if loi else ""
    if loi and ck.get("loai") == "code" and state.get("answer"):
        lt += ("\nCÂU TRẢ LỜI LẦN TRƯỚC (giữ phần đúng, chỉ sửa các lỗi trên, viết lại đầy đủ):\n<<<\n"
               + state["answer"].strip() + "\n>>>\n")
    goc = state["question"].strip()
    cg = f"(Câu hỏi gốc của người dùng: {goc})" if goc != state["rewritten"].strip() else ""
    try:
        tl, vet = goi_llm("generate", ngu_canh_he_thong(khoi),
                          prompt("generate", CAU_HOI=state["rewritten"], CAU_GOC=cg, LOI_TRUOC=lt), max_tokens=1200)
    except Exception as e:
        tl, vet = f"[Không sinh được câu trả lời: {type(e).__name__}]", f"generate: LLM lỗi {e}"
    if RE_CJK.search(tl):
        lt2 = lt + ("\nLẦN TRƯỚC CÂU TRẢ LỜI LẪN CHỮ KHÔNG PHẢI TIẾNG VIỆT («" + "".join(RE_CJK.findall(tl))[:20]
                    + "»). CHỈ VIẾT BẰNG TIẾNG VIỆT.\n")
        try:
            tl2, vet2 = goi_llm("generate", ngu_canh_he_thong(khoi),
                                prompt("generate", CAU_HOI=state["rewritten"], CAU_GOC=cg, LOI_TRUOC=lt2), max_tokens=1200)
            tl, vet = tl2, f"{vet}; lẫn chữ CJK → sinh lại: {vet2}"
        except Exception as e:
            vet += f"; lẫn chữ CJK, sinh lại lỗi {type(e).__name__}"
        if RE_CJK.search(tl):
            tl = re.sub(r"[ \t]*" + RE_CJK.pattern + r"+", "", tl)
            vet += "; đã xóa cụm chữ CJK còn sót"
    return {"answer": tl, "trace": [f"{vet}; khối nguồn {len(khoi)} ký tự, {len(bang)} nguồn"]}


def check(state):
    khoi, bang = ngu_canh.dung(state)
    tl = state.get("answer") or ""
    loi, da_trich = kiem_code(state, tl, bang, khoi)
    vet = [f"check (code): {len(loi)} lỗi" + (f": {loi}" if loi else "")]
    loai = "code" if loi else ""
    if not loi:
        try:
            kq, v = goi_llm("check", ngu_canh_he_thong(khoi), prompt("check", CAU_HOI=state["rewritten"], TRA_LOI=tl),
                            json_out=True, max_tokens=400)
            loi_llm = [str(x) for x in kq.get("loi") or []] if kq.get("ok") is False or kq.get("loi") else []
            vet.append(f"{v} -> " + ("đạt" if not loi_llm else f"{len(loi_llm)} lỗi: {loi_llm}"))
            loi = ["(LLM soát) " + x for x in loi_llm]
            loai = "llm" if loi else ""
        except Exception as e:
            vet.append(f"check (LLM): lỗi {type(e).__name__} -> chỉ dựa vào kiểm tra bằng code")
    return {"check": {"ok": not loi, "loi": loi, "loai": loai}, "citations": da_trich, "trace": vet}


def sau_check(state):
    ck = state.get("check") or {}
    if not ck.get("ok", True) and (state.get("answer_loops") or 0) < toi_da_lam_lai():
        return "sua_loi" if ck.get("loai") == "code" else "lam_lai"
    return "finalize"


def sua_loi(state):
    n = (state.get("answer_loops") or 0) + 1
    return {"answer_loops": n, "trace": [f"check -> lỗi số liệu/trích dẫn, sinh lại lần {n}/{toi_da_lam_lai()} "
                                         "(giữ nguồn, gửi kèm danh sách lỗi)"]}


def lam_lai(state):
    n = (state.get("answer_loops") or 0) + 1
    return {"answer_loops": n, "missing": [], "trace": [f"check -> LLM soát thấy khẳng định không có nguồn, làm lại "
                                                        f"lần {n}/{toi_da_lam_lai()} từ rewrite"]}


def _dong_nguon(ma, b):
    if b["loai"] == "tam":
        return f"[{ma}] {b['nhan']}"
    if b["loai"] == "db":
        args = ", ".join(f"{k}={v}" for k, v in (b.get("args") or {}).items())
        ng = "; ".join(b.get("nguon") or [])[:200]
        return f"[{ma}] CSDL tiến độ – {b['ham']}({args})" + (f" – gốc Excel: {ng}" if ng else "")
    d = b["doan"]
    if b["loai"] == "luat":
        tr = (f", trang {d['trang_tu']}" + (f"–{d['trang_den']}" if d.get("trang_den") != d.get("trang_tu") else "")
              if d.get("trang_tu") else "")
        return f"[{ma}] {b['nhan'].split(' [CẢNH BÁO')[0]} – file {d.get('file')}{tr}"
    dd = d.get("duong_dan")
    dd = dd[0] if isinstance(dd, list) and dd else dd
    return f"[{ma}] {b['nhan']} – {dd}"


def finalize(state):
    khoi, bang = ngu_canh.dung(state)
    tl = state.get("answer") or ""
    ck = state.get("check") or {}
    da_trich = state.get("citations")
    if da_trich is None or not ck:
        da_trich = []
        for m in RE_MA.finditer(tl):
            for x in (s.strip() for s in re.split(r"[,;]", m.group(1))):
                if x in bang and x not in da_trich:
                    da_trich.append(x)
    phan = [tl.strip()]
    if ck and not ck.get("ok", True):
        phan.append("**Phần chưa xác minh được** (hệ thống tự kiểm thấy, đã thử lại tối đa "
                    f"{toi_da_lam_lai()} lần):\n" + "\n".join(f"- {x}" for x in ck.get("loi", [])))
    if da_trich:
        phan.append("**Nguồn:**\n" + "\n".join(f"- {_dong_nguon(x, bang[x])}" for x in da_trich))
    if any(bang[x]["loai"] == "luat" for x in da_trich):
        phan.append(LUU_Y_PHAP_LY)
    final = "\n\n".join(phan)
    cits = [{"ma": x, **{k: v for k, v in bang[x].items() if k != "doan"},
             **({"chunk_id": bang[x]["doan"]["id"]} if "doan" in bang[x] else {})} for x in da_trich]
    return {"final": final, "citations": cits, "history": [{"hoi": state["question"], "dap": tl}],
            "trace": [f"finalize: {len(da_trich)} nguồn được trích, kiểm tra "
                      + ("đạt" if ck.get("ok", True) else "còn lỗi") + (" (không có bước check)" if not ck else "")]}
