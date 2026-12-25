import functools
import os
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QObject, QRect, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QScrollArea,
                               QSizePolicy, QStyledItemDelegate, QTableView, QTextBrowser, QToolButton,
                               QVBoxLayout, QWidget)

from desktop import giao_dien as G

TRANG_THAI_NHAN = {"Đã hoàn tất": "Đã hoàn tất", "Đang làm": "Đang làm", "Bị vướng": "Bị vướng"}
MAU = G.NHAN
CSS = G.QSS


_KHOA_NAP = threading.RLock()


def _khoa_mo_hinh():
    from rag import tim_kiem as T
    if getattr(T, "_desktop_da_khoa", False):
        return
    goc_bge, goc_rr = T._bge, T._rr

    def _bge():
        if "bge" in T._M:
            return T._M["bge"]
        with _KHOA_NAP:
            return goc_bge()

    def _rr():
        if "rr" in T._M:
            return T._M["rr"]
        with _KHOA_NAP:
            return goc_rr()

    T._bge, T._rr, T._desktop_da_khoa = _bge, _rr, True


_khoa_mo_hinh()
_KHOA_DO_THI = threading.Lock()


def do_thi(che_do="day_du"):
    with _KHOA_DO_THI:
        return _do_thi(che_do)


@functools.lru_cache(maxsize=None)
def _do_thi(che_do):
    from rag import tim_kiem as T
    from rag.graph import dung_do_thi
    try:
        T._bge().encode(["khởi động"], batch_size=1, max_length=32, return_dense=True, return_sparse=True)
        T._rr().compute_score([["khởi động", "khởi động"]], normalize=False, batch_size=1, max_length=32)
    except Exception:
        T._bge()
        T._rr()
    return dung_do_thi(che_do)


_HANG_DOI = []
_KHOA = threading.Lock()


def bat_hang_doi():
    with _KHOA:
        if not _HANG_DOI:
            from app.hang_doi import khoi_dong
            _HANG_DOI.append(khoi_dong())


class _Tin(QObject):
    xong = Signal(object)
    loi = Signal(str)
    buoc = Signal(object)


class ViecNen(QThread):
    def __init__(self, f, khi_xong=None, khi_loi=None, khi_buoc=None, parent=None):
        super().__init__(parent)
        self.f = f
        self.tin = _Tin()
        if khi_xong:
            self.tin.xong.connect(khi_xong)
        if khi_loi:
            self.tin.loi.connect(khi_loi)
        if khi_buoc:
            self.tin.buoc.connect(khi_buoc)

    def run(self):
        try:
            self.tin.xong.emit(self.f(self.tin.buoc.emit))
        except Exception as e:
            self.tin.loi.emit(f"{type(e).__name__}: {e}")


_DANG_CHAY = set()


def chay_nen(f, khi_xong=None, khi_loi=None, khi_buoc=None):
    v = ViecNen(f, khi_xong, khi_loi, khi_buoc)
    _DANG_CHAY.add(v)
    v.finished.connect(lambda: _DANG_CHAY.discard(v))
    v.start()
    return v


class MoHinhBang(QAbstractTableModel):
    def __init__(self, dong=None, cot=None, pt_cot=()):
        super().__init__()
        self.dong, self.cot, self.pt_cot = dong or [], cot or [], set(pt_cot)

    def dat(self, dong, cot=None):
        self.beginResetModel()
        self.dong = dong
        if cot is not None:
            self.cot = cot
        self.endResetModel()

    def rowCount(self, p=QModelIndex()):
        return 0 if p.isValid() else len(self.dong)

    def columnCount(self, p=QModelIndex()):
        return 0 if p.isValid() else len(self.cot)

    def data(self, idx, vai=Qt.DisplayRole):
        if not idx.isValid():
            return None
        k = self.cot[idx.column()][0]
        v = self.dong[idx.row()].get(k)
        if vai == Qt.DisplayRole:
            if k in self.pt_cot:
                return None
            return "" if v is None else str(v)
        if vai == Qt.UserRole:
            return v
        if vai == Qt.ToolTipRole and v is not None and k not in self.pt_cot:
            s = str(v)
            return s if len(s) > 40 else None
        return None

    def headerData(self, i, huong, vai=Qt.DisplayRole):
        if vai == Qt.DisplayRole and huong == Qt.Horizontal:
            return self.cot[i][1]
        return None


class VeThanh(QStyledItemDelegate):
    def __init__(self, dinh_dang="{:.0f}%", parent=None):
        super().__init__(parent)
        self.dd = dinh_dang

    def paint(self, p, opt, idx):
        super().paint(p, opt, idx)
        v = idx.data(Qt.UserRole)
        if v is None:
            return
        r = opt.rect.adjusted(8, 11, -58, -11)
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ECE9E2"))
        p.drawRoundedRect(r, 3, 3)
        w = int(r.width() * max(0.0, min(float(v), 100.0)) / 100)
        if w:
            p.setBrush(QColor(MAU))
            p.drawRoundedRect(QRect(r.x(), r.y(), w, r.height()), 3, 3)
        p.setPen(QColor(G.CHU_PHU))
        p.drawText(opt.rect.adjusted(0, 0, -4, 0), Qt.AlignRight | Qt.AlignVCenter, self.dd.format(float(v)))
        p.restore()

    def sizeHint(self, opt, idx):
        return QSize(140, 30)


def bang(cot, pt_cot=(), cao=None, chon_dong=False):
    m = MoHinhBang(cot=cot, pt_cot=pt_cot)
    v = QTableView()
    v.setModel(m)
    v.verticalHeader().hide()
    v.verticalHeader().setDefaultSectionSize(34)
    v.setShowGrid(False)
    v.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    v.setFrameShape(QFrame.NoFrame)
    v.setAlternatingRowColors(True)
    v.setWordWrap(False)
    v.setEditTriggers(QTableView.NoEditTriggers)
    v.setSelectionBehavior(QTableView.SelectRows)
    v.setSelectionMode(QTableView.SingleSelection if chon_dong else QTableView.NoSelection)
    v.horizontalHeader().setStretchLastSection(True)
    v.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    for i, (k, _) in enumerate(cot):
        if k in pt_cot:
            v.setItemDelegateForColumn(i, VeThanh("{:.0f}%" if "moc" in k else "{:.1f}%", v))
    if cao:
        v.setMinimumHeight(cao)
    return v, m


def vua_cot(v):
    v.resizeColumnsToContents()
    m = v.model()
    for i in range(m.columnCount()):
        toi_thieu = 170 if m.cot[i][0] in m.pt_cot else 70
        v.setColumnWidth(i, min(max(v.columnWidth(i), toi_thieu), 380))


class ChuMd(QTextBrowser):
    def __init__(self, md="", parent=None):
        super().__init__(parent)
        self.setOpenExternalLinks(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet("QTextBrowser{background:transparent; border:none}")
        self.document().setDocumentMargin(0)
        self.document().setDefaultStyleSheet(
            f"body{{font-size:11pt; color:{G.CHU}; line-height:150%}} p{{margin:0 0 8px 0}}"
            "h1{font-size:14pt; margin:6px 0 6px 0} h2{font-size:13pt; margin:10px 0 4px 0}"
            "h3{font-size:11.5pt; margin:8px 0 4px 0} li{margin:2px 0}"
            f"a{{color:{G.NHAN}; text-decoration:none}} th{{background:{G.NEN_BEN}; font-weight:600}}"
            f"code{{background:{G.NEN_BEN}}}")
        self.document().documentLayout().documentSizeChanged.connect(self._gian)
        self.dat(md)

    CO_TIEU_DE = {1: 14, 2: 12.5, 3: 11.5, 4: 11, 5: 11, 6: 11}

    def dat(self, md):
        from PySide6.QtGui import QFont, QTextCharFormat, QTextCursor
        self.setMarkdown(md or "")
        self.document().setDefaultFont(self.font())
        b = self.document().begin()
        while b.isValid():
            muc = b.blockFormat().headingLevel()
            if muc:
                c = QTextCursor(b)
                c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                f = QTextCharFormat()
                f.setFontPointSize(self.CO_TIEU_DE.get(muc, 11))
                f.setFontWeight(QFont.DemiBold)
                c.mergeCharFormat(f)
                bf = b.blockFormat()
                bf.setTopMargin(10 if b.previous().isValid() else 0)
                bf.setBottomMargin(4)
                QTextCursor(b).setBlockFormat(bf)
            b = b.next()
        for t in self.document().rootFrame().childFrames():
            f = t.frameFormat()
            if f.isTableFormat():
                tf = f.toTableFormat()
                tf.setBorder(0.5)
                tf.setCellPadding(6)
                tf.setCellSpacing(0)
                tf.setBorderBrush(QColor(G.VIEN_DAM))
                tf.setBorderStyle(tf.BorderStyle.BorderStyle_Solid)
                t.setFrameFormat(tf)
        self._gian()

    def _gian(self, *_):
        self.document().setTextWidth(self.viewport().width())
        self.setFixedHeight(int(self.document().size().height()) + 6)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._gian()


def nhan(chu, ten=None, chon_duoc=False, gap=True):
    lb = QLabel(chu)
    if ten:
        lb.setObjectName(ten)
    lb.setWordWrap(gap)
    if chon_duoc:
        lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return lb


def khung(ten="the", ngang=False):
    f = QFrame()
    f.setObjectName(ten)
    lay = QHBoxLayout(f) if ngang else QVBoxLayout(f)
    lay.setContentsMargins(16, 14, 16, 14)
    return f, lay


def the_so(tieu_de, gia_tri, goi_y=None):
    f, lay = khung("o_so")
    lay.setSpacing(2)
    a = nhan(tieu_de, "phu")
    a.setStyleSheet("font-size:9.5pt")
    b = QLabel(str(gia_tri))
    b.setStyleSheet("font-size: 20pt; font-weight: 600;")
    lay.addWidget(a)
    lay.addWidget(b)
    if goi_y:
        f.setToolTip(goi_y)
    return f


class GapMo(QWidget):
    def __init__(self, tieu_de, noi_dung: QWidget, mo=False):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.nut = QToolButton(text=tieu_de, checkable=True, checked=mo)
        self.nut.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.nut.setArrowType(Qt.DownArrow if mo else Qt.RightArrow)
        self.nut.setStyleSheet(f"QToolButton{{border:none; font-weight:600; color:{G.CHU}; padding:4px 0}}"
                               f"QToolButton:hover{{color:{G.NHAN}}}")
        self.nut.setCursor(Qt.PointingHandCursor)
        self.nd = noi_dung
        self.nd.setVisible(mo)
        self.nut.toggled.connect(self._doi)
        lay.addWidget(self.nut)
        lay.addWidget(self.nd)

    def _doi(self, mo):
        self.nut.setArrowType(Qt.DownArrow if mo else Qt.RightArrow)
        self.nd.setVisible(mo)


def cuon(w):
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setFrameShape(QFrame.NoFrame)
    s.setWidget(w)
    return s


class XemAnh(QDialog):
    def __init__(self, tieu_de, du_lieu_png=None, duong_dan=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tieu_de)
        self.resize(900, 1000)
        pm = QPixmap()
        if du_lieu_png:
            pm.loadFromData(du_lieu_png)
        elif duong_dan:
            pm.load(duong_dan)
        lb = QLabel()
        lb.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        lb.setPixmap(pm if pm.isNull() or pm.width() <= 860 else pm.scaledToWidth(860, Qt.SmoothTransformation))
        lay = QVBoxLayout(self)
        lay.addWidget(cuon(lb))


class XemChu(QDialog):
    def __init__(self, tieu_de, chu, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tieu_de)
        self.resize(760, 640)
        t = QTextBrowser()
        t.setPlainText(chu)
        QVBoxLayout(self).addWidget(t)


def mo_file(p):
    from app.nguon import duong_dan_dai
    for x in (p, duong_dan_dai(p)):
        try:
            os.startfile(x)
            return True
        except OSError:
            continue
    return False
