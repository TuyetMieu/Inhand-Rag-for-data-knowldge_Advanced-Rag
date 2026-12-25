import datetime as dt
import json
import re

from dien_ho_so import cau_hinh
from dien_ho_so.cau_hinh import GOC
from dien_ho_so.doc_tin_nhan import kd
from dien_ho_so.truong_giay import T

from db import truy_van as q
from tools.sinh_ho_so import doc_so, tien

LAP_THEO = {"giu_cho": "giu_cho", "phieu_thong_tin": "giu_cho", "kiem_tra_trung": "giu_cho", "dat_coc": "dat_coc", "phieu_thu": "dat_coc",
            "da_nhan_coc": "dat_coc", "hdmb": "hdmb", "pl_san_pham": "hdmb", "pl_gia_ban": "hdmb", "pl_tien_do": "hdmb"}
TIEN_THEO = {"giu_cho": "gc.tien", "dat_coc": "dc.tien", "phieu_thu": "dc.tien", "da_nhan_coc": "dc.tien", "giao_nhan_tien": "tra.tien", "hdmb": "hd.gia", "thong_bao_thanh_toan": "tb.tien", "phieu_vay": "vay.tien",
             "giao_nhan_hd": "hd.gia", "pl_dieu_chinh": "hd.gia", "huy_coc": "dc.tien", "thue_nha": "thue.gia", "gia_han": "gh.tien", "nhac_no": "gh.tien", "moi_gioi": "mg.phi"}
TU_TIN = {"ho_ten": "mua.ho_ten", "gioi_tinh": "mua.gioi_tinh", "ngay_sinh": "mua.ngay_sinh", "cccd": "mua.cccd", "ngay_cap": "mua.ngay_cap", "noi_cap": "mua.noi_cap",
          "dia_chi": "mua.dia_chi", "sdt": "mua.sdt", "email": "mua.email", "hon_nhan": "mua.hon_nhan", "vo_chong": "vc.ho_ten", "cccd_vo_chong": "vc.cccd",
          "nguoi_uy_quyen": "uq.ho_ten", "ngay_ky": "lap", "ma_can": "sp.ma_can"}
TIEN = re.compile(r"^(gc|dc)\.tien$|^hd\.(gia|gia_sau|gia_cuoi|uu_dai_tien|phap_khac)$|^sp\.(gia_\w+|vat|kpbt|don_gia|thue_phi)$|^tt\d\.(tien|da|con)$|^tt\.(da_nop|con_lai|tong|phat_sinh|khac)$"
                  r"|^tb\.(tien|khau_tru|uu_dai|con|no_sau)$|^vay\.(tien|tu_co)$|^tra\.tien$|^ud\d\.tien$|^kv\.(thu_nhap|tong_tn|chi_phi|no_cu|tra_no)$|^mg\.phi$|^huy\.tra$|^thue\.(gia|coc)$|^gh\.tien$")
TIN, TAY, HOM_NAY = "Tin nhắn", "Người dùng nhập", "Hôm nay (bạn không nêu ngày)"


def la_ngay(k):
    return f"{k}.d" in T or k in ("mua.ngay_cap",)


def ngay_vn(x):
    if isinstance(x, dt.date):
        return x
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(x))
    if m:
        x = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    try:
        return dt.date.fromisoformat(str(x))
    except ValueError:
        raise ValueError(f"{x!r} không phải ngày hợp lệ, ghi theo dạng dd/mm/yyyy") from None


class Gom:
    def __init__(self, giay, ma_kh=None, doc=None, dat=None, tin="", ho_so=True, hom_nay=None, mua_lai=None):
        self.hom_nay = hom_nay or cau_hinh.hom_nay()
        self.giay, self.v, self.nguon, self.ly_do, self.hoi, self.luu_y = giay, {}, {}, {}, [], []
        self.che, self.csdl = {}, {}
        self.ml = mua_lai
        for k, v in ({} if mua_lai else json.loads((GOC / "chu_dau_tu.json").read_text(encoding="utf-8"))).items():
            if v and not k.startswith("_"):
                self.dat(k, v, "Khai báo chủ đầu tư")
        if ma_kh:
            self._csdl(ma_kh)
        self.csdl = dict(self.v)
        if mua_lai:
            self._mua_lai()
        if doc:
            self._tin(doc, tin)
        dat = dict(dat or {})
        for k, v in dat.items():
            if k not in T or re.search(r"\.(d|m|y|yy)$", k):
                raise ValueError(f"Không có trường {k!r}")
            self.dat(k, self._dang(k, v), TAY)
        self.hoi = [h for h in self.hoi if h["khoa"] not in dat]
        for h in self.hoi:
            self.v.pop(h["khoa"], None)
        if "lap" not in self.v and not any(h["khoa"] == "lap" for h in self.hoi):
            self.dat("lap", self.hom_nay, HOM_NAY)
            cu = self.v.get({"giu_cho": "gc.tu", "dat_coc": "dc.ngay", "hdmb": "hd.ngay"}.get(LAP_THEO.get(self.giay)))
            if self.giay == "ban_giao" and ma_kh:
                cu = self.bg["ngay_thuc_te"]
            if cu and cu != self.hom_nay and not mua_lai:
                self.luu_y.append(f"{'Ngày bàn giao' if self.giay == 'ban_giao' else 'Ngày ký'} trong CSDL là {cu:%d/%m/%Y}, giấy đang ghi hôm nay {self.hom_nay:%d/%m/%Y}. "
                                  f"Muốn theo CSDL thì nhắn: sửa ngày lập giấy thành {cu:%d/%m/%Y}.")
        self._tai_lieu(ma_kh, dat)
        if ma_kh and ho_so:
            self._ho_so(ma_kh)
        self._tinh()

    @staticmethod
    def _dang(k, v):
        if la_ngay(k):
            return ngay_vn(v)
        if TIEN.match(k):
            so = re.sub(r"[.\s]|đồng|vnđ|đ$", "", str(v).lower())
            if not so.isdigit():
                raise ValueError(f"{k}: số tiền phải ghi bằng chữ số, đang là {v!r}")
            return int(so)
        return v

    def dat(self, k, v, nguon):
        if v is not None and v != "" and v != q.NA:
            self.v[k], self.nguon[k] = v, nguon

    def thieu(self, k, ly):
        self.ly_do[k] = ly

    def _csdl(self, ma_kh):
        c = "CSDL"
        from dien_ho_so import khach_moi
        if self.ml or khach_moi.la_moi(ma_kh):
            return self._csdl_moi(q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", ma_kh)[0])
        h, tt, vay, td = q.get_hop_dong(ma_kh), q.get_thanh_toan(ma_kh), q.get_khoan_vay(ma_kh), q.get_tien_do(ma_kh)
        k = q._q("SELECT * FROM khach_hang WHERE ma_kh = %s", h["ma_kh"])[0]
        can, hd = h["can_ho"], {x["loai"]: x for x in h["hop_dong"]}
        for a, b in [("mua.ma_kh", k["ma_kh"]), ("mua.ho_ten", k["ho_ten"]), ("mua.gioi_tinh", k["gioi_tinh"]), ("mua.noi_cap", k["noi_cap_cccd"]),
                     ("mua.hon_nhan", k["tinh_trang_hon_nhan"]), ("vc.ho_ten", k["ho_ten_vo_chong"]), ("uq.ho_ten", k["nguoi_duoc_uy_quyen"])]:
            self.dat(a, b, c)
        self.che = {"mua.cccd": k["cccd_che"], "mua.sdt": k["sdt_che"], "vc.cccd": k["cccd_vo_chong_che"]}
        for a, m in self.che.items():
            if m:
                self.thieu(a, f"CSDL chỉ có bản che {m}")
        for a, lo in [("gc", "giu_cho"), ("dc", "dat_coc"), ("hd", "hdmb")]:
            if lo in hd:
                x = hd[lo]
                so, ky = {"gc": ("hd.so_gc", "gc.tu"), "dc": ("hd.so_dc", "dc.ngay"), "hd": ("hd.so", "hd.ngay")}[a]
                n = x["ngay_ky"] and ngay_vn(x["ngay_ky"])
                chua = bool(n and n > self.hom_nay)
                if chua:
                    for b in (so, ky):
                        self.thieu(b, f"tính tới hôm nay {self.hom_nay:%d/%m/%Y} giấy này chưa ký")
                else:
                    self.dat(so, x["so_hieu"], c)
                    self.dat(ky, n, c)
                if chua and a == "dc" and TIEN_THEO.get(self.giay) != "dc.tien":
                    self.thieu("dc.tien", f"tính tới hôm nay {self.hom_nay:%d/%m/%Y} khách chưa đặt cọc")
                else:
                    self.dat({"gc": "gc.tien", "dc": "dc.tien", "hd": "hd.gia"}[a], x["gia_tri"], c + " (dự kiến, chưa ký)" * chua)
        cc = can["loai_can"] == "Chung cư"
        if "sp.du_an" not in self.v:
            self.dat("sp.du_an", can["du_an"], c)
            self.luu_y.append(f"Tên dự án lấy theo CSDL là \"{can['du_an']}\"; CSDL đang có hai cách ghi (Gate/Gates), cần thống nhất tên đúng (khai trong dien_ho_so/chu_dau_tu.json).")
        for a, b in [("ma_can", can["ma_can"]), ("phan_khu", can["phan_khu"]), ("loai", f"{can['loai_can']} ({can['loai_hinh']})" if can["loai_hinh"] else can["loai_can"]),
                     ("vi_tri", ", ".join(x for x in (can["phan_khu"], can["truc_duong"]) if x)), ("dt_dat", can["dt_dat_m2"]), ("dt_san", can["dtxd_m2"]), ("tcbg", can["tcbg"]),
                     ("gia_goc", can["gia_truoc_vat"]), ("vat", can["vat"]), ("kpbt", can["kpbt"]), ("dt_gia", can["dtxd_m2"] if cc else can["dt_dat_m2"])]:
            self.dat("sp." + a, b, c)
        self.loai_can = can["loai_can"]
        if can["dt_dat_m2"] is None:
            self.thieu("sp.dt_dat", "căn hộ chung cư không có diện tích đất riêng" if cc else "CSDL không có")
        self.thieu("sp.vat_tl", "VAT tính trên phần giá đã trừ tiền đất nên không suy được tỷ lệ")
        for d in tt["dot"]:
            i = d["dot"]
            self.dat(f"tt{i}.tl", f"{d['ty_le'] * 100:g}".replace(".", ","), c)
            self.dat(f"tt{i}.tien", d["so_tien"], c)
            if not re.match(r"Đợt \d", d["ten_dot"]):
                self.dat(f"tt{i}.moc", d["ten_dot"], c)
        self.dots = tt["dot"]
        self.dat("tt.so_dot", len(tt["dot"]), c)
        if any("trừ ưu đãi 1" in (d["lich_ap_dung"] or "") for d in tt["dot"]):
            self.luu_y.append("Khách có ưu đãi trừ vào một số đợt: số tiền từng đợt trong CSDL là theo giá trị HĐMB, chưa trừ ưu đãi. Kiểm lại trước khi xuất.")
            self.uu_dai = True
        if vay["co_vay"]:
            self.dat("vay.nh", vay["khoan_vay"]["ngan_hang"], c)
            self.dat("vay.tien", vay["khoan_vay"]["so_tien_vay"], c)
        else:
            for a in ("vay.nh", "vay.tien", "vay.tu_co"):
                self.thieu(a, "khách không vay ngân hàng")
        bg = next((m for m in td["moc"] if m["buoc"] == "ban_giao"), {})
        self.bg = {a: ngay_vn(bg[a]) if bg.get(a) not in (None, q.NA) else None for a in ("ngay_du_kien", "ngay_thuc_te")}
        if self.bg["ngay_thuc_te"] and self.bg["ngay_thuc_te"] > self.hom_nay:
            self.bg["ngay_thuc_te"] = None
        self.chot = ngay_vn(td["ngay_chot_du_lieu"])

    def _csdl_moi(self, k):
        for a, b in [("mua.ma_kh", k["ma_kh"]), ("mua.ho_ten", k["ho_ten"]), ("mua.gioi_tinh", k["gioi_tinh"]), ("mua.noi_cap", k["noi_cap_cccd"]),
                     ("mua.hon_nhan", k["tinh_trang_hon_nhan"]), ("vc.ho_ten", k["ho_ten_vo_chong"]), ("uq.ho_ten", k["nguoi_duoc_uy_quyen"])]:
            self.dat(a, b, "CSDL")
        self.che = {"mua.cccd": k["cccd_che"], "mua.sdt": k["sdt_che"], "vc.cccd": k["cccd_vo_chong_che"]}
        for a, m in self.che.items():
            if m:
                self.thieu(a, f"CSDL chỉ có bản che {m}")
        self.loai_can = None
        self.bg = {"ngay_du_kien": None, "ngay_thuc_te": None}
        if not self.ml:
            self.luu_y.append("Khách mới chưa gắn với căn nào trong dữ liệu nên phần căn nhà, giá và lịch thanh toán để trống.")

    def _mua_lai(self):
        b, k = self.ml["can"], kd
        if not b:
            self.loai_can = None
            for a, (v, nguon) in (self.ml.get("giu") or {}).items():
                self.dat(a, self._dang(a, v), nguon)
            return
        n, loai = f"Tin rao {b.get('ma_bds') or ''}".strip(), k(b.get("loai") or "")
        cc, dat = bool(re.search(r"can ho|chung cu", loai)), bool(re.match(r"dat\b|lo dat|manh dat", loai))
        self.loai_can = None
        self.dat("sp.dia_chi", b.get("dia_chi"), n)
        self.dat("sp.loai", b.get("loai"), n)
        dt_ = b.get("dien_tich_m2")
        self.dat("sp.dt_gia", dt_, n)
        self.dat("sp.dt_san" if cc else "sp.dt_dat", dt_, n)
        if cc:
            self.thieu("sp.dt_dat", "căn hộ chung cư không có diện tích đất riêng")
        if b.get("gia_vnd") and b.get("gia_tu_vnd", b["gia_vnd"]) == b.get("gia_den_vnd", b["gia_vnd"]):
            self.dat("hd.gia", int(b["gia_vnd"]), f"{n} (giá rao, chưa phải giá chốt)")
        else:
            self.thieu("hd.gia", "tin rao không ghi một giá cụ thể")
        for a in ("ban.dai_dien", "ban.dd_cccd", "gcn.so"):
            self.thieu(a, "tin rao không có")
        for a, (v, nguon) in (self.ml.get("giu") or {}).items():
            self.dat(a, self._dang(a, v), nguon)
        if not dat:
            self.dat("sp.goi", "căn hộ" if cc else "nhà, đất", "Tính")
            self.dat("sp.goi_quyen", "căn hộ" if cc else "quyền sử dụng đất và quyền sở hữu nhà ở", "Tính")
        self.dat("ban.goi", "Ông/Bà", "Tính")
        self.luu_y.append(f"Địa chỉ, diện tích, giá lấy từ {n[0].lower() + n[1:]}; hãy đối chiếu với sổ gốc và giá đã chốt trước khi ký.")
        if self.nguon.get("sp.dia_chi") == n and not re.match(r"(?:so (?:nha )?)?\d", k(b.get("dia_chi") or "")):
            self.luu_y.append(f"Tin rao chỉ ghi địa chỉ chung “{b.get('dia_chi')}”, chưa có số nhà. Nhắn “sửa địa chỉ nhà đất thành …” theo đúng sổ.")
        pl = k(b.get("phap_ly") or "")
        if self.giay in ("dat_coc", "hdmb") and re.search(r"hop dong mua ban|hdmb", pl) and not re.search(r"\bso (?:do|hong)\b|chung nhan", pl):
            self.luu_y.append("Tin ghi căn này mới có hợp đồng mua bán với chủ đầu tư, chưa nêu có sổ. Nếu đúng chưa có sổ thì phải làm văn bản chuyển nhượng hợp đồng, không dùng hợp đồng mua bán này.")
        if self.giay == "hdmb":
            self.luu_y.append("Đây là bản nháp để hai bên thống nhất nội dung. Hợp đồng chuyển nhượng nhà đất phải công chứng hoặc chứng thực mới có hiệu lực.")

    def _tin(self, doc, tin):
        for x in doc["can_xac_nhan"]:
            k = TIEN_THEO.get(self.giay) if x["khoa"] == "so_tien" else TU_TIN.get(x["khoa"])
            self.hoi.append({"khoa": k or x["khoa"], "gia_tri": x["gia_tri"], "ly_do": x["ly_do"]})
        for a, v in doc["truong"].items():
            k = TIEN_THEO.get(self.giay) if a == "so_tien" else TU_TIN.get(a)
            if a in ("ma_kh", "giay") or self.ml and a == "ma_can":
                continue
            if not k:
                self.luu_y.append(f"Số tiền {tien(int(v))} trong tin nhắn chưa biết ghi vào đâu của giấy này.")
                continue
            v = int(v) if a == "so_tien" else ngay_vn(v) if la_ngay(k) else v
            cu, che = self.csdl.get(k), self.che.get(k)
            lech = None
            if che and re.sub(r"\D", "", che.split("*")[0]) + re.sub(r"\D", "", che.split("*")[-1]) != v[:len(che.split("*")[0])] + v[-len(che.split("*")[-1]):]:
                lech = f"không khớp bản che trong CSDL {che}"
            elif cu is not None and kd(cu) != kd(v) and k != "mua.noi_cap":
                lech = f"CSDL đang ghi {tien(cu) if isinstance(cu, int) else cu}"
            if lech:
                self.hoi.append({"khoa": k, "gia_tri": tien(v) if isinstance(v, int) else f"{v:%d/%m/%Y}" if isinstance(v, dt.date) else v, "ly_do": lech})
                continue
            self.dat(k, v, TIN + (f" ({doc['suy_ra'][a]})" if a in doc["suy_ra"] else ""))
        m = re.search(r"\bdot (?:so )?(\d)\b", kd(tin))
        if m and self.giay in ("thong_bao_thanh_toan", "xac_nhan_tien"):
            self.dat("tb.dot", m[1], TIN)

    def _tai_lieu(self, ma_kh, dat):
        from dien_ho_so.nhap_tai_lieu.api import cho_dien
        hoi = {h["khoa"] for h in self.hoi} | set(dat)
        for k, ds in cho_dien(ma_kh, self.v.get("mua.ho_ten"), self.hom_nay).items():
            if k not in T or k in hoi or self.ml and not k.startswith(("mua.", "vc.")):
                continue
            chuan = lambda x: re.sub(r"\W+", " ", str(x).lower()).strip()
            v, nguon = ds[0]["gia_tri"], ds[0]["nguon"]
            v = ngay_vn(v) if la_ngay(k) else v
            hien = f"{v:%d/%m/%Y}" if isinstance(v, dt.date) else tien(v) if isinstance(v, int) else v
            khac = next((x for x in ds if chuan(x["gia_tri"]) != chuan(ds[0]["gia_tri"])), None)
            che, ly = self.che.get(k), None
            if che and not (v.startswith(che.split("*")[0]) and v.endswith(che.split("*")[-1])):
                ly = f"không khớp bản che trong CSDL {che}"
            elif k in self.v:
                if chuan(self.chu(k)) != chuan(hien) and k != "mua.noi_cap":
                    ly = f"{'tin nhắn' if self.nguon[k].startswith(TIN) else 'CSDL'} đang ghi {self.chu(k)}"
            elif khac:
                ly = f"tài liệu khác ghi {khac['gia_tri']} ({khac['nguon'].removeprefix('Tài liệu bạn đưa vào: ')})"
            if ly:
                self.hoi.append({"khoa": k, "gia_tri": hien, "ly_do": ly, "nguon": nguon})
                self.v.pop(k, None)
            elif k not in self.v:
                self.dat(k, v, nguon)

    def _ho_so(self, ma_kh):
        from dien_ho_so.tra_ho_so import tra
        hoi, lap = {h["khoa"] for h in self.hoi}, self.v.get("lap")
        for k, x in tra(ma_kh, self.csdl["mua.ho_ten"], self.csdl.get("vc.ho_ten"), self.che, lap if lap and lap < self.hom_nay else None).items():
            v = x["gia_tri"]
            if k not in T or k in hoi or self.ml and not k.startswith(("mua.", "vc.")):
                continue
            if v is None:
                if k not in self.v:
                    self.thieu(k, x["ly_do"])
                continue
            if la_ngay(k):
                v = ngay_vn(v)
                if v > self.hom_nay:
                    if k not in self.v:
                        self.thieu(k, "hồ sơ ghi ngày sau hôm nay")
                    continue
            if k not in self.v:
                self.dat(k, v, f"Hồ sơ: {x['ten'][0]}" + (f" và {len(x['ten']) - 1} giấy khác" if len(x["ten"]) > 1 else ""))
            elif self.nguon[k].startswith(TIN) and re.sub(r"\W+", " ", kd(self.chu(k))) != re.sub(r"\W+", " ", kd(f"{v:%d/%m/%Y}" if isinstance(v, dt.date) else v)):
                cu = f"{v:%d/%m/%Y}" if isinstance(v, dt.date) else v
                if k in ("mua.ngay_sinh", "mua.ngay_cap", "vc.cccd"):
                    self.hoi.append({"khoa": k, "gia_tri": self.chu(k), "ly_do": f"hồ sơ đang ghi {cu} ({len(x['ten'])} giấy)"})
                    del self.v[k]
                else:
                    self.luu_y.append(f"{T[k][0]}: tin nhắn khác hồ sơ (hồ sơ ghi {cu}, {len(x['ten'])} giấy). Đang dùng theo tin nhắn.")

    def _cac_can(self):
        v = self.v
        if self.ml:
            ds = [{"du_an": b.get("dia_chi"), "ma": b.get("ma_bds"), "loai": b.get("loai"), "dt": b.get("dien_tich_m2"), "gia": b.get("gia_vnd") or b.get("gia_tu_vnd"), "uoc": not b.get("gia_vnd")} for b in self.ml.get("ds") or [self.ml["can"]] if b]
            ng = "Tin rao"
        else:
            ds, ng = [{"du_an": v.get("sp.du_an"), "ma": v.get("sp.ma_can"), "loai": v.get("sp.loai"), "dt": v.get("sp.dt_san"), "gia": v.get("sp.gia_goc"), "uoc": False}] if "sp.ma_can" in v else [], "CSDL"
        for i, x in enumerate(ds[:4], 1):
            for a in ("du_an", "ma", "loai"):
                self.dat(f"xem{i}.{a}", x[a], ng)
            if x["dt"]:
                self.dat(f"xem{i}.dt", f"{float(x['dt']):g}".replace(".", ","), ng)
            if x["gia"]:
                self.dat(f"xem{i}.gia", ("từ " if x["uoc"] else "") + f"{int(x['gia']):,}".replace(",", "."), ng)

    def _tinh(self):
        v, c = self.v, "Tính"
        for k in ("mua", "vc", "dsh", "uq"):
            if f"{k}.ngay_sinh" in v:
                self.dat(f"{k}.nam_sinh", str(v[f"{k}.ngay_sinh"])[-4:], c)
            if f"{k}.sdt" in v or f"{k}.email" in v:
                self.dat(f"{k}.lien_he", " / ".join(v[x] for x in (f"{k}.sdt", f"{k}.email") if x in v), c)
        for k in ("mua", "vc"):
            if f"{k}.ngay_cap" in v and f"{k}.noi_cap" in v:
                n = v[f"{k}.ngay_cap"]
                self.dat(f"{k}.cap", f"{f'{n:%d/%m/%Y}' if isinstance(n, dt.date) else n} / {v[f'{k}.noi_cap']}", c)
            if m := re.match(r"(\d{1,2})/(\d{1,2})/\d{4}$", str(v.get(f"{k}.ngay_sinh", ""))):
                self.dat(f"{k}.sinh_ngay", m[1].zfill(2), c)
                self.dat(f"{k}.sinh_thang", m[2].zfill(2), c)
        if self.giay in ("phieu_tu_van", "dan_khach"):
            self._cac_can()
        if "ban.sdt" in v or "ban.email" in v:
            self.dat("ban.lien_he", " / ".join(v[x] for x in ("ban.sdt", "ban.email") if x in v), c)
        for a, b in [("gc.tien_chu", "gc.tien"), ("dc.tien_chu", "dc.tien"), ("tra.tien_chu", "tra.tien"), ("vay.tien_chu", "vay.tien"), ("huy.tra_chu", "huy.tra"), ("thue.gia_chu", "thue.gia"), ("gh.tien_chu", "gh.tien"), ("hd.gia_chu", "hd.gia"), ("hd.gia_cuoi_chu", "hd.gia_cuoi")]:
            if b in v:
                self.dat(a, doc_so(v[b]), c)
        if "sp.gia_goc" in v and v.get("sp.dt_gia"):
            self.dat("sp.don_gia", round(v["sp.gia_goc"] / float(v["sp.dt_gia"])), "Tính (giá trước VAT / diện tích tính giá)")
        if "sp.vat" in v and "sp.kpbt" in v:
            self.dat("sp.thue_phi", v["sp.vat"] + v["sp.kpbt"], "Tính (VAT + phí bảo trì)")
            self.dat("sp.kpbt_tl", f"{round(v['sp.kpbt'] / v['sp.gia_goc'] * 100, 2):g}".replace(".", ","), c)
        if "vay.tien" in v and "hd.gia" in v:
            self.dat("vay.tu_co", v["hd.gia"] - v["vay.tien"], "Tính (giá trị HĐMB − tiền vay)")
            self.dat("vay.tl", f"{v['vay.tien'] / v['hd.gia'] * 100:.1f}".rstrip("0").rstrip(".").replace(".", ","), "Tính (tiền vay / giá mua)")
        if "tsr.tai_san" not in v and "sp.dia_chi" in v:
            self.dat("tsr.tai_san", f"{v.get('sp.goi') or 'nhà, đất'} tại {v['sp.dia_chi']}", c)
        if "sp.ma_can" in v:
            self.dat("dc.muc_dich", f"đảm bảo ký kết Hợp đồng mua bán căn {v['sp.ma_can']}", c)
            self.dat("dc.ly_do", f"Đặt cọc mua căn {v['sp.ma_can']}" + (f", dự án {v['sp.du_an']}" if "sp.du_an" in v else ""), c)
            self.dat("sp.mo_ta", ", ".join(x for x in (f"căn {v['sp.ma_can']}", v.get("sp.vi_tri"), f"dự án {v['sp.du_an']}" if "sp.du_an" in v else "") if x), c)
        if self.ml:
            noi = v.get("sp.dia_chi")
            if noi:
                self.dat("dc.muc_dich", f"đảm bảo ký kết hợp đồng mua bán {v.get('sp.goi', 'đất')} tại {noi}", c)
                self.dat("dc.ly_do", f"Đặt cọc mua {v.get('sp.goi', 'đất')} tại {noi}", c)
                if "bg.dia_diem" not in v:
                    self.dat("bg.dia_diem", noi, "Tính (địa chỉ nhà đất)")
            if "bd.noi_dung" not in v:
                self.dat("bd.noi_dung", "Nhận chuyển nhượng " + ("quyền sở hữu căn hộ chung cư" if v.get("sp.goi") == "căn hộ" else v.get("sp.goi_quyen", "quyền sử dụng đất")), "Tính (nhà mua lại)")
            self.dat("bd.kem", "Hợp đồng chuyển nhượng đã công chứng hoặc chứng thực", "Tính (nhà mua lại)")
            if self.giay in ("dat_coc", "phieu_thu") and "lap" in v:
                self.dat("dc.ngay", v["lap"], "Tính (ngày lập giấy đặt cọc)")
        elif self.giay == "dat_coc":
            cc = getattr(self, "loai_can", None) == "Chung cư"
            self.dat("sp.goi", "căn hộ" if cc else "nhà ở", c)
            self.dat("sp.goi_quyen", "căn hộ" if cc else "nhà ở và quyền sử dụng đất", c)
            self.dat("ban.goi", "Người đại diện " + (v.get("ban.ten") or "chủ đầu tư"), c)
            if v.get("hd.gia") and v.get("dc.tien", 0) > v["hd.gia"] * 0.05:
                self.luu_y.append(f"Tiền đặt cọc bằng {round(v['dc.tien'] / v['hd.gia'] * 100, 1):g}% giá bán".replace(".", ",") + ". Với nhà ở hình thành trong tương lai, chủ đầu tư chỉ được thu cọc tối đa 5% giá bán (Điều 23 Luật Kinh doanh bất động sản 2023).")
        if "dc.den" in v and "lap" in v and v["dc.den"] >= v["lap"]:
            self.dat("dc.thoi_han", f"{(v['dc.den'] - v['lap']).days} ngày, đến hết ngày {v['dc.den']:%d/%m/%Y}", c)
        else:
            self.thieu("dc.thoi_han", "chưa có ngày hết hạn đặt cọc")
        if hasattr(self, "bg") and self.ml:
            self.thieu("bg.ngay", "chưa có ngày bàn giao hai bên thỏa thuận")
        elif hasattr(self, "bg"):
            n = self.bg["ngay_du_kien"]
            if n is None and self.giay in ("ban_giao", "du_dk_ban_giao"):
                n = self.bg["ngay_thuc_te"]
            if n:
                self.dat("bg.ngay", n, "CSDL (dự kiến)" if self.bg["ngay_du_kien"] else "CSDL")
            else:
                self.thieu("bg.ngay", "CSDL không có ngày bàn giao dự kiến")
        if not hasattr(self, "dots"):
            return
        lap = v.get("lap")
        if lap is None or min(lap, self.hom_nay) < self.chot:
            ly = f"CSDL chỉ biết số đã nộp tại ngày chốt {self.chot:%d/%m/%Y}" + (f", chưa biết số đã nộp tới {min(lap, self.hom_nay):%d/%m/%Y}" if lap else "; chưa có ngày lập giấy")
            for a in ["tt.da_nop", "tt.con_lai", "tt.tl_da", "tb.no_sau"] + [f"tt{i}.{b}" for i in range(1, 7) for b in ("da", "con")]:
                self.thieu(a, ly)
        elif getattr(self, "uu_dai", False):
            for a in ["tt.da_nop", "tt.con_lai", "tt.tl_da", "tb.no_sau"] + [f"tt{i}.{b}" for i in range(1, 7) for b in ("da", "con")]:
                self.thieu(a, "khách có ưu đãi trừ vào đợt, CSDL chưa trừ")
        else:
            ng = f"CSDL (tại {self.chot:%d/%m/%Y})"
            da = sum(d["so_tien"] for d in self.dots if d["da_nop"])
            for a, b in [("tt.da_nop", da), ("tt.con_lai", self.csdl["hd.gia"] - da), ("tt.tl_da", f"{round(da / self.csdl['hd.gia'] * 100, 2):g}".replace(".", ","))]:
                if a not in v:
                    self.dat(a, b, ng)
            for d in self.dots:
                self.dat(f"tt{d['dot']}.da", d["so_tien"] if d["da_nop"] else 0, ng)
                self.dat(f"tt{d['dot']}.con", 0 if d["da_nop"] else d["so_tien"], ng)
        self.dat("tt.tong", sum(d["so_tien"] for d in self.dots), c)
        if str(v.get("tb.dot", "")).isdigit():
            i = int(v["tb.dot"])
            d = next((x for x in self.dots if x["dot"] == i), None)
            if not d:
                self.hoi.append({"khoa": "tb.dot", "gia_tri": i, "ly_do": f"lịch thanh toán chỉ có {len(self.dots)} đợt"})
                return
            for a, b in [("tb.tl", v[f"tt{i}.tl"]), ("tb.tien", d["so_tien"]), ("tb.moc", v.get(f"tt{i}.moc"))]:
                if a not in v:
                    self.dat(a, b, "CSDL")
            if self.nguon["tb.tien"] == TIN and v["tb.tien"] != d["so_tien"]:
                self.hoi.append({"khoa": "tb.tien", "gia_tri": tien(v["tb.tien"]), "ly_do": f"CSDL ghi đợt {i} là {tien(d['so_tien'])}"})
                del v["tb.tien"]
            self.dat("tt.phat_sinh", sum(x["so_tien"] for x in self.dots if x["dot"] <= i), c)
            if "tt.da_nop" in v and "tb.tien" in v and v["tt.da_nop"] == sum(x["so_tien"] for x in self.dots if x["dot"] < i):
                self.dat("tb.no_sau", v["tt.con_lai"] - v["tb.tien"], c)
            if "tb.tien" in v and "tb.khau_tru" in v and "tb.uu_dai" in v:
                self.dat("tb.con", v["tb.tien"] - v["tb.khau_tru"] - v["tb.uu_dai"], c)
        if "tb.tien" in v:
            self.dat("tb.tien_chu", doc_so(v["tb.tien"]), c)

    def chu(self, k):
        m = re.fullmatch(r"(.+)\.(d|m|y|yy)", k)
        if m and la_ngay(m[1]):
            n = self.v.get(m[1])
            return None if n is None else {"d": f"{n.day:02d}", "m": f"{n.month:02d}", "y": str(n.year), "yy": f"{n.year % 100:02d}"}[m[2]]
        x = self.v.get(k)
        if x is None:
            return None
        if isinstance(x, dt.date):
            return f"{x:%d/%m/%Y}"
        if TIEN.match(k):
            return tien(x)
        if isinstance(x, (int, float)) or type(x).__name__ == "Decimal":
            return f"{float(x):g}".replace(".", ",")
        return str(x)

    def goc(self, k):
        m = re.fullmatch(r"(.+)\.(d|m|y|yy)", k)
        return m[1] if m and la_ngay(m[1]) else k
