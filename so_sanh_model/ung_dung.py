import json
import os
import re
import sys
import threading
import time
import traceback
import urllib.request
import uuid
from pathlib import Path

GOC = Path(__file__).resolve().parent
KQ = GOC / "ket_qua"
if str(GOC.parent) not in sys.path:
    sys.path.insert(0, str(GOC.parent))
if sys.stdout is None or sys.stderr is None:
    KQ.mkdir(exist_ok=True)
    sys.stdout = sys.stderr = open(KQ / "app.log", "a", encoding="utf-8", buffering=1)

from dien_ho_so import dien, tro_ly
from dien_ho_so.de_cu import NHOM, de_cu, theo_thu_tu
from dien_ho_so.doc_tin_nhan import HetMienPhi, LoiModel, _co_lai, doc_tin, goi_model, noi_chay

from PySide6.QtCore import QProcess, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSplitter,
                               QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from so_sanh_model.xem_truoc import anh_trang, doi_pdf

from desktop import giao_dien as G
from tro_ly_chung import goi_api
from desktop.chung import _DANG_CHAY, chay_nen, nhan

dien.RA = KQ / "giay"
NHAP = KQ / "nhap"
CAI_DAT = GOC / "cai_dat_app.json"
MO_HINH = GOC / "mo_hinh.json"
TEN_TRUONG = {"y_dinh": "Ý định", "ma_kh": "Mã khách", "ma_can": "Mã căn", "ho_ten": "Họ tên", "gioi_tinh": "Giới tính", "ngay_sinh": "Ngày sinh", "cccd": "CCCD",
              "ngay_cap": "Ngày cấp", "noi_cap": "Nơi cấp", "dia_chi": "Địa chỉ", "sdt": "Điện thoại", "email": "Email", "hon_nhan": "Hôn nhân", "vo_chong": "Vợ/chồng",
              "cccd_vo_chong": "CCCD vợ/chồng", "nguoi_uy_quyen": "Người được ủy quyền", "so_tien": "Số tiền", "ngay_ky": "Ngày ký", "giay": "Loại giấy"}


def ds_model():
    return json.loads(MO_HINH.read_text(encoding="utf-8"))


def cai_dat_app(**moi):
    try:
        d = json.loads(CAI_DAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    if moi:
        d.update(moi)
        CAI_DAT.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


def _khoa_luot(m):
    return "OpenRouter" if noi_chay(m) == "OpenRouter" else f"{noi_chay(m)}:{m['model']}"


def bi_chan(k):
    m = ds_model()[k]
    d = cai_dat_app()
    if m["model"] in d.get("het_model", {}):
        return HetMienPhi("model", d["het_model"][m["model"]])
    den = d.get("het_luot", {}).get(_khoa_luot(m), 0)
    if time.time() < den:
        return HetMienPhi("luot", f"Hết lượt miễn phí hôm nay của {noi_chay(m)}, có lại lúc {time.strftime('%H:%M ngày %d/%m', time.localtime(den))}", den)
    return None


def ghi_chan(k, e):
    if e.loai == "luot":
        cai_dat_app(het_luot={**cai_dat_app().get("het_luot", {}), _khoa_luot(ds_model()[k]): e.den or _co_lai("")})
    else:
        cai_dat_app(het_model={**cai_dat_app().get("het_model", {}), ds_model()[k]["model"]: str(e)})


def bo_chan(k):
    d, m = cai_dat_app(), ds_model()[k]
    cai_dat_app(het_luot={a: b for a, b in d.get("het_luot", {}).items() if a != _khoa_luot(m)},
                het_model={a: b for a, b in d.get("het_model", {}).items() if a != m["model"]})


TRO_LY = {"luat": "Luật", "dat": "Nhà đất", "ho_so": "Hồ sơ"}


def goi_co_chot(tin, hom_nay, k):
    e = bi_chan(k)
    if e:
        raise e
    try:
        return goi_model(tin, hom_nay, k)
    except HetMienPhi as e:
        ghi_chan(k, e)
        raise


def goi_chung(tro_ly, messages, k=None, **kw):
    return goi_api.chat(tro_ly, messages, k, chinh=model_dang_dung(tro_ly), chan=bi_chan, ghi=ghi_chan, **kw)


def con_mien_phi(ma):
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as r:
        ds = json.loads(r.read())["data"]
    return len(ds) < 20 or any(m["id"] == ma for m in ds)


def model_dang_dung(tro_ly="ho_so"):
    t = cai_dat_app().get("model_tro_ly", {}).get(tro_ly)
    ds = ds_model()
    return t if t in ds else next((x for x in goi_api.PHAN_CONG[tro_ly] if x in ds), next(iter(ds)))


def luu_model(t, tro_ly="ho_so"):
    cai_dat_app(model_tro_ly={**cai_dat_app().get("model_tro_ly", {}), tro_ly: t})


def ten_gon(k):
    return ds_model()[k]["ten"].split(" (")[0]


def het_ca_chuoi(tro_ly):
    ds = [bi_chan(k) for k in goi_api.chuoi(tro_ly, model_dang_dung(tro_ly))]
    return min(ds, key=lambda e: e.den or float("inf")) if ds and all(ds) else None


def model_mien_phi():
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as r:
        ds = json.loads(r.read())["data"]
    return sorted(({"id": m["id"], "ten": m["name"], "ngu_canh": m.get("context_length"), "suy_nghi": "reasoning" in m["supported_parameters"]}
                   for m in ds if m["id"].endswith(":free") and "response_format" in (m.get("supported_parameters") or [])), key=lambda x: x["ten"])


def them_model(m):
    ds = ds_model()
    co = next((k for k, x in ds.items() if x["model"] == m["id"]), None)
    if co:
        return co
    k = re.sub(r"\W+", "_", m["id"].split("/")[-1].removesuffix(":free")).strip("_").lower()
    while k in ds:
        k += "_2"
    ds[k] = {"ten": m["ten"].replace(" (free)", "") + " (online, miễn phí)", "url": "https://openrouter.ai/api/v1", "model": m["id"], "khoa": "OPENROUTER_API_KEY_2",
             "luot_moi_phut": 18, "them": {"reasoning": {"enabled": False}} if m["suy_nghi"] else {}}
    MO_HINH.write_text(json.dumps(ds, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return k


def nut(chu, f, chinh=False, tip=None, icon=None):
    b = QPushButton(chu)
    if chinh:
        b.setObjectName("chinh")
    if icon:
        b.setIcon(G.icon(icon, "#FFFFFF" if chinh else G.CHU, 15))
    if tip:
        b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _=False: f())
    return b


def mo(p):
    try:
        os.startfile(p)
    except OSError as e:
        QMessageBox.warning(None, "Không mở được", f"{p}\n{e}")


def bang(cot):
    t = QTableWidget(0, len(cot))
    t.setHorizontalHeaderLabels(cot)
    t.verticalHeader().hide()
    t.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    t.setWordWrap(True)
    t.setTextElideMode(Qt.ElideNone)
    t.horizontalHeader().sectionResized.connect(lambda *_: t.resizeRowsToContents())
    t.setShowGrid(False)
    t.setFrameShape(QFrame.NoFrame)
    t.setEditTriggers(QTableWidget.NoEditTriggers)
    t.setSelectionMode(QTableWidget.NoSelection)
    t.setFocusPolicy(Qt.StrongFocus)
    t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    t.setStyleSheet(f"QTableWidget{{background:{G.TRANG};border:1px solid {G.VIEN};border-radius:10px}} QTableWidget::item{{padding:5px 8px;border-bottom:1px solid #F1EFEA}}")
    return t


def o(chu, dam=False, mau=None, nen=None):
    i = QTableWidgetItem("" if chu is None else str(chu))
    if dam:
        f = QFont(G.FONT, 10)
        f.setBold(True)
        i.setFont(f)
    if mau:
        i.setForeground(QColor(mau))
    if nen:
        i.setBackground(QColor(nen))
    return i


def don(lay):
    while lay.count():
        w = lay.takeAt(0).widget()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()


class ONhap(QPlainTextEdit):
    gui = Signal()
    dan = Signal(list)
    DUOI = (".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".docx", ".xlsx")
    nhan_file = False

    def canInsertFromMimeData(self, m):
        return self.nhan_file and (m.hasImage() or m.hasUrls()) or super().canInsertFromMimeData(m)

    def insertFromMimeData(self, m):
        if self.nhan_file:
            ds = [u.toLocalFile() for u in m.urls() if u.isLocalFile() and u.toLocalFile().lower().endswith(self.DUOI)] if m.hasUrls() else []
            if not ds and m.hasImage() and not m.hasText():
                a = QImage(m.imageData())
                if not a.isNull():
                    f = NHAP / "dan" / f"anh_dan_{time.strftime('%H%M%S')}_{uuid.uuid4().hex[:4]}_NHAP.png"
                    f.parent.mkdir(parents=True, exist_ok=True)
                    if a.save(str(f)):
                        ds = [str(f)]
            if ds:
                return self.dan.emit(ds)
        super().insertFromMimeData(m)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers() & Qt.ShiftModifier:
            self.gui.emit()
        else:
            super().keyPressEvent(e)


class XemGiay(QScrollArea):
    def __init__(self):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        w.setStyleSheet("background:#E9E7E1")
        self.l = QVBoxLayout(w)
        self.l.setContentsMargins(10, 10, 10, 10)
        self.l.setSpacing(10)
        self.l.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.setWidget(w)
        self.trang, self.lan, self.khoa, self.tep, self.nho = [], 0, None, None, {}

    def _chu(self, s):
        don(self.l)
        self.trang = []
        self.l.addWidget(nhan(s, "phu"))

    def hien(self, tep, khoa):
        if tep == self.tep and self.trang:
            return
        self.lan += 1
        lan, tep = self.lan, str(tep)
        cu = self.verticalScrollBar().value() if khoa == self.khoa else 0
        self.tep, self.khoa = tep, khoa
        if tep in self.nho:
            return self._ve(self.nho[tep], cu)
        if not (cu and self.trang):
            self._chu("Đang dựng trang giấy…")

        def lam(_b):
            f = doi_pdf([tep], con_can=lambda: lan == self.lan)[0]
            return anh_trang(f) if lan == self.lan and f.exists() else None

        def xong(a):
            if lan == self.lan and a:
                for k in list(self.nho)[:-3]:
                    del self.nho[k]
                self.nho[tep] = a
                self._ve(a, cu)

        def loi(e):
            if lan == self.lan:
                self._chu(f"Chưa dựng được trang xem trước: {e}\n\nGiấy vẫn soạn bình thường: xem số liệu ở thẻ Thông tin, rồi lưu file Word để mở. Xem trước cần Microsoft Word trên máy.")
        chay_nen(lam, xong, loi)

    def _ve(self, anh, cuon):
        don(self.l)
        self.trang = []
        for r, c, b, d in anh:
            n = QLabel()
            n.goc = QPixmap.fromImage(QImage(b, r, c, d, QImage.Format_RGB888))
            self.l.addWidget(n)
            self.trang.append(n)
        self._co()
        QTimer.singleShot(30, lambda: self.verticalScrollBar().setValue(cuon))

    def _co(self):
        r = min(self.viewport().width() - 20, 900)
        x = self.devicePixelRatioF()
        for n in self.trang:
            p = n.goc.scaledToWidth(max(50, int(r * x)), Qt.SmoothTransformation)
            p.setDevicePixelRatio(x)
            n.setPixmap(p)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._co()


class BangXacNhan(QFrame):
    viec = Signal(str, dict)
    NHOM = [("hoi_lai", "Phải xác nhận", G.DO, G.DO_NEN), ("thieu", "Còn thiếu (nhập được, bỏ trống thì giữ dấu chấm)", G.VANG, G.VANG_NEN),
            ("co", "Sẽ điền", G.XANH, G.XANH_NEN), ("nhan_vien", "Nhân viên ghi tay", G.CHU_PHU, G.NEN_BEN)]

    def __init__(self):
        super().__init__()
        self.setObjectName("ngan")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 14)
        h = QHBoxLayout()
        self.ten = nhan("", "tieu_de_nho")
        h.addWidget(self.ten, 1)
        self.n_word = nut("Mở bằng Word", self._mo_word, icon="ngoai")
        h.addWidget(self.n_word)
        self.n_dong = nut("Đóng", self.hide, tip="Ẩn khung này; bấm thẻ file trong trò chuyện để mở lại")
        h.addWidget(self.n_dong)
        lay.addLayout(h)
        self.hai = QTabWidget()
        self.hai.setUsesScrollButtons(False)
        self.xem = XemGiay()
        self.hai.addTab(self.xem, "Trang giấy")
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(nhan("Bấm đúp vào cột Giá trị để sửa. Số tiền ghi bằng chữ số, ngày ghi dd/mm/yyyy.", "phu"))
        self.tab = QTabWidget()
        self.tab.tabBar().hide()
        v.addWidget(self.tab, 1)
        self.hai.addTab(w, "Thông tin")
        self.chon = QComboBox()
        self.chon.activated.connect(self._doi_giay)
        lay.addWidget(self.chon)
        h = QHBoxLayout()
        self.ban = QComboBox()
        self.ban.setToolTip("Các lần sửa của giấy này, lưu theo khách trong cơ sở dữ liệu")
        self.ban.activated.connect(self._doi_ban)
        h.addWidget(self.ban, 1)
        self.n_lay = nut("Dùng lại bản này", self._lay_ban, icon="lam_moi")
        h.addWidget(self.n_lay)
        lay.addLayout(h)
        self.ban.hide()
        self.n_lay.hide()
        self.ma_can, self.doc_so, self.cu = "", False, None
        lay.addWidget(self.hai, 1)
        self.bao = nhan("", "phu")
        lay.addWidget(self.bao)
        h = QHBoxLayout()
        self.n_huy = nut("Bỏ bản nháp", lambda: self.viec.emit("huy", {}))
        self.n_sua = nut("Cập nhật giá trị", self._cap_nhat)
        self.n_ok = nut("Đồng ý, lưu file Word", lambda: self.viec.emit("dong_y", {}), chinh=True, icon="xong")
        h.addWidget(self.n_huy)
        h.addStretch()
        h.addWidget(self.n_sua)
        h.addWidget(self.n_ok)
        lay.addLayout(h)
        self.bangs, self.co_hoi, self.xem_lai = [], False, None

    def _nap_ban(self, p):
        self.cu = None
        self.n_lay.hide()
        self.ban.clear()
        ds = []
        if self.doc_so and p.get("ma_kh"):
            from dien_ho_so import so_giay
            try:
                ds = so_giay.cac_ban(p["ma_kh"], p["giay"], self.ma_can)
            except Exception as e:
                print("Không đọc được các bản cũ:", type(e).__name__, e)
        self.ban.addItem("Bản đang sửa" + (f" (bản {ds[0]['phien_ban']})" if ds else ""), None)
        for x in ds[1:]:
            self.ban.addItem(f"Bản {x['phien_ban']} · {so_giay.TRANG_THAI[x['trang_thai']]} · {x['cap_nhat']:%d/%m %H:%M}", x["id"])
        self.ban.setVisible(len(ds) > 1)

    def _doi_ban(self, _i):
        id_, (t, p) = self.ban.currentData(), self.bangs[max(0, self.tab.currentIndex())]
        self.cu = None
        self.n_lay.setVisible(id_ is not None)
        self.hai.setTabVisible(1, id_ is None)
        if id_ is None:
            self.xem.hien(self.nhap[p["id"]], p["giay"])
            return self._ve_nut()
        from dien_ho_so import so_giay
        try:
            self.cu = so_giay.lay(id_)["p"]
            tep = str(dien.xuat(self.cu, self.cu["ma_xac_nhan"], NHAP / "cu", nhap=True))
        except Exception as e:
            self.n_lay.setVisible(self.cu is not None)
            return self.bao.setText(f"Chưa mở được bản này: {e}")
        for b in (self.n_sua, self.n_ok):
            b.setEnabled(False)
        doi = self._khac()
        nay = {m["khoa"]: m["gia_tri"] for m in p["muc"] if m["trang_thai"] == "co" and not (m["nguon"] or "").startswith("Tính")}
        them = [dien.nhan(k) for k in nay if k not in {m["khoa"] for m in self.cu["muc"] if m["trang_thai"] == "co"}]
        sau = f" Bản này chưa có: {', '.join(them[:5])}{'…' if len(them) > 5 else ''}." if them else ""
        self.bao.setText("Đang xem bản cũ. " + (f"Khác bản đang sửa {len(doi)} mục: " + "; ".join(f"{dien.nhan(k)} = {v}" for k, v in list(doi.items())[:4]) + ("…" if len(doi) > 4 else "") + "." if doi else "" if sau else "Nội dung giống bản đang sửa.") + sau)
        self.n_lay.setEnabled(bool(doi))
        self.xem.hien(tep, p["giay"])

    def _khac(self):
        p = self.bangs[max(0, self.tab.currentIndex())][1]
        nay = {m["khoa"]: m["gia_tri"] for m in p["muc"] if m["trang_thai"] == "co"}
        co = {m["khoa"] for m in p["muc"]}
        return {m["khoa"]: str(m["gia_tri"]) for m in self.cu["muc"] if m["trang_thai"] == "co" and m["khoa"] in co and not (m["nguon"] or "").startswith("Tính") and nay.get(m["khoa"]) != m["gia_tri"]}

    def _lay_ban(self):
        d = self._khac() if self.cu else {}
        if d:
            self.viec.emit("bo_sung", d)

    def _mo_word(self):
        if self.xem.tep:
            mo(self.xem.tep)

    def _doi_giay(self, i):
        t, p = self.bangs[i]
        self.xem_lai = None
        self.n_word.hide()
        self.chon.setCurrentIndex(i)
        self.tab.setCurrentIndex(i)
        self.ten.setText("Bản nháp" + (f" · {p['ma_kh']}" if p["ma_kh"] else ""))
        self.chon.show()
        self.hai.setTabVisible(1, True)
        n = sum(x["trang_thai"] == "hoi_lai" for x in p["muc"])
        self.hai.setTabText(1, "Thông tin" + (f" ({n} phải xác nhận)" if n else ""))
        self.hai.tabBar().setTabTextColor(1, QColor(G.DO if n else G.CHU))
        self.xem.hien(self.nhap[p["id"]], p["giay"])
        for b in (self.n_huy, self.n_sua, self.n_ok):
            b.show()
        self._nap_ban(p)
        self._ve_nut()

    def mo_giay(self, tep, ten):
        self.show()
        i = next((i for i, (_, p) in enumerate(self.bangs) if self.nhap[p["id"]] == tep), None)
        if i is not None:
            return self._doi_giay(i)
        self.xem_lai = tep
        self.ban.hide()
        self.n_lay.hide()
        self.ten.setText(ten)
        self.chon.setVisible(False)
        self.n_word.setVisible("_NHAP" not in tep)
        self.hai.setTabVisible(1, False)
        for b in (self.n_huy, self.n_sua, self.n_ok):
            b.hide()
        self.bao.setText("Bản nháp cũ, chỉ để xem." if "_NHAP" in tep else f"Đã lưu trong thư mục {os.path.basename(os.path.dirname(tep))}.")
        self.xem.hien(tep, None)

    def hien(self, phieu, nhap, mo_ma=None):
        self.nhap = nhap
        self.chon.clear()
        self.tab.clear()
        self.bangs = []
        self.co_hoi = any(x["trang_thai"] == "hoi_lai" for p in phieu for x in p["muc"])
        for p in phieu:
            t = bang(["Thông tin", "Giá trị", "Nguồn / lý do"])
            t.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.SelectedClicked | QTableWidget.AnyKeyPressed)
            t.setSelectionMode(QTableWidget.SingleSelection)
            t.khoa = {}
            for tt, ten, mau, nen in self.NHOM:
                ds = [x for x in p["muc"] if x["trang_thai"] == tt]
                if not ds:
                    continue
                r = t.rowCount()
                t.insertRow(r)
                d = o(f"{ten} – {len(ds)}", True, mau, nen)
                d.setFlags(Qt.ItemIsEnabled)
                t.setItem(r, 0, d)
                t.setSpan(r, 0, 1, 3)
                for x in ds:
                    r = t.rowCount()
                    t.insertRow(r)
                    a, b, c = o(x["nhan"]), o(x["gia_tri"], True), o(" – ".join(y for y in (x["nguon"], x["ly_do"]) if y), mau=G.CHU_PHU)
                    a.setToolTip(x["khoa"])
                    a.setFlags(Qt.ItemIsEnabled)
                    c.setFlags(Qt.ItemIsEnabled)
                    if (x["nguon"] or "").startswith("Tính"):
                        b.setFlags(Qt.ItemIsEnabled)
                        b.setToolTip("Tự tính từ mục khác")
                    else:
                        t.khoa[r] = (x["khoa"], b.text())
                    if tt == "hoi_lai":
                        a.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                        a.setCheckState(Qt.Unchecked)
                        a.setText(x["nhan"] + "\n(đánh dấu: dùng giá trị này)")
                    for i, y in enumerate((a, b, c)):
                        t.setItem(r, i, y)
            t.itemChanged.connect(lambda _i: self._ve_nut())
            n = sum(x["trang_thai"] == "hoi_lai" for x in p["muc"])
            self.tab.addTab(t, p["ten"])
            self.chon.addItem(p["ten"] + (f"  –  {n} mục phải xác nhận" if n else ""))
            self.bangs.append((t, p))
        ma = [p["giay"] for p in phieu]
        if phieu:
            self._doi_giay(ma.index(mo_ma) if mo_ma in ma else 0)

    def giay_dang_xem(self):
        return self.bangs[max(0, self.tab.currentIndex())][1]["giay"] if self.bangs and not self.xem_lai else None

    def da_sua(self):
        d = {}
        for t, _ in self.bangs:
            for r, (k, cu) in t.khoa.items():
                v = t.item(r, 1).text().strip()
                if v and (v != cu or t.item(r, 0).checkState() == Qt.Checked and t.item(r, 0).flags() & Qt.ItemIsUserCheckable):
                    d[k] = v
        return d

    def _ve_nut(self):
        n = len(self.da_sua())
        self.n_sua.setEnabled(n > 0)
        self.n_ok.setEnabled(n == 0 and not self.co_hoi)
        if self.xem_lai or not self.bangs:
            return
        p = self.bangs[max(0, self.tab.currentIndex())][1]
        self.bao.setText(f"Có {n} mục vừa sửa. Bấm Cập nhật giá trị để tính lại trước khi lưu." if n else
                         "Còn mục phải xác nhận: mở thẻ Thông tin, sửa lại hoặc đánh dấu dùng giá trị đó." if self.co_hoi else
                         f"Chữ tô vàng là phần vừa điền ({len(p['o'])} ô), còn trống {p['o_trong']} ô." + (" Tô xanh là chỗ đã sửa nội dung." if p.get("sua") else "") + " File lưu ra không tô màu." + (f" Lưu cả {len(self.bangs)} giấy." if len(self.bangs) > 1 else ""))

    def _cap_nhat(self):
        self.setFocus()
        d = self.da_sua()
        if d:
            self.viec.emit("bo_sung", d)

    def khoa_nut(self, ban):
        for b in (self.n_huy, self.n_sua, self.n_ok):
            b.setEnabled(not ban)
        if not ban:
            self._ve_nut()


class TrangChat(QWidget):
    xet_chan = Signal()
    GOI_Y = ["KH022 giờ cần giấy tờ gì?", "Tôi cần phiếu thu tiền cọc cho KH001", "Soạn phụ lục tiến độ thanh toán và phụ lục giá bán cho KH008",
             "Khách mới Lưu Thị Bịa, sinh 04/09/1991, sđt 0900000123, mai ký thỏa thuận giữ chỗ 100 triệu căn AB1-02"]

    def __init__(self):
        super().__init__()
        self.san = {}
        self.app = tro_ly.dung(self._goi)
        self.dang_chay = False
        ngoai = QHBoxLayout(self)
        ngoai.setContentsMargins(0, 0, 0, 0)
        self.chia = QSplitter(Qt.Horizontal)
        ngoai.addWidget(self.chia)
        trai = QWidget()
        lay = QVBoxLayout(trai)
        lay.setContentsMargins(28, 20, 28, 18)
        self.cuon = QScrollArea()
        self.cuon.setWidgetResizable(True)
        self.cuon.setFrameShape(QFrame.NoFrame)
        self.cuon.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        self.ds = QVBoxLayout(w)
        self.ds.setSpacing(12)
        self.ds.setAlignment(Qt.AlignTop)
        self.cuon.setWidget(w)
        self.theo_den = 0
        self.cuon.verticalScrollBar().rangeChanged.connect(lambda _a, b: time.time() < self.theo_den and self.cuon.verticalScrollBar().setValue(b))
        lay.addWidget(self.cuon, 1)
        hop = QFrame()
        hop.setObjectName("hop_hoi")
        hl = QHBoxLayout(hop)
        hl.setContentsMargins(14, 8, 8, 8)
        self.o = ONhap()
        self.o.setObjectName("o_hoi")
        self.o.setPlaceholderText("Nhắn thông tin khách, hỏi cần giấy gì, hoặc nói giấy cần điền… (Enter gửi)")
        self.o.setFixedHeight(58)
        self.o.gui.connect(self.gui)
        hl.addWidget(self.o, 1)
        self.n_gui = QPushButton()
        self.n_gui.setObjectName("gui")
        self.n_gui.setIcon(G.icon("len", "#FFFFFF", 18))
        self.n_gui.setFixedSize(34, 34)
        self.n_gui.setToolTip("Gửi (Enter)")
        self.n_gui.clicked.connect(self.gui)
        hl.addWidget(self.n_gui, 0, Qt.AlignBottom)
        lay.addWidget(hop)
        self.chu_y = nhan("", "mo")
        lay.addWidget(self.chu_y)
        self.chia.addWidget(trai)
        self.bang = BangXacNhan()
        self.bang.viec.connect(self._viec)
        self.chia.addWidget(self.bang)
        self.chia.setChildrenCollapsible(False)
        trai.setMinimumWidth(420)
        self.bang.setMinimumWidth(480)
        self.chia.setSizes([600, 620])
        self.moi()

    def _goi(self, tin, hom_nay):
        if tin in self.san:
            return self.san.pop(tin)
        self.da_goi = True
        return goi_co_chot(tin, hom_nay, self.model)

    def moi(self):
        if self.dang_chay:
            return
        self.phien = uuid.uuid4().hex
        self.da_luu_y, self.phieu = set(), []
        self.bang.bangs, self.bang.xem_lai = [], None
        self.bang.hide()
        don(self.ds)
        self.ds.addWidget(nhan("Hôm nay làm hồ sơ cho khách nào?", "tieu_de"))
        self.ds.addWidget(nhan("Nhắn như nói với đồng nghiệp. Cần giấy gì cứ nói: tôi gợi ý, soạn luôn và mở trang giấy bên phải để bạn xem, sửa rồi lưu.", "phu"))
        for g in self.GOI_Y:
            b = QPushButton()
            b.setObjectName("the_goi_y")
            l2 = QHBoxLayout(b)
            l2.setContentsMargins(14, 10, 14, 10)
            c = nhan(g)
            c.setAttribute(Qt.WA_TransparentForMouseEvents)
            l2.addWidget(c)
            b.setMinimumHeight(46)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, x=g: self.gui(x))
            self.ds.addWidget(b)
        self.trong = True
        self.lam_moi()

    def lam_moi(self):
        self.model = model_dang_dung()
        m = ds_model()[self.model]
        self.chu_y.setText(f"{m['ten']}. " + f"Tin nhắn được gửi lên {noi_chay(m)}: chỉ nhắn dữ liệu giả lập. Hồ sơ khách không bị gửi đi.")

    def _nguoi(self, chu):
        f = QFrame()
        f.setObjectName("bong")
        l1 = QVBoxLayout(f)
        l1.setContentsMargins(14, 9, 14, 9)
        l1.addWidget(nhan(chu, chon_duoc=True))
        f.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(90, 0, 0, 0)
        h.addWidget(f)
        self.ds.addWidget(w)

    def _may(self, chu, phu="", tep=(), nhap=(), goi_y=()):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(2, 0, 40, 0)
        v.setSpacing(6)
        v.addWidget(self._chu(chu))
        for p, f in nhap:
            n = sum(x["trang_thai"] == "hoi_lai" for x in p["muc"])
            v.addWidget(self._the(p["ten"], f"Bản nháp · điền {len(p['o'])} ô, còn trống {p['o_trong']}" + (f" · {n} mục phải xác nhận" if n else ""), f))
        for t in tep:
            h = QHBoxLayout()
            v.addWidget(self._the(os.path.basename(t), "Bản sao mẫu trong kho · bạn điền tay" if "MAU_TRONG" in t else "File Word đã lưu · bấm để xem", t))
            h.addWidget(nut("Mở bằng Word", lambda x=t: mo(x), chinh=True, icon="ngoai"))
            h.addWidget(nut("Mở thư mục", lambda x=t: mo(os.path.dirname(x))))
            h.addStretch()
            v.addLayout(h)
        if goi_y:
            v.addWidget(nhan("Bấm vào tên giấy để làm:", "phu"))
            for x in goi_y[:6]:
                b = nut(x["ten"] + ("" if x.get("dien_duoc", True) else " (mở mẫu trống)"), lambda y=x: self.dien_giay(None, y["ten"], y["giay"]), icon="cong")
                b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
                v.addWidget(b)
        if phu:
            v.addWidget(nhan(phu, "mo"))
        self.ds.addWidget(w)
        self._xuong()

    def _chu(self, chu):
        return nhan(chu, chon_duoc=True)

    def _the(self, ten, phu, tep):
        b = QPushButton()
        b.setObjectName("the_goi_y")
        h = QHBoxLayout(b)
        h.setContentsMargins(12, 8, 12, 8)
        i = QLabel()
        i.setPixmap(G.icon("trang", G.CHU_PHU, 20).pixmap(20, 20))
        i.setAttribute(Qt.WA_TransparentForMouseEvents)
        h.addWidget(i)
        v = QVBoxLayout()
        v.setSpacing(1)
        for c, k in ((ten, None), (phu, "mo")):
            n = nhan(c, k) if k else nhan(c)
            n.setAttribute(Qt.WA_TransparentForMouseEvents)
            v.addWidget(n)
        h.addLayout(v, 1)
        b.setMinimumHeight(58)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False: self.bang.mo_giay(tep, ten))
        return b

    def dien_giay(self, ma_kh, ten_giay, ma_giay):
        tin = f"Điền {ten_giay}" + (f" cho {ma_kh}" if ma_kh else "")
        if tro_ly.tim_giay(tin) == [ma_giay]:
            self.san[tin] = json.dumps({"y_dinh": "dien_giay", "truong": {"ma_kh": ma_kh} if ma_kh else {}})
        self.gui(tin)

    def gui(self, tin=None):
        tin = (tin if isinstance(tin, str) else self.o.toPlainText()).strip()
        if not tin or self.dang_chay:
            return
        if self.trong:
            don(self.ds)
            self.trong = False
        self.o.clear()
        self._nguoi(tin)
        self._chay(lambda: self._gui(tin), ds_model()[self.model]["ten"], tin)

    def _gui(self, tin, **k):
        r = tro_ly.gui(self.app, tin, self.phien, **k)
        r["nhap"] = {p["id"]: str(dien.xuat(p, p["ma_xac_nhan"], NHAP, nhap=True)) for p in r["phieu"]} if r["cho_duyet"] else {}
        return r

    def _viec(self, viec, dat):
        if self.dang_chay:
            return
        self._nguoi({"dong_y": "Đồng ý, lưu file Word", "huy": "Bỏ bản nháp"}.get(viec) or "Cập nhật: " + "; ".join(f"{dien.nhan(k)} = {v}" for k, v in dat.items()))
        self._chay(lambda: self._gui("", viec=viec, dat=dat), None)

    def _xuong(self):
        self.theo_den = time.time() + 1.5
        QTimer.singleShot(60, lambda: self.cuon.verticalScrollBar().setValue(self.cuon.verticalScrollBar().maximum()))

    def _chay(self, f, ten_model, tin=""):
        self.dang_chay, self.da_goi = True, False
        self.n_gui.setEnabled(False)
        self.bang.khoa_nut(True)
        self.cho = cho = nhan("Đang xử lý…", "phu")
        self.ds.addWidget(cho)
        self._xuong()
        t0 = time.time()

        def het():
            cho.hide()
            cho.setParent(None)
            cho.deleteLater()
            self.dang_chay = False
            self.n_gui.setEnabled(True)
            self.bang.khoa_nut(False)
            self.o.setFocus()

        def xong(r):
            phu = (r["model_chu"] + "\n" if r.get("model_chu") else f"{ten_model} · " if ten_model and self.da_goi else "") + f"{time.time() - t0:.1f} giây"
            chu, moi, nhap = r["tra_loi"], [], r["nhap"]
            if r["phieu"] and r["cho_duyet"]:
                cu = {p["id"] for p in self.phieu}
                moi = [p for p in r["phieu"] if p["id"] not in cu]
                doi_bo = [p["id"] for p in self.phieu] != [p["id"] for p in r["phieu"]]
                self.phieu = r["phieu"]
                if doi_bo:
                    self.bang.hien(r["phieu"], nhap, r.get("giay_mo") or (moi[0]["giay"] if moi else None))
                    dong = [x for x in chu.splitlines() if x.startswith("Không điền được")]
                    if "Tôi đã soạn sẵn:" in chu:
                        dong += chu.split("Tôi đã soạn sẵn:")[0].strip().splitlines() + ["", "Tôi đã soạn sẵn giấy bắt buộc:"]
                    elif moi:
                        dong.append(f"Đã soạn cho {moi[0]['ma_kh'] or 'khách mới'} {moi[0]['khach'] or ''}:".replace(" :", ":") if not cu else "Bản nháp mới:")
                    else:
                        dong.append("Đã bỏ giấy đó khỏi bộ đang soạn.")
                    dong.append(tro_ly.dong_ngay(r["phieu"]))
                    ly = [y for y in dict.fromkeys(y for p in r["phieu"] for y in p["luu_y"]) if y not in self.da_luu_y]
                    self.da_luu_y |= set(ly)
                    phu = "\n".join(["Lưu ý: " + x for x in ly] + [phu])
                    chu = r["tra_loi"] if r.get("tu_soan") else "\n".join(([r["giu"], ""] if r.get("giu") else []) + dong)
                self.bang.show()
            else:
                self.phieu = []
                self.bang.bangs = []
                self.bang.xem.nho.clear()
                self.bang.hide()
                if r["tep"]:
                    khong = [x for x in chu.splitlines() if x.startswith("Chưa tạo")]
                    chu = chu if any("MAU_TRONG" in x for x in r["tep"]) else "\n".join(["Đã lưu file Word:"] + khong)
                    self.bang.mo_giay(r["tep"][0], os.path.basename(r["tep"][0]))
            het()
            if r["tra_loi"].startswith("Chưa đọc được tin nhắn") and not self.o.toPlainText():
                self.o.setPlainText(tin)
            self._may(chu, phu, r["tep"], [(p, nhap[p["id"]]) for p in moi], r["goi_y"])
            self.xet_chan.emit()

        def loi(e):
            het()
            self._may(f"Có lỗi, chưa làm được: {e}\nNếu lỗi kết nối CSDL, kiểm tra PostgreSQL đang chạy rồi gửi lại.")

        chay_nen(lambda _b: f(), xong, loi)


class TrangDeCu(QWidget):
    def __init__(self, dien_giay):
        super().__init__()
        self.dien_giay = dien_giay
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 18)
        lay.addWidget(nhan("Đề cử giấy theo giai đoạn", "tieu_de"))
        lay.addWidget(nhan("Tính từ CSDL và quy tắc, không gọi model nên không tốn lượt.", "phu"))
        h = QHBoxLayout()
        self.kh = QComboBox()
        self.kh.setMinimumWidth(320)
        self.kh.setMaxVisibleItems(18)
        self.kh.activated.connect(lambda _i: self.xem())
        h.addWidget(self.kh)
        h.addStretch()
        lay.addLayout(h)
        self.dau = nhan("", chon_duoc=True)
        lay.addWidget(self.dau)
        self.bang = bang(["Giấy", "Nhóm", "Tình trạng", ""])
        hd = self.bang.horizontalHeader()
        for i, r in ((1, 170), (2, 170), (3, 130)):
            hd.setSectionResizeMode(i, QHeaderView.Fixed)
            self.bang.setColumnWidth(i, r)
        lay.addWidget(self.bang, 1)

    def lam_moi(self):
        from db import truy_van as q
        ds, cu = q._q("SELECT ma_kh, ho_ten FROM khach_hang ORDER BY ma_kh"), self.kh.currentData()
        if len(ds) == self.kh.count():
            return
        self.kh.clear()
        for r in ds:
            self.kh.addItem(f"{r['ma_kh']} – {r['ho_ten']}", r["ma_kh"])
        self.kh.setCurrentIndex(max(0, self.kh.findData(cu)))
        self.xem()

    def xem(self):
        k = de_cu(self.kh.currentData())
        self.dau.setText(f"Giai đoạn: {k['ten_moc']}" + (f" · đợt thanh toán {k['dot']}" if k["dot"] else "") + ("\nTẠM DỪNG: chưa được điền giấy cho khách này." if k["tam_dung"] else "")
                         + "".join("\nLưu ý: " + x for x in k["luu_y"]))
        t = self.bang
        t.setRowCount(0)
        for nhom, x in theo_thu_tu(k):
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, o(x["ten"], nhom == "bat_buoc"))
            t.setItem(r, 1, o(dict(NHOM)[nhom] + (" · về tiền" if x["ve_tien"] else ""), mau=G.CHU_PHU))
            t.setItem(r, 2, o("Đã có" if x["da_co"] else "Cần làm", mau=G.XANH if x["da_co"] else G.VANG))
            if x["khoa_dien"]:
                t.setItem(r, 3, o("Mẫu đang khóa", mau=G.CHU_MO))
            elif x["ma_ban_do"] and not k["tam_dung"]:
                t.setCellWidget(r, 3, nut("Điền giấy", lambda m=k["ma_kh"], g=x["ma_ban_do"]: self._dien(m, g)))
                t.verticalHeader().setSectionResizeMode(r, QHeaderView.Fixed)
                t.setRowHeight(r, 50)

    def _dien(self, ma_kh, g):
        self.dien_giay(ma_kh, dien.ban_do(g)["ten"], g)


class TrangSoSanh(QWidget):
    xet_chan = Signal()

    def __init__(self):
        super().__init__()
        self.tt = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 18)
        lay.addWidget(nhan("So sánh model", "tieu_de"))
        lay.addWidget(nhan("Bộ thử gồm 32 câu có đáp án, dữ liệu bịa. Mỗi lần chạy đủ bộ tốn 32 lượt miễn phí (mỗi ngày: OpenRouter 50, Groq 100; NVIDIA chưa rõ).", "phu"))
        h = QHBoxLayout()
        self.chon = QComboBox()
        self.chon.setMinimumWidth(330)
        h.addWidget(self.chon)
        self.n_chay = nut("Chạy bộ thử", self.chay, chinh=True)
        self.n_dung = nut("Dừng", self.dung)
        self.n_dung.setEnabled(False)
        self.n_bc = nut("Mở báo cáo từng câu", self.bao_cao, icon="ngoai")
        for b in (self.n_chay, self.n_dung, self.n_bc):
            h.addWidget(b)
        h.addStretch()
        lay.addLayout(h)
        self.bao = nhan("", "phu")
        lay.addWidget(self.bao)
        self.bang = bang(["Chỉ số"])
        lay.addWidget(self.bang, 3)
        lay.addSpacing(8)
        lay.addWidget(nhan("Thử một tin nhắn trên nhiều model", "tieu_de_nho"))
        h = QHBoxLayout()
        self.tin = QLineEdit()
        self.tin.setPlaceholderText("Nhập tin nhắn giả lập, ví dụ: mai KH005 ký hđmb, giá 3 tỷ 250")
        self.tin.returnPressed.connect(self.thu)
        h.addWidget(self.tin, 1)
        self.n_thu = nut("Đọc thử", self.thu)
        h.addWidget(self.n_thu)
        lay.addLayout(h)
        self.bang2 = bang(["Thông tin"])
        lay.addWidget(self.bang2, 2)

    def lam_moi(self):
        cu = self.chon.currentData() or model_dang_dung()
        self.chon.clear()
        for k, m in ds_model().items():
            self.chon.addItem(m["ten"], k)
        self.chon.setCurrentIndex(max(0, self.chon.findData(cu)))
        self.ve()

    def ket_qua(self):
        from so_sanh_model import cham as C
        bo = json.loads((GOC / "bo_thu.json").read_text(encoding="utf-8"))
        ra = {}
        for k, m in ds_model().items():
            f = KQ / f"{k}.jsonl"
            d = {x["id"]: x for x in map(json.loads, f.read_text(encoding="utf-8").splitlines()) if not x["loi"]} if f.exists() else {}
            cs = [c for c in bo if c["id"] in d]
            ra[k] = (m["ten"], C.tong([(c, C.cham(c, d[c["id"]])) for c in cs], [d[c["id"]] for c in cs]) if cs else None, len(bo))
        return ra

    def ve(self):
        kq = self.ket_qua()
        t = self.bang
        t.setColumnCount(len(kq) + 1)
        t.setHorizontalHeaderLabels(["Chỉ số"] + [x[0] for x in kq.values()])
        dong = [("Số câu đã chạy", lambda s, n: f"{s['n']}/{n}"), ("Câu đúng trọn vẹn", lambda s, n: f"{s['tron']}/{s['n']}"), ("Trường trích đúng", lambda s, n: f"{s['dung']}/{s['can']}"),
                ("Trường sai giá trị", lambda s, n: s["sai"]), ("Trường bỏ sót", lambda s, n: s["sot"]), ("Trường thêm thừa", lambda s, n: s["thua"]),
                ("Đúng ý định", lambda s, n: f"{s['y']}/{s['n']}"), ("Thời gian giữa", lambda s, n: f"{s['tb']} giây")]
        t.setRowCount(len(dong))
        for r, (ten, f) in enumerate(dong):
            t.setItem(r, 0, o(ten))
            for i, (_, s, n) in enumerate(kq.values(), 1):
                t.setItem(r, i, o(f(s, n) if s else ("Chưa chạy" if r == 0 else "–"), bool(s), None if s else G.CHU_MO))

    def chay(self):
        k = self.chon.currentData()
        if bi_chan(k):
            self.bao.setText(f"Chưa chạy: {bi_chan(k)}.")
            return
        f = KQ / f"{k}.jsonl"
        lai = []
        if f.exists() and len([1 for x in f.read_text(encoding="utf-8").splitlines() if not json.loads(x)["loi"]]) >= 32:
            if QMessageBox.question(self, "Chạy lại từ đầu?", f"{self.chon.currentText()} đã có đủ 32 câu. Chạy lại sẽ thay kết quả cũ"
                                    + " và tốn 32 lượt miễn phí của hôm nay.") != QMessageBox.Yes:
                return
            lai = ["--lai"]
        self.dang_do = k
        self._mo_tien_trinh(["chay.py", k, *lai], self._xong_chay)

    def _mo_tien_trinh(self, lenh, khi_xong):
        self.ra, self.dem = "", 0
        self.tt = QProcess(self)
        self.tt.setWorkingDirectory(str(GOC))
        self.tt.setProcessChannelMode(QProcess.MergedChannels)
        self.tt.readyRead.connect(self._doc)
        self.tt.finished.connect(khi_xong)
        self.n_chay.setEnabled(False)
        self.n_dung.setEnabled(True)
        self.bao.setText("Đang chạy…")
        self.tt.start(sys.executable.replace("pythonw.exe", "python.exe"), ["-X", "utf8", "-u", *lenh])

    def _doc(self):
        self.ra += bytes(self.tt.readAll()).decode("utf-8", "replace")
        d = [x for x in self.ra.splitlines() if x.strip()]
        self.bao.setText(f"Đang chạy: đã thêm {sum(bool(re.match(r'T?\w+ [\d.]+s$', x)) for x in d)} câu. {d[-1] if d else ''}")

    def _xong_chay(self, *_):
        self._doc()
        self.n_chay.setEnabled(True)
        self.n_dung.setEnabled(False)
        self.tt = None
        het = re.search(r"Hết lượt miễn phí, có lại lúc (\d\d:\d\d ngày \d\d/\d\d/\d{4})", self.ra)
        if het:
            ghi_chan(self.dang_do, HetMienPhi("luot", "", time.mktime(time.strptime(het[1], "%H:%M ngày %d/%m/%Y")) + 60))
            self.xet_chan.emit()
        self.bao.setText("\n".join([x for x in self.ra.splitlines() if x.strip()][-2:]) or "Đã dừng.")
        self.ve()

    def dung(self):
        if self.tt:
            self.tt.kill()

    def bao_cao(self):
        import contextlib
        import io

        from so_sanh_model import cham as C
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                C.main()
        except SystemExit as e:
            self.bao.setText(str(e))
            return
        mo(str(KQ / "bao_cao.html"))

    def thu(self):
        tin = self.tin.text().strip()
        if not tin or not self.n_thu.isEnabled():
            return
        self.n_thu.setEnabled(False)
        self.n_thu.setText("Đang đọc…")
        ds = ds_model()

        def lam(_b):
            import datetime as dt
            from concurrent.futures import ThreadPoolExecutor

            def mot(k):
                t0 = time.time()
                try:
                    d = doc_tin(tin, dt.date.today(), lambda x, n: goi_co_chot(x, n, k))
                except LoiModel as e:
                    return k, None, str(e)
                return k, d, f"{time.time() - t0:.1f} giây"
            with ThreadPoolExecutor(4) as ex:
                return list(ex.map(mot, ds))

        def xong(kq):
            self.xet_chan.emit()
            self.n_thu.setEnabled(True)
            self.n_thu.setText("Đọc thử")
            t = self.bang2
            t.setColumnCount(len(kq) + 1)
            t.setHorizontalHeaderLabels(["Thông tin"] + [ds[k]["ten"] for k, *_ in kq])
            hang = [("Thời gian / lỗi", [x[2] for x in kq]), ("Ý định", [{"de_cu": "Đề cử giấy", "dien_giay": "Điền giấy", "hoi_dap": "Hỏi đáp"}.get(d["y_dinh"], "") if d else "–" for _, d, _ in kq])]
            for f, ten in TEN_TRUONG.items():
                g = []
                for _, d, _ in kq:
                    h = next((x for x in d["can_xac_nhan"] if x["khoa"] == f), None) if d else None
                    g.append("–" if not d else f"{h['gia_tri']} (phải hỏi lại: {h['ly_do']})" if h else d["truong"].get(f, ""))
                if any(x not in ("", "–") for x in g):
                    hang.append((ten, g))
            t.setRowCount(len(hang))
            for r, (ten, g) in enumerate(hang):
                t.setItem(r, 0, o(ten))
                co = {x for x in g if x != "–"}
                for i, x in enumerate(g, 1):
                    t.setItem(r, i, o(x, True, nen=G.VANG_NEN if r > 0 and len(co) > 1 and x != "–" else None))

        def loi(e):
            self.n_thu.setEnabled(True)
            self.n_thu.setText("Đọc thử")
            self.bao.setText(e)
        chay_nen(lam, xong, loi)


class TrangModel(QWidget):
    da_doi = Signal()
    xet_chan = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 18)
        lay.addWidget(nhan("Model", "tieu_de"))
        lay.addWidget(nhan("Mỗi trợ lý dùng một model chính, đổi ở hàng ô chọn bên dưới. Model chính hết lượt hoặc không phản hồi thì app tự sang model dự phòng rồi tự quay lại. Khóa nằm trong bds_rag/.env, mỗi nơi thêm được nhiều khóa (NVIDIA_API_KEY_1, _2…), khóa này hết lượt thì dùng khóa kế.", "phu"))
        hc = QHBoxLayout()
        self.chon = {}
        for t, ten in TRO_LY.items():
            hc.addWidget(nhan(ten, "phu"))
            c = self.chon[t] = QComboBox()
            c.activated.connect(lambda _i, x=t: self.dung(self.chon[x].currentData(), x))
            hc.addWidget(c, 1)
        lay.addLayout(hc)
        self.bang = bang(["Model", "Nơi chạy", "Dùng cho", ""])
        self.bang.horizontalHeader().setSectionResizeMode(3, QHeaderView.Fixed)
        self.bang.setColumnWidth(3, 130)
        lay.addWidget(self.bang, 1)
        h = QHBoxLayout()
        self.n_tai = nut("Thêm model miễn phí từ OpenRouter…", self.tai, icon="cong")
        h.addWidget(self.n_tai)
        h.addStretch()
        lay.addLayout(h)
        self.bao = nhan("", "phu", chon_duoc=True)
        lay.addWidget(self.bao)

    def lam_moi(self):
        t, dang = self.bang, {x: model_dang_dung(x) for x in TRO_LY}
        for x, c in self.chon.items():
            c.clear()
            for k in ds_model():
                c.addItem(ten_gon(k), k)
            c.setCurrentIndex(c.findData(dang[x]))
        t.setRowCount(0)
        for k, m in ds_model().items():
            r = t.rowCount()
            t.insertRow(r)
            t.setItem(r, 0, o(m["ten"], k in dang.values()))
            t.setItem(r, 1, o(noi_chay(m)))
            dung = ", ".join(TRO_LY[x] for x in TRO_LY if dang[x] == k)
            t.setItem(r, 2, o(dung or "dự phòng", bool(dung), None if dung else G.CHU_PHU))
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(4, 4, 4, 4)
            h.addWidget(nut("Thử kết nối", lambda x=k: self.thu(x), tip="Gửi một câu bịa ngắn, tốn 1 lượt"))
            t.setCellWidget(r, 3, w)
            t.verticalHeader().setSectionResizeMode(r, QHeaderView.Fixed)
            t.setRowHeight(r, 50)

    def dung(self, k, tro_ly="ho_so"):
        luu_model(k, tro_ly)
        self.lam_moi()
        self.da_doi.emit()

    def thu(self, k):
        import datetime as dt
        ten, t0 = ds_model()[k]["ten"], time.time()
        self.bao.setText(f"Đang thử {ten}…")

        def xong(d):
            ok = d["truong"].get("ma_kh") == "KH005"
            self.bao.setText(f"{ten}: {'chạy được, đọc đúng câu thử' if ok else 'có trả lời nhưng đọc sai câu thử'} ({time.time() - t0:.1f} giây).")
        def loi(e):
            self.bao.setText(f"{ten}: chưa chạy được. {e.split(': ', 1)[-1]}")
            self.xet_chan.emit()
        chay_nen(lambda _b: doc_tin("KH005 cần giấy tờ gì?", dt.date.today(), lambda x, n: goi_co_chot(x, n, k)), xong, loi)

    def tai(self):
        self.n_tai.setEnabled(False)
        self.bao.setText("Đang tải danh sách…")

        def xong(ds):
            self.n_tai.setEnabled(True)
            self.bao.setText("")
            chu = [f"{m['ten']}  ·  {m['id']}" for m in ds]
            c, ok = QInputDialog.getItem(self, "Thêm model miễn phí", "Các model miễn phí hỗ trợ trả JSON:", chu, 0, False)
            if ok:
                k = them_model(ds[chu.index(c)])
                self.lam_moi()
                self.bao.setText(f"Đã thêm {ds_model()[k]['ten']}. Bấm Thử kết nối trước khi dùng.")
                self.da_doi.emit()

        def loi(e):
            self.n_tai.setEnabled(True)
            self.bao.setText(f"Không tải được danh sách: {e}")
        chay_nen(lambda _b: model_mien_phi(), xong, loi)


class CuaSo(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trợ lý bất động sản")
        self.resize(1400, 860)
        goc = QWidget()
        h = QHBoxLayout(goc)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        ben = QWidget()
        ben.setObjectName("ben")
        ben.setAttribute(Qt.WA_StyledBackground)
        ben.setFixedWidth(230)
        b = QVBoxLayout(ben)
        b.setContentsMargins(12, 16, 12, 14)
        b.setSpacing(3)
        b.addWidget(nhan("Trợ lý bất động sản", "ten_app"))
        b.addSpacing(10)
        m = QPushButton("  Trò chuyện mới")
        m.setObjectName("moi")
        m.setIcon(G.icon("cong", G.CHU, 16))
        m.setShortcut("Ctrl+N")
        m.clicked.connect(self.moi)
        b.addWidget(m)
        b.addSpacing(8)
        from so_sanh_model.trang_chung import TrangChatChung, TrangHoSoKhach, TrangNhaDat, TrangTaiLieu
        self.chat = TrangChatChung()
        self.nd = TrangNhaDat()
        self.tl = TrangTaiLieu()
        self.chat.mo_nhap.connect(self._mo_tai_lieu)
        self.nd.hoi.connect(self._hoi)
        self.hk = TrangHoSoKhach()
        self.hk.mo_lai.connect(self._mo_giay)
        self.hk.hoi.connect(self._hoi)
        self.de_cu = TrangDeCu(self.dien_giay)
        self.ss = TrangSoSanh()
        self.md = TrangModel()
        self.md.da_doi.connect(self._doi_model)
        self.trang = QStackedWidget()
        self.nhom = QButtonGroup(self)
        for i, (ic, ten, w) in enumerate([("chat", "Trò chuyện", self.chat), ("tim", "Nhà đất", self.nd), ("nguoi", "Hồ sơ khách", self.hk), ("tai_lieu", "Tài liệu", self.tl), ("tien_do", "Đề cử giấy", self.de_cu), ("tong_quan", "So sánh model", self.ss), ("cai_dat", "Model", self.md)]):
            n = QPushButton(f"  {ten}")
            n.setObjectName("nav")
            n.setCheckable(True)
            n.setIcon(G.icon(ic, G.CHU_PHU, 17))
            n.setIconSize(QSize(17, 17))
            self.nhom.addButton(n, i)
            b.addWidget(n)
            w.setObjectName("trang")
            self.trang.addWidget(w)
        self.nhom.idClicked.connect(self.chuyen)
        b.addSpacing(10)
        b.addWidget(nhan("Gần đây", "mo"))
        self.cuoc = QListWidget()
        self.cuoc.setTextElideMode(Qt.ElideRight)
        self.cuoc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.cuoc.itemClicked.connect(self._mo_cuoc)
        self.cuoc.setContextMenuPolicy(Qt.CustomContextMenu)
        self.cuoc.customContextMenuRequested.connect(self._xoa_cuoc)
        self.cuoc.setToolTip("Bấm để mở lại; bấm chuột phải để xóa")
        self.chat.da_luu_cuoc.connect(self._ve_cuoc)
        b.addWidget(self.cuoc, 1)
        b.addWidget(nut("Mở thư mục file đã tạo", self._thu_muc, icon="tai_lieu"))
        b.addSpacing(6)
        self.tt = nhan("", "mo")
        b.addWidget(self.tt)
        h.addWidget(ben)
        phai = QVBoxLayout()
        phai.setSpacing(0)
        self.dai = QFrame()
        self.dai.setObjectName("dai_het")
        self.dai.setStyleSheet(f"#dai_het{{background:{G.DO_NEN};border-bottom:1px solid {G.DO}}} #dai_het QLabel{{color:{G.DO}}}")
        d = QHBoxLayout(self.dai)
        d.setContentsMargins(28, 10, 20, 10)
        self.dai_chu = nhan("")
        d.addWidget(self.dai_chu, 1)
        d.addWidget(nut("Chọn model khác", lambda: self.chuyen(self.md)))
        d.addWidget(nut("Thử lại", self._thu_lai, tip="Bỏ chặn; tin nhắn kế tiếp sẽ gọi model thật"))
        self.dai.hide()
        phai.addWidget(self.dai)
        phai.addWidget(self.trang, 1)
        h.addLayout(phai, 1)
        self.setCentralWidget(goc)
        self.dang_chan = None
        for t in (self.chat, self.ss, self.md):
            t.xet_chan.connect(self.xet_chan)
        self.hen = QTimer(self)
        self.hen.timeout.connect(self.xet_chan)
        self.hen.start(30000)
        self._doi_model()
        self.chuyen(0)
        self._ve_cuoc()

    def xet_chan(self, hien_hop=True):
        het = {t: e for t in TRO_LY if (e := het_ca_chuoi(t))}
        t, e = next(iter(het.items()), (None, None))
        moi = e and str(e) != self.dang_chan
        self.dang_chan = str(e) if e else None
        self.dai.setVisible(bool(e))
        if not e:
            return
        con = "Vẫn dùng được: trang Đề cử giấy, các nút soạn giấy, câu “sửa … thành …”, “bỏ …”, “đồng ý”."
        self.dai_chu.setText(f"Trợ lý {', '.join(TRO_LY[x] for x in het)}: model chính và dự phòng đều hết miễn phí. {e}. App đã ngừng gửi tin lên model, không phát sinh tiền.\n" + con)
        if moi and hien_hop:
            QMessageBox.warning(self, "Hết miễn phí", self.dai_chu.text())

    def _thu_lai(self):
        for t in TRO_LY:
            for k in goi_api.chuoi(t, model_dang_dung(t)):
                bo_chan(k)
        self.xet_chan()

    def _kiem_model(self):
        k = next((x for x in map(model_dang_dung, TRO_LY) if noi_chay(ds_model()[x]) == "OpenRouter"), None)
        if not k:
            return
        m = ds_model()[k]

        def xong(con):
            if not con:
                ghi_chan(k, HetMienPhi("model", f"{m['ten']} không còn bản miễn phí trên OpenRouter"))
            elif m["model"] in cai_dat_app().get("het_model", {}):
                cai_dat_app(het_model={a: b for a, b in cai_dat_app()["het_model"].items() if a != m["model"]})
            self.xet_chan()
        chay_nen(lambda _b: con_mien_phi(m["model"]), xong, lambda _e: None)

    def _thu_muc(self):
        dien.RA.mkdir(parents=True, exist_ok=True)
        mo(str(dien.RA))

    def _doi_model(self):
        self.chat.lam_moi()
        self.xet_chan(hien_hop=False)
        self._kiem_model()
        self.tt.setText("\n".join(f"{ten}: {ten_gon(model_dang_dung(t))}" for t, ten in TRO_LY.items()) + "\nNgày lập giấy: hôm nay, trừ khi bạn nêu ngày\nGiai đoạn khách: tính tới hôm nay")

    def moi(self):
        self.chat.moi()
        self.chuyen(0)
        self._ve_cuoc()

    def _ve_cuoc(self):
        from so_sanh_model import kho_chat
        self.cuoc.clear()
        for ma, ten in kho_chat.ds():
            i = QListWidgetItem(" ".join(ten.split()))
            i.setData(Qt.UserRole, ma)
            i.setToolTip(ten)
            self.cuoc.addItem(i)
            if ma == self.chat.phien:
                self.cuoc.setCurrentItem(i)

    def _mo_cuoc(self, i):
        if self.chat.dang_chay:
            return
        self.chuyen(0)
        try:
            self.chat.mo_cuoc(i.data(Qt.UserRole))
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, "Không mở được", f"Cuộc trò chuyện này không mở lại được: {e}")

    def _xoa_cuoc(self, vt):
        i = self.cuoc.itemAt(vt)
        if not i or self.chat.dang_chay or QMessageBox.question(self, "Xóa cuộc trò chuyện?", f"Xóa “{i.text()[:60]}” khỏi lịch sử? Giấy tờ đã lưu cho khách vẫn còn.") != QMessageBox.Yes:
            return
        from so_sanh_model import kho_chat
        ma = i.data(Qt.UserRole)
        kho_chat.xoa(ma)
        if ma == self.chat.phien:
            self.chat.moi()
        self._ve_cuoc()

    def _mo_giay(self, id_, ten):
        if not self.chat.dang_chay:
            self.chuyen(0)
            self.chat.mo_lai(id_, ten)

    def dien_giay(self, *a):
        if self.chat.dang_chay:
            return
        self.chuyen(0)
        self.chat.dien_giay(*a)

    def _hoi(self, tin):
        if not self.chat.dang_chay:
            self.chuyen(0)
            self.chat.gui(tin)

    def _mo_tai_lieu(self, ma):
        self.tl.ma = ma or None
        self.tl.loai.setCurrentIndex(0)
        self.chuyen(self.tl)

    def chuyen(self, i):
        i = i if isinstance(i, int) else self.trang.indexOf(i)
        self.nhom.button(i).setChecked(True)
        self.trang.setCurrentIndex(i)
        try:
            self.trang.widget(i).lam_moi()
        except Exception as e:
            traceback.print_exc()
            QMessageBox.warning(self, "Không đọc được dữ liệu", f"{type(e).__name__}: {e}\n\nKiểm tra PostgreSQL đang chạy rồi mở lại trang.")

    def closeEvent(self, e):
        self.ss.dung()
        self.tl._dung()
        self.tl.xem.lan += 1
        self.chat.bang.xem.lan += 1
        self.hide()
        han = time.time() + 20
        for v in list(_DANG_CHAY):
            v.wait(max(1, int((han - time.time()) * 1000)))
        super().closeEvent(e)


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont(G.FONT, 10))
    app.setStyleSheet(G.QSS)
    dien.RA.mkdir(parents=True, exist_ok=True)
    for f in NHAP.glob("*/*_NHAP.*"):
        try:
            if time.time() - f.stat().st_mtime > 86400:
                f.unlink()
        except OSError:
            pass
    for k in {model_dang_dung(t) for t in TRO_LY}:
        if ds_model()[k].get("cho"):
            threading.Thread(target=goi_api.thu_lai, args=(k,), daemon=True).start()
    w = CuaSo()
    w.show()
    from dien_ho_so import cau_hinh
    from tro_ly_chung import may_chu
    may_chu.chay_nen(w.chat.dp, hom_nay=cau_hinh.hom_nay)
    return app.exec()


if __name__ == "__main__":
    from so_sanh_model.ung_dung import main as chay
    sys.exit(chay())
