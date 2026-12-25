import streamlit as st

TRANG_THAI_NHAN = {"Đã hoàn tất": "✅ Đã hoàn tất", "Đang làm": "🔄 Đang làm", "Bị vướng": "⚠️ Bị vướng"}


@st.cache_resource(show_spinner="Đang nạp mô hình tìm kiếm (BGE-M3, reranker) và đồ thị hỏi đáp…")
def do_thi(che_do="day_du"):
    from rag import tim_kiem as T
    from rag.graph import dung_do_thi
    T._bge()
    T._rr()
    return dung_do_thi(che_do)


@st.cache_resource
def bat_hang_doi():
    from app.hang_doi import khoi_dong
    return khoi_dong()
