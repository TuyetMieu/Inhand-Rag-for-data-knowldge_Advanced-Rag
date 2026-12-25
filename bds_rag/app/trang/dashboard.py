import datetime as dt

import altair as alt
import pandas as pd
import streamlit as st

from app import dieu_khien as K
from app import du_lieu as D
from app import he_thong as H
from app.chung import TRANG_THAI_NHAN
from rag import cai_dat as CD

MAU_SERIES = "#257de0"
BUOC = ["Chưa giữ chỗ", "Giữ chỗ", "Đặt cọc", "Ký HĐMB", "Bàn giao", "Nộp hồ sơ sang tên", "Nhận GCN"]


@st.cache_data(ttl=10, show_spinner=False)
def _dich_vu():
    return H.dich_vu()


@st.cache_data(ttl=10, show_spinner=False)
def _tai_nguyen():
    return H.tai_nguyen()


def ty(n):
    return f"{n / 1e9:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " tỷ"


st.title("Dashboard nhân viên")
ds = D.tong_quan()
cs = D.chi_so(ds)
tab_tq, tab_sua, tab_ts, tab_ht, tab_nk = st.tabs(
    ["Tổng quan", "Sửa dữ liệu khách", "Thông số", "Hệ thống và nạp lại", "Nhật ký"])

with tab_tq:
    a, b, c, d = st.columns(4)
    a.metric("Khách hàng", cs["so_khach"])
    tt = cs["theo_trang_thai"]
    b.metric("✅ Đã hoàn tất", tt.get("Đã hoàn tất", 0))
    c.metric("🔄 Đang làm", tt.get("Đang làm", 0))
    d.metric("⚠️ Bị vướng", tt.get("Bị vướng", 0))
    a, b = st.columns(2)
    c, d = st.columns(2)
    a.metric("Tổng giá trị HĐMB", ty(cs["tong_hdmb"]), help=f"{D.tien(cs['tong_hdmb'])} đồng")
    b.metric("Đã thu", ty(cs["da_thu"]), help=f"{D.tien(cs['da_thu'])} đồng "
             f"({cs['da_thu'] / cs['tong_hdmb'] * 100:.1f}% tổng HĐMB)")
    c.metric("Còn phải thu", ty(cs["con_phai_thu"]), help=f"{D.tien(cs['con_phai_thu'])} đồng")
    d.metric("Khách vay ngân hàng", f"{cs['so_vay']} khách", help=f"Tổng tiền vay {D.tien(cs['tong_vay'])} đồng")

    st.subheader("Khách đang ở mốc nào")
    dem = pd.DataFrame({"Mốc gần nhất đã xong": BUOC, "Số khách": [sum(1 for r in ds if r["so_moc_xong"] == i)
                                                                 for i in range(len(BUOC))]})
    dem = dem[dem["Số khách"] > 0]
    bieu_do = alt.Chart(dem).mark_bar(color=MAU_SERIES, cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=36).encode(
        x=alt.X("Mốc gần nhất đã xong:N", sort=BUOC, axis=alt.Axis(labelAngle=0, title=None)),
        y=alt.Y("Số khách:Q", axis=alt.Axis(tickMinStep=1, grid=True, gridColor="#e7e7e7")),
        tooltip=["Mốc gần nhất đã xong", "Số khách"])
    nhan = bieu_do.mark_text(dy=-8, color="#666666").encode(text="Số khách:Q")
    st.altair_chart((bieu_do + nhan).properties(height=260), use_container_width=True)

    st.subheader("Tiến độ từng khách")
    sx = st.segmented_control("Sắp xếp", ["Mã khách", "Mốc ít nhất trước", "Tiền đã nộp ít nhất trước"],
                              default="Mã khách")
    key = {"Mốc ít nhất trước": lambda r: (r["pt_moc"], r["ma_kh"]),
           "Tiền đã nộp ít nhất trước": lambda r: (r["pt_tien"] or 0, r["ma_kh"])}.get(sx, lambda r: r["ma_kh"])
    st.dataframe(pd.DataFrame([{
        "Mã KH": r["ma_kh"], "Khách": r["ho_ten"], "Trạng thái": TRANG_THAI_NHAN[r["trang_thai"]],
        "Mốc đã xong": r["pt_moc"], "Đã nộp tiền": r["pt_tien"], "Đã nộp đến đợt": r["da_nop_den_dot"],
        "Còn phải nộp": D.tien(r["con_phai_nop"]), "Giấy tờ": r["so_giay"], "Vướng": r["ly_do_vuong"] or ""}
        for r in sorted(ds, key=key)]), hide_index=True, use_container_width=True, height=420,
        column_config={
            "Mốc đã xong": st.column_config.ProgressColumn(format="%d%%", min_value=0, max_value=100,
                                                           help="Số mốc đã xong / 6 mốc"),
            "Đã nộp tiền": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=100,
                                                           help="Tổng các đợt đã nộp / giá trị HĐMB")})


with tab_ht:
    cot = st.columns(3)
    for col, dv in zip(cot, _dich_vu()):
        with col.container(border=True):
            st.markdown(f"{'🟢' if dv['ok'] else '🔴'} **{dv['ten']}** – {'đang chạy' if dv['ok'] else 'không kết nối được'}")
            st.caption(dv["chi_tiet"])
    tn = _tai_nguyen()
    a, b = st.columns(2)
    a.metric("RAM còn trống", f"{tn['ram_trong_gb']} / {tn['ram_tong_gb']} GB".replace(".", ","))
    if tn["gpu_dung_mb"] is not None:
        b.metric("GPU đang dùng", f"{tn['gpu_dung_mb'] / 1024:.1f} / {tn['gpu_tong_mb'] / 1024:.1f} GB".replace(".", ","))

    st.markdown("**Nạp lại dữ liệu**")
    st.caption("Chạy nền, mỗi lúc một việc. Nạp lại CSDL: đọc lại Excel nguồn (vài giây). Cắt và nhúng lại: cắt toàn bộ "
               "hồ sơ + luật rồi chỉ nhúng đoạn mới hoặc đã đổi (lâu nếu dữ liệu đổi nhiều; hỏi đáp chậm lại trong lúc "
               "chạy vì dùng chung GPU).")
    a, b = st.columns(2)
    for col, (ten, (nhan, _)) in zip((a, b), K.VIEC.items()):
        if col.button(nhan, key=f"viec_{ten}", disabled=K.viec_nen()["trang_thai"] == "dang_chay",
                      icon=":material/sync:"):
            K.chay_nen(ten)
            st.rerun()

    @st.fragment(run_every=3)
    def trang_thai_viec():
        v = K.viec_nen()
        if not v["ten"]:
            st.caption("Chưa chạy việc nào từ khi mở ứng dụng.")
            return
        ten = K.VIEC[v["ten"]][0]
        giay = (v["ket_thuc"] or __import__("time").time()) - v["bat_dau"]
        if v["trang_thai"] == "dang_chay":
            st.info(f"⚙️ Đang chạy: {ten} · {giay:.0f} giây")
        elif v["trang_thai"] == "xong":
            st.success(f"✅ Xong: {ten} · {giay:.0f} giây")
        else:
            st.error(f"⛔ Lỗi: {ten} – {v['loi']}")
        if v["nhat_ky"]:
            with st.expander("Nhật ký chạy"):
                st.code(v["nhat_ky"], language=None)

    trang_thai_viec()

with tab_sua:
    st.caption("Sửa mốc tiến độ, trạng thái hồ sơ và đợt đã nộp. Thay đổi được ghi vào file Excel nguồn "
               "(dataset/Data/Du_lieu_mau_100_final.xlsx) rồi nạp lại CSDL, nên Excel và CSDL luôn khớp nhau. "
               "Mỗi lần lưu được ghi vào Nhật ký.")
    khach = {r["ma_kh"]: f"{r['ma_kh']} – {r['ho_ten']}" for r in ds}
    ma = st.selectbox("Khách", list(khach), format_func=khach.get, index=None, placeholder="Chọn khách")
    if ma:
        if K.excel_dang_mo():
            st.error("File Excel nguồn đang mở ở chương trình khác: đóng file trước khi sửa.", icon="🔒")
        cu = K.doc(ma)
        with st.form(f"sua_{ma}"):
            moi = {}
            st.markdown("**Mốc tiến độ**")
            c = st.columns(2)
            for i, t in enumerate(["Ngày dự kiến bàn giao", "Ngày bàn giao", "Ngày nộp hồ sơ dự kiến",
                                   "Ngày nộp hồ sơ sang tên", "Ngày nhận GCN dự kiến", "Ngày nhận GCN"]):
                moi[t] = c[i % 2].date_input(t, cu.get(t), format="DD/MM/YYYY", min_value=dt.date(2024, 1, 1),
                                             max_value=dt.date(2030, 12, 31))
            c = st.columns(2)
            moi["Số hồ sơ đăng ký biến động"] = c[0].text_input("Số hồ sơ đăng ký biến động",
                                                                  cu.get("Số hồ sơ đăng ký biến động") or "")
            moi["Số GCN mới"] = c[1].text_input("Số GCN mới", cu.get("Số GCN mới") or "")
            st.markdown("**Thanh toán và trạng thái hồ sơ**")
            c = st.columns(2)
            moi["Đã nộp đến đợt"] = c[0].number_input("Đã nộp đến đợt", 0, 5, int(cu.get("Đã nộp đến đợt") or 0))
            nh = cu.get("Nhóm trạng thái")
            moi["Nhóm trạng thái"] = c[1].selectbox("Nhóm trạng thái", K.NHOM_TRANG_THAI,
                                                    index=K.NHOM_TRANG_THAI.index(nh) if nh in K.NHOM_TRANG_THAI else 1)
            for t in ["Trạng thái hồ sơ", "Bước đang dừng", "Lý do vướng", "Việc cần làm để tiếp tục",
                      "Ghi chú ngày nộp hồ sơ"]:
                moi[t] = st.text_input(t, cu.get(t) or "")
            ly_do = st.text_input("Lý do sửa (ghi vào nhật ký)")
            luu = st.form_submit_button("Lưu vào Excel và nạp lại CSDL", type="primary", icon=":material/save:")
        if luu:
            moi = {k: (v.strip() if isinstance(v, str) else v) for k, v in moi.items()}
            try:
                with st.spinner("Đang ghi Excel và nạp lại CSDL…"):
                    doi = K.sua(ma, moi, ly_do=ly_do.strip())
            except K.ExcelDangMo as e:
                st.error(str(e), icon="🔒")
            except Exception as e:
                st.error(f"Không lưu được: {type(e).__name__}: {e}")
            else:
                if doi:
                    st.success(f"Đã lưu {len(doi)} thay đổi của {ma} và nạp lại CSDL.")
                    st.dataframe(pd.DataFrame([{"Trường": x["truong"], "Cũ": x["cu"], "Mới": x["moi"]} for x in doi]),
                                 hide_index=True)
                else:
                    st.info("Không có gì thay đổi.")

with tab_ts:
    ts = CD.lay()
    st.caption("Có hiệu lực ngay với câu hỏi tiếp theo, không cần khởi động lại. Lưu ở data/cai_dat.json "
               "(và chép vào bảng cau_hinh mỗi lần nạp lại CSDL).")
    with st.form("thong_so"):
        ngay = st.date_input(CD.MO_TA["ngay_tham_chieu"], dt.date.fromisoformat(ts["ngay_tham_chieu"]),
                             min_value=dt.date(2025, 1, 1), max_value=D.ngay_chot(), format="DD/MM/YYYY",
                             help="Không chọn được sau ngày chốt dữ liệu: sau ngày đó bộ dữ liệu chưa có.")
        c = st.columns(2)
        so_ngay = c[0].number_input(CD.MO_TA["so_ngay_canh_bao"], 1, 365, int(ts["so_ngay_canh_bao"]))
        che_do = c[1].radio(CD.MO_TA["che_do_mac_dinh"], ["day_du", "thang"],
                            index=0 if ts["che_do_mac_dinh"] == "day_du" else 1, horizontal=True,
                            format_func={"day_du": "Đầy đủ (có tự kiểm)", "thang": "Nhanh"}.get)
        c = st.columns(2)
        tim_lai = c[0].number_input(CD.MO_TA["toi_da_tim_lai"], 0, 5, int(ts["toi_da_tim_lai"]))
        sinh_lai = c[1].number_input(CD.MO_TA["toi_da_sinh_lai"], 0, 5, int(ts["toi_da_sinh_lai"]))
        if st.form_submit_button("Lưu thông số", type="primary", icon=":material/save:"):
            CD.luu({"ngay_tham_chieu": ngay.isoformat(), "so_ngay_canh_bao": int(so_ngay), "che_do_mac_dinh": che_do,
                    "toi_da_tim_lai": int(tim_lai), "toi_da_sinh_lai": int(sinh_lai)})
            st.toast("Đã lưu thông số")
    if st.button("Về mặc định", icon=":material/restart_alt:"):
        CD.luu(CD.MAC_DINH)
        st.rerun()

with tab_nk:
    st.markdown("**Câu hỏi gần đây**")
    hd = K.cau_hoi_gan_day(50)
    if hd:
        st.dataframe(pd.DataFrame([{
            "Thời gian": x["thoi_gian"].replace("T", " ")[:16], "Câu hỏi": x["cau_hoi"],
            "Chế độ": "Nhanh" if x["che_do"] == "thang" else "Đầy đủ", "Giây": x["giay"], "Lần gọi LLM": x["so_lan_llm"],
            "Tự kiểm": x["kiem_tra"] or "", "Số nguồn": x["so_nguon"], "Đính kèm": "📎" if x["co_dinh_kem"] else "",
            "Lỗi": x["loi"] or ""} for x in hd]), hide_index=True, use_container_width=True)
        tb = sum(x["giay"] or 0 for x in hd) / len(hd)
        st.caption(f"{len(hd)} câu gần nhất · trung bình {tb:.0f} giây/câu")
    else:
        st.caption("Chưa có câu hỏi nào.")
    st.markdown("**Nhật ký sửa dữ liệu**")
    sk = K.nhat_ky_sua(50)
    if sk:
        st.dataframe(pd.DataFrame([{"Thời gian": x["thoi_gian"].replace("T", " ")[:16], "Khách": x["ma_kh"],
                                    "Người sửa": x["nguoi"], "Lý do": x["ly_do"],
                                    "Thay đổi": "; ".join(f"{d['truong']}: {d['cu']} → {d['moi']}" for d in x["thay_doi"])}
                                   for x in sk]), hide_index=True, use_container_width=True)
    else:
        st.caption("Chưa có lần sửa nào.")
