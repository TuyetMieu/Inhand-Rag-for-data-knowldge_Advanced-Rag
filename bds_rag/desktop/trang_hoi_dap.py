import datetime as dt
import os
import time
import uuid

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QVBoxLayout,
                               QWidget)

from desktop import giao_dien as G
from desktop import lich_su as LS
from desktop.chung import ChuMd, XemAnh, XemChu, bat_hang_doi, chay_nen, do_thi, mo_file, nhan

DUOI = ["docx", "pdf", "xlsx", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"]
NHAN_TT = {"cho_xu_ly": ("Chờ xử lý", "xam"), "dang_xu_ly": ("Đang đọc chữ…", "lam"), "cho_duyet": ("Chờ duyệt", "vang"),
           "cho_nap": ("Chờ nạp kho", "lam"), "dang_nap": ("Đang nạp kho…", "lam"), "da_nap": ("Đã nạp kho", "xanh"),
           "tu_choi": ("Đã từ chối", "xam"), "loi": ("Lỗi", "do"), "da_go": ("Đã gỡ khỏi kho", "xam")}
NHAN_NUT = {
    "bat_dau": "Bắt đầu", "rewrite": "Đang viết lại câu hỏi cho rõ", "plan": "Đang lập kế hoạch tra cứu",
    "clarify": "Câu hỏi chưa rõ, đang hỏi lại", "tool_db": "Đang tra CSDL tiến độ", "tool_hoso": "Đang tìm trong hồ sơ khách",
    "tool_luat": "Đang tìm trong kho luật", "rerank": "Đang xếp hạng lại kết quả", "expand": "Đang lấy thêm đoạn liền kề",
    "grade": "Đang chấm xem nguồn đã đủ chưa", "lap_tim": "Nguồn chưa đủ, đang tìm thêm", "generate": "Đang viết câu trả lời",
    "check": "Đang tự kiểm số liệu, trích dẫn, căn cứ luật", "sua_loi": "Đang sửa lỗi bộ kiểm phát hiện",
    "lam_lai": "Đang làm lại từ đầu", "finalize": "Hoàn tất"}
GOI_Y_CHUNG = [("tien_do", "KH001 đóng cọc vậy có đúng luật không?"),
               ("lich", "Trong 30 ngày tới những khách nào phải nộp hồ sơ sang tên?"),
               ("sach", "Lệ phí trước bạ nhà, đất là bao nhiêu phần trăm?"),
               ("canh_bao", "Những khách nào đang bị vướng và cần làm gì tiếp?")]
CHE_DO = [("day_du", "Kỹ · có tự kiểm"), ("thang", "Nhanh")]
COT = 780


def goi_y_khach(ma):
    return [("tien_do", "Đang ở bước nào?", f"{ma} đang ở bước nào và bước tiếp theo là gì?"),
            ("lich", "Còn phải nộp bao nhiêu?", f"{ma} đã đóng đến đợt mấy, còn phải nộp bao nhiêu?"),
            ("canh_bao", "Đang vướng gì?", f"Hồ sơ {ma} đang vướng gì và cần làm gì tiếp?"),
            ("sach", "Đóng cọc có đúng luật?", f"{ma} đóng cọc vậy có đúng luật không?")]


def loi_chao():
    h = dt.datetime.now().hour
    return "Chào buổi sáng" if h < 11 else ("Chào buổi trưa" if h < 13 else ("Chào buổi chiều" if h < 18 else "Chào buổi tối"))


def nut_icon(ten, chu="", ten_obj="ma", tip=None, co=16, mau=G.CHU_PHU):
    b = QPushButton(chu)
    b.setObjectName(ten_obj)
    b.setIcon(G.icon(ten, mau, co))
    b.setIconSize(QSize(co, co))
    b.setCursor(Qt.PointingHandCursor)
    if tip:
        b.setToolTip(tip)
    return b


def xoa_het(lay, giu=0):
    while lay.count() > giu:
        it = lay.takeAt(0)
        w = it.widget()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()


class _ONhap(QPlainTextEdit):
    gui = Signal()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers() & Qt.ShiftModifier:
            self.gui.emit()
            return
        super().keyPressEvent(e)


class OHoi(QFrame):
    gui = Signal(str)
    kem = Signal()

    def __init__(self, che_do_mac_dinh):
        super().__init__()
        self.setObjectName("hop_hoi")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 8)
        lay.setSpacing(6)
        self.hang_tep = QHBoxLayout()
        self.hang_tep.setSpacing(6)
        self.khu_tep = QWidget()
        self.khu_tep.setLayout(self.hang_tep)
        self.hang_tep.setContentsMargins(0, 0, 0, 0)
        self.khu_tep.hide()
        lay.addWidget(self.khu_tep)
        self.o = _ONhap()
        self.o.setObjectName("o_hoi")
        self.o.setPlaceholderText("Hỏi về khách, hồ sơ, luật… (có thể đính kèm ảnh, PDF, Word)")
        self.o.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.o.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.o.textChanged.connect(self._gian)
        self.o.gui.connect(lambda: self.gui.emit(self.o.toPlainText()))
        lay.addWidget(self.o)
        duoi = QHBoxLayout()
        duoi.setSpacing(4)
        self.nut_kem = nut_icon("kep", tip="Đính kèm ảnh, PDF, Word (hoặc kéo-thả file vào cửa sổ)", co=18)
        self.nut_kem.clicked.connect(self.kem.emit)
        self.che_do = QComboBox()
        self.che_do.setObjectName("che_do")
        for k, t in CHE_DO:
            self.che_do.addItem(t, k)
        self.che_do.setItemData(0, "Chấm nguồn, tự kiểm số liệu và căn cứ luật, sửa nếu sai (chậm hơn)", Qt.ToolTipRole)
        self.che_do.setItemData(1, "Bỏ bước chấm nguồn và tự kiểm: nhanh hơn nhưng không kiểm số liệu, căn cứ luật",
                                Qt.ToolTipRole)
        self.che_do.setCurrentIndex(1 if che_do_mac_dinh == "thang" else 0)
        self.nut_gui = QPushButton()
        self.nut_gui.setObjectName("gui")
        self.nut_gui.setIcon(G.icon("len", "#FFFFFF", 18))
        self.nut_gui.setIconSize(QSize(18, 18))
        self.nut_gui.setFixedSize(34, 34)
        self.nut_gui.setCursor(Qt.PointingHandCursor)
        self.nut_gui.setToolTip("Gửi (Enter)")
        self.nut_gui.clicked.connect(lambda: self.gui.emit(self.o.toPlainText()))
        duoi.addWidget(self.nut_kem)
        duoi.addWidget(self.che_do)
        duoi.addStretch()
        duoi.addWidget(self.nut_gui)
        lay.addLayout(duoi)
        self._gian()

    def _gian(self):
        n = int(self.o.document().size().height())
        dong = max(1, min(8, n))
        self.o.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if n > 8 else Qt.ScrollBarAlwaysOff)
        self.o.setFixedHeight(self.o.fontMetrics().lineSpacing() * dong + 14)

    def dat_tep(self, ds):
        xoa_het(self.hang_tep)
        for ten in ds:
            f = QFrame()
            f.setObjectName("chip")
            h = QHBoxLayout(f)
            h.setContentsMargins(8, 4, 10, 4)
            ic = QLabel()
            ic.setPixmap(G.icon("trang", G.CHU_PHU, 15).pixmap(15, 15))
            h.addWidget(ic)
            h.addWidget(QLabel(ten if len(ten) < 40 else ten[:37] + "…"))
            self.hang_tep.addWidget(f)
        self.hang_tep.addStretch()
        self.khu_tep.setVisible(bool(ds))

    def ban(self, b):
        self.nut_gui.setEnabled(not b)

    def lay_che_do(self):
        return self.che_do.currentData()


class TheTep(QFrame):
    def __init__(self, vid, sang_tai_lieu):
        super().__init__()
        self.setObjectName("the")
        self.vid = vid
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(4)
        dau = QHBoxLayout()
        ic = QLabel()
        ic.setPixmap(G.icon("trang", G.CHU_PHU, 18).pixmap(18, 18))
        self.ten = QLabel()
        self.ten.setStyleSheet("font-weight:600")
        self.nhan = G.nhan_mau("…")
        dau.addWidget(ic)
        dau.addWidget(self.ten, 1)
        dau.addWidget(self.nhan)
        lay.addLayout(dau)
        self.phu = nhan("", "phu")
        self.phu.setStyleSheet("font-size:9.5pt")
        lay.addWidget(self.phu)
        hang = QHBoxLayout()
        self.nut_duyet = QPushButton("Duyệt nhanh")
        self.nut_duyet.setToolTip("Nạp vào kho với thông tin hệ thống đoán; muốn sửa thì mở trang Tài liệu")
        self.nut_duyet.clicked.connect(self._duyet)
        self.nut_sang = QPushButton("Soát ở trang Tài liệu")
        self.nut_sang.clicked.connect(sang_tai_lieu)
        hang.addWidget(self.nut_duyet)
        hang.addWidget(self.nut_sang)
        hang.addStretch()
        lay.addLayout(hang)
        self.hen = QTimer(self, interval=2000, timeout=self.cap_nhat)
        self.hen.start()
        self.cap_nhat()

    def cap_nhat(self):
        from app import hang_doi as Q
        v = Q.lay(self.vid)
        if not v:
            return
        t = v["truong"] or {}
        self.ten.setText(v["ten_file"])
        chu, loai = NHAN_TT.get(v["trang_thai"], (v["trang_thai"], "xam"))
        mau = {"xanh": (G.XANH, G.XANH_NEN), "vang": (G.VANG, G.VANG_NEN), "do": (G.DO, G.DO_NEN),
               "lam": (G.NHAN, G.NHAN_NHAT), "xam": (G.CHU_PHU, G.NEN_BEN)}[loai]
        self.nhan.setText(chu)
        self.nhan.setStyleSheet(f"color:{mau[0]}; background:{mau[1]}; border-radius:9px; padding:2px 9px; font-size:9pt;")
        cho = v["trang_thai"] == "cho_duyet"
        self.nut_duyet.setVisible(cho)
        self.nut_sang.setVisible(cho)
        self.nut_duyet.setEnabled(bool(t.get("ma_kh")))
        if cho:
            chu = "\n".join(k["text"] for k in v["khoi"] or [])
            ng = t.get("ngay_giay")
            self.phu.setText(
                f"Đọc được {len(chu):,} ký tự".replace(",", ".")
                + (f" (OCR, tin cậy {v['tin_cay']:.0f}/100)" if v["nguon_chu"] == "ocr" and v["tin_cay"] else "")
                + f" · đoán: khách {t.get('ma_kh') or '?'}, «{t.get('ten_giay') or '?'}»"
                + (f", ngày {ng[8:]}/{ng[5:7]}/{ng[:4]}" if ng else "")
                + "\nHỏi được ngay về giấy này (nguồn [T…], chưa duyệt). Duyệt thì giấy vào kho chung.")
        elif v["trang_thai"] == "da_nap":
            kq = v["ket_qua"] or {}
            self.phu.setText(f"Đã nạp {kq.get('so_doan', '?')} đoạn vào kho hồ sơ của {kq.get('ma_kh', '')}.")
        elif v["trang_thai"] == "loi":
            self.phu.setText(v["loi"] or "")
        else:
            self.phu.setText("")
        self.phu.setVisible(bool(self.phu.text()))
        if v["trang_thai"] in ("da_nap", "tu_choi", "loi", "da_go"):
            self.hen.stop()

    def _duyet(self):
        from app import hang_doi as Q
        v = Q.lay(self.vid)
        t = v["truong"] or {}
        Q.duyet(self.vid, {k: t.get(k) for k in ("ma_kh", "ten_giay", "ngay_giay")}, v["khoi"])
        self.cap_nhat()


class TheNguon(QFrame):
    LOAI = {"luat": ("Luật", "lam"), "hoso": ("Hồ sơ khách", "xanh"), "db": ("CSDL tiến độ", "xam"),
            "tam": ("File vừa gửi", "vang")}

    def __init__(self, c, cha):
        super().__init__()
        from app import nguon as N
        self.setObjectName("the")
        self.c, self.cha, self.N = c, cha, N
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        dau = QHBoxLayout()
        ma = QLabel(f"[{c['ma']}]")
        ma.setStyleSheet(f"font-weight:600; color:{G.NHAN}")
        dau.addWidget(ma)
        ten, mau = self.LOAI.get(c["loai"], (c["loai"], "xam"))
        dau.addWidget(G.nhan_mau(ten, mau))
        dau.addStretch()
        lay.addLayout(dau)
        if c["loai"] == "db":
            args = ", ".join(f"{k}={v}" for k, v in (c.get("args") or {}).items())
            lay.addWidget(nhan(f"<code>{c['ham']}({args})</code>"))
            if c.get("nguon"):
                g = nhan("Gốc Excel: " + "; ".join(c["nguon"])[:400], "phu", chon_duoc=True)
                g.setStyleSheet("font-size:9.5pt")
                lay.addWidget(g)
            return
        lay.addWidget(nhan(c.get("nhan", ""), chon_duoc=True))
        if c["loai"] == "tam":
            return
        self.kho = "luat" if c["loai"] == "luat" else "hoso"
        self.trich = nhan("", "phu", chon_duoc=True)
        self.trich.setStyleSheet(f"font-size:9.5pt; background:{G.NEN}; border-radius:8px; padding:8px;")
        self.trich.hide()
        lay.addWidget(self.trich)
        hang = QHBoxLayout()
        hang.setSpacing(6)
        self.nut_trich = QPushButton("Xem đoạn trích")
        self.nut_trich.setObjectName("vien_tron")
        self.nut_trich.clicked.connect(self._trich)
        hang.addWidget(self.nut_trich)
        b2 = QPushButton("Xem trang gốc" if self.kho == "luat" else "Mở giấy tờ gốc")
        b2.setObjectName("vien_tron")
        b2.setIcon(G.icon("ngoai", G.CHU_PHU, 13))
        b2.clicked.connect(self._goc)
        hang.addWidget(b2)
        hang.addStretch()
        lay.addLayout(hang)

    def _doan(self):
        return self.N.doan(self.kho, self.c["chunk_id"]) if self.c.get("chunk_id") else None

    def _trich(self):
        if self.trich.isVisible():
            self.trich.hide()
            self.nut_trich.setText("Xem đoạn trích")
            return
        if not self.trich.text():
            d = self._doan()
            t = (d or {}).get("text") or "Không đọc được đoạn nguồn."
            self.trich.setText(t[:2500] + ("…" if len(t) > 2500 else ""))
        self.trich.show()
        self.nut_trich.setText("Ẩn đoạn trích")

    def _goc(self):
        d = self._doan()
        if self.kho == "luat":
            p = self.N.file_luat((d or {}).get("file"))
            anh = self.N.anh_trang_pdf(p, int(d["trang_tu"])) if p and d and d.get("trang_tu") else None
            if anh:
                XemAnh(f"{d.get('file')} – trang {d['trang_tu']}", du_lieu_png=anh, parent=self.cha).exec()
            else:
                XemChu("Không mở được", "Không tìm thấy trang PDF gốc của đoạn này.", self.cha).exec()
        else:
            p = self.N.file_hoso((d or {}).get("duong_dan")) if d else None
            if not (p and mo_file(p)):
                XemChu("Không mở được", f"Không mở được file gốc: {p or '(không có đường dẫn)'}", self.cha).exec()


class NganNguon(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("ngan")
        self.setFixedWidth(400)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        dau = QHBoxLayout()
        dau.setContentsMargins(18, 14, 10, 10)
        self.tieu_de = nhan("Nguồn", "tieu_de_nho")
        dong = nut_icon("dong", tip="Đóng", co=18)
        dong.clicked.connect(self.hide)
        dau.addWidget(self.tieu_de)
        dau.addStretch()
        dau.addWidget(dong)
        lay.addLayout(dau)
        self.vung = QWidget()
        self.vung.setStyleSheet(f"background:{G.TRANG}")
        self.ds = QVBoxLayout(self.vung)
        self.ds.setContentsMargins(14, 0, 14, 14)
        self.ds.setSpacing(10)
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setFrameShape(QFrame.NoFrame)
        s.setStyleSheet(f"QScrollArea{{background:{G.TRANG}}}")
        s.setWidget(self.vung)
        lay.addWidget(s, 1)
        self.hide()

    def hien(self, cits, cha):
        xoa_het(self.ds)
        self.tieu_de.setText(f"Nguồn · {len(cits)}")
        for c in cits:
            self.ds.addWidget(TheNguon(c, cha))
        if any(c["loai"] == "luat" for c in cits):
            g = nhan("Thông tin pháp lý chỉ để tham khảo, dựa trên các văn bản có trong kho; khi có tranh chấp cần "
                     "luật sư xem lại.", "mo")
            self.ds.addWidget(g)
        self.ds.addStretch()
        self.show()


class BongNguoi(QWidget):
    def __init__(self, cau, tep_widgets=()):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 6, 0, 6)
        h.addStretch()
        cot = QVBoxLayout()
        cot.setSpacing(6)
        if cau:
            f = QFrame()
            f.setObjectName("bong")
            f.setMaximumWidth(560)
            fl = QVBoxLayout(f)
            fl.setContentsMargins(14, 9, 14, 9)
            lb = nhan(cau, chon_duoc=True)
            lb.setStyleSheet("font-size:11pt")
            f11 = lb.font()
            f11.setPointSizeF(11)
            rong = max(QFontMetrics(f11).horizontalAdvance(x) for x in cau.splitlines() or [""])
            lb.setMinimumWidth(min(rong + 8, 530))
            fl.addWidget(lb)
            cot.addWidget(f, 0, Qt.AlignRight)
        for w in tep_widgets:
            w.setMaximumWidth(560)
            cot.addWidget(w, 0, Qt.AlignRight)
        h.addLayout(cot)


class TraLoi(QWidget):
    def __init__(self, m, mo_nguon):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 14)
        lay.setSpacing(8)
        lay.addWidget(ChuMd(m["answer"]))
        ck = m.get("check") or {}
        if ck and not ck.get("ok", True):
            f = QFrame()
            f.setObjectName("canh_bao")
            fl = QVBoxLayout(f)
            fl.setContentsMargins(14, 10, 14, 10)
            fl.addWidget(nhan(f"<b style='color:{G.VANG}'>Phần chưa xác minh được</b> (bộ tự kiểm vẫn thấy lỗi sau khi "
                              "sửa tối đa):<br>" + "<br>".join(f"• {x}" for x in ck.get("loi", []))))
            lay.addWidget(f)
        hang = QHBoxLayout()
        hang.setSpacing(6)
        cits = m.get("cits") or []
        if cits:
            b = nut_icon("sach", f"{len(cits)} nguồn", "vien_tron", "Mở ngăn nguồn bên phải", 14)
            b.clicked.connect(lambda: mo_nguon(cits))
            hang.addWidget(b)
        vet = m.get("trace") or []
        b2 = nut_icon("buoc", f"{len(vet)} bước · {m.get('giay', 0):.0f} giây", "vien_tron",
                      f"{m.get('llm', 0)} lần gọi LLM", 14)
        b2.setCheckable(True)
        hang.addWidget(b2)
        chep = nut_icon("chep", tip="Sao chép câu trả lời", co=15)
        chep.clicked.connect(lambda: self._chep(chep, m["answer"]))
        hang.addWidget(chep)
        hang.addStretch()
        lay.addLayout(hang)
        self.vet = nhan("\n".join(f"{i + 1}. {x}" for i, x in enumerate(vet)), "phu", chon_duoc=True)
        self.vet.setStyleSheet(f"font-size:9.5pt; background:{G.NEN_BEN}; border-radius:10px; padding:10px 12px;")
        self.vet.hide()
        b2.toggled.connect(self.vet.setVisible)
        lay.addWidget(self.vet)

    @staticmethod
    def _chep(nut, chu):
        QApplication.clipboard().setText(chu)
        nut.setIcon(G.icon("xong", G.XANH, 15))
        QTimer.singleShot(1500, lambda: nut.setIcon(G.icon("chep", G.CHU_PHU, 15)))


class DangCho(QWidget):
    def __init__(self):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 8, 0, 8)
        self.xoay = G.VongXoay()
        self.chu = nhan("Đang xử lý…", "phu", gap=False)
        h.addWidget(self.xoay)
        h.addWidget(self.chu)
        h.addStretch()
        self.t0 = time.time()
        self.viec = "Đang xử lý"
        self.hen = QTimer(self, interval=1000, timeout=self._ve)
        self.hen.start()

    def dat(self, viec):
        self.viec = viec
        self._ve()

    def _ve(self):
        self.chu.setText(f"{self.viec}… {time.time() - self.t0:.0f} giây")


class TheGoiY(QFrame):
    bam = Signal(str)

    def __init__(self, ic, chu):
        super().__init__()
        self.chu = chu
        self.setObjectName("the")
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.setStyleSheet(f"QFrame#the:hover{{border-color:{G.VIEN_DAM}; background:#FDFCFA}}")
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 12, 14, 12)
        h.setSpacing(10)
        i = QLabel()
        i.setPixmap(G.icon(ic, G.CHU_PHU, 18).pixmap(18, 18))
        i.setAlignment(Qt.AlignTop)
        h.addWidget(i)
        lb = nhan(chu)
        lb.setStyleSheet(f"color:{G.CHU_PHU}")
        h.addWidget(lb, 1)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.bam.emit(self.chu)


class TrangHoiDap(QWidget):
    da_doi_lich_su = Signal()

    def __init__(self, sang_tai_lieu):
        super().__init__()
        from rag import cai_dat as CD
        self.sang_tai_lieu = sang_tai_lieu
        self.setAcceptDrops(True)
        self.phien = uuid.uuid4().hex[:12]
        self.tieu_de = None
        self.tep_cho = []
        self.dang_hoi = False

        goc = QHBoxLayout(self)
        goc.setContentsMargins(0, 0, 0, 0)
        goc.setSpacing(0)
        chinh = QWidget()
        cl = QVBoxLayout(chinh)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        goc.addWidget(chinh, 1)
        self.ngan = NganNguon()
        goc.addWidget(self.ngan)

        self.o_hoi = OHoi(CD.lay()["che_do_mac_dinh"])
        self.o_hoi.gui.connect(self.gui)
        self.o_hoi.kem.connect(self.chon_tep)

        self.man = QStackedWidget()
        cl.addWidget(self.man, 1)
        chao = QWidget()
        ch = QVBoxLayout(chao)
        ch.addStretch(3)
        self.cot_chao = QVBoxLayout()
        self.cot_chao.setSpacing(14)
        self.loi_chao = QLabel()
        self.loi_chao.setAlignment(Qt.AlignHCenter)
        self.loi_chao.setStyleSheet(f"font-family: Georgia, 'Times New Roman'; font-size: 26pt; color:{G.CHU};")
        self.cot_chao.addWidget(self.loi_chao)
        phu = nhan("Hỏi về tiến độ khách, hồ sơ, giấy tờ hoặc luật. Câu trả lời luôn kèm nguồn để kiểm tra.", "phu")
        phu.setAlignment(Qt.AlignHCenter)
        self.cot_chao.addWidget(phu)
        self.cot_chao.addSpacing(8)
        self.cho_o_chao = QVBoxLayout()
        self.cot_chao.addLayout(self.cho_o_chao)
        self.luoi = QGridLayout()
        self.luoi.setSpacing(10)
        self.cot_chao.addLayout(self.luoi)
        ch.addLayout(self._giua(self.cot_chao, 720))
        ch.addStretch(4)
        self.man.addWidget(chao)
        hoi = QWidget()
        hl = QVBoxLayout(hoi)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        self.dau = nhan("", "phu", gap=False)
        self.dau.setStyleSheet(f"color:{G.CHU_PHU}; padding: 12px 24px; border-bottom: 1px solid {G.VIEN};")
        hl.addWidget(self.dau)
        self.vung = QWidget()
        self.ds_tin = QVBoxLayout()
        self.ds_tin.setSpacing(4)
        self.ds_tin.addStretch()
        vl = QVBoxLayout(self.vung)
        vl.setContentsMargins(24, 16, 24, 24)
        vl.addLayout(self._giua(self.ds_tin, COT))
        self.cuon = QScrollArea()
        self.cuon.setWidgetResizable(True)
        self.cuon.setFrameShape(QFrame.NoFrame)
        self.cuon.setWidget(self.vung)
        hl.addWidget(self.cuon, 1)
        day = QVBoxLayout()
        day.setContentsMargins(24, 6, 24, 10)
        day.setSpacing(6)
        self.hang_goi_y = QHBoxLayout()
        self.hang_goi_y.setSpacing(6)
        day.addLayout(self.hang_goi_y)
        self.cho_o_day = QVBoxLayout()
        day.addLayout(self.cho_o_day)
        mien = nhan("Trợ lý có thể nhầm. Thông tin pháp lý chỉ để tham khảo, dựa trên văn bản có trong kho.", "mo")
        mien.setAlignment(Qt.AlignHCenter)
        day.addWidget(mien)
        hl.addLayout(self._giua(day, COT))
        self.man.addWidget(hoi)
        self._ve_man_chao()

    @staticmethod
    def _giua(lay_trong, rong):
        w = QWidget()
        w.setLayout(lay_trong)
        w.setMaximumWidth(rong)
        w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        h = QHBoxLayout()
        h.setContentsMargins(0, 0, 0, 0)
        h.addStretch(1)
        h.addWidget(w, 100)
        h.addStretch(1)
        return h

    def _ve_the_chao(self, ds):
        xoa_het(self.luoi)
        for i, (ic, g) in enumerate(ds):
            t = TheGoiY(ic, g)
            t.bam.connect(self.gui)
            self.luoi.addWidget(t, i // 2, i % 2)

    def _ve_man_chao(self, ds=None):
        self._ve_the_chao(ds or GOI_Y_CHUNG)
        self.loi_chao.setText(loi_chao())
        self.cho_o_chao.addWidget(self.o_hoi)
        self.man.setCurrentIndex(0)
        self.o_hoi.o.setFocus()

    def _sang_hoi_thoai(self):
        if self.man.currentIndex() != 1:
            self.cho_o_day.addWidget(self.o_hoi)
            self.man.setCurrentIndex(1)
        self.dau.setText(self.tieu_de or "Cuộc trò chuyện mới")

    def dat_goi_y(self, ds):
        xoa_het(self.hang_goi_y)
        for ic, nh, g in ds:
            b = nut_icon(ic, nh, "vien_tron", g, 14)
            b.clicked.connect(lambda _=False, x=g: self.gui(x))
            self.hang_goi_y.addWidget(b)
        self.hang_goi_y.addStretch()

    def dien_khach(self, ma):
        if self.ds_tin.count() <= 1:
            self._ve_man_chao([(ic, g) for ic, _, g in goi_y_khach(ma)])
        else:
            self._sang_hoi_thoai()
            self.dat_goi_y(goi_y_khach(ma))
        self.o_hoi.o.setPlainText(f"{ma} ")
        self.o_hoi.o.moveCursor(self.o_hoi.o.textCursor().MoveOperation.End)
        self.o_hoi.o.setFocus()

    def hoi_thoai_moi(self):
        if self.dang_hoi:
            return False
        self.phien = uuid.uuid4().hex[:12]
        self.tieu_de = None
        xoa_het(self.ds_tin, 1)
        self.tep_cho = []
        self.o_hoi.dat_tep([])
        self.o_hoi.o.clear()
        self.dat_goi_y([])
        self.ngan.hide()
        self._ve_man_chao()
        return True

    def mo_phien(self, phien):
        if self.dang_hoi or phien == self.phien and self.man.currentIndex() == 1:
            return
        tin = LS.doc(phien)
        if not tin:
            return
        self.hoi_thoai_moi()
        self.phien = phien
        self.tieu_de = next((r["tieu_de"] for r in LS.gan_day(200) if r["phien"] == phien), None)
        for vai, nd in tin:
            if vai == "nguoi":
                tep = [nhan("Đính kèm: " + ", ".join(nd.get("tep") or []), "mo")] if nd.get("tep") else []
                self._them(BongNguoi(nd.get("cau", ""), tep))
            else:
                self._them(TraLoi(nd, self._mo_nguon))
        self._sang_hoi_thoai()
        self._cuon_cuoi()

    def them_tep(self, duong_dan):
        from app import hang_doi as Q
        bat_hang_doi()
        for p in duong_dan:
            if p.rsplit(".", 1)[-1].lower() not in DUOI:
                continue
            with open(p, "rb") as f:
                self.tep_cho.append((Q.them(f.read(), os.path.basename(p), nguon="chat", phien=self.phien),
                                     os.path.basename(p)))
        self.o_hoi.dat_tep([t for _, t in self.tep_cho])
        self.o_hoi.o.setFocus()

    def chon_tep(self):
        ds, _ = QFileDialog.getOpenFileNames(self, "Chọn file đính kèm", "",
                                             "Tài liệu (" + " ".join(f"*.{d}" for d in DUOI) + ")")
        if ds:
            self.them_tep(ds)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.them_tep([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])

    def _them(self, w):
        self.ds_tin.insertWidget(self.ds_tin.count() - 1, w)
        self._cuon_cuoi()
        return w

    def _cuon_cuoi(self):
        QTimer.singleShot(60, lambda: self.cuon.verticalScrollBar().setValue(self.cuon.verticalScrollBar().maximum()))

    def _mo_nguon(self, cits):
        self.ngan.hien(cits, self)

    def gui(self, cau=None):
        if self.dang_hoi:
            return
        cau = (cau if isinstance(cau, str) else self.o_hoi.o.toPlainText()).strip()
        tep = list(self.tep_cho)
        if not cau and not tep:
            return
        self.o_hoi.o.clear()
        self.tep_cho = []
        self.o_hoi.dat_tep([])
        self.dat_goi_y([])
        if not self.tieu_de:
            ten = cau or tep[0][1]
            self.tieu_de = ten if len(ten) <= 60 else ten[:57] + "…"
        self._sang_hoi_thoai()
        self._them(BongNguoi(cau, [TheTep(vid, self.sang_tai_lieu) for vid, _ in tep]))
        try:
            LS.ghi(self.phien, "nguoi", {"cau": cau, "tep": [t for _, t in tep]}, self.tieu_de)
            self.da_doi_lich_su.emit()
        except Exception:
            pass
        if cau:
            self.hoi(cau, bool(tep))

    def hoi(self, cau, co_tep):
        from app import hang_doi as Q
        from rag import cai_dat as CD
        self.dang_hoi = True
        self.o_hoi.ban(True)
        che_do = self.o_hoi.lay_che_do()
        ts = CD.lay()
        cho = self._them(DangCho())
        phien, t0 = self.phien, time.time()
        vet = []

        def lam(bao):
            from rag import llm
            from rag.graph import hoi_tung_buoc
            han = time.time() + 180
            if Q.ds(["cho_xu_ly", "dang_xu_ly"], phien=phien):
                bao(("cho", "Đang đọc file đính kèm"))
            while Q.ds(["cho_xu_ly", "dang_xu_ly"], phien=phien) and time.time() < han:
                time.sleep(1)
            tam = [{"ten": (v["truong"] or {}).get("ten_giay") or v["ten_file"], "viec_id": v["id"],
                    "text": "\n".join(k["text"] for k in v["khoi"] or [])}
                   for v in Q.ds(["cho_duyet", "cho_nap", "dang_nap"], phien=phien)]
            bao(("cho", "Đang nạp mô hình tìm kiếm (lần đầu khoảng 20 giây)"))
            app = do_thi(che_do)
            n0, kq = len(llm.THONG_KE), None
            for loai, nut, gt in hoi_tung_buoc(app, cau, thread_id=f"{che_do}_{phien}", che_do=che_do,
                                               tai_lieu_tam=tam, ngay_tham_chieu=ts["ngay_tham_chieu"]):
                if loai == "buoc":
                    bao(("buoc", nut))
                else:
                    kq = gt
            return kq, len(llm.THONG_KE) - n0

        def khi_buoc(x):
            if x[0] == "cho":
                cho.dat(x[1])
            else:
                ten = NHAN_NUT.get(x[1], x[1])
                vet.append(f"{ten.removeprefix('Đang ')[:1].upper()}{ten.removeprefix('Đang ')[1:]} · "
                           f"{time.time() - t0:.0f} giây")
                cho.dat(ten)

        def ghi(kq, so_llm, loi):
            try:
                from app.dieu_khien import ghi_cau_hoi
                ck = (kq or {}).get("check") or {}
                ghi_cau_hoi(phien, cau, che_do, time.time() - t0, so_llm,
                            ("đạt" if ck.get("ok") else "còn lỗi") if che_do == "day_du" and ck else
                            ("hỏi lại" if (kq or {}).get("clarify") else ""),
                            len((kq or {}).get("citations") or []), co_tep, loi)
            except Exception:
                pass

        def xong(kq_llm):
            kq, so_llm = kq_llm
            ghi(kq, so_llm, None)
            cho.deleteLater()
            cits = kq.get("citations")
            m = {"answer": kq.get("answer") or kq.get("final") or kq.get("clarify") or "",
                 "check": kq.get("check") if che_do == "day_du" else None,
                 "cits": cits if isinstance(cits, list) and cits and isinstance(cits[0], dict) else [],
                 "trace": vet or kq.get("trace"), "giay": time.time() - t0, "llm": so_llm}
            if phien == self.phien:
                self._them(TraLoi(m, self._mo_nguon))
            try:
                LS.ghi(phien, "tro_ly", m)
                self.da_doi_lich_su.emit()
            except Exception:
                pass
            self._xong_hoi()

        def loi(e):
            ghi(None, 0, e[:300])
            cho.deleteLater()
            f = QFrame()
            f.setObjectName("loi")
            fl = QVBoxLayout(f)
            fl.setContentsMargins(14, 10, 14, 10)
            fl.addWidget(nhan(f"<b style='color:{G.DO}'>Chưa trả lời được.</b> {e}<br>Kiểm tra LLM, Qdrant, "
                              "PostgreSQL ở Cài đặt › Hệ thống rồi hỏi lại."))
            self._them(f)
            self._xong_hoi()

        chay_nen(lam, xong, loi, khi_buoc)

    def _xong_hoi(self):
        self.dang_hoi = False
        self.o_hoi.ban(False)
        self.o_hoi.o.setFocus()
        self._cuon_cuoi()
