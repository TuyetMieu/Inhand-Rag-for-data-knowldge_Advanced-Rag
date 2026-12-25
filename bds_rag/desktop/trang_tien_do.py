import datetime as dt

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QScrollArea, QToolTip, QVBoxLayout, QWidget)

from desktop import giao_dien as G
from desktop.chung import GapMo, bang, nhan, vua_cot

TT_MAU = {"Đã hoàn tất": "xanh", "Đang làm": "lam", "Bị vướng": "do"}
MOC_NGAN = {"giu_cho": "Giữ chỗ", "dat_coc": "Đặt cọc", "ky_hdmb": "Ký HĐMB", "ban_giao": "Bàn giao",
            "nop_ho_so_sang_ten": "Nộp hồ sơ", "nhan_gcn": "Nhận GCN"}


def la_ngay(x):
    return isinstance(x, str) and len(x) >= 10 and x[:4].isdigit()


def ngay(x):
    return f"{x[8:10]}/{x[5:7]}/{x[:4]}" if la_ngay(x) else ""


def xoa_het(lay):
    while lay.count():
        it = lay.takeAt(0)
        w = it.widget()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif it.layout():
            xoa_het(it.layout())


class ThanhNho(QWidget):
    def __init__(self, pt, mau=G.NHAN):
        super().__init__()
        self.pt, self.mau = pt or 0, mau
        self.setFixedHeight(5)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E9E6DF"))
        p.drawRoundedRect(QRectF(0, 0, self.width(), 5), 2.5, 2.5)
        if self.pt:
            p.setBrush(QColor(self.mau))
            p.drawRoundedRect(QRectF(0, 0, self.width() * min(self.pt, 100) / 100, 5), 2.5, 2.5)


class OLoc(QFrame):
    bam = Signal(str)

    def __init__(self, khoa, mau, nen):
        super().__init__()
        self.khoa, self.mau, self.nen = khoa, mau, nen
        self.setObjectName("o_loc")
        self.setCursor(Qt.PointingHandCursor)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(0)
        self.so = QLabel("–")
        self.so.setStyleSheet(f"font-size:20pt; font-weight:600; color:{mau}; background:transparent")
        self.chu = QLabel("")
        self.chu.setStyleSheet(f"color:{mau}; background:transparent")
        lay.addWidget(self.so)
        lay.addWidget(self.chu)
        self.dat_chon(False)

    def dat(self, so, chu):
        self.so.setText(str(so))
        self.chu.setText(chu)

    def dat_chon(self, chon):
        self.chon = chon
        vien = f"2px solid {self.mau}" if chon else "2px solid transparent"
        self.setStyleSheet(f"QFrame#o_loc{{background:{self.nen}; border:{vien}; border-radius:12px}}")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.bam.emit(self.khoa)


class DongKhach(QWidget):
    def __init__(self, r, them=None):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        lay.setSpacing(4)
        h1 = QHBoxLayout()
        ten = QLabel(r["ho_ten"])
        ten.setStyleSheet("font-weight:600; background:transparent")
        h1.addWidget(ten, 1)
        h1.addWidget(G.nhan_mau(r["trang_thai"], TT_MAU.get(r["trang_thai"], "xam")))
        lay.addLayout(h1)
        h2 = QHBoxLayout()
        a = nhan(f"{r['ma_kh']} · {r['ma_can']}", "phu", gap=False)
        a.setStyleSheet("font-size:9.5pt")
        b = nhan(f"{r['so_moc_xong']}/6 mốc", "mo", gap=False)
        h2.addWidget(a, 1)
        h2.addWidget(b)
        lay.addLayout(h2)
        if them:
            c = QLabel(them[0])
            c.setStyleSheet(f"color:{them[1]}; font-size:9.5pt; background:transparent")
            lay.addWidget(c)
        lay.addWidget(ThanhNho(r["pt_moc"], G.XANH if r["pt_moc"] == 100 else G.NHAN))


class DongMoc(QWidget):
    def __init__(self, moc, vuong=False):
        super().__init__()
        self.moc, self.vuong = moc, vuong
        self.setFixedHeight(118)
        self.setMouseTracking(True)
        self.diem = []

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.moc)
        if not n:
            return
        le = 16
        o = (self.width() - 2 * le) / n
        y = 18
        xs = [le + o * i + o / 2 for i in range(n)]
        xong = [la_ngay(m.get("ngay_thuc_te")) for m in self.moc]
        hien_tai = next((i for i, x in enumerate(xong) if not x), None)
        for i in range(n - 1):
            p.setPen(QPen(QColor(G.XANH if xong[i + 1] else G.VIEN_DAM), 2))
            p.drawLine(QPointF(xs[i] + 10, y), QPointF(xs[i + 1] - 10, y))
        self.diem = []
        for i, m in enumerate(self.moc):
            x = xs[i]
            tt = m.get("trang_thai") or ""
            tre = "quá" in tt or tt.startswith("chưa thực hiện")
            if xong[i]:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(G.XANH))
                p.drawEllipse(QPointF(x, y), 9, 9)
                p.setPen(QPen(QColor("white"), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPolyline([QPointF(x - 4, y), QPointF(x - 1, y + 3), QPointF(x + 4.5, y - 3.5)])
            elif i == hien_tai:
                mau = QColor(G.DO if (tre or self.vuong) else G.NHAN)
                p.setPen(QPen(mau, 2.5))
                p.setBrush(QColor(G.TRANG))
                p.drawEllipse(QPointF(x, y), 8.5, 8.5)
                p.setPen(Qt.NoPen)
                p.setBrush(mau)
                p.drawEllipse(QPointF(x, y), 3.5, 3.5)
            else:
                p.setPen(QPen(QColor(G.VIEN_DAM), 2))
                p.setBrush(QColor(G.TRANG))
                p.drawEllipse(QPointF(x, y), 8, 8)
            self.diem.append((QRectF(x - o / 2, 0, o, self.height()), m))
            r = QRectF(x - o / 2 + 2, y + 16, o - 4, 20)
            p.setFont(QFont(G.FONT, 9, QFont.DemiBold if i == hien_tai else QFont.Normal))
            p.setPen(QColor(G.CHU if xong[i] or i == hien_tai else G.CHU_PHU))
            p.drawText(r, Qt.AlignHCenter | Qt.AlignTop, MOC_NGAN.get(m["buoc"], m["ten_buoc"]))
            p.setFont(QFont(G.FONT, 8))
            if xong[i]:
                p.setPen(QColor(G.CHU_PHU))
                p.drawText(r.translated(0, 19), Qt.AlignHCenter | Qt.AlignTop, ngay(m["ngay_thuc_te"]))
            elif la_ngay(m.get("ngay_du_kien")):
                p.setPen(QColor(G.CHU_MO))
                p.drawText(r.translated(0, 19), Qt.AlignHCenter | Qt.AlignTop, "dự kiến " + ngay(m["ngay_du_kien"]))
            if not xong[i] and la_ngay(m.get("han_nop")):
                con = m.get("so_ngay_con_lai")
                p.setPen(QColor(G.DO if (con is not None and con < 0) else G.VANG))
                p.drawText(r.translated(0, 36), Qt.AlignHCenter | Qt.AlignTop, f"hạn {ngay(m['han_nop'])}")
                if con is not None:
                    p.drawText(r.translated(0, 53), Qt.AlignHCenter | Qt.AlignTop,
                               f"quá {-con} ngày" if con < 0 else f"còn {con} ngày")

    def mouseMoveEvent(self, e):
        for r, m in self.diem:
            if r.contains(e.position()):
                ct = [m["ten_buoc"], f"Trạng thái: {m.get('trang_thai') or ''}"]
                if la_ngay(m.get("ngay_thuc_te")):
                    ct.append(f"Ngày thực tế: {ngay(m['ngay_thuc_te'])}")
                if la_ngay(m.get("ngay_du_kien")):
                    ct.append(f"Ngày dự kiến: {ngay(m['ngay_du_kien'])}")
                if m.get("so_giay") and not str(m["so_giay"]).startswith("["):
                    ct.append(f"Số giấy: {m['so_giay']}")
                if m.get("ghi_chu"):
                    ct.append(m["ghi_chu"])
                QToolTip.showText(e.globalPosition().toPoint(), "\n".join(ct), self)
                return
        QToolTip.hideText()


def the(tieu_de=None, phu=None):
    f = QFrame()
    f.setObjectName("the")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 14, 18, 14)
    lay.setSpacing(8)
    if tieu_de:
        h = QHBoxLayout()
        h.addWidget(nhan(tieu_de, "tieu_de_nho", gap=False))
        h.addStretch()
        if phu:
            h.addWidget(nhan(phu, "phu", gap=False))
        lay.addLayout(h)
    return f, lay


def bang_vua(cot, dong):
    v, m = bang(cot)
    m.dat(dong)
    vua_cot(v)
    v.setFixedHeight(38 + 34 * max(1, len(dong)))
    v.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    v.setStyleSheet("QTableView{border:none}")
    return v


def o_so(tieu_de, gia_tri, phu=None, mau=G.CHU):
    f = QFrame()
    f.setObjectName("o_so")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(16, 12, 16, 12)
    lay.setSpacing(2)
    a = nhan(tieu_de, "phu", gap=False)
    a.setStyleSheet("font-size:9.5pt")
    b = QLabel(gia_tri)
    b.setStyleSheet(f"font-size:15pt; font-weight:600; color:{mau}")
    lay.addWidget(a)
    lay.addWidget(b)
    if phu:
        lay.addWidget(nhan(phu, "mo"))
    return f


class TrangTienDo(QWidget):
    def __init__(self, hoi_ve_khach):
        super().__init__()
        self.hoi_ve_khach = hoi_ve_khach
        self.ds = []
        self.cb = None
        self.loc_kieu = None
        self.ma_chon = None
        goc = QVBoxLayout(self)
        goc.setContentsMargins(32, 24, 32, 16)
        goc.setSpacing(12)

        dau = QHBoxLayout()
        cot = QVBoxLayout()
        cot.setSpacing(2)
        cot.addWidget(nhan("Tiến độ khách", "tieu_de"))
        self.phu = nhan("", "phu", gap=False)
        cot.addWidget(self.phu)
        dau.addLayout(cot)
        dau.addStretch()
        dau.addWidget(nhan("Cảnh báo trong", "phu", gap=False))
        self.nhom_ngay = QButtonGroup(self)
        self.hang_ngay = dau
        goc.addLayout(dau)

        hang = QHBoxLayout()
        hang.setSpacing(12)
        self.o_loc = {"qua": OLoc("qua", G.DO, G.DO_NEN), "sap": OLoc("sap", G.VANG, G.VANG_NEN),
                      "moc": OLoc("moc", G.NHAN, G.NHAN_NHAT)}
        for o in self.o_loc.values():
            o.bam.connect(self._bam_loc)
            hang.addWidget(o, 1)
        goc.addLayout(hang)

        than = QHBoxLayout()
        than.setSpacing(16)
        goc.addLayout(than, 1)
        trai, tl = QFrame(), None
        trai.setObjectName("the")
        trai.setFixedWidth(350)
        tl = QVBoxLayout(trai)
        tl.setContentsMargins(12, 12, 12, 8)
        tl.setSpacing(8)
        self.tim = QLineEdit()
        self.tim.setPlaceholderText("Tìm tên, mã khách hoặc mã căn")
        self.tim.addAction(G.icon("tim", G.CHU_MO, 16), QLineEdit.LeadingPosition)
        self.tim.setClearButtonEnabled(True)
        self.tim.textChanged.connect(self.loc)
        tl.addWidget(self.tim)
        chips = QHBoxLayout()
        chips.setSpacing(4)
        self.nhom_tt = QButtonGroup(self)
        for i, t in enumerate(["Tất cả", "Đang làm", "Bị vướng", "Đã hoàn tất"]):
            b = QPushButton(t)
            b.setObjectName("vien_tron")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(i == 0)
            self.nhom_tt.addButton(b, i)
            chips.addWidget(b)
        chips.addStretch()
        self.nhom_tt.idClicked.connect(lambda _: self.loc())
        tl.addLayout(chips)
        self.dem = nhan("", "mo")
        tl.addWidget(self.dem)
        self.lst = QListWidget()
        self.lst.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.lst.currentItemChanged.connect(self._chon)
        tl.addWidget(self.lst, 1)
        than.addWidget(trai)
        self.ct = QWidget()
        self.ct_lay = QVBoxLayout(self.ct)
        self.ct_lay.setContentsMargins(0, 0, 8, 8)
        self.ct_lay.setSizeConstraint(QVBoxLayout.SetMinimumSize)
        self.ct_lay.setSpacing(12)
        s = QScrollArea()
        s.setWidgetResizable(True)
        s.setFrameShape(QFrame.NoFrame)
        s.setWidget(self.ct)
        than.addWidget(s, 1)

    def lam_moi(self):
        from app import du_lieu as D
        from rag.cai_dat import lay as cai_dat
        self.ds = D.tong_quan()
        self.phu.setText(f"{len(self.ds)} khách · theo ngày chốt dữ liệu {D.ngay_chot():%d/%m/%Y}")
        md = int(cai_dat()["so_ngay_canh_bao"])
        if not self.nhom_ngay.buttons():
            for n in sorted({7, 30, 60, md}):
                b = QPushButton(f"{n} ngày")
                b.setObjectName("vien_tron")
                b.setCheckable(True)
                b.setCursor(Qt.PointingHandCursor)
                b.setProperty("n", n)
                self.nhom_ngay.addButton(b)
                self.hang_ngay.addWidget(b)
                b.setChecked(n == md)
            self.nhom_ngay.buttonClicked.connect(lambda _: (self.ve_canh_bao(), self.loc()))
        self.ve_canh_bao()
        self.loc()

    def so_ngay(self):
        b = self.nhom_ngay.checkedButton()
        return b.property("n") if b else 30

    def ve_canh_bao(self):
        from app import du_lieu as D
        n = self.so_ngay()
        self.cb = D.canh_bao(n)
        han = self.cb["han_nop_ho_so_sang_ten"]
        qua = [h for h in han if h["qua_han"]]
        self.o_loc["qua"].dat(len(qua), "khách quá hạn nộp hồ sơ sang tên")
        self.o_loc["sap"].dat(len(han) - len(qua), f"khách sắp đến hạn nộp hồ sơ ({n} ngày)")
        self.o_loc["moc"].dat(len(self.cb["moc_sap_toi"]), f"mốc tiến độ trong {n} ngày tới")

    def _bam_loc(self, k):
        self.loc_kieu = None if self.loc_kieu == k else k
        for kk, o in self.o_loc.items():
            o.dat_chon(kk == self.loc_kieu)
        self.loc()

    def _them_theo_loc(self):
        if not self.loc_kieu or not self.cb:
            return None
        if self.loc_kieu == "moc":
            them = {}
            for m in self.cb["moc_sap_toi"]:
                them.setdefault(m["ma_kh"], (f"{MOC_NGAN.get(m.get('buoc'), m['ten_buoc'])[:40]} · "
                                             f"{ngay(m['ngay'])} ({m['loai_ngay']})", G.NHAN))
            return them
        qua = self.loc_kieu == "qua"
        return {h["ma_kh"]: (f"Hạn nộp hồ sơ {ngay(h['han_nop'])} · " + (f"quá {-h['so_ngay_con_lai']} ngày" if qua
                                                                          else f"còn {h['so_ngay_con_lai']} ngày"),
                             G.DO if qua else G.VANG)
                for h in self.cb["han_nop_ho_so_sang_ten"] if h["qua_han"] == qua}

    def loc(self):
        tu = self.tim.text().strip()
        ds = self.ds
        if tu:
            from db import truy_van as q
            ma = {r["ma_kh"] for r in q.tim_khach(tu)}
            ds = [r for r in ds if r["ma_kh"] in ma]
        tt = {1: "Đang làm", 2: "Bị vướng", 3: "Đã hoàn tất"}.get(self.nhom_tt.checkedId())
        if tt:
            ds = [r for r in ds if r["trang_thai"] == tt]
        them = self._them_theo_loc()
        if them is not None:
            ds = [r for r in ds if r["ma_kh"] in them]
        self.lst.blockSignals(True)
        self.lst.clear()
        chon = None
        for r in ds:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, r["ma_kh"])
            w = DongKhach(r, (them or {}).get(r["ma_kh"]))
            it.setSizeHint(QSize(300, w.sizeHint().height()))
            self.lst.addItem(it)
            self.lst.setItemWidget(it, w)
            if r["ma_kh"] == self.ma_chon:
                chon = it
        self.lst.blockSignals(False)
        self.dem.setText(f"{len(ds)}/{len(self.ds)} khách" + (" · đang lọc theo ô cảnh báo" if them is not None else ""))
        if chon is None and self.lst.count():
            chon = self.lst.item(0)
        if chon is not None:
            self.lst.setCurrentItem(chon)
            if chon.data(Qt.UserRole) != self.ma_chon or not self.ct_lay.count():
                self.ve_chi_tiet(chon.data(Qt.UserRole))
        else:
            xoa_het(self.ct_lay)
            self.ct_lay.addWidget(nhan("Không có khách nào khớp bộ lọc.", "phu"))
            self.ct_lay.addStretch()

    def _chon(self, it, _cu=None):
        if it is not None:
            self.ve_chi_tiet(it.data(Qt.UserRole))

    def ve_chi_tiet(self, ma):
        from app import du_lieu as D
        self.ma_chon = ma
        xoa_het(self.ct_lay)
        ct = D.chi_tiet(ma)
        td = ct["tien_do"]
        r = next((x for x in self.ds if x["ma_kh"] == ma), {})
        tt = td["tinh_trang_tai_ngay_chot"]

        dau = QHBoxLayout()
        cot = QVBoxLayout()
        cot.setSpacing(2)
        h = QHBoxLayout()
        ten = QLabel(td["ho_ten"])
        ten.setStyleSheet("font-size:17pt; font-weight:600")
        h.addWidget(ten)
        if r:
            h.addWidget(G.nhan_mau(r["trang_thai"], TT_MAU.get(r["trang_thai"], "xam")))
        h.addStretch()
        cot.addLayout(h)
        cot.addWidget(nhan(f"{ma} · căn {td['ma_can']}" + (f" · {r['loai_hinh']}" if r.get("loai_hinh") else "")
                           + (f" · {r['so_hdmb']}" if r.get("so_hdmb") else ""), "phu"))
        dau.addLayout(cot, 1)
        hoi = QPushButton("  Hỏi về khách này")
        hoi.setObjectName("chinh")
        hoi.setIcon(G.icon("chat", "#FFFFFF", 16))
        hoi.setCursor(Qt.PointingHandCursor)
        hoi.clicked.connect(lambda: self.hoi_ve_khach(ma))
        dau.addWidget(hoi, 0, Qt.AlignTop)
        self.ct_lay.addLayout(dau)

        if tt.get("ly_do_vuong"):
            f = QFrame()
            f.setObjectName("loi")
            fl = QVBoxLayout(f)
            fl.setContentsMargins(16, 12, 16, 12)
            fl.addWidget(nhan(f"<b style='color:{G.DO}'>Đang vướng:</b> {tt['ly_do_vuong']}<br>"
                              f"<b>Cần làm:</b> {tt.get('viec_can_lam') or '[chưa có dữ liệu]'}"))
            self.ct_lay.addWidget(f)

        f, fl = the("Tiến độ", f"{tt['trang_thai_ho_so']}")
        fl.addSpacing(4)
        fl.addWidget(DongMoc(td["moc"], bool(tt.get("ly_do_vuong"))))
        tiep = td.get("buoc_tiep_theo")
        fl.addWidget(nhan(f"<b>Bước tiếp theo:</b> {tiep}" if tiep else f"<b>Hiện tại:</b> {tt.get('buoc_dang_dung') or ''}"))
        self.ct_lay.addWidget(f)

        t_ = ct["thanh_toan"]
        v = ct["khoan_vay"]
        hang = QHBoxLayout()
        hang.setSpacing(12)
        pt = r.get("pt_tien")
        hang.addWidget(o_so("Đã nộp", f"{D.tien(t_['tong_da_nop'])} đ",
                            f"{pt:g}% giá trị HĐMB" if pt is not None else None, G.XANH), 1)
        hang.addWidget(o_so("Còn phải nộp", f"{D.tien(t_['con_phai_nop'])} đ",
                            f"Đã nộp đến đợt {r.get('da_nop_den_dot') or 0}", G.CHU if t_["con_phai_nop"] else G.XANH), 1)
        if v["co_vay"]:
            kv = v["khoan_vay"]
            hang.addWidget(o_so("Vay ngân hàng", kv["ngan_hang"],
                                f"{D.tien(kv['so_tien_vay'])} đ · {kv['ty_le_vay'] * 100:g}%"), 1)
        else:
            hang.addWidget(o_so("Vay ngân hàng", "Không vay"), 1)
        self.ct_lay.addLayout(hang)

        f, fl = the("Thanh toán", f"HĐMB {D.tien(t_.get('gia_tri_hdmb'))} đ")
        fl.addWidget(bang_vua([("dot", "Đợt"), ("tl", "Tỷ lệ"), ("tien", "Số tiền (đ)"), ("nop", "Trạng thái")],
                              [{"dot": d["ten_dot"], "tl": f"{d['ty_le'] * 100:g}%" if d["ty_le"] else "",
                                "tien": D.tien(d["so_tien"]), "nop": "Đã nộp" if d["da_nop"] else "Chưa nộp"}
                               for d in t_["dot"]]))
        self.ct_lay.addWidget(f)

        f, fl = the("Hợp đồng")
        fl.addWidget(bang_vua([("loai", "Loại"), ("so", "Số hiệu"), ("ngay", "Ngày ký"), ("gt", "Giá trị (đ)")],
                              [{"loai": {"giu_cho": "Giữ chỗ", "dat_coc": "Đặt cọc", "hdmb": "HĐMB"}[h["loai"]],
                                "so": h["so_hieu"], "ngay": D.ngay_vn(h["ngay_ky"]), "gt": D.tien(h["gia_tri"])}
                               for h in ct["hop_dong"]["hop_dong"]]))
        self.ct_lay.addWidget(f)

        f, fl = the()
        fl.addWidget(GapMo(f"Chi tiết các mốc ({len(td['moc'])})", bang_vua(
            [("moc", "Mốc"), ("tt", "Trạng thái"), ("tte", "Ngày thực tế"), ("dk", "Ngày dự kiến"), ("han", "Hạn nộp"),
             ("sg", "Số giấy")],
            [{"moc": m["ten_buoc"], "tt": m["trang_thai"], "tte": D.ngay_vn(m["ngay_thuc_te"]),
              "dk": D.ngay_vn(m["ngay_du_kien"]), "han": D.ngay_vn(m.get("han_nop")), "sg": m["so_giay"]}
             for m in td["moc"]])))
        gv = bang_vua([("gd", "Giai đoạn"), ("dot", "Đợt"), ("giay", "Giấy"), ("ngay", "Ngày"), ("dd", "Đường dẫn")],
                      [{"gd": g["giai_doan"], "dot": g["dot"] or "", "giay": g["loai_giay"],
                        "ngay": D.ngay_vn(g["ngay_giay"]), "dd": g["duong_dan"]} for g in ct["giay"]])
        gv.setFixedHeight(min(gv.height(), 420))
        gv.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        fl.addWidget(GapMo(f"Giấy tờ đã có ({len(ct['giay'])})", gv))
        self.ct_lay.addWidget(f)
        self.ct_lay.addStretch()
