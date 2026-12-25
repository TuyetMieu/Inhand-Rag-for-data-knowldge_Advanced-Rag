import time
import uuid

import streamlit as st

from app import hang_doi as Q
from app import nguon as N
from app.chung import bat_hang_doi, do_thi

DUOI = ["docx", "pdf", "xlsx", "png", "jpg", "jpeg", "tif", "tiff", "bmp", "webp"]
NHAN_TT = {"cho_xu_ly": "⏳ chờ xử lý", "dang_xu_ly": "⚙️ đang đọc chữ (OCR nếu là ảnh)", "cho_duyet": "📝 chờ duyệt",
           "cho_nap": "⏳ chờ nạp kho", "dang_nap": "⚙️ đang nạp kho", "da_nap": "✅ đã duyệt, đã nạp kho",
           "tu_choi": "✖️ đã từ chối", "loi": "⛔ lỗi"}

NHAN_NUT = {
    "bat_dau": "Bắt đầu", "rewrite": "Viết lại câu hỏi cho rõ", "plan": "Lập kế hoạch tra cứu",
    "clarify": "Câu hỏi chưa rõ – hỏi lại", "tool_db": "Tra CSDL tiến độ", "tool_hoso": "Tìm trong hồ sơ khách",
    "tool_luat": "Tìm trong kho luật", "rerank": "Xếp hạng lại kết quả", "expand": "Lấy thêm đoạn liền kề",
    "grade": "Chấm xem nguồn đã đủ chưa", "lap_tim": "Nguồn chưa đủ – tìm thêm", "generate": "Viết câu trả lời",
    "check": "Tự kiểm số liệu, trích dẫn, căn cứ luật", "sua_loi": "Sửa lỗi bộ kiểm phát hiện",
    "lam_lai": "Làm lại từ đầu", "finalize": "Hoàn tất"}
GOI_Y_CHUNG = ["KH001 đóng cọc vậy có đúng luật không?", "Trong 30 ngày tới những khách nào phải nộp hồ sơ sang tên?",
               "Lệ phí trước bạ nhà, đất là bao nhiêu phần trăm?"]


def goi_y_khach(ma):
    return [f"{ma} đang ở bước nào và bước tiếp theo là gì?", f"{ma} đã đóng đến đợt mấy, còn phải nộp bao nhiêu?",
            f"Hồ sơ {ma} đang vướng gì và cần làm gì tiếp?"]


def ve_nguon(i, c):
    if c["loai"] == "tam":
        st.markdown(f"**[{c['ma']}]** {c.get('nhan', '')}")
        return
    if c["loai"] == "db":
        args = ", ".join(f"{k}={v}" for k, v in (c.get("args") or {}).items())
        st.markdown(f"**[{c['ma']}]** CSDL tiến độ – `{c['ham']}({args})`")
        if c.get("nguon"):
            st.caption("Gốc Excel: " + "; ".join(c["nguon"])[:300])
        return
    kho = "luat" if c["loai"] == "luat" else "hoso"
    d = N.doan(kho, c["chunk_id"]) if c.get("chunk_id") else None
    st.markdown(f"**[{c['ma']}]** {c.get('nhan', '')}")
    if not d:
        st.caption("Không đọc được đoạn nguồn trong kho.")
        return
    with st.popover("Xem đoạn trích", use_container_width=False):
        st.text(d.get("text", "")[:3000])
    if kho == "luat":
        p = N.file_luat(d.get("file"))
        if p and d.get("trang_tu") and st.toggle(f"Xem trang {d['trang_tu']} bản gốc", key=f"pdf_{i}_{c['ma']}"):
            anh = N.anh_trang_pdf(p, int(d["trang_tu"]))
            st.image(anh, caption=f"{d.get('file')} – trang {d['trang_tu']}") if anh else st.caption("Không mở được.")
    else:
        p = N.file_hoso(d.get("duong_dan"))
        if p and st.toggle("Tải giấy tờ gốc", key=f"hs_{i}_{c['ma']}"):
            try:
                with open(N.duong_dan_dai(p), "rb") as f:
                    st.download_button("Tải về", f.read(), file_name=p.replace("\\", "/").rsplit("/", 1)[-1],
                                       key=f"tai_{i}_{c['ma']}")
            except OSError as e:
                st.caption(f"Không mở được file: {type(e).__name__}")


@st.fragment(run_every=2)
def the_tep(vid):
    v = Q.lay(vid)
    if not v:
        return
    t = v["truong"] or {}
    st.markdown(f"📎 **{v['ten_file']}** – {NHAN_TT.get(v['trang_thai'], v['trang_thai'])}")
    if v["trang_thai"] == "cho_duyet":
        chu = "\n".join(k["text"] for k in v["khoi"] or [])
        st.caption(f"Đọc được {len(chu):,} ký tự".replace(",", ".")
                   + (f" (OCR, tin cậy {v['tin_cay']:.0f}/100)" if v["nguon_chu"] == "ocr" and v["tin_cay"] else "")
                   + f" · đoán: khách {t.get('ma_kh') or '?'}, giấy «{t.get('ten_giay') or '?'}»"
                   + (f", ngày {t['ngay_giay'][8:]}/{t['ngay_giay'][5:7]}/{t['ngay_giay'][:4]}" if t.get("ngay_giay") else ""))
        st.caption("Đã hỏi được về giấy này trong cuộc trò chuyện (nguồn [T…], chưa duyệt). Duyệt thì giấy vào kho chung.")
        a, b = st.columns(2)
        if a.button("Duyệt nhanh", key=f"dn_{vid}", icon=":material/check:", disabled=not t.get("ma_kh"),
                    help="Nạp vào kho với thông tin hệ thống đoán; muốn sửa thì sang trang Tải tài liệu"):
            Q.duyet(vid, {k: t.get(k) for k in ("ma_kh", "ten_giay", "ngay_giay")}, v["khoi"])
        b.page_link("trang/tai_lieu.py", label="Soát và sửa ở trang Tải tài liệu", icon=":material/edit:")
    elif v["trang_thai"] == "da_nap":
        kq = v["ket_qua"] or {}
        st.caption(f"Đã nạp {kq.get('so_doan', '?')} đoạn vào kho hồ sơ của {kq.get('ma_kh', '')}.")
    elif v["trang_thai"] == "loi":
        st.caption(v["loi"] or "")


def tai_lieu_tam():
    out = []
    for v in Q.ds(["cho_duyet", "cho_nap", "dang_nap"], phien=st.session_state.phien):
        out.append({"ten": (v["truong"] or {}).get("ten_giay") or v["ten_file"], "viec_id": v["id"],
                    "text": "\n".join(k["text"] for k in v["khoi"] or [])})
    return out


def ve_tra_loi(i, m):
    st.markdown(m["answer"])
    ck = m.get("check") or {}
    if ck and not ck.get("ok", True):
        st.warning("**Phần chưa xác minh được** (bộ tự kiểm vẫn thấy lỗi sau khi sửa tối đa):\n\n"
                   + "\n".join(f"- {x}" for x in ck.get("loi", [])), icon="⚠️")
    if m.get("cits"):
        with st.expander(f"Nguồn ({len(m['cits'])})"):
            for c in m["cits"]:
                ve_nguon(i, c)
        if any(c["loai"] == "luat" for c in m["cits"]):
            st.caption("Thông tin pháp lý chỉ để tham khảo, dựa trên các văn bản có trong kho; khi có tranh chấp cần "
                       "luật sư xem lại.")
    with st.expander(f"Các bước agent · {m['giay']:.0f} giây · {m['llm']} lần gọi LLM"):
        st.markdown("\n".join(f"- {x}" for x in m.get("trace") or []))


bat_hang_doi()
st.title("Hỏi đáp")
if "phien" not in st.session_state:
    st.session_state.phien = uuid.uuid4().hex[:12]
    st.session_state.tin = []
from rag import cai_dat as CD

TS = CD.lay()
nhanh = st.sidebar.toggle("Chế độ nhanh", value=TS["che_do_mac_dinh"] == "thang",
                          help="Bỏ bước chấm nguồn và tự kiểm: nhanh hơn nhưng không kiểm số liệu, căn cứ luật")
che_do = "thang" if nhanh else "day_du"
if st.sidebar.button("Cuộc hội thoại mới", icon=":material/add_comment:"):
    st.session_state.phien = uuid.uuid4().hex[:12]
    st.session_state.tin = []
    st.rerun()

for i, m in enumerate(st.session_state.tin):
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            if m.get("text"):
                st.markdown(m["text"])
            for vid in m.get("tep") or []:
                the_tep(vid)
        else:
            ve_tra_loi(i, m)

ma_dien = (st.session_state.pop("cau_dien_san", "") or "").strip()
goi_y = goi_y_khach(ma_dien) if ma_dien else (GOI_Y_CHUNG if not st.session_state.tin else [])
chon = st.pills("Gợi ý", goi_y, key=f"goi_y_{len(st.session_state.tin)}_{ma_dien}") if goi_y else None
vao = st.chat_input("Hỏi bất cứ điều gì về khách, hồ sơ, luật… (có thể đính kèm ảnh, PDF, Word)",
                    accept_file="multiple", file_type=DUOI)
cau = (vao.text.strip() if vao and vao.text else "") or chon
tep = [Q.them(f.getvalue(), f.name, nguon="chat", phien=st.session_state.phien) for f in (vao.files if vao else [])]
if tep and not cau:
    st.session_state.tin.append({"role": "user", "text": "", "tep": tep})
    st.rerun()

if cau:
    st.session_state.tin.append({"role": "user", "text": cau, "tep": tep})
    with st.chat_message("user"):
        st.markdown(cau)
        for vid in tep:
            st.markdown(f"📎 {Q.lay(vid)['ten_file']}")
    with st.chat_message("assistant"):
        dang = [v for v in Q.ds(["cho_xu_ly", "dang_xu_ly"], phien=st.session_state.phien)]
        if dang:
            with st.spinner(f"Đang đọc {len(dang)} file đính kèm…"):
                han = time.time() + 180
                while Q.ds(["cho_xu_ly", "dang_xu_ly"], phien=st.session_state.phien) and time.time() < han:
                    time.sleep(1)
        app = do_thi(che_do)
        from rag import llm
        from rag.graph import hoi_tung_buoc
        n0, t0, kq = len(llm.THONG_KE), time.time(), None
        try:
            with st.status("Đang xử lý…", expanded=True) as trang_thai:
                for loai, nut, _ in hoi_tung_buoc(app, cau, thread_id=f"{che_do}_{st.session_state.phien}",
                                                  che_do=che_do, tai_lieu_tam=tai_lieu_tam(),
                                                  ngay_tham_chieu=TS["ngay_tham_chieu"]):
                    if loai == "buoc":
                        trang_thai.write(f"{NHAN_NUT.get(nut, nut)} · {time.time() - t0:.0f}s")
                        trang_thai.update(label=f"{NHAN_NUT.get(nut, nut)}…")
                    else:
                        kq = _
                trang_thai.update(label=f"Xong trong {time.time() - t0:.0f} giây", state="complete", expanded=False)
        except Exception as e:
            st.error(f"Không trả lời được: {type(e).__name__}: {e}. Kiểm tra LLM, Qdrant, PostgreSQL ở Dashboard.")
            loi_hoi = f"{type(e).__name__}: {e}"[:300]
        else:
            loi_hoi = None
        try:
            from app.dieu_khien import ghi_cau_hoi
            ck = (kq or {}).get("check") or {}
            ghi_cau_hoi(st.session_state.phien, cau, che_do, time.time() - t0, len(llm.THONG_KE) - n0,
                        ("đạt" if ck.get("ok") else "còn lỗi") if che_do == "day_du" and ck else
                        ("hỏi lại" if (kq or {}).get("clarify") else ""),
                        len((kq or {}).get("citations") or []), bool(tep), loi_hoi)
        except Exception:
            pass
        if kq is not None:
            st.session_state.tin.append({
                "role": "assistant", "answer": kq.get("answer") or kq.get("final") or "",
                "check": kq.get("check") if che_do == "day_du" else None,
                "cits": kq.get("citations") if isinstance(kq.get("citations"), list) and kq.get("citations")
                and isinstance(kq["citations"][0], dict) else [],
                "trace": kq.get("trace"), "giay": time.time() - t0, "llm": len(llm.THONG_KE) - n0})
            st.rerun()
