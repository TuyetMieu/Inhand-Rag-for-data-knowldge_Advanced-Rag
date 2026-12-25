import pandas as pd
import streamlit as st

from app import du_lieu as D
from app.chung import TRANG_THAI_NHAN

st.title("Tiến độ khách hàng")

ds = D.tong_quan()

from rag.cai_dat import lay as _cai_dat

_MD = int(_cai_dat()["so_ngay_canh_bao"])
so_ngay = st.segmented_control("Cảnh báo trong", sorted({7, 30, 60, _MD}), default=_MD,
                               format_func=lambda n: f"{n} ngày")
cb = D.canh_bao(so_ngay or _MD)
with st.container(border=True):
    st.subheader("Cảnh báo hạn")
    han = cb["han_nop_ho_so_sang_ten"]
    qua = [h for h in han if h["qua_han"]]
    sap = [h for h in han if not h["qua_han"]]
    a, b, c = st.columns(3)
    a.metric("Quá hạn nộp hồ sơ GCN", f"{len(qua)} khách")
    b.metric(f"Sắp hạn nộp hồ sơ GCN ({so_ngay} ngày)", f"{len(sap)} khách")
    c.metric(f"Mốc sắp tới ({so_ngay} ngày)", f"{len(cb['moc_sap_toi'])} mốc")
    if han:
        st.dataframe(pd.DataFrame([{
            "Tình trạng": "⛔ Quá hạn" if h["qua_han"] else "⏳ Sắp hạn", "Mã KH": h["ma_kh"], "Khách": h["ho_ten"],
            "Hạn nộp hồ sơ": D.ngay_vn(h["han_nop"]),
            "Số ngày": f"quá {-h['so_ngay_con_lai']} ngày" if h["qua_han"] else f"còn {h['so_ngay_con_lai']} ngày"}
            for h in han]), hide_index=True, use_container_width=True)
    if cb["moc_sap_toi"]:
        with st.expander(f"Các mốc sắp tới trong {so_ngay} ngày"):
            st.dataframe(pd.DataFrame([{"Ngày": D.ngay_vn(m["ngay"]), "Mã KH": m["ma_kh"], "Khách": m["ho_ten"],
                                        "Mốc": m["ten_buoc"], "Loại ngày": m["loai_ngay"]} for m in cb["moc_sap_toi"]]),
                         hide_index=True, use_container_width=True)
    st.caption("Hạn thanh toán từng đợt: [chưa có dữ liệu] trong CSDL.")

st.subheader("Danh sách khách")
f1, f2 = st.columns([2, 3])
tu = f1.text_input("Tìm theo tên, mã khách hoặc mã căn", placeholder="vd: KH020, Yến, TCO-2709")
loc = f2.multiselect("Trạng thái", list(TRANG_THAI_NHAN), default=list(TRANG_THAI_NHAN))
if tu.strip():
    from db import truy_van as q
    ma_tim = {r["ma_kh"] for r in q.tim_khach(tu)}
    ds_loc = [r for r in ds if r["ma_kh"] in ma_tim]
else:
    ds_loc = ds
ds_loc = [r for r in ds_loc if r["trang_thai"] in loc]

bang = pd.DataFrame([{
    "Mã KH": r["ma_kh"], "Khách": r["ho_ten"], "Căn": r["ma_can"], "Trạng thái": TRANG_THAI_NHAN[r["trang_thai"]],
    "Bước hiện tại": r["buoc_dang_dung"], "Mốc đã xong": r["pt_moc"], "Đã nộp tiền": r["pt_tien"],
    "Giá trị HĐMB": D.tien(r["gia_tri_hdmb"]), "Ngân hàng": r["ngan_hang"] or "—"} for r in ds_loc])
chon = st.dataframe(
    bang, hide_index=True, use_container_width=True, on_select="rerun", selection_mode="single-row",
    column_config={
        "Mốc đã xong": st.column_config.ProgressColumn("Mốc đã xong", format="%d%%", min_value=0, max_value=100,
                                                       help="Số mốc đã xong / 6 mốc (giữ chỗ → nhận GCN)"),
        "Đã nộp tiền": st.column_config.ProgressColumn("Đã nộp tiền", format="%.1f%%", min_value=0, max_value=100,
                                                       help="Tổng các đợt đã nộp / giá trị HĐMB"),
    })
st.caption(f"{len(ds_loc)}/{len(ds)} khách. Bấm vào một dòng để xem chi tiết.")

hang = chon.selection.rows if chon and chon.selection else []
if hang:
    ma = bang.iloc[hang[0]]["Mã KH"]
    ct = D.chi_tiet(ma)
    td = ct["tien_do"]
    st.divider()
    t1, t2 = st.columns([4, 1])
    t1.subheader(f"{ma} – {td['ho_ten']} (căn {td['ma_can']})")
    if t2.button("Hỏi về khách này", icon=":material/chat:", use_container_width=True):
        st.session_state["cau_dien_san"] = f"{ma} "
        st.switch_page("trang/hoi_dap.py")
    tt = td["tinh_trang_tai_ngay_chot"]
    st.markdown(f"**{tt['trang_thai_ho_so']}** – {tt['buoc_dang_dung'] or ''}")
    if tt.get("ly_do_vuong"):
        st.warning(f"**Vướng:** {tt['ly_do_vuong']}\n\n**Cần làm:** {tt.get('viec_can_lam') or '[chưa có dữ liệu]'}",
                   icon="⚠️")
    k1, k2 = st.columns(2)
    with k1:
        st.markdown("**Các mốc**")
        st.dataframe(pd.DataFrame([{
            "Mốc": m["ten_buoc"], "Trạng thái": m["trang_thai"], "Ngày thực tế": D.ngay_vn(m["ngay_thuc_te"]),
            "Ngày dự kiến": D.ngay_vn(m["ngay_du_kien"]), "Hạn nộp": D.ngay_vn(m.get("han_nop")),
            "Số giấy": m["so_giay"]} for m in td["moc"]]), hide_index=True, use_container_width=True)
    with k2:
        tt_ = ct["thanh_toan"]
        st.markdown(f"**Thanh toán** – {tt_['so_hdmb']}: đã nộp {D.tien(tt_['tong_da_nop'])} đ, "
                    f"còn {D.tien(tt_['con_phai_nop'])} đ")
        st.dataframe(pd.DataFrame([{"Đợt": d["ten_dot"], "Tỷ lệ": f"{d['ty_le'] * 100:g}%" if d["ty_le"] else "",
                                    "Số tiền": D.tien(d["so_tien"]), "Đã nộp": "✅" if d["da_nop"] else "—"}
                                   for d in tt_["dot"]]), hide_index=True, use_container_width=True)
    k3, k4 = st.columns(2)
    with k3:
        st.markdown("**Hợp đồng**")
        st.dataframe(pd.DataFrame([{"Loại": {"giu_cho": "Giữ chỗ", "dat_coc": "Đặt cọc", "hdmb": "HĐMB"}[h["loai"]],
                                    "Số": h["so_hieu"], "Ngày ký": D.ngay_vn(h["ngay_ky"]),
                                    "Giá trị": D.tien(h["gia_tri"])} for h in ct["hop_dong"]["hop_dong"]]),
                     hide_index=True, use_container_width=True)
    with k4:
        v = ct["khoan_vay"]
        st.markdown("**Khoản vay**")
        if v["co_vay"]:
            kv = v["khoan_vay"]
            st.markdown(f"{kv['ngan_hang']} – tỷ lệ {kv['ty_le_vay'] * 100:g}% – {D.tien(kv['so_tien_vay'])} đ")
        else:
            st.markdown("Không vay ngân hàng")
    with st.expander(f"Giấy tờ đã có ({len(ct['giay'])})"):
        st.dataframe(pd.DataFrame([{"Giai đoạn": g["giai_doan"], "Đợt": g["dot"] or "", "Giấy": g["loai_giay"],
                                    "Ngày": D.ngay_vn(g["ngay_giay"]), "Đường dẫn": g["duong_dan"]} for g in ct["giay"]]),
                     hide_index=True, use_container_width=True)
