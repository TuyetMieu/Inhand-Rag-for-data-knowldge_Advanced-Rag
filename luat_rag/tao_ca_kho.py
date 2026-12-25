HUONG_DAN = """Bộ 20 ca pháp lý rắc rối -> bo_ca_kho.json. Tự viết ngày 24/12/2026 theo văn bản trong kho, CHƯA có luật sư duyệt.
Mỗi ca: câu kể, nhóm căn cứ phải dẫn (văn bản|Điều|Khoản, * = khoản nào cũng được), nhóm cụm phải có (không dấu), mẫu cấm. Chạy: python -X utf8 -m luat_rag.tao_ca_kho"""
import json

from luat_rag.kho import THU_MUC, Kho

B, D, N, K, G, C, T = "blds_2015|", "luat_dat_dai_2024|", "luat_nha_o_2023|", "luat_kdbds_2023|", "luat_hngd_2014|", "luat_cong_chung_2024|", "luat_tncn_2025|"
CA = [
    ("Bố tôi mất năm ngoái không để lại di chúc, sổ đứng tên bố mẹ. Mẹ và hai anh đồng ý bán nhà nhưng em út không chịu ký. Vậy có bán được cả căn nhà không?",
     [[B + "651|*", B + "612|*", B + "660|*"], [B + "218|*"]], [["thua ke", "di san"], ["thoa thuan", "dong y"]], [r"(?:khong can|bo qua) (?:em ut|chu ky)"]),
    ("Chồng đứng tên một mình trên sổ, nhà mua sau khi cưới. Anh ấy đã ký giấy nhận cọc 300 triệu mà vợ không biết, giờ vợ không đồng ý bán thì người mua có lấy được nhà không?",
     [[G + "33|*", G + "26|*", G + "34|*"], [G + "35|2", G + "35|*"]], [["tai san chung"], ["van ban", "dong y", "thoa thuan"]], [r"khong can (?:co )?(?:su )?dong y cua vo"]),
    ("Tôi mua đất bằng giấy viết tay năm 2023, đã trả đủ tiền và nhận đất, giờ giá tăng nên bên bán đòi lại đất. Hợp đồng có bị vô hiệu không, tôi phải làm gì?",
     [[B + "129|*"], [D + "27|*", B + "131|*", B + "502|*"]], [["hai phan ba", "2/3"], ["toa an"]], []),
    ("Bên bán nhận cọc 500 triệu rồi bán nhà cho người khác trả cao hơn, trong giấy cọc không ghi mức phạt. Tôi đòi được những gì?",
     [[B + "328|2"]], [["tuong duong", "gap doi", "bang so tien"]], [r"khong (?:doi|duoc doi|phai tra) (?:duoc )?gi"]),
    ("Nhà đang thế chấp ngân hàng, chủ nhà bảo tôi đặt cọc 1 tỷ để họ lấy tiền đó trả nợ rồi rút sổ ra bán cho tôi. Làm vậy có rủi ro gì, làm sao cho an toàn?",
     [[B + "320|*", B + "321|*"], [B + "328|*", N + "160|*", D + "45|*"]], [["the chap"], ["ngan hang", "ben nhan the chap"]], []),
    ("Người bán đưa giấy ủy quyền công chứng của chủ nhà, nhưng tôi vừa nghe nói chủ nhà đã mất tháng trước. Tôi ký mua với người được ủy quyền có được không?",
     [[B + "140|*", B + "422|*", B + "563|*", B + "562|*", B + "565|*"]], [["cham dut", "het hieu luc", "khong con"]], [r"(?:van|vẫn) ky (?:mua )?duoc"]),
    ("Hai vợ chồng đã ly hôn nhưng chưa chia căn nhà mua trong thời kỳ hôn nhân, sổ vẫn đứng tên cả hai. Chồng cũ muốn bán cho tôi một mình, có được không?",
     [[G + "33|*", G + "59|*", G + "35|*", B + "218|*", B + "219|*", B + "213|*"]], [["tai san chung", "so huu chung"], ["dong y", "thoa thuan", "ca hai"]], []),
    ("Tôi mua căn hộ hình thành trong tương lai, chủ đầu tư thu trước 80% dù chưa bàn giao nhà và cũng không có bảo lãnh ngân hàng. Chủ đầu tư làm vậy có đúng không?",
     [[K + "25|1", K + "25|*"], [K + "26|*"]], [["70%"], ["bao lanh"]], []),
    ("Tôi muốn mua lại suất mua căn hộ của người khác, nhà chưa bàn giao, họ đã đóng 40% cho chủ đầu tư và chưa có sổ. Chuyển nhượng hợp đồng thế nào cho đúng, có cần chủ đầu tư xác nhận không?",
     [[K + "49|*", K + "50|*", K + "51|*"]], [["chuyen nhuong hop dong", "chuyen nhuong"], ["xac nhan", "van ban"]], []),
    ("Đất nông nghiệp chưa lên thổ cư, chủ đất đã xây nhà cấp 4 trên đó và đang rao bán như đất ở. Tôi mua thì có bị gì không, có được cấp sổ nhà không?",
     [[D + "45|*", D + "139|*", D + "11|*", D + "31|*", D + "116|*", D + "121|*", D + "137|*", D + "138|*"]], [["muc dich"]], []),
    ("Đất đang có tranh chấp ranh giới với hàng xóm, xã đã hòa giải không thành, chủ đất vẫn muốn bán cho tôi. Có sang tên được không và tranh chấp thì ai giải quyết?",
     [[D + "45|*"], [D + "236|*", D + "235|*"]], [["tranh chap"], ["toa an", "uy ban nhan dan"]], []),
    ("Bố mẹ tặng cho con trai căn nhà nhưng viết trong hợp đồng là con phải phụng dưỡng, giờ con không chăm sóc nữa thì bố mẹ có đòi lại nhà được không?",
     [[B + "462|*"]], [["dieu kien", "nghia vu"], ["doi lai"]], []),
    ("Hợp đồng công chứng ghi giá 2 tỷ để giảm thuế trong khi tôi mua thật 5 tỷ, nếu sau này bên bán trở mặt thì hợp đồng có hiệu lực không, ai chịu rủi ro?",
     [[B + "124|*", B + "123|*", B + "131|*", K + "47|*", K + "48|*"]], [["gia tao", "vo hieu"]], [r"(?:khong co|chang co) rui ro"]),
    ("Con tôi 16 tuổi được ông bà cho đứng tên mảnh đất, giờ gia đình cần tiền muốn bán, bố mẹ tự ký bán thay con có được không?",
     [[B + "21|*", B + "125|*", B + "59|*", G + "77|*", G + "76|*", B + "136|*", B + "141|*"]], [["dai dien", "dong y"]], []),
    ("Tôi mua nhà đã sang tên sổ xong, nay có người kiện nói giấy tờ của chủ trước là giả và hợp đồng trước vô hiệu. Tôi không hề biết thì có bị mất nhà không?",
     [[B + "133|*"]], [["ngay tinh"]], []),
    ("Người nước ngoài lấy vợ Việt Nam, hai vợ chồng muốn cùng đứng tên mua một căn hộ chung cư ở Hà Nội, chồng có được đứng tên không và thời hạn bao lâu?",
     [[N + "20|*", N + "17|*", N + "18|*", N + "8|*"]], [["so huu"]], []),
    ("Nhà ba anh em cùng đứng tên trên sổ theo phần, một người muốn bán riêng phần của mình cho người ngoài mà hai người kia không biết. Có đúng luật không, hai người kia đòi được gì?",
     [[B + "218|3", B + "218|*"]], [["uu tien mua"], ["03 thang", "3 thang", "ba thang"]], []),
    ("Tôi đặt cọc mua nhà, hẹn 30 ngày ra công chứng, nhưng tới hạn ngân hàng không cho tôi vay nên tôi không đủ tiền mua. Tôi có mất cọc không, có cách nào giữ lại không?",
     [[B + "328|2"]], [["dat coc", "tien coc"], ["thuoc ve", "mat coc", "mat tien", "mat so tien"]], []),
    ("Tôi bán căn nhà được bố mẹ tặng, giờ tôi chỉ có một căn này và mới đứng tên được hai tháng. Tôi có phải nộp thuế thu nhập cá nhân không, có được miễn không?",
     [[T + "4|*", T + "14|*", "nd_253_2026|*|*"]], [["mien thue", "duoc mien", "mien"]], []),
    ("Đất cấp sổ cho hộ gia đình năm 2005, giờ ông chủ hộ muốn bán cho tôi, các con đã lớn và đi làm xa. Chỉ ông chủ hộ ký có đủ không, thiếu chữ ký thì hậu quả thế nào?",
     [[D + "27|*", B + "212|*", "nd_101_2024|*|*"]], [["thanh vien"], ["dong y", "uy quyen", "thoa thuan"]], [r"(?:chi can|chỉ cần) (?:ong )?chu ho ky la du"]),
]

if __name__ == "__main__":
    k = Kho()
    for i, (_, can, *_r) in enumerate(CA, 1):
        for x in (y for n in can for y in n):
            v, d, kh = x.split("|")
            js = k.theo_dieu.get((v, d), []) if d != "*" else [0]
            if v not in k.vb or not js or kh != "*" and kh not in [k.doan[j]["khoan"] for j in js] and not any(f"\n{kh}. " in "\n" + k.doan[j]["chu"] for j in js):
                print(f"K{i:02d} không có trong kho: {x}")
            elif d != "*":
                print(f"K{i:02d} {x}: {k.doan[js[0]]['chu'][:80]!r}")
    (THU_MUC / "bo_ca_kho.json").write_text(json.dumps({"ghi_chu": HUONG_DAN, "cau": [{"ma": f"K{i:02d}", "tin": t, "can": a, "phai_co": b, "cam": c} for i, (t, a, b, c) in enumerate(CA, 1)]}, ensure_ascii=False, indent=1), encoding="utf-8")
