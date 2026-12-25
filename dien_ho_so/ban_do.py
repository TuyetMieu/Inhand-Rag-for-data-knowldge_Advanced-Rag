import hashlib
import html
import json
import os
import re
import unicodedata

from dien_ho_so.cau_hinh import DU_LIEU
from dien_ho_so.danh_muc import FORM, GAP, LP, W, docx
from dien_ho_so.truong_giay import NGUON, T

MG = "Giai đoạn 2-Kí Hợp Đồng mua bán/Hồ sơ bổ sung khi mua qua môi giới/"
G1, G2 = "Giai đoạn 1-Giữ chỗ và đặt cọc/", "Giai đoạn 2-Kí Hợp Đồng mua bán/giấy tờ chung/"


def nguoi(n, p, tt="ho_ten ngay_sinh cccd,ngay_cap,noi_cap dia_chi sdt"):
    return "\n".join(f"{n + i}: " + " ".join(f"{p}.{k}" for k in d.split(",")) for i, d in enumerate(tt.split()))


def bang(dau, buoc, so_dong, mau):
    return "\n".join(f"{dau + (i - 1) * buoc + c}: {o.format(i=i)}" for i in range(1, so_dong + 1) for c, o in enumerate(mau.split("|")) if o)


NGAY = lambda k: f"{k}.d {k}.m {k}.y"
DAU_PL = f"4: hd.so {NGAY('hd.ngay')}\n5: hd.ma_pl\n6: {NGAY('lap')}\n7: mua.ma_kh\n8: hd.so"

MAU = {
 "phieu_thong_tin": ("Phiếu thông tin khách hàng", G1 + "1. Hồ sơ khách hàng/1.phiếu thông tin khác hàng/01-Phiếu thông tin khách hàng.docx",
  ["Mẫu in sẵn tên dự án THE ARENA; khi điền, app thay bằng tên dự án của khách.", "Đoạn 16 lặp lại Sinh ngày của người đồng sở hữu."],
  f"2: {NGAY('lap')}\n6: sp.ma_can\n" + nguoi(8, "mua", "ho_ten,ngay_sinh cccd,ngay_cap,noi_cap dia_chi dia_chi_lh sdt email") + "\n"
  + nguoi(15, "dsh", "ho_ten,ngay_sinh ngay_sinh cccd,ngay_cap,noi_cap dia_chi dia_chi_lh sdt email") + "\n27: khac\n32: khac"),
 "giu_cho": ("Thỏa thuận giữ chỗ", G1 + "*/thoả thuận giữ chỗ.docx", ["Số văn bản có đuôi in sẵn /TTGC-; số trong CSDL đã đầy đủ (dạng GC-001/2025/HP), khi điền, app bỏ đuôi in sẵn."],
  f"5: hd.so_gc lap.y\n6: {NGAY('lap')} dia_diem\n9: ban.ten\n11: ban.mst\n13: ban.dia_chi\n15: ban.dai_dien\n17: ban.chuc_vu\n19: ban.can_cu\n21: ban.lien_he\n"
  "24: mua.ho_ten\n26: mua.cccd\n28: mua.cap\n30: mua.dia_chi\n32: mua.dia_chi_lh\n34: mua.lien_he\n37: sp.du_an\n39: sp.ma_can\n41: khac\n43: sp.vi_tri\n"
  f"45: sp.dt_dat sp.dt_san sp.dt_tt\n47: sp.gia_goc\n49: gc.tien gc.tien_chu\n50: gc.han_nop\n51: {NGAY('gc.tu')} {NGAY('gc.den')}\n52: khac\n69: gc.dk_hoan\n83: hd.so_ban hd.so_ban_moi"),
 "kiem_tra_trung": ("Phiếu xác nhận căn không bị bán trùng", G1 + "2. Hồ sơ căn nhà hoặc căn hộ/Phiếu xác nhận căn không bị bán trùng/03-Phiếu xác nhận căn không bị bán trùng.docx",
  ["Chọn bản 03 (phiếu nội bộ, dùng trước khi đặt cọc). Bản 01 là giấy xác nhận giữa hai bên; bản 02 in sẵn UBND phường Thới Hòa, Bình Dương."],
  "0: ban.ten\n2: nv.bo_phan\n3: so_giay\n8: sp.du_an\n10: sp.phan_khu\n12: sp.ma_can\n14: khac\n16: sp.dt_dat sp.vi_tri\n18: sp.gia_goc\n"
  + "\n".join(f"{n}: nv.ghi" for n in range(29, 55, 5)) + f"\n57: mua.ho_ten\n59: mua.ma_kh\n61: hd.so_gc {NGAY('gc.tu')}\n63: so_giay {NGAY('nv.ngay')}\n65: hd.so_dc\n74: nv.ghi"),
 "dat_coc": ("Hợp đồng đặt cọc", G1 + "5. Hồ sơ đặt cọc/03-hợp đồng đặt cọc.docx",
  ["Mẫu in sẵn đặt cọc “bằng tiền mặt” và bên bán chịu mọi khoản thuế; hai bên thỏa thuận khác thì sửa trong file Word trước khi ký."],
  f"4: lap.d lap.m lap.yy dia_diem khac\n6: mua.ho_ten\n7: mua.ngay_sinh\n8: mua.cccd mua.ngay_cap mua.noi_cap\n9: mua.dia_chi\n11: ban.dai_dien\n12: ban.dd_ngay_sinh\n13: ban.dd_cccd ban.dd_ngay_cap ban.dd_noi_cap\n14: ban.dia_chi\n"
  "15: ban2.ho_ten\n16: ban2.ngay_sinh\n17: ban2.cccd ban2.ngay_cap ban2.noi_cap\n18: ban2.dia_chi\n" + "\n".join(f"{n}: nv.ghi" for n in (20, 21, 23, 24, 25, 27)) + "\n22: nv.ghi nv.ghi nv.ghi\n26: nv.ghi nv.ghi nv.ghi\n"
  "30: dc.tien\n31: dc.tien_chu\n33: dc.thoi_han lap.d lap.m\n35: sp.mo_ta\n36: sp.mo_ta sp.dt_gia\n37: hd.gia\n64: hd.hieu_luc\n65: hd.so_trang hd.so_ban hd.so_ban_moi"),
 "giao_nhan_tien": ("Giấy giao nhận tiền", G1 + "6. Chứng từ nhận tiền/Phiếu xác nhận đã nhận đủ tiền đặt cọc/02-Phiếu xác nhận đã nhận đủ tiền đặt cọc..docx",
  ["Mẫu ghi căn cứ là hợp đồng đặt cọc; nếu trả tiền theo hợp đồng mua bán thì sửa số và tên hợp đồng ở đoạn này."],
  f"4: {NGAY('lap')} dia_diem\n5: mua.ho_ten\n6: mua.cccd mua.ngay_cap mua.noi_cap\n7: mua.dia_chi\n8: mua.dia_chi\n9: mua.dia_chi_lh\n10: ban.dai_dien\n11: ban.dd_cccd ban.dd_ngay_cap ban.dd_noi_cap\n12: ban.dia_chi\n13: ban.dia_chi\n14: nv.ghi\n"
  f"15: hd.so_dc dc.ngay khac mua.ho_ten tra.tien ban.dai_dien\n17: dia_diem {NGAY('lap')}\n21: nv.ghi\n22: nv.ghi nv.ghi nv.ghi\n23: nv.ghi\n24: nv.ghi\n25: nv.ghi\n26: tra.tien tra.tien_chu"),
 "phieu_thu": ("Giấy biên nhận tiền đặt cọc", G1 + "6. Chứng từ nhận tiền/*Phiếu thu tiền đặt cọc.docx",
  ["Năm 2026 in sẵn ở ngày lập và thời hạn đặt cọc; khi điền, app thay theo ngày thật.", "Mẫu viết cho hai cá nhân; bên nhận cọc là công ty nên phần Bên B ghi người đại diện."],
  "4: lap.d lap.m dia_diem\n" + nguoi(6, "mua") + "\n12: ban.dai_dien\n13: ban.dd_ngay_sinh\n14: ban.dd_cccd ban.dd_ngay_cap ban.dd_noi_cap\n15: ban.dia_chi\n16: ban.sdt\n"
  "18: huong_dan dc.muc_dich\n19: sp.vi_tri\n21: dc.tien\n22: dc.tien_chu\n24: dc.gio_nop\n26: dc.ngay.d dc.ngay.m dc.den.d dc.den.m\n37: hd.so_ban hd.so_ban_moi\n41: mua.ho_ten\n44: ban.dai_dien\n46: khac"),
 "da_nhan_coc": ("Phiếu xác nhận đã nhận đủ tiền đặt cọc", G1 + "6. Chứng từ nhận tiền/Phiếu xác nhận đã nhận đủ tiền đặt cọc/01-Phiếu xác nhận đã nhận đủ tiền đặt cọc..docx",
  ["Chọn bản 01. Bản 03 là giấy đặt cọc mua cổ phiếu, không dùng cho mua nhà."],
  f"4: nv.thu_tien\n5: ban.ten\n6: mua.ho_ten\n7: mua.cccd\n8: dc.tien\n9: dc.tien_chu\n10: dc.ly_do\n12: dia_diem {NGAY('lap')}"),
 "uy_quyen": ("Giấy ủy quyền", G1 + "1. Hồ sơ khách hàng/5.văn bản uỷ quyền/03-văn bản uỷ quyền.docx",
  ["Chọn bản 03. Bản 01 là giấy của sinh viên gửi nhà trường, bản 02 là giấy nhận chế độ BHXH.",
   "Phạm vi in sẵn trong mẫu là của bên bán. App đã đổi mục 2 sang việc của bên mua (nhận chuyển nhượng, trả tiền cho bên bán); hãy đọc lại mục này trước khi ký.",
   "Ủy quyền mua bán nhà đất nên ký tại phòng công chứng; mẫu ghi giấy có hiệu lực từ ngày được công chứng, chứng thực."],
  "3: lap.d lap.m dia_diem\n" + nguoi(5, "mua", "ho_ten ngay_sinh cccd,ngay_cap,noi_cap dia_chi dia_chi_lh sdt") + "\n" + nguoi(12, "uq", "ho_ten ngay_sinh cccd,ngay_cap,noi_cap dia_chi dia_chi_lh sdt")
  + "\n21: gcn.thua\n22: gcn.to\n23: sp.dia_chi\n24: sp.dt_dat\n25: gcn.hinh_thuc\n26: gcn.so\n27: gcn.vao_so\n28: gcn.co_quan\n29: gcn.ngay_cap\n40: uq.tu.d uq.tu.m uq.den.d uq.den.m"),
 "uq_ban": ("Giấy ủy quyền của bên bán", G1 + "1. Hồ sơ khách hàng/5.văn bản uỷ quyền/03-văn bản uỷ quyền.docx",
  ["Mẫu cho người được ủy quyền cả việc nhận tiền; chủ nhà không muốn vậy thì bỏ dòng “Nhận tiền chuyển nhượng”.", "Nhà là tài sản chung thì mọi người đứng tên, gồm cả vợ hoặc chồng, đều phải ký; nên ký tại phòng công chứng."],
  "3: lap.d lap.m dia_diem\n5: ban.dai_dien\n6: ban.dd_ngay_sinh\n7: ban.dd_cccd ban.dd_ngay_cap ban.dd_noi_cap\n8: ban.dia_chi\n9: khac\n10: ban.sdt\n" + nguoi(12, "uq", "ho_ten ngay_sinh cccd,ngay_cap,noi_cap dia_chi dia_chi_lh sdt")
  + "\n21: gcn.thua\n22: gcn.to\n23: sp.dia_chi\n24: sp.dt_dat\n25: gcn.hinh_thuc\n26: gcn.so\n27: gcn.vao_so\n28: gcn.co_quan\n29: gcn.ngay_cap\n40: uq.tu.d uq.tu.m uq.den.d uq.den.m"),
 "phieu_tu_van": ("Phiếu tư vấn sản phẩm", MG + "Phiếu tư vấn sản phẩm/01-Phiếu tư vấn sản phẩm..docx", ["Các ô vuông (kênh tư vấn, nội dung, bước tiếp theo) nhân viên đánh dấu khi gặp khách."],
  f"0: mg.ten\n2: so_giay so_giay\n6: {NGAY('lap')} nv.ghi\n7: nv.ghi\n8: nv.ghi\n12: mua.ho_ten\n14: mua.sdt mua.email\n16: khac\n19: nv.ten\n21: nv.ghi nv.sdt\n"
  + bang(31, 7, 4, "xem{i}.du_an|xem{i}.ma|xem{i}.loai|xem{i}.dt|xem{i}.gia|xem{i}.tt") + "\n61: khac\n62: nv.ghi\n63: nv.ghi\n66: kh.ngan_sach\n70: kh.uu_tien"),
 "dan_khach": ("Biên bản dẫn khách xem nhà", MG + "Biên bản dẫn khách xem nhà/01-Biên bản dẫn khách xem nhà.docx", ["Khách ký ngay sau buổi xem để xác nhận ai là người dẫn khách."],
  f"0: mg.ten\n2: so_giay\n6: {NGAY('xem.ngay')}\n7: nv.ghi nv.ghi\n8: nv.ghi\n9: nv.ghi\n12: mua.ho_ten\n14: mua.cccd\n16: mua.lien_he\n18: mua.dia_chi\n21: nv.ten\n23: nv.sdt\n25: mg.ten\n27: nv.ghi nv.ghi nv.ghi nv.ghi\n"
  + bang(36, 6, 3, "xem{i}.du_an|xem{i}.ma|xem{i}.loai|xem{i}.dt|xem{i}.gc") + "\n54: nv.ghi\n55: khac\n57: nv.ghi\n58: nv.ghi\n65: kh.uu_tien\n66: nv.ghi nv.ghi nv.ghi nv.ghi"),
 "xac_nhan_vc": ("Văn bản xác nhận của vợ/chồng", "Giai đoạn 2-Kí Hợp Đồng mua bán/Hồ sơ bổ sung theo từng loại người mua/CH-004*/Văn bản xác nhận của người còn lại/01-Văn bản xác nhận của người còn lại.docx",
  ["Mẫu dùng khi người mua dùng tài sản riêng và đứng tên một mình. Nhà mua bằng tài sản chung thì không dùng mẫu này."],
  f"5: {NGAY('lap')} dia_diem\n8: vc.ho_ten\n10: vc.sinh_ngay vc.sinh_thang vc.nam_sinh\n12: vc.cccd\n14: vc.cap\n16: vc.dia_chi\n18: vc.dia_chi_lh\n20: vc.lien_he\n23: mua.ho_ten\n25: mua.sinh_ngay mua.sinh_thang mua.nam_sinh\n27: mua.cccd\n31: nv.ghi nv.ghi nv.ghi nv.ghi\n"
  f"34: sp.du_an\n36: sp.ma_can\n38: sp.dia_chi\n40: ban.ten\n42: hd.gia\n44: hd.so {NGAY('hd.ngay')}\n58: khac\n61: mua.ho_ten\n65: mua.ho_ten\n67: mua.ho_ten\n69: khac\n85: khac"),
 "xac_nhan_tien": ("Giấy xác nhận tiền", "Giai đoạn 3-Thanh toán theo tiến độ/hồ sơ của từng đợt thanh toán/giấy xác nhận tiền.docx", ["Phần giao dịch ghi Có do kế toán chép từ sao kê ngân hàng, app không tự điền."],
  "3: ban.tk_ten\n4: ban.tk\n5: ban.nh\n6: ban.nh_cn\n8: nv.ghi\n10: nv.ghi nv.ghi nv.ghi\n11: nv.ghi nv.ghi nv.ghi\n12: nv.ghi nv.ghi nv.ghi\n" + "\n".join(f"{n}: nv.ghi" for n in range(13, 22))
  + "\n23: mua.ho_ten\n24: mua.ma_kh\n25: hd.so\n26: sp.du_an\n27: sp.ma_can\n28: tb.dot\n29: tb.tien\n30: nv.ghi\n31: nv.ghi\n33: nv.ghi\n40: khac\n" + bang(49, 7, 5, "nv.ghi||nv.ghi|nv.ghi||nv.ghi|nv.ghi") + "\n"
  + "\n".join(f"{n}: nv.ghi" for n in (85, 86, 87, 88, 89, 93, 97, 99, 100)) + "\n96: nv.ghi nv.ghi nv.ghi\n98: nv.ghi nv.ghi nv.ghi"),
 "bg_thiet_bi": ("Biên bản bàn giao nhà và trang thiết bị", "Giai đoạn 4*/Giấy tờ dùng chung*/Thông báo bàn giao nhà/04-Thông báo bàn giao nhà.docx", ["Số lượng và tình trạng từng món đồ, chỉ số điện nước hai bên ghi tại chỗ."],
  "3: lap.d lap.m dia_diem\n5: ban.dai_dien\n6: ban.dd_ngay_sinh\n7: ban.dd_cccd\n8: ban.dd_ngay_cap ban.dd_noi_cap\n9: ban.dia_chi\n10: ban.sdt\n12: mua.ho_ten\n13: mua.ngay_sinh\n14: mua.cccd\n15: mua.ngay_cap mua.noi_cap\n16: mua.dia_chi\n17: mua.sdt\n"
  "20: sp.dia_chi\n22: sp.dt_dat\n23: sp.dt_san\n24: sp.so_tang\n25: nv.ghi\n69: nv.ghi\n70: nv.ghi\n72: bg.ngay.d bg.ngay.m"),
 "hdmb": ("Hợp đồng mua bán", G2 + "15.Hợp đồng mua bán/01-Hợp đồng mua bán..docx",
  ["Bảng tiến độ chỉ có 4 dòng, trong khi lịch thanh toán trong CSDL có 5 đợt; khi điền, app tự thêm dòng đợt 5.", "Số văn bản có đuôi in sẵn /HĐMB-BĐS; khi điền, app bỏ đuôi này vì số trong CSDL đã đầy đủ."],
  f"5: hd.so\n6: {NGAY('lap')} dia_diem\n8: ban.ten\n9: ban.mst\n10: ban.mst_ngay ban.mst_noi\n11: ban.dia_chi\n12: ban.sdt ban.email\n13: ban.dai_dien\n14: ban.chuc_vu ban.can_cu\n15: ban.tk\n16: ban.nh\n"
  + nguoi(18, "mua", "ho_ten ngay_sinh,gioi_tinh cccd ngay_cap,noi_cap dia_chi dia_chi_lh sdt,email") + "\n25: mua.hon_nhan\n26: vc.ho_ten\n30: sp.du_an\n31: sp.ma_can\n32: sp.loai\n33: gcn.thua gcn.to\n34: sp.dia_chi\n"
  "35: sp.dt_dat sp.dt_san khac\n36: gcn.muc_dich\n37: gcn.thoi_han\n38: gcn.nguon_goc\n39: gcn.so gcn.vao_so\n40: gcn.co_quan gcn.ngay_cap\n42: sp.tai_san_kem\n43: sp.tai_san_kem\n45: hd.gia\n46: hd.gia_chu\n47: hd.uu_dai\n48: hd.gia_sau\n51: khac\n"
  + bang(58, 5, 4, "tt{i}.moc|tt{i}.tl|tt{i}.tien|tt{i}.gc") + "\n78: ban.tk\n80: dc.tien\n81: hd.so_dc\n82: dc.ngay tt.khac\n85: bg.ngay\n86: bg.dia_diem\n94: khac\n110: hd.dieu_khoan\n111: hd.dieu_khoan\n112: hd.dieu_khoan\n"
  "115: hd.dieu_khoan\n116: hd.dieu_khoan\n126: hd.dieu_khoan\n128: hd.hieu_luc\n130: hd.so_trang hd.so_ban hd.so_ban_a hd.so_ban_b\n137: khac"),
 "pl_san_pham": ("Phụ lục thông tin sản phẩm", G2 + "*/01-Phụ lục thông tin sản phẩm..docx", [],
  DAU_PL + "\n11: sp.du_an\n13: ban.ten\n15: sp.dia_chi_da\n17: sp.phan_khu\n19: khac\n22: sp.ma_can\n24: sp.loai\n26: sp.toa sp.tang sp.so_can sp.phan_khu\n28: sp.huong sp.huong_bc\n30: khac\n"
  "38: sp.dt_dat\n43: sp.dt_nen\n48: sp.dt_san\n53: sp.dt_tt\n58: sp.dt_vuon\n" + bang(40, 5, 5, "nv.ghi|nv.ghi") + "\n63: sp.so_tang\n65: sp.ket_cau\n67: sp.tcbg\n69: sp.noi_that\n72: gcn.so\n74: gcn.vao_so\n76: gcn.co_quan\n"
  f"78: {NGAY('gcn.ngay_cap')}\n80: gcn.thua gcn.to\n82: gcn.muc_dich\n84: gcn.thoi_han\n86: gcn.nguon_goc\n88: gcn.han_che\n95: nv.ghi\n96: sp.gia_goc\n97: nv.ghi\n99: ud1.tl\n100: ud1.tien\n101: ud1.dk\n103: ud2.tl\n104: ud2.tien\n105: ud2.dk\n"
  "107: ud3.tl\n108: ud3.tien\n109: ud3.dk\n112: hd.gia_sau\n113: nv.ghi\n115: sp.vat_tl\n116: sp.vat\n117: nv.ghi\n119: sp.kpbt_tl\n120: sp.kpbt\n121: nv.ghi\n124: hd.gia_cuoi\n125: nv.ghi\n"
  + bang(133, 5, 5, "tt{i}.moc|tt{i}.tl|tt{i}.tien|tt{i}.gc") + "\n158: dc.tien\n160: vay.tu_co\n162: vay.tien\n164: vay.nh\n167: bg.ngay\n169: bg.dieu_kien\n171: sp.do_xe\n173: sp.rieng\n175: sp.chung\n177: nv.ghi\n185: khac\n187: hd.so"),
 "pl_gia_ban": ("Phụ lục giá bán", G2 + "*/01-Phụ lục giá bán..docx", [],
  DAU_PL + "\n11: sp.du_an\n13: ban.ten\n15: sp.ma_can\n17: khac\n19: sp.toa sp.tang sp.so_can\n21: sp.dt_gia\n31: sp.don_gia\n36: sp.gia_goc\n41: sp.gia_dat\n46: sp.gia_xd\n50: sp.vat_tl\n51: sp.vat\n55: sp.kpbt_tl\n56: sp.kpbt\n61: hd.phap_khac\n"
  "32: nv.ghi\n37: nv.ghi\n42: nv.ghi\n47: nv.ghi\n52: nv.ghi\n57: nv.ghi\n62: nv.ghi\n" + bang(70, 5, 4, "ud{i}.ten|ud{i}.tl|ud{i}.tien|ud{i}.dk")
  + "\n92: sp.gia_goc\n94: hd.uu_dai_tien\n96: hd.gia_sau\n98: sp.thue_phi\n100: hd.gia_cuoi\n102: hd.gia_cuoi_chu\n105: dc.tien\n107: tt.da_nop\n109: tt.con_lai\n113: vay.nh\n115: khac\n"
  + bang(123, 5, 5, "tt{i}.moc|tt{i}.tl|tt{i}.tien|tt{i}.gc") + "\n151: hd.so"),
 "pl_tien_do": ("Phụ lục tiến độ thanh toán", G2 + "*/01-Phụ lục tiến độ thanh toán.docx", [],
  DAU_PL + "\n11: mua.ho_ten\n13: mua.cccd\n15: sp.du_an\n17: sp.ma_can\n19: khac\n21: hd.gia\n24: hd.gia\n26: dc.tien\n28: hd.uu_dai_tien\n30: sp.thue_phi\n32: hd.gia_cuoi\n34: tt.da_nop\n36: tt.con_lai\n"
  + bang(46, 7, 6, "tt{i}.moc|tt{i}.tl|tt{i}.tien|tt{i}.da|tt{i}.con|tt{i}.gc") + "\n90: tt.tong\n91: tt.da_nop\n92: tt.con_lai\n97: khac\n99: ban.tk\n101: ban.nh\n105: vay.nh\n107: vay.tien\n"
  + bang(114, 4, 4, "nv.ghi|nv.ghi") + f"\n137: hd.so_dc\n138: {NGAY('dc.ngay')}\n139: nv.ghi\n" + bang(142, 5, 4, "nv.chung_tu|" + NGAY("nv.ngay") + "|nv.ghi")
  + f"\n166: {NGAY('nv.ngay')}\n168: tt.da_nop\n170: tt.con_lai\n174: nv.ghi\n176: hd.so"),
 "thong_bao_thanh_toan": ("Thông báo thanh toán", "Giai đoạn 3-Thanh toán theo tiến độ/*/thông báo thanh toán.docx", [],
  f"0: ban.ten\n1: so_giay lap.y\n7: mua.ho_ten\n8: mua.ma_kh\n9: hd.so\n10: sp.du_an\n11: sp.ma_can\n12: sp.loai\n14: hd.so {NGAY('hd.ngay')}\n19: tb.dot\n20: tb.moc\n21: tb.tl\n22: hd.gia\n23: tb.tien\n24: tb.tien_chu\n25: tt.da_nop\n26: tb.khau_tru\n"
  f"27: tb.uu_dai\n28: tb.con\n29: tb.gio tb.phut {NGAY('tb.han')}\n32: ban.tk_ten\n33: ban.tk\n34: ban.nh\n35: ban.nh_cn\n49: hd.gia\n50: tt.phat_sinh\n51: tt.da_nop\n52: nv.ghi\n53: tb.tien\n54: tb.no_sau\n55: nv.chung_tu {NGAY('nv.ngay')}\n"
  f"73: {NGAY('nv.ngay')}\n74: nv.ghi\n75: nv.chung_tu\n77: nv.ghi\n79: nv.ten\n80: nv.sdt\n81: nv.email\n82: nv.bo_phan\n83: ban.lien_he"),
 "ban_giao": ("Biên bản kiểm tra, nghiệm thu và bàn giao nhà", "Giai đoạn 4*/*/Biên bản kiểm tra, nghiệm thu và bàn giao nhà.docx",
  ["Bên giao viết cho cá nhân; chủ đầu tư là công ty nên ghi người đại diện.", "Các ô trống trong bảng hiện trạng không có dấu chấm nên không nằm trong bản đồ; nhân viên ghi tại chỗ."],
  "4: lap.d lap.m lap.yy bg.dia_diem\n7: ban.dai_dien\n8: ban.dd_cccd ban.dd_ngay_cap ban.dd_noi_cap\n9: ban.dia_chi\n10: ban.sdt\n" + nguoi(12, "mua", "ho_ten cccd,ngay_cap,noi_cap dia_chi sdt")
  + "\n18: sp.loai\n19: sp.dia_chi\n20: sp.dt_tt sp.dt_san\n64: nv.ghi\n69: nv.ghi\n70: nv.ghi\n72: nv.ghi nv.ghi\n73: nv.ghi nv.ghi\n78: bg.bao_hanh"),
 "du_dk_ban_giao": ("Phiếu xác nhận đủ điều kiện bàn giao", "Giai đoạn 4*/*/phiếu xác thực đủ điều kiện bàn giao.docx",
  ["File nằm trong thư mục Phiếu kiểm tra hiện trạng trước bàn giao nhưng nội dung là phiếu xác nhận đủ điều kiện."],
  f"0: ban.ten\n1: so_giay lap.y\n8: mua.ho_ten\n9: mua.ma_kh\n10: hd.so\n11: {NGAY('hd.ngay')}\n12: sp.du_an\n13: sp.phan_khu\n14: sp.ma_can\n15: sp.loai\n16: sp.dt_san\n17: {NGAY('bg.ngay')}\n18: nv.ten\n20: hd.gia\n21: tt.da_nop\n22: tt.tl_da\n23: tt.con_lai\n"
  f"24: nv.ghi\n25: nv.ghi\n26: nv.ghi\n27: nv.ghi\n29: nv.ghi\n38: khac\n59: nv.ghi\n60: nv.bo_phan\n61: {NGAY('nv.ngay')}\n63: {NGAY('bg.ngay')}\n64: bg.gio\n65: bg.dia_diem\n66: nv.ten\n67: nv.sdt\n68: mua.ho_ten\n69: bg.ho_so\n70: bg.ho_so\n75: nv.ghi\n"
  f"78: {NGAY('nv.ngay')}\n79: {NGAY('nv.ngay')}\n80: nv.ghi\n81: nv.ghi"),
 "dang_ky_bien_dong": ("Đơn đăng ký biến động đất đai", "Giai đoạn 5 - Nhận Sổ hồng/*/Đơn đăng ký biến động đất đai, tài sản gắn liền với đất.docx", [],
  f"3: bd.noi_nop\n5: mua.ho_ten\n6: mua.cccd\n7: mua.dia_chi\n8: mua.sdt mua.email\n10: bd.noi_dung\n11: bd.noi_dung\n14: bd.kem\n15: bd.kem\n19: dia_diem {NGAY('lap')}\n22: huong_dan\n23: huong_dan\n25: huong_dan huong_dan\n26: huong_dan huong_dan"),
 "giao_nhan_gcn": ("Biên bản giao nhận Giấy chứng nhận", "Giai đoạn 5 - Nhận Sổ hồng/Biên bản giao nhận Giấy chứng nhận/Bien Ban Ban Giao 2024 (1).docx", ["Thiếu chỗ ghi năm ở đoạn 17 (mẫu chỉ có chữ năm); khi điền, app tự thêm năm."],
  "0: ban.ten so_giay huong_dan\n1: lap.d lap.m lap.yy\n3: sp.dia_chi\n4: hd.so\n7: ban.dai_dien ban.chuc_vu\n8: ban.ten\n9: ban.dia_chi\n10: ban.sdt\n12: mua.ho_ten mua.chuc_vu\n13: mua.cccd CAP mua.noi_cap\n14: mua.dia_chi\n15: mua.dia_chi_lh\n16: mua.sdt\n"
  "17: lap.d lap.m gcn.so bg.dia_diem\n19: mua.ho_ten mua.nam_sinh\n20: mua.dia_chi\n22: gcn.so gcn.ngay_cap gcn.co_quan\n25: gcn.thua\n26: sp.dia_chi\n27: gcn.dt gcn.dt_chu\n28: gcn.hinh_thuc\n29: gcn.muc_dich\n30: gcn.thoi_han\n31: gcn.nha_o"
  .replace("CAP", "mua.ngay_cap.d mua.ngay_cap.m mua.ngay_cap.y")),
 "moi_gioi": ("Hợp đồng môi giới", G1 + "TH-01-mua qua mô giới/hợp đồng mô giới.docx", ["Bên A là bên thuê môi giới (bên bán). Phí môi giới, số ngày xử lý hồ sơ do hai bên thỏa thuận."],
  f"4: so_giay lap.y\n5: {NGAY('lap')} dia_diem\n7: ban.ten\n8: ban.mst\n9: ban.dia_chi\n10: ban.sdt\n11: ban.email\n12: ban.tk\n13: ban.nh\n14: ban.dai_dien\n15: ban.chuc_vu\n16: khac\n17: khac\n"
  "20: mg.ten\n21: mg.cccd\n22: mg.dia_chi\n23: mg.sdt\n24: mg.email\n25: mg.tk\n26: mg.nh\n27: mg.dai_dien\n28: mg.chuc_vu\n29: mg.chung_chi\n30: khac\n52: nv.ghi\n58: mg.phi_tl nv.ghi\n59: mg.phi\n60: nv.ghi\n67: nv.ghi\n68: nv.ghi\n"
  f"99: {NGAY('mg.tu')} {NGAY('mg.den')}\n101: nv.ghi\n111: nv.ghi\n112: ban.lien_he\n113: nv.ghi\n114: nv.ghi\n119: nv.ghi\n123: hd.so_ban hd.so_ban_moi hd.so_ban_moi\n130: khac"),
 "phieu_vay": ("Phiếu đăng ký nhu cầu vay", G1 + "TH-02-vay ngân hàng/Phiếu đăng ký nhu cầu vay..docx", ["Phiếu này chỉ ghi nhu cầu vay; ngân hàng mới là nơi quyết định cho vay bao nhiêu."],
  f"0: ban.ten\n1: so_giay lap.y\n4: vay.nh\n5: ban.ten\n7: mua.ho_ten\n8: mua.sinh_ngay mua.sinh_thang mua.nam_sinh mua.gioi_tinh mua.quoc_tich\n9: mua.cccd mua.ngay_cap.d mua.ngay_cap.m mua.ngay_cap.y mua.noi_cap\n10: mua.dia_chi\n11: mua.dia_chi_lh\n"
  "12: mua.sdt mua.email\n13: khac\n14: kv.dong_vay\n15: kv.quan_he\n17: khac\n18: kv.don_vi\n19: kv.chuc_vu\n20: nv.ghi nv.ghi\n21: kv.thu_nhap\n22: kv.tn_khac\n23: kv.tong_tn\n24: kv.chi_phi\n25: kv.no_cu\n26: kv.tra_no\n28: sp.du_an\n29: sp.ma_can\n"
  "30: khac\n31: sp.vi_tri\n32: sp.dt_dat sp.dt_san sp.dt_tt\n33: hd.gia\n34: hd.gia_sau\n35: dc.tien\n36: tt.con_lai\n38: vay.tien\n39: vay.tien_chu\n40: vay.tl\n41: vay.tu_co\n42: kv.nam khac\n43: khac\n44: nv.ghi nv.ghi nv.ghi\n46: vay.nh\n47: khac\n"
  "50: nv.ghi\n51: nv.ghi\n52: nv.ghi\n53: khac\n54: khac\n82: nv.ghi nv.ghi nv.ghi\n83: nv.ghi\n84: nv.ghi\n85: nv.ghi\n87: nv.ghi\n88: nv.ghi nv.ghi\n89: nv.ghi"),
 "cam_ket_tsr": ("Cam kết tài sản riêng của vợ/chồng", G1 + "1. Hồ sơ khách hàng/3.giấy tờ hôn nhân/Văn bản xác định_thỏa thuận tài sản riêng/02-Văn bản xác định_thỏa thuận tài sản riêng.docx",
  ["Người ký cam kết là vợ hoặc chồng của bên mua. Nên ký tại phòng công chứng."],
  f"3: {NGAY('lap')} dia_diem\n4: vc.ho_ten vc.nam_sinh vc.cccd vc.noi_cap vc.ngay_cap vc.dia_chi mua.ho_ten mua.nam_sinh mua.cccd mua.noi_cap mua.ngay_cap mua.dia_chi\n5: nv.ghi\n6: nv.ghi nv.ghi nv.ghi nv.ghi nv.ghi\n7: nv.ghi nv.ghi nv.ghi nv.ghi nv.ghi\n"
  "9: tsr.tai_san mua.ho_ten tsr.tai_san\n12: tsr.tai_san\n17: nv.ghi vc.ho_ten vc.ho_ten"),
 "giao_nhan_hd": ("Biên bản giao nhận hợp đồng", G2 + "22.Biên bản giao nhận hợp đồng/01-biên bản gaio nhận hợp đồng.docx", ["Bảng tài liệu và số bản do nhân viên đếm rồi ghi khi giao."],
  f"5: so_giay\n6: {NGAY('lap')}\n7: mua.ma_kh\n8: nv.ghi\n9: nv.ghi nv.ghi {NGAY('lap')} dia_diem\n13: ban.ten\n15: ban.dai_dien\n17: ban.chuc_vu\n19: ban.mst\n21: ban.dia_chi\n23: ban.lien_he\n26: mua.ho_ten\n28: khac\n30: khac\n32: mua.cccd\n34: mua.dia_chi\n36: mua.lien_he\n"
  f"39: nv.ghi\n41: hd.so\n43: {NGAY('hd.ngay')}\n45: sp.du_an\n47: sp.ma_can\n49: ban.ten\n51: mua.ho_ten\n53: hd.gia\n" + bang(64, 7, 8, "|".join(["nv.ghi"] * 5)) + "\n" + bang(125, 4, 7, "nv.ghi|nv.ghi")
  + "\n153: nv.ghi\n155: nv.ghi\n157: nv.ghi\n159: nv.ghi\n163: nv.ghi nv.ghi nv.ghi\n165: nv.ghi\n172: hd.so_ban hd.so_ban_moi hd.so_ban_moi"),
 "pl_dieu_chinh": ("Phụ lục điều chỉnh tiến độ thanh toán", "Giai đoạn 3-Thanh toán theo tiến độ/TH-02-khách hàng thanh toán chậm/Phụ lục điều chỉnh thanh toán.docx", ["Lịch trả tiền mới, lãi phạt được miễn hay không là do hai bên thống nhất nên để trống."],
  f"0: ban.ten\n1: so_giay lap.y\n6: hd.so\n7: {NGAY('lap')} dia_diem\n9: ban.ten\n10: ban.mst\n11: ban.dia_chi\n12: ban.dai_dien\n13: ban.chuc_vu\n14: ban.can_cu\n16: mua.ho_ten\n17: mua.cccd\n18: mua.ngay_cap.d mua.ngay_cap.m mua.ngay_cap.y mua.noi_cap\n19: mua.dia_chi\n"
  f"20: mua.sdt\n21: mua.email\n23: sp.du_an\n24: sp.ma_can\n25: sp.loai\n26: hd.so\n27: {NGAY('hd.ngay')}\n28: hd.gia\n29: tt.da_nop\n30: tt.con_lai\n34: nv.ghi\n35: nv.ghi\n36: nv.ghi\n" + bang(45, 6, 6, "tt{i}.tl|tt{i}.tien|nv.ghi|tt{i}.da|tt{i}.con") + "\n"
  + bang(89, 7, 6, "|".join(["nv.ghi"] * 6)) + "\n130: nv.ghi\n131: nv.ghi\n132: nv.ghi nv.ghi nv.ghi\n137: khac\n138: nv.ghi\n139: nv.ghi\n140: nv.ghi\n141: nv.ghi\n146: nv.ghi\n147: nv.ghi\n155: nv.ghi nv.ghi nv.ghi\n156: nv.ghi nv.ghi nv.ghi\n158: hd.so_ban hd.so_ban_moi hd.so_ban_moi"),
 "yeu_cau_sua": ("Biên bản yêu cầu sửa chữa", "Giai đoạn 4*/Giấy tờ dùng chung*/Biên bản yêu cầu sửa chữa.docx", ["Nên chụp ảnh chỗ hỏng và kèm theo biên bản."],
  "2: lap.d lap.m lap.yy dia_diem\n5: mua.ho_ten khac\n6: sp.mo_ta\n8: ban.dai_dien ban.chuc_vu\n9: ban.ten\n17: sc.muc1\n18: sc.tt1\n19: sc.nn1\n21: sc.muc2\n22: sc.tt2\n23: sc.nn2\n26: sc.han.d sc.han.m sc.han.yy\n28: hd.so_ban hd.so_ban_moi"),
 "hoan_thanh_sua": ("Biên bản xác nhận hoàn thành sửa chữa", "Giai đoạn 4*/Giấy tờ dùng chung*/biên bản xác nhận hoàn toàn sửa chữa.docx", ["Kết quả kiểm tra lại do hai bên đánh dấu tại chỗ."],
  f"5: lap.d lap.m lap.yy dia_diem\n7: mua.ho_ten\n8: mua.ma_kh\n9: hd.so\n10: sp.du_an\n11: sp.phan_khu\n12: sp.ma_can\n13: sp.dia_chi\n14: {NGAY('bg.ngay')}\n15: so_giay\n16: {NGAY('lap')}\n" + "\n".join(f"{n}: nv.ghi" for n in range(23, 29))
  + "\n33: nv.ghi\n34: nv.ghi nv.ghi nv.ghi\n35: nv.ghi\n43: nv.ghi nv.ghi nv.ghi\n44: nv.ghi\n51: khac"),
}
T.update({f"mua.ngay_cap.{h}": (f"Ngày cấp CCCD bên mua – {c}", "hoi") for h, c in [("d", "ngày"), ("m", "tháng"), ("y", "năm")]})
T.update({"vc.sinh_ngay": ("Ngày sinh vợ/chồng – ngày", "tinh"), "vc.sinh_thang": ("Ngày sinh vợ/chồng – tháng", "tinh")})
T.update({"mua.sinh_ngay": ("Ngày sinh bên mua – ngày", "tinh"), "mua.sinh_thang": ("Ngày sinh bên mua – tháng", "tinh")})


def nfc(s):
    return unicodedata.normalize("NFC", s)


_TEP = None


def tim_mau(duong):
    global _TEP
    if _TEP is None:
        _TEP = [os.path.join(dp, f) for dp, _, fs in os.walk(LP + FORM) for f in fs if f.lower().endswith(".docx")]
    mau = re.compile(".*".join(map(re.escape, nfc(duong).split("*"))) + r"\Z")
    ra = [p for p in _TEP if mau.match(nfc(p[len(LP + FORM) + 1:]).replace("\\", "/"))]
    if len(ra) != 1:
        raise LookupError(f"{duong}: thấy {len(ra)} file {[p[-60:] for p in ra]}")
    return ra[0]


def chu_doan(p):
    return "".join(e.text or "" if e.tag == W + "t" else "\t" for e in p.iter(W + "t", W + "tab") if e.tag == W + "t" or e.getparent().tag == W + "r")


def doc_doan(path):
    return [chu_doan(p) for p in docx.Document(path).element.body.iter(W + "p")]


def bam(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def doc_ban_do(txt):
    ra = {}
    for d in txt.splitlines():
        n, ks = d.split(":", 1)
        if int(n) in ra:
            raise ValueError(f"đoạn {n} khai hai lần")
        ra[int(n)] = ks.split()
    return ra


NHAN = [(r"(email|gmail|hộp thư)[^:]*:\s*$", r"\.(email|lien_he)$"), (r"điện thoại(/email)?[^:]*:\s*$", r"\.(sdt|lien_he)$"),
        (r"(cccd|cmnd|căn cước|hộ chiếu|chứng minh)[^:]*:\s*$", r"\.(cccd|dd_cccd|mst|cap)$"), (r"nơi cấp:\s*$", r"noi(_cap)?$|\.cap$|dd_noi_cap"),
        (r"(ngày cấp|cấp ngày):?\s*$", r"ngay_cap|mst_ngay"), (r"(sinh ngày|ngày sinh|năm sinh|sinh năm)\s*:\s*$", r"ngay_sinh|nam_sinh|sinh_ngay"),
        (r"bằng chữ:?\s*$", r"chu$"), (r"(họ và tên|ông/bà|ông \(bà\))\s*:\s*$", r"ho_ten$|dai_dien$"), (r"thường trú:\s*$", r"dia_chi$"),
        (r"sinh năm\s*$", r"nam_sinh$"), (r"ngày\s*$", r"\.d$|ngay|den$|han_ky|khac|gcn|dc\."), (r"tháng\s*$", r"\.m$"), (r"\bnăm\s*$", r"\.y$"), (r"năm 20\s*$", r"\.yy$"),
        (r"thửa đất số\s*:\s*$", r"thua$"), (r"tờ bản đồ số:\s*$", r"\.to$"), (r"mã khách hàng:\s*$", r"ma_kh$"), (r"mã (căn|sản phẩm)[^:]*:\s*$", r"ma_can$"), (r"tên dự án[^:]*:\s*$", r"du_an$")]

NGUOC = [(r"\.dia_chi(_lh|_da)?$", r"địa chỉ|thường trú|trụ sở|nơi ở|chỗ ở|hộ khẩu|căn nhà"), (r"\.mst$", r"mã số|cccd"), (r"\.chuc_vu$", r"chức vụ"), (r"\.can_cu$", r"căn cứ"),
         (r"^ban\.tk$", r"tài khoản"), (r"\.nh$", r"ngân hàng"), (r"sdt$", r"điện thoại"), (r"email$", r"email|thư điện tử"), (r"cccd$", r"cccd|cmnd|căn cước|chứng minh|nhân thân|hộ chiếu"),
         (r"ma_can$", r"mã|ký hiệu"), (r"du_an$", r"dự án"), (r"_chu$|\.chu$", r"chữ"), (r"gcn\.thua", r"thửa"), (r"gcn\.to$", r"bản đồ"), (r"gcn\.vao_so", r"vào sổ"),
         (r"gcn\.(muc_dich|hinh_thuc|thoi_han|nguon_goc)", r"mục đích|hình thức|thời hạn|nguồn gốc"), (r"sp\.dt_|gcn\.dt$", r"diện tích|đất|xây dựng|thông thủy|sàn|sử dụng|kê"),
         (r"^mua\.ho_ten$", r"tên|ông|khách|người|bên|nhận của|kính gửi")]


def lap():
    ra, loi = {}, []
    for ma, (ten, duong, canh, txt) in MAU.items():
        try:
            path, bd = tim_mau(duong), doc_ban_do(txt)
        except (LookupError, ValueError) as e:
            loi.append(f"{ma}: {e}")
            continue
        ds, o = doc_doan(path), []
        for n, t in enumerate(ds):
            g, ks = list(GAP.finditer(t)), bd.pop(n, [])
            if len(g) != len(ks):
                loi.append(f"{ma} đoạn {n}: {len(g)} chỗ trống nhưng khai {len(ks)} khóa {ks}: {t[:90]}")
                continue
            for i, (m, k) in enumerate(zip(g, ks), 1):
                if k not in T:
                    loi.append(f"{ma} đoạn {n}: khóa lạ {k}")
                    continue
                truoc = t[g[i - 2].end() if i > 1 else 0:m.start()].strip() or next((x for x in reversed(ds[max(0, n - 1):n]) if x.strip()), "")
                if T[k][1] != "nv":
                    for mau, dung in NHAN:
                        if re.search(mau, nfc(truoc).lower(), re.I):
                            if not re.search(dung, k):
                                loi.append(f"{ma} đoạn {n} ô {i}: nhãn {truoc[-40:]!r} nhưng khóa {k}")
                            break
                    nh = next((x for x in NGUOC if re.search(x[0], k)), None)
                    if nh and not re.search(nh[1], nfc(truoc).lower()):
                        loi.append(f"{ma} đoạn {n} ô {i}: khóa {k} nhưng nhãn là {truoc[-60:]!r}")
                o.append({"doan": n, "o": i, "khoa": k, "nhan": truoc[-60:]})
        loi += [f"{ma} đoạn {n}: không có trong mẫu" for n in bd]
        ra[ma] = {"ten": ten, "duong_dan": path[len(LP + FORM) + 1:].replace("\\", "/"), "sha256": bam(path), "canh_bao": canh, "o": o, "_ds": ds}
    return ra, loi


def ghi_html(ra):
    e = html.escape
    than, muc = "", ""
    for ma, m in ra.items():
        o = {(x["doan"], x["o"]): x["khoa"] for x in m["o"]}
        dem = {s: sum(T[x["khoa"]][1] == s for x in m["o"]) for s in NGUON}
        muc += f"<li><a href='#{ma}'>{e(m['ten'])}</a> · {len(m['o'])} ô{' · <b class=ngh>cần sửa mẫu</b>' if any('NGHIÊM TRỌNG' in c for c in m['canh_bao']) else ''}</li>"
        than += f"<section id='{ma}'><h2>{e(m['ten'])}</h2><p class='f'>{e(m['duong_dan'])}</p>" + "".join(f"<p class='cb'>{e(c)}</p>" for c in m["canh_bao"])
        than += "<p>" + " ".join(f"<span class='o {s}'>{e(NGUON[s])}: {n}</span>" for s, n in dem.items() if n) + "</p><div class='giay'>"
        for n, t in enumerate(m["_ds"]):
            if not t.strip():
                continue
            s, cu = "", 0
            for i, g in enumerate(GAP.finditer(t), 1):
                nh, ng = T[o[n, i]]
                s += e(t[cu:g.start()]) + f"<span class='o {ng}'>{e(nh)}</span>"
                cu = g.end()
            than += f"<p><small>{n}</small> {s + e(t[cu:])}</p>"
        than += "</div></section>"
    chu = " ".join(f"<span class='o {s}'>{e(t)}</span>" for s, t in NGUON.items())
    (DU_LIEU / "soat_ban_do.html").write_text(f"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Soát bản đồ ô</title><style>
body{{font:15px/1.65 "Segoe UI",sans-serif;max-width:960px;margin:0 auto;padding:24px 16px;color:#1d2430;background:#f5f6f8}}h1{{font-size:26px}}h2{{font-size:20px;margin:40px 0 4px}}
.giay{{background:#fff;border:1px solid #d9dde4;padding:16px 20px;overflow-wrap:anywhere}}.giay p{{margin:4px 0}}small{{color:#667085;display:inline-block;min-width:28px}}.f{{color:#5b6473;font-size:13px;margin:0;overflow-wrap:anywhere}}
.o{{padding:1px 7px;border-radius:4px;font-weight:600;font-size:13px}}.csdl{{background:#d3efdc;color:#10502a}}.hoi{{background:#ffe3b8;color:#6b3a00}}.tinh{{background:#d6e6ff;color:#143f7d}}.cdt{{background:#e7dcfb;color:#4b2a86}}.nv{{background:#e4e7ec;color:#3b4454}}
.cb{{background:#fff4f2;border:1px solid #f0b9b0;padding:8px 12px;margin:8px 0}}.ngh{{color:#a32414}}</style></head><body>
<h1>Soát bản đồ ô của {len(ra)} giấy cốt lõi</h1><p>Mỗi ô màu là một chỗ trống trong mẫu và thông tin sẽ điền vào đó. Số nhỏ đầu dòng là số đoạn, dùng để báo chỗ cần sửa.</p><p>{chu}</p><ul>{muc}</ul>{than}</body></html>""", encoding="utf-8")


def main():
    ra, loi = lap()
    for x in loi:
        print("LỖI", x)
    if loi:
        raise SystemExit(f"{len(loi)} lỗi, chưa ghi file")
    ghi_html(ra)
    (DU_LIEU / "ban_do_o.json").write_text(json.dumps({k: {a: b for a, b in v.items() if a != "_ds"} for k, v in ra.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
    for ma, m in ra.items():
        d = {s: sum(T[x["khoa"]][1] == s for x in m["o"]) for s in NGUON}
        print(f"{ma:22} {len(m['o']):4} ô |", ", ".join(f"{s} {n}" for s, n in d.items()), "| cảnh báo", len(m["canh_bao"]))
    print("Tổng", sum(len(m["o"]) for m in ra.values()), "ô,", len(ra), "giấy")


if __name__ == "__main__":
    main()
