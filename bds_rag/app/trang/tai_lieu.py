import datetime as dt
import os
import re

import streamlit as st

from app import hang_doi as Q
from app import nguon as N
from app.chung import bat_hang_doi

GIAI_DOAN = {0: "0 – Quản lý hồ sơ", 1: "1 – Giữ chỗ và đặt cọc", 2: "2 – Ký HĐMB", 3: "3 – Thanh toán theo tiến độ",
             4: "4 – Bàn giao", 5: "5 – Nhận sổ hồng"}
NHAN_TT = {"cho_xu_ly": "⏳ Chờ xử lý", "dang_xu_ly": "⚙️ Đang trích chữ/OCR", "cho_duyet": "📝 Chờ duyệt",
           "cho_nap": "⏳ Chờ nạp kho", "dang_nap": "⚙️ Đang nạp kho", "da_nap": "✅ Đã nạp kho",
           "tu_choi": "✖️ Đã từ chối", "loi": "⛔ Lỗi", "da_go": "↩️ Đã gỡ khỏi kho"}
DUOI = ["docx", "pdf", "xlsx", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"]
TACH = "=== Trang {} ==="

bat_hang_doi()
st.title("Tải tài liệu")
st.caption("Tải giấy tờ mới của khách (ảnh chụp, PDF, Word). Hệ thống trích chữ (OCR nếu là ảnh/scan) ở nền; nhân viên "
           "soát chữ, sửa thông tin rồi Duyệt thì giấy mới được đưa vào kho để hỏi đáp. File gốc lưu riêng ở "
           "data/bo_sung, không sửa Mock Data.")

with st.form("tai_len", clear_on_submit=True):
    files = st.file_uploader("Chọn file", type=DUOI, accept_multiple_files=True)
    if st.form_submit_button("Đưa vào hàng đợi", icon=":material/upload:") and files:
        for f in files:
            Q.them(f.getvalue(), f.name, nguon="trang3")
        st.toast(f"Đã đưa {len(files)} file vào hàng đợi")


@st.fragment(run_every=3)
def hang_doi_dang_chay():
    dang = Q.ds(["cho_xu_ly", "dang_xu_ly", "cho_nap", "dang_nap"])
    if dang:
        st.info("Đang xử lý ở nền: " + ", ".join(f"{v['ten_file']} ({NHAN_TT[v['trang_thai']]})" for v in dang))
    dau = tuple(sorted((v["id"], v["trang_thai"]) for v in dang + Q.ds(["cho_duyet"])))
    if st.session_state.setdefault("_dau_hang_doi", dau) != dau:
        st.session_state["_dau_hang_doi"] = dau
        st.rerun(scope="app")


hang_doi_dang_chay()


def ghep_khoi(khoi):
    if len(khoi) == 1:
        return khoi[0]["text"]
    return "\n\n".join(f"{TACH.format(k.get('trang', i + 1))}\n{k['text']}" for i, k in enumerate(khoi))


def tach_khoi(chu, khoi_cu):
    phan = re.split(r"^=== Trang (\d+) ===$", chu, flags=re.M)
    if len(khoi_cu) == 1 or len(phan) < 3:
        loai = khoi_cu[0].get("loai", "doan") if khoi_cu else "doan"
        return [{"loai": loai, "trang": 1, "text": chu.strip()}]
    cu = {str(k.get("trang")): k for k in khoi_cu}
    return [dict(cu.get(phan[i], {"loai": "trang"}), trang=int(phan[i]), text=phan[i + 1].strip())
            for i in range(1, len(phan) - 1, 2) if phan[i + 1].strip()]


def xem_truoc(v):
    p, duoi = v["duong_dan_tam"], v["ten_file"].rsplit(".", 1)[-1].lower()
    try:
        if duoi in ("png", "jpg", "jpeg", "bmp", "webp"):
            st.image(p)
        elif duoi == "pdf":
            anh = N.anh_trang_pdf(p, 1, zoom=1.2)
            if anh:
                st.image(anh, caption="Trang 1")
        else:
            st.caption(f"Không xem trước được .{duoi}; xem chữ trích được bên phải.")
    except Exception as e:
        st.caption(f"Không xem trước được: {type(e).__name__}")


cho = Q.ds(["cho_duyet"])
st.subheader(f"Chờ duyệt ({len(cho)})")
if not cho:
    st.caption("Không có tài liệu nào chờ duyệt.")
from app import du_lieu as D

khach = {r["ma_kh"]: f"{r['ma_kh']} – {r['ho_ten']}" for r in D.tong_quan()}
for v in cho:
    t = v["truong"] or {}
    with st.container(border=True):
        st.markdown(f"**{v['ten_file']}** · tải lên {v['tao_luc'][11:16]} "
                    f"{'từ khung chat' if v['nguon'] == 'chat' else ''} · chữ "
                    + ("OCR" + (f", độ tin cậy {v['tin_cay']:.0f}/100" if v["tin_cay"] else "") if v["nguon_chu"] == "ocr"
                       else "có sẵn trong file"))
        if v["nguon_chu"] == "ocr" and (v["tin_cay"] or 0) < 80:
            st.warning("Độ tin cậy OCR thấp: soát kỹ số tiền, ngày tháng trước khi duyệt.", icon="⚠️")
        trai, phai = st.columns([2, 3])
        with trai:
            xem_truoc(v)
            goi_y = {k: t[k] for k in ("so_tien_lon_nhat", "so_hop_dong", "lai_suat") if t.get(k)}
            if goi_y:
                st.caption("Rút được từ chữ (để đối chiếu): " + "; ".join(
                    f"số tiền lớn nhất {D.tien(x)}" if k == "so_tien_lon_nhat" else f"{k.replace('_', ' ')} {x}"
                    for k, x in goi_y.items()))
        with phai:
            ds_ma = list(khach)
            ma = st.selectbox("Khách", ds_ma, index=ds_ma.index(t["ma_kh"]) if t.get("ma_kh") in khach else None,
                              format_func=khach.get, key=f"kh_{v['id']}", placeholder="Chọn khách")
            ten = st.text_input("Tên giấy", t.get("ten_giay", ""), key=f"ten_{v['id']}")
            c1, c2, c3 = st.columns([5, 3, 3])
            gd = c1.selectbox("Giai đoạn", list(GIAI_DOAN), format_func=GIAI_DOAN.get, index=None,
                              key=f"gd_{v['id']}", placeholder="Chọn")
            dot = c2.text_input("Đợt thanh toán (nếu có)", key=f"dot_{v['id']}")
            ng = c3.date_input("Ngày của giấy", dt.date.fromisoformat(t["ngay_giay"]) if t.get("ngay_giay") else None,
                               format="DD/MM/YYYY", key=f"ng_{v['id']}")
            chu = st.text_area("Chữ trích được (sửa lại nếu OCR sai)", ghep_khoi(v["khoi"] or []), height=260,
                               key=f"chu_{v['id']}")
            b1, b2 = st.columns(2)
            if b1.button("Duyệt và nạp vào kho", type="primary", key=f"ok_{v['id']}", icon=":material/check:",
                         disabled=not (ma and ten.strip())):
                Q.duyet(v["id"], {"ma_kh": ma, "ten_giay": ten.strip(), "giai_doan": gd, "dot": dot.strip() or None,
                                  "ngay_giay": ng.isoformat() if ng else None}, tach_khoi(chu, v["khoi"] or []))
                st.toast(f"Đã duyệt {ten.strip()} – đang nạp kho ở nền")
                st.rerun()
            if b2.button("Từ chối", key=f"no_{v['id']}", icon=":material/close:"):
                Q.tu_choi(v["id"], "Nhân viên từ chối")
                st.rerun()
            if not (ma and ten.strip()):
                st.caption("Cần chọn khách và ghi tên giấy trước khi duyệt.")

st.subheader("Lịch sử")
xong = Q.ds(["da_nap", "tu_choi", "loi", "da_go"])
if xong:
    import pandas as pd
    st.dataframe(pd.DataFrame([{
        "Thời gian": v["cap_nhat_luc"].replace("T", " ")[:16], "File": v["ten_file"],
        "Trạng thái": NHAN_TT[v["trang_thai"]], "Khách": (v["truong"] or {}).get("ma_kh", ""),
        "Tên giấy": (v["ket_qua"] or {}).get("ten_giay") or (v["truong"] or {}).get("ten_giay", ""),
        "Số đoạn nạp": (v["ket_qua"] or {}).get("so_doan", ""), "Ghi chú": v["loi"] or ""} for v in xong]),
        hide_index=True, use_container_width=True)
    da_nap = [v for v in xong if v["trang_thai"] == "da_nap"]
    if da_nap:
        with st.expander("Gỡ tài liệu đã nạp khỏi kho (khi duyệt nhầm)"):
            ten = {v["id"]: f"{(v['ket_qua'] or {}).get('ma_kh', '')} – {(v['ket_qua'] or {}).get('ten_giay', v['ten_file'])}"
                   f" (duyệt {v['cap_nhat_luc'][:16].replace('T', ' ')})" for v in da_nap}
            chon = st.selectbox("Tài liệu", list(ten), format_func=ten.get, index=None, placeholder="Chọn tài liệu")
            if st.button("Gỡ khỏi kho", disabled=not chon, icon=":material/delete:",
                         help="Xóa các đoạn trong kho tìm kiếm, dòng trong bảng tai_lieu và file đã chép; không đụng Mock Data"):
                Q.go_bo(chon)
                st.toast("Đã gỡ khỏi kho")
                st.rerun()
else:
    st.caption("Chưa có.")
