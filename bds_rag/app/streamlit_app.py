import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st

st.set_page_config(page_title="Trợ lý hồ sơ BĐS", page_icon=":material/apartment:", layout="wide")

trang = st.navigation([
    st.Page("trang/hoi_dap.py", title="Hỏi đáp", icon=":material/chat:", default=True),
    st.Page("trang/tien_do.py", title="Tiến độ khách", icon=":material/timeline:"),
    st.Page("trang/tai_lieu.py", title="Tải tài liệu", icon=":material/upload_file:"),
    st.Page("trang/dashboard.py", title="Dashboard nhân viên", icon=":material/dashboard:"),
])

try:
    from app.du_lieu import ngay_chot
    import datetime as _dt

    from rag.cai_dat import lay as _cai_dat
    st.sidebar.caption(f"Ngày chốt dữ liệu (\"hôm nay\" của bộ dữ liệu): **{ngay_chot():%d/%m/%Y}**")
    _ntc = _dt.date.fromisoformat(_cai_dat()["ngay_tham_chieu"])
    if _ntc != ngay_chot():
        st.sidebar.warning(f"Hỏi đáp đang tính theo ngày tham chiếu **{_ntc:%d/%m/%Y}** (đổi ở Dashboard > Thông số)",
                           icon="📅")
except Exception as e:
    st.sidebar.error(f"Không đọc được CSDL: {type(e).__name__}. Kiểm tra PostgreSQL đã chạy chưa.")
st.sidebar.caption("Thông tin pháp lý chỉ để tham khảo, dựa trên các văn bản có trong kho.")

trang.run()
