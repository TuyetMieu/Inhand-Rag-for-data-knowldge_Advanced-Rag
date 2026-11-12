"""Kiểm hồ sơ theo schemas/legal_rules.yaml: code tính, LLM chỉ diễn giải (kịch bản C).

    from inhand_rag.rules.legal_checks import run, select
    results = run("KH002")                      # mọi quy tắc
    results = select(run("KH002"), "Tiền cọc có đúng quy định không?")   # quy tắc liên quan câu hỏi

Nguồn số liệu:
- nguong_ty_le, thoi_han: bảng SQLite (data/bang/bang.sqlite3, nạp từ Excel) theo mã khách.
- dieu_khoan_bat_buoc: dò mẫu `tim_trong_van_ban` trong các văn bản docx thuộc doc_types áp dụng.
- theo_case: dò `dau_hieu_chua_dat` trong văn bản; quy tắc không có dấu hiệu thì chỉ nêu nhận xét chuyên gia.
- nhat_quan_du_lieu: R13 so số CCCD của từng người trong mọi văn bản và với SQLite; R11 so số tổng thu nhập
  giữa các văn bản. Các quy tắc còn lại ghi "chưa kiểm tự động".

Nhà hình thành trong tương lai: suy ra từ dữ liệu (ký HĐMB trước ngày bàn giao), manifest chưa có trường này.
"""
from __future__ import annotations

import json
import re
import sqlite3
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
RULES_FILE = ROOT / "schemas" / "legal_rules.yaml"
HOSO_DIR = ROOT / "data" / "hoso"
DB_FILE = ROOT / "data" / "bang" / "bang.sqlite3"

TEN_COT = {  # tên cột SQLite -> cách gọi trong câu trả lời
    "tien_dat_coc": "tiền đặt cọc", "gia_tri_hdmb": "giá trị HĐMB", "dot_1": "đợt 1", "dot_2": "đợt 2",
    "dot_3": "đợt 3", "dot_4_ban_giao": "đợt 4 (bàn giao)", "dot_5_nhan_gcn": "đợt 5 (nhận GCN)",
    "ngay_ban_giao": "ngày bàn giao", "ngay_nop_hs_sang_ten": "ngày nộp hồ sơ cấp sổ",
}
KET_QUA_VI = {"dat": "ĐẠT", "vi_pham": "VI PHẠM", "thieu": "THIẾU", "lech": "LỆCH", "chua_kiem": "CHƯA KIỂM TỰ ĐỘNG",
              "khong_ap_dung": "KHÔNG ÁP DỤNG"}
MUC_DO_VI = {"vi_pham": "vi phạm luật", "canh_bao": "cảnh báo", "can_bo_sung": "cần bổ sung"}


@dataclass
class KetQua:
    id: str
    ten: str
    loai: str
    muc_do: str
    ket_qua: str  # dat | vi_pham | thieu | lech | chua_kiem | khong_ap_dung
    chi_tiet: str  # số liệu và phép tính, viết sẵn để LLM chép nguyên
    can_cu: list[dict] = field(default_factory=list)  # {key, label, trich, trang_thai}
    tai_lieu: list[str] = field(default_factory=list)  # mã tài liệu hồ sơ làm căn cứ
    nhan_xet_chuyen_gia: str = ""
    gia_tri: float | None = None

    @property
    def key(self) -> str:
        return "KQ-" + self.id

    def to_text(self) -> str:
        """Đoạn văn đưa vào ngữ cảnh LLM."""
        lines = ["Quy tắc %s: %s" % (self.id, self.ten),
                 "Kết quả do code tính: %s. Mức độ nếu không đạt: %s." % (KET_QUA_VI[self.ket_qua],
                                                                          MUC_DO_VI.get(self.muc_do, self.muc_do)),
                 self.chi_tiet]
        for c in self.can_cu:
            lines.append("Căn cứ: %s%s" % (c["label"], (": \"%s\"" % c["trich"]) if c.get("trich") else ""))
        if self.tai_lieu:
            lines.append("Tài liệu hồ sơ liên quan: " + ", ".join(self.tai_lieu))
        if self.nhan_xet_chuyen_gia:
            lines.append("Nhận xét chuyên gia: " + self.nhan_xet_chuyen_gia)
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {**asdict(self), "key": self.key}


# ---------------------------------------------------------------------------------------------------
def tien(x: float) -> str:
    return "{:,.0f}".format(x).replace(",", ".") + " đồng"


def pct(x: float) -> str:
    return ("%.2f" % (100 * x)).replace(".", ",") + "%"


def docx_text(path: Path) -> str:
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    paras = ["".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)]
    return re.sub(r"[ \t]+", " ", "\n".join(paras))


@lru_cache(maxsize=1)
def rules_doc() -> dict:
    return yaml.safe_load(RULES_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=8)
def load_case(ma: str) -> dict:
    """Manifest, văn bản docx và các dòng SQLite của một hồ sơ."""
    hoso = HOSO_DIR / ma
    manifest = json.loads((hoso / "manifest.json").read_text(encoding="utf-8"))
    docs = manifest["tai_lieu"]
    texts = {d["id"]: docx_text(hoso / d["file"]) for d in docs}
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    row = {}
    for table in ("khach_hang", "giao_dich", "tien_do_thanh_toan", "ban_giao"):
        r = con.execute("SELECT * FROM %s WHERE ma_kh = ?" % table, (ma,)).fetchone()
        row.update(dict(r) if r else {})
    con.close()
    case = dict(manifest.get("case", {}))
    if row.get("ngay_ky_hdmb") and row.get("ngay_ban_giao"):
        case["nha_hinh_thanh_trong_tuong_lai"] = row["ngay_ky_hdmb"] < row["ngay_ban_giao"]
    return {"ma": ma, "docs": docs, "texts": texts, "row": row, "case": case}


@lru_cache(maxsize=1)
def _dieu_table() -> dict:
    path = ROOT / "data" / "luat" / "dieu.jsonl"
    return {r["id"]: r for r in map(json.loads, path.open(encoding="utf-8"))} if path.exists() else {}


def can_cu(rule: dict) -> list[dict]:
    van_ban = rules_doc().get("van_ban", {})
    out = []
    for c in rule.get("can_cu", []):
        if c.get("van_ban") and c.get("dieu"):
            key = "%s-D%d" % (c["van_ban"], c["dieu"])
            vb = van_ban.get(c["van_ban"], {})
            label = "%s %s, Điều %d" % (vb.get("ten", c["van_ban"]), vb.get("so_hieu", ""), c["dieu"])
            if c.get("khoan"):
                label += " khoản %d" % c["khoan"]
            if c.get("diem"):
                label += " điểm %s" % c["diem"]
            out.append({"key": key, "label": label, "trich": c.get("trich", ""), "trang_thai": c["trang_thai"]})
        else:
            out.append({"key": "", "label": c.get("ten") or "thông lệ nghiệp vụ (không phải quy định cứng)",
                        "trich": "", "trang_thai": c.get("trang_thai", "")})
    return out


def applies(rule: dict, case: dict) -> bool:
    ap = rule.get("ap_dung", {})
    if ap.get("nha_hinh_thanh_trong_tuong_lai") and not case.get("nha_hinh_thanh_trong_tuong_lai"):
        return False
    return all(case.get(k) == v for k, v in (ap.get("case") or {}).items())


def docs_of(c: dict, doc_types: list[str]) -> list[str]:
    return [d["id"] for d in c["docs"] if "*" in doc_types or d["doc_type"] in doc_types]


# Từng loại quy tắc ------------------------------------------------------------------------------------
def _nguong_ty_le(rule: dict, c: dict) -> tuple[str, str, float]:
    ts, row = rule["tham_so"], c["row"]
    cols = ts["tu_so"] if isinstance(ts["tu_so"], list) else [ts["tu_so"]]
    tu_so = sum(row[x] for x in cols)
    mau_so = row[ts["mau_so"]]
    ty_le = tu_so / mau_so
    toi_da = ts["toi_da"]
    kq = "dat" if ty_le <= toi_da + 1e-9 else "vi_pham"
    phan = " + ".join("%s %s" % (TEN_COT.get(x, x), tien(row[x])) for x in cols)
    tong = "" if len(cols) == 1 else " = %s" % tien(tu_so)
    text = "%s%s, bằng %s %s %s; mức tối đa %s (%s %s)." % (
        phan, tong, pct(ty_le), TEN_COT.get(ts["mau_so"], ts["mau_so"]), tien(mau_so), pct(toi_da),
        "vượt" if kq == "vi_pham" else "trong giới hạn", "%s điểm %%" % pct(abs(ty_le - toi_da)).rstrip("%"))
    if ts.get("toi_da_ben_ban_co_von_nuoc_ngoai"):
        text += " Nếu bên bán có vốn đầu tư nước ngoài thì mức tối đa là %s." % pct(ts["toi_da_ben_ban_co_von_nuoc_ngoai"])
    return kq, text, ty_le


def _thoi_han(rule: dict, c: dict) -> tuple[str, str, float]:
    ts, row = rule["tham_so"], c["row"]
    d0, d1 = date.fromisoformat(row[ts["tu_ngay"]]), date.fromisoformat(row[ts["den_ngay"]])
    so_ngay = (d1 - d0).days
    kq = "dat" if so_ngay <= ts["toi_da_ngay"] else "vi_pham"
    text = "%s %s, %s %s: cách nhau %d ngày; thời hạn tối đa %d ngày (%s)." % (
        TEN_COT.get(ts["tu_ngay"], ts["tu_ngay"]).capitalize(), d0.strftime("%d/%m/%Y"),
        TEN_COT.get(ts["den_ngay"], ts["den_ngay"]), d1.strftime("%d/%m/%Y"), so_ngay, ts["toi_da_ngay"],
        "đúng hạn" if kq == "dat" else "quá hạn %d ngày" % (so_ngay - ts["toi_da_ngay"]))
    return kq, text, so_ngay


def _dieu_khoan(rule: dict, c: dict) -> tuple[str, str, list[str]]:
    rx = re.compile(rule["tham_so"]["tim_trong_van_ban"], re.I)
    ids = docs_of(c, rule["ap_dung"]["doc_types"])
    hits = [i for i in ids if rx.search(c["texts"][i])]
    if hits:
        return "dat", "Tìm thấy điều khoản trong: %s." % ", ".join(hits), hits
    return "thieu", "Không tìm thấy điều khoản này trong %d văn bản áp dụng (%s)." % (len(ids), ", ".join(ids)), ids


def _dau_hieu(rule: dict, c: dict) -> tuple[str, str, list[str]]:
    ids = docs_of(c, rule["ap_dung"]["doc_types"])
    hits = [(i, s) for i in ids for s in rule["tham_so"]["dau_hieu_chua_dat"] if s.lower() in c["texts"][i].lower()]
    if hits:
        return "thieu", "Văn bản ghi dấu hiệu chưa đạt: " + "; ".join("%s ghi \"%s\"" % h for h in hits) + ".", \
            sorted({i for i, _ in hits})
    return "dat", "Không thấy dấu hiệu chưa đạt trong %s." % ", ".join(ids), ids


RE_CCCD = re.compile(r"(?:CCCD|CCD|[Cc]ăn cước)[^0-9\n]{0,40}(\d{9,12})")


def _cccd(rule: dict, c: dict) -> tuple[str, str, list[str]]:
    """R13: số CCCD đứng sau tên mỗi người trong mọi văn bản, so với nhau và với dữ liệu khách hàng."""
    row = c["row"]
    people = {row.get("ho_ten"): row.get("cccd"), row.get("vo_chong_ho_ten"): row.get("vo_chong_cccd")}
    people = {k: v for k, v in people.items() if k}
    seen: dict[str, Counter] = {p: Counter() for p in people}
    where: dict[tuple, set] = {}
    for doc_id, t in c["texts"].items():
        for p in people:
            for m in re.finditer(re.escape(p), t):
                n = RE_CCCD.search(t[m.end():m.end() + 250])
                if n:
                    seen[p][n.group(1)] += 1
                    where.setdefault((p, n.group(1)), set()).add(doc_id)
    parts, lech, docs = [], False, set()
    for p, cnt in seen.items():
        others = {v for q, v in people.items() if q != p}
        cnt = Counter({k: v for k, v in cnt.items() if k not in others})  # bỏ số của người kia bắt nhầm
        if not cnt:
            continue
        excel = people[p]
        forms = ", ".join("%s (%d lần, ví dụ %s)" % (k, v, sorted(where[(p, k)])[0]) for k, v in cnt.most_common())
        top = cnt.most_common(1)[0][0]
        bad = len(cnt) > 1 or (excel and top != excel)
        lech |= bad
        parts.append("%s: %d dạng số trong hồ sơ: %s; dữ liệu khách hàng ghi %s%s." % (
            p, len(cnt), forms, excel or "không có",
            "" if not excel or excel == top else ", khác số dùng nhiều nhất"))
        docs |= {d for (q, _), ds in where.items() if q == p for d in ds}
    return ("lech" if lech else "dat"), " ".join(parts) or "Không tìm thấy số CCCD.", sorted(docs)


# Chỉ số TỔNG thu nhập hộ: "thu nhập hộ gia đình…", "thu nhập kê khai…", "Tổng hộ gia đình…", hoặc "Thu nhập"
# đứng liền số. Bỏ thu nhập từng người ("Thu nhập bình quân hàng tháng: 150…", "lương vợ 150…").
RE_THU_NHAP = re.compile(r"(?:thu nhập hộ gia đình[^:\n\d]{0,25}|thu nhập kê khai[^:\n\d]{0,30}|tổng hộ gia đình[^:\n\d]{0,30}"
                         r"|\bthu nhập)[:\s]{0,3}(\d{1,3}(?:\.\d{3}){2,})", re.I)


def _thu_nhap(rule: dict, c: dict) -> tuple[str, str, list[str]]:
    """R11: số tổng thu nhập hằng tháng ghi trong các văn bản phải giống nhau."""
    found: dict[int, set] = {}
    for doc_id, t in c["texts"].items():
        if not re.search(r"vay|thu nhập", t, re.I):
            continue
        for m in RE_THU_NHAP.finditer(t):
            v = int(m.group(1).replace(".", ""))
            if v >= 50_000_000:  # bỏ số dư sau chi tiêu, khoản nhỏ
                found.setdefault(v, set()).add(doc_id)
    if not found:
        return "chua_kiem", "Không trích được số thu nhập.", []
    text = "Số tổng thu nhập/tháng ghi trong hồ sơ: " + "; ".join(
        "%s ở %s" % (tien(v), ", ".join(sorted(ds))) for v, ds in sorted(found.items())) + "."
    return ("lech" if len(found) > 1 else "dat"), text, sorted({d for ds in found.values() for d in ds})


SPECIAL = {"R11": _thu_nhap, "R13": _cccd}


def evaluate(rule: dict, c: dict) -> KetQua:
    base = dict(id=rule["id"], ten=rule["ten"], loai=rule["loai"], muc_do=rule["muc_do"], can_cu=can_cu(rule),
                nhan_xet_chuyen_gia=rule.get("nhan_xet_chuyen_gia", "") or rule.get("ghi_chu_chuyen_gia", ""))
    if not applies(rule, c["case"]):
        return KetQua(**base, ket_qua="khong_ap_dung", chi_tiet="Không áp dụng cho hồ sơ này (điều kiện: %s)."
                      % json.dumps(rule.get("ap_dung", {}), ensure_ascii=False))
    loai, gia_tri, docs = rule["loai"], None, docs_of(c, rule.get("ap_dung", {}).get("doc_types", []))
    if loai == "nguong_ty_le":
        kq, text, gia_tri = _nguong_ty_le(rule, c)
        text += " Số liệu lấy từ bảng tiến độ thanh toán / giao dịch (Excel)."
    elif loai == "thoi_han":
        kq, text, gia_tri = _thoi_han(rule, c)
        text += " Ngày lấy từ bảng bàn giao (Excel)."
    elif loai == "dieu_khoan_bat_buoc":
        kq, text, docs = _dieu_khoan(rule, c)
    elif rule["id"] in SPECIAL:
        kq, text, docs = SPECIAL[rule["id"]](rule, c)
    elif loai == "theo_case" and rule.get("tham_so", {}).get("dau_hieu_chua_dat"):
        kq, text, docs = _dau_hieu(rule, c)
    else:
        kq, text = "chua_kiem", "Chưa kiểm tự động; cần người đọc các văn bản liên quan."
    return KetQua(**base, ket_qua=kq, chi_tiet=text, tai_lieu=docs[:8], gia_tri=gia_tri)


def run(ma: str) -> list[KetQua]:
    c = load_case(ma)
    return [evaluate(r, c) for r in rules_doc()["quy_tac"]]


def checklist_bo_sung(ma: str) -> list[dict]:
    """Giấy tờ phải bổ sung theo case (kịch bản B)."""
    case = load_case(ma)["case"]
    return [x for x in rules_doc().get("checklist_bo_sung", []) if all(case.get(k) == v for k, v in x["khi"].items())]


def _fold(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", s.lower()).replace("đ", "d")
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def select(results: list[KetQua], question: str, limit: int = 3) -> list[KetQua]:
    """Chọn quy tắc liên quan tới câu hỏi theo `tu_khoa` trong legal_rules.yaml (so không dấu)."""
    q = _fold(question)
    kw = {r["id"]: [_fold(k) for k in r.get("tu_khoa", [])] for r in rules_doc()["quy_tac"]}
    scored = [(sum(k in q for k in kw.get(r.id, [])), i, r) for i, r in enumerate(results)]
    scored = [x for x in scored if x[0] > 0 and x[2].ket_qua != "khong_ap_dung"]
    if scored:  # chỉ giữ quy tắc khớp ít nhất một nửa số từ khóa của quy tắc khớp nhiều nhất
        top = max(x[0] for x in scored)
        scored = [x for x in scored if 2 * x[0] >= top]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [r for _, _, r in scored[:limit]]
