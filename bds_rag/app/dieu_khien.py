import datetime as dt
import io
import json
import os
import sqlite3
import sys
import threading
import time
import traceback
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config import DATASET_DIR

XLSX = os.path.join(str(DATASET_DIR), "Data", "Du_lieu_mau_100_final.xlsx")
NHAT_KY_SUA = os.path.join(ROOT, "data", "nhat_ky_sua.jsonl")
DB_HOI = os.path.join(ROOT, "data", "hang_doi.sqlite")
DONG_TD = 3
TRUONG = {
    "Ngày dự kiến bàn giao": ("Bàn giao", "ngay"), "Ngày bàn giao": ("Bàn giao", "ngay"),
    "Ngày nộp hồ sơ dự kiến": ("Bàn giao", "ngay"), "Ngày nộp hồ sơ sang tên": ("Bàn giao", "ngay"),
    "Số hồ sơ đăng ký biến động": ("Bàn giao", "chu"), "Ngày nhận GCN dự kiến": ("Bàn giao", "ngay"),
    "Ngày nhận GCN": ("Bàn giao", "ngay"), "Số GCN mới": ("Bàn giao", "chu"),
    "Trạng thái hồ sơ": ("Bàn giao", "chu"), "Nhóm trạng thái": ("Bàn giao", "chu"),
    "Bước đang dừng": ("Bàn giao", "chu"), "Lý do vướng": ("Bàn giao", "chu"),
    "Việc cần làm để tiếp tục": ("Bàn giao", "chu"), "Ghi chú ngày nộp hồ sơ": ("Bàn giao", "chu"),
    "Đã nộp đến đợt": ("TĐ_Thanh toán", "so"),
}
NHOM_TRANG_THAI = ["Đã hoàn thành", "Chưa hoàn thành", "Bị vướng – cần xử lý để tiếp tục"]


class ExcelDangMo(Exception):
    pass


def excel_dang_mo():
    if os.path.exists(os.path.join(os.path.dirname(XLSX), "~$" + os.path.basename(XLSX))):
        return True
    try:
        with open(XLSX, "r+b"):
            return False
    except PermissionError:
        return True


def _o(ws, ma):
    hd = {c.value: c.column for c in ws[DONG_TD] if c.value}
    for r in range(DONG_TD + 1, ws.max_row + 1):
        if ws.cell(r, 1).value == ma:
            return r, hd
    raise KeyError(f"Không thấy {ma} trong sheet {ws.title}")


def _ra_py(v):
    if isinstance(v, dt.datetime):
        return v.date()
    return v


def doc(ma):
    import openpyxl
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    try:
        out = {}
        for sheet in {s for s, _ in TRUONG.values()}:
            ws = wb[sheet]
            hd = [c.value for c in next(ws.iter_rows(min_row=DONG_TD, max_row=DONG_TD))]
            for row in ws.iter_rows(min_row=DONG_TD + 1, values_only=True):
                if row and row[0] == ma:
                    for t, (s, _) in TRUONG.items():
                        if s == sheet and t in hd:
                            out[t] = _ra_py(row[hd.index(t)])
                    break
        return out
    finally:
        wb.close()


def sua(ma, thay_doi, nguoi="nhân viên", ly_do=""):
    import openpyxl
    if excel_dang_mo():
        raise ExcelDangMo("File Excel nguồn đang mở ở chương trình khác: đóng file rồi lưu lại")
    wb = openpyxl.load_workbook(XLSX)
    doi = []
    for t, v in thay_doi.items():
        sheet, kieu = TRUONG[t]
        ws = wb[sheet]
        r, hd = _o(ws, ma)
        o = ws.cell(r, hd[t])
        cu = _ra_py(o.value)
        if kieu == "ngay" and isinstance(v, dt.date) and not isinstance(v, dt.datetime):
            v_ghi = dt.datetime(v.year, v.month, v.day)
        elif kieu == "so" and v not in (None, ""):
            v_ghi = int(v)
        else:
            v_ghi = v if v not in ("",) else None
        if _ra_py(v_ghi) == cu or (cu in (None, "") and v_ghi in (None, "")):
            continue
        o.value = v_ghi
        doi.append({"truong": t, "sheet": sheet, "dong": r, "cu": cu, "moi": _ra_py(v_ghi)})
    if not doi:
        return []
    tam = XLSX + ".tam.xlsx"
    wb.save(tam)
    os.replace(tam, XLSX)
    from db import nap_excel
    with redirect_stdout(io.StringIO()):
        nap_excel.main()
    os.makedirs(os.path.dirname(NHAT_KY_SUA), exist_ok=True)
    with open(NHAT_KY_SUA, "a", encoding="utf-8") as f:
        f.write(json.dumps({"thoi_gian": dt.datetime.now().isoformat(timespec="seconds"), "nguoi": nguoi, "ma_kh": ma,
                            "ly_do": ly_do, "thay_doi": doi}, ensure_ascii=False, default=str) + "\n")
    return doi


def nhat_ky_sua(n=50):
    if not os.path.exists(NHAT_KY_SUA):
        return []
    return [json.loads(x) for x in open(NHAT_KY_SUA, encoding="utf-8").read().splitlines()[-n:]][::-1]


_VIEC = {"ten": None, "trang_thai": "ranh", "bat_dau": None, "ket_thuc": None, "nhat_ky": "", "loi": None}
_KHOA = threading.Lock()


def viec_nen():
    return dict(_VIEC)


def _nap_csdl():
    from db import nap_excel
    nap_excel.main()


def _cat_nhung():
    from ingest import chunk, embed
    from rag import tim_kiem as T
    chunk.main()
    with T._KHOA_GPU:
        for kho in ("luat", "hoso"):
            print(embed.nap(kho, T._bge(), T._qd()))


VIEC = {"nap_csdl": ("Nạp lại CSDL từ Excel", _nap_csdl),
        "cat_nhung": ("Cắt đoạn và nhúng lại kho tìm kiếm (chỉ nhúng đoạn mới/đổi)", _cat_nhung)}


def chay_nen(ten):
    with _KHOA:
        if _VIEC["trang_thai"] == "dang_chay":
            return False
        _VIEC.update(ten=ten, trang_thai="dang_chay", bat_dau=time.time(), ket_thuc=None, nhat_ky="", loi=None)

    def _chay():
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                VIEC[ten][1]()
            _VIEC.update(trang_thai="xong")
        except Exception as e:
            _VIEC.update(trang_thai="loi", loi=f"{type(e).__name__}: {e}")
            traceback.print_exc()
        _VIEC.update(ket_thuc=time.time(), nhat_ky=buf.getvalue()[-4000:])

    threading.Thread(target=_chay, name="viec_" + ten, daemon=True).start()
    return True


def _cn():
    cn = sqlite3.connect(DB_HOI, timeout=30)
    cn.row_factory = sqlite3.Row
    cn.execute("""CREATE TABLE IF NOT EXISTS hoi_dap (id INTEGER PRIMARY KEY AUTOINCREMENT, thoi_gian TEXT, phien TEXT,
                  cau_hoi TEXT, che_do TEXT, giay REAL, so_lan_llm INTEGER, kiem_tra TEXT, so_nguon INTEGER,
                  co_dinh_kem INTEGER, loi TEXT)""")
    return cn


def ghi_cau_hoi(phien, cau, che_do, giay, so_lan_llm, kiem_tra, so_nguon, co_dinh_kem=False, loi=None):
    with _cn() as cn:
        cn.execute("INSERT INTO hoi_dap (thoi_gian, phien, cau_hoi, che_do, giay, so_lan_llm, kiem_tra, so_nguon, "
                   "co_dinh_kem, loi) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (dt.datetime.now().isoformat(timespec="seconds"), phien, cau, che_do, round(giay, 1), so_lan_llm,
                    kiem_tra, so_nguon, int(co_dinh_kem), loi))


def cau_hoi_gan_day(n=50):
    with _cn() as cn:
        return [dict(r) for r in cn.execute("SELECT * FROM hoi_dap ORDER BY id DESC LIMIT ?", (n,)).fetchall()]
