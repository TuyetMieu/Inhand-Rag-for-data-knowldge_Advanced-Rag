import datetime as dt
import re
import sys
import time

from dien_ho_so import tim_noi_dung as T

NAY = dt.date(2026, 12, 25)
CAU = [
    ("chậm bàn giao nhà thì bên bán bị phạt thế nào", r"Lãi chậm bàn giao", ("KH001", "KH044")),
    ("giao nhà trễ bao lâu thì khách được bỏ hợp đồng lấy lại tiền", r"Quyền chấm dứt: chậm quá", ("KH003", "KH012")),
    ("vi phạm hợp đồng thì mức phạt bao nhiêu phần trăm", r"Mức phạt vi phạm[^\n]*\d", ("KH004", "KH031")),
    ("tranh chấp thì đưa ra tòa nào", r"(?i)cơ quan/tòa án/trọng tài được lựa chọn", ("KH003", "KH024")),
    ("ngân hàng bảo lãnh cho người mua như thế nào", r"Bảo lãnh ngân hàng \(Điều 26", ("KH001", "KH006")),
    ("phí quản lý hàng tháng bao nhiêu một mét", r"Phí quản lý/vận hành; Đơn giá", ("KH001", "KH025")),
    ("gửi ô tô mỗi tháng mất bao nhiêu", r"Phí gửi xe; Đơn giá", ("KH003", "KH046")),
    ("tường trần sàn được bảo hành mấy tháng", r"Tường, trần, sàn hoàn thiện; Thời hạn", ("KH001", "KH007")),
    ("trường hợp nào không được bảo hành", r"KHÔNG THUỘC PHẠM VI BẢO HÀNH", ("KH012", "KH050")),
    ("muốn báo hỏng cần sửa thì làm các bước nào", r"QUY TRÌNH TIẾP NHẬN VÀ XỬ LÝ BẢO HÀNH", ("KH001", "KH032")),
    ("sàn nhà lát bằng gì, hãng nào", r"Hạng mục: Sàn;", ("KH001", "KH043")),
    ("hết hàng thiết bị thì chủ đầu tư được đổi loại khác không", r"không còn được sản xuất, hết hàng", ("KH024", "KH047")),
    ("không mua nữa thì tiền giữ chỗ có được trả lại không", r"tự nguyện rút yêu cầu giữ chỗ", ("KH001", "KH023")),
    ("có được nhường suất giữ chỗ cho người khác không", r"Không chuyển giao quyền giữ chỗ", ("KH004", "KH038")),
    ("thuế và lệ phí bên nào chịu", r"THUẾ, PHÍ VÀ CHI PHÍ LIÊN QUAN", ("KH044", "KH048")),
    ("bao lâu sau khi nhận nhà thì chủ đầu tư nộp hồ sơ làm sổ", r"(?i)Thời hạn nộp hồ sơ cấp Giấy chứng nhận", ("KH003", "KH033")),
    ("rủi ro hư hỏng căn nhà tính cho ai kể từ lúc nào", r"Rủi ro và trách nhiệm quản lý tài sản", ("KH006", "KH042")),
    ("hợp đồng mua bán làm mấy bản, mỗi bên giữ mấy bản", r"được lập thành \d+ bản có giá trị như nhau; Bên A giữ", ("KH003", "KH004")),
    ("ưu đãi có được cộng dồn không", r"(?i)cộng dồn", ("KH012", "KH037")),
    ("diện tích thực tế lệch so với hợp đồng thì xử lý sao", r"(?i)(?:sai lệch|chênh lệch) diện tích", ("KH025", "KH046")),
]


def _vector(jina):
    import hashlib
    import tempfile
    from pathlib import Path
    import numpy as np
    from luat_rag.kho import MaHoa
    m, g = MaHoa("cuda"), Path(tempfile.gettempdir()) / "do_tim_noi_dung"
    g.mkdir(exist_ok=True)

    def f(cau, ds, tt):
        tep = g / (hashlib.sha1("".join(x["id"] for x in ds).encode()).hexdigest() + ".npy")
        if tep.exists():
            v = np.load(tep)
        else:
            v = m._nhung([f"title: {x['ten']} | text: {x['chu']}" for x in ds], 8)
            np.save(tep, v)
        v, d = v @ m._nhung([f"task: search result | query: {cau}"], 1)[0], {}
        for th in (tt, [int(i) for i in np.argsort(-v)[:T.LAY]]):
            for h, i in enumerate(th):
                d[i] = d.get(i, 0) + 1 / (60 + h)
        ra = sorted(d, key=lambda i: -d[i])[:T.LAY]
        return T.xep_jina(cau, ds, ra) if jina else ra
    return f


if __name__ == "__main__":
    cach = sys.argv[1]
    xep = _vector(cach.endswith("jina")) if cach.startswith("vector") else T.xep_jina if cach == "jina" else None
    if len(sys.argv) > 2:
        i, n = map(int, sys.argv[2].split("/"))
        CAU = CAU[i - 1::n]
    hang, lau, thieu = [], [], []
    for cau, mau, ds_kh in CAU:
        for ma in ds_kh:
            dung = {x["id"] for x in T.doan_cua(ma, NAY) if re.search(mau, x["chu"])}
            if not dung:
                thieu.append((ma, cau))
                continue
            t = time.perf_counter()
            ra = T.tim(ma, f"{ma} {cau}", NAY, jina=False, xep=xep)
            lau.append(time.perf_counter() - t)
            h = next((i for i, x in enumerate(ra, 1) if re.search(mau, x["chu"])), 99)
            hang.append((h, ma, cau))
    n = len(hang)
    print(f"{cach}: {n} câu; " + ", ".join(f"đạt@{k} {sum(h <= k for h, *_ in hang)}/{n}" for k in (1, 3, 6)) + f"; MRR {sum(1 / h for h, *_ in hang if h < 99) / n:.3f}; giữa {sorted(lau)[n // 2] * 1000:.0f} ms")
    print("  hạng:", [h for h, *_ in hang])
    print("  trượt:", [(m, c) for h, m, c in hang if h == 99])
    if thieu:
        print("  không có đáp án trong giấy:", thieu)
