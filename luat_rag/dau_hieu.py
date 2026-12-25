import re

ND, NO, KD, DS, HN, TN = "luat_dat_dai_2024", "luat_nha_o_2023", "luat_kdbds_2023", "blds_2015", "luat_hngd_2014", "luat_tncn_2025"
_KHONG = r"(?:khong|chua|ko|k|chang|het|da het)"
_CC = [(NO, "164", "1"), (ND, "27", "3")]
_DK = [(NO, "160", "1"), (ND, "45", "1")]

BANG = {
    "khong_so": ("canh_bao", "Nhà đất chưa có sổ",
                 rf"\b{_KHONG} (?:he |duoc )?(?:co |ra |lam |cap |thay )(?:duoc |cap )?(?:so(?: do| hong)?|giay chung nhan|gcn)\b(?! (?:nha|dien thoai|lieu|tien|luong|luat|may|tai khoan|hop dong|cccd|can cuoc))|\bchua (?:len|cap) so\b|\bso chung\b|\bgiay to (?:chua|khong) (?:du|day du|ro)|\bmat so (?:do|hong)\b",
                 r"tim|loc|co so (?:do |hong )?roi",
                 "Muốn bán, tặng cho hay thế chấp thì nhà đất phải có Giấy chứng nhận, trừ một số trường hợp luật nêu riêng như nhà hình thành trong tương lai.",
                 "Chưa giao tiền. Yêu cầu bên bán đưa Giấy chứng nhận bản gốc, hoặc chứng minh thuộc trường hợp được miễn.", _DK),
    "giay_tay": ("canh_bao", "Mua bán bằng giấy viết tay, không công chứng",
                 rf"\bgiay (?:viet )?tay\b|\bviet tay\b|\bgiay lap tay\b|\b(?:khong|chua|khoi|bo qua|ko) (?:can |phai |di |qua |ra )*(?:cong chung|chung thuc)\b|\btu (?:viet|lam) (?:giay|hop dong)\b",
                 None,
                 "Hợp đồng mua bán nhà ở, chuyển nhượng quyền sử dụng đất giữa cá nhân phải được công chứng hoặc chứng thực. Thiếu bước này, giao dịch có thể bị tuyên vô hiệu, trừ trường hợp đã thực hiện ít nhất hai phần ba nghĩa vụ và được Tòa án công nhận.",
                 "Ký hợp đồng mua bán tại tổ chức hành nghề công chứng hoặc nơi chứng thực. Giấy đặt cọc nên ghi rõ số tiền, thời hạn và cách xử lý khi một bên không làm.", [*_CC, (DS, "129", "2")]),
    "vi_bang": ("canh_bao", "Mua bán bằng vi bằng", r"\bvi bang\b|\bthua phat lai\b", None,
                "Luật yêu cầu hợp đồng mua bán nhà ở phải được công chứng hoặc chứng thực, và nhà phải có Giấy chứng nhận. Vi bằng không nằm trong hai hình thức đó. Dữ liệu luật của tôi chưa có văn bản riêng về vi bằng.",
                "Không dùng vi bằng thay hợp đồng công chứng. Hỏi rõ căn này có Giấy chứng nhận riêng hay không trước khi giao tiền.", [(NO, "164", "1"), (NO, "160", "1"), (ND, "27", "3")]),
    "the_chap": ("canh_bao", "Nhà đất đang thế chấp",
                 r"\bdang (?:the chap|cam co|cam|vay the chap)\b|\b(?:nha|so|can|dat)(?: \w+){0,3} (?:the chap|cam) (?:o |trong |tai |cho )?(?:ngan hang|nh|nguoi)|\bso (?:\w+ ){0,3}(?:o|trong|nam|nam o|giu o) (?:trong )?ngan hang|\bcam so\b|\bngan hang (?:dang )?(?:giu|cam) so\b|\bchua giai chap\b|\bthe chap ngan hang\b",
                 rf"\b{_KHONG} (?:bi |dang |co |he |phai )*(?:the chap|cam)|\bda (?:giai chap|xoa the chap)|(?:de|toi|minh|khach) (?:\w+ ){{0,3}}vay",
                 "Bên thế chấp không được bán tài sản đang thế chấp, trừ trường hợp luật cho phép, trong đó có việc bên nhận thế chấp (thường là ngân hàng) đồng ý.",
                 "Hỏi dư nợ, yêu cầu văn bản đồng ý của ngân hàng hoặc xóa thế chấp trước. Không giao tiền cho bên bán khi chưa rõ cách trả nợ và lấy sổ ra.", [(DS, "320", "8"), (DS, "321", None)]),
    "tranh_chap": ("canh_bao", "Tranh chấp hoặc kê biên",
                   r"\btranh chap\b|\b(?:doi|kien) (?:\w+ ){0,3}ranh gioi\b|\bdang kien\b|\bkien (?:tung|cao|nhau|ra toa)\b|\bkhieu (?:kien|nai)\b|\bke bien\b|\bphong toa\b|\bthi hanh an\b|\bra toa\b",
                   rf"\b{_KHONG} (?:bi |dang |co |he |dinh |vuong )*(?:tranh chap|kien|khieu|ke bien|phong toa)",
                   "Nhà đất đang tranh chấp quyền sở hữu hoặc bị kê biên thì không đủ điều kiện mua bán.",
                   "Dừng việc đặt cọc. Hỏi thông tin tại cơ quan đăng ký đất đai và Ủy ban nhân dân cấp xã, chỉ đi tiếp khi có văn bản giải quyết đã có hiệu lực.", _DK),
    "uy_quyen": ("canh_bao", "Người ký không phải chủ, ký theo ủy quyền",
                 r"\buy quyen\b|\b(?:nguoi ban|nguoi ky|nguoi nhan (?:tien|coc))(?: \w+){0,2} la (?:con|chau|em|anh|chi|vo|chong|ban|nguoi nha|nguoi than|moi gioi)\b|\bchu (?:nha |dat |so )?(?:\w+ ){0,2}o nuoc ngoai\b|\b(?:ky|ban|nhan tien|nhan coc) (?:thay|ho|dum)\b|\bkhong phai (?:la )?chu (?:nha|dat|so)\b|\b(?:con|em|anh|chi|chau|ban|nguoi nha)(?: \w+){0,2} (?:dung ra )?ban (?:thay|ho|giup)\b",
                 rf"\b{_KHONG} (?:co |can |he )*uy quyen",
                 "Người được ủy quyền chỉ được làm đúng phạm vi ghi trong ủy quyền. Nếu không ghi thời hạn và luật không quy định khác, ủy quyền chỉ có hiệu lực một năm từ ngày lập.",
                 "Xem bản gốc văn bản ủy quyền: có quyền bán, nhận cọc, nhận tiền không, còn hạn không. Gọi trực tiếp chủ nhà để xác nhận.", [(DS, "141", None), (DS, "563", None)]),
    "dung_ten_ho": ("canh_bao", "Nhờ người khác đứng tên", r"\bdung ten (?:ho|giup|dum|gium)\b|\b(?:nho|muon|thue) (?:\w+ ){0,3}dung ten\b", None,
                    "Nếu giấy tờ ghi một người mua để che giấu việc người khác mới là bên mua thật, giao dịch đó có thể bị coi là giả tạo và vô hiệu.",
                    "Để đúng người mua đứng tên. Nếu có lý do phải nhờ, hỏi luật sư trước khi ký.", [(DS, "124", None)]),
    "hai_gia": ("canh_bao", "Ghi giá trên hợp đồng khác giá thật",
                r"\bhai gia\b|\bhop dong (?:\w+ ){0,2}(?:ghi|khai|de) (?:\w+ ){0,3}\d+ ?(?:ty|tr|trieu)\b.*\b(?:trong khi|con|nhung|thuc te|gia that|mua)\b|\b2 gia\b|\b(?:ghi|khai|de|ke) (?:\w+ ){0,4}(?:gia (?:\w+ ){0,3})?thap (?:hon|di|xuong)\b|\b(?:ghi|khai) (?:gia )?thap\b|\b(?:ne|tron|giam|lach|bot) (?:tien )?thue\b|\bgia (?:tren )?hop dong (?:\w+ ){0,3}(?:thap|khac)",
                r"thap hon gia thi truong|tim|duoi \d",
                "Hợp đồng ghi giá không thật để che giấu giá thật là giao dịch giả tạo, có thể bị vô hiệu. Bên kinh doanh bất động sản còn phải ghi đúng giá thực tế và chịu trách nhiệm nếu ghi sai.",
                "Ghi đúng giá đã trả. Ghi thấp còn khiến người mua khó đòi lại đủ tiền khi có tranh chấp.", [(DS, "124", None), (KD, "47", "2")]),
    "vo_chong": ("canh_bao", "Nhà là tài sản chung vợ chồng",
                 r"\b(?:vo|chong)(?: \w+){0,3} (?:khong|chua|ko) (?:\w+ ){0,2}(?:dong y|biet|ky|chiu)\b|\bchua (?:hoi|noi|ban) (?:\w+ ){0,2}(?:vo|chong)\b|\bgiau (?:\w+ )?(?:vo|chong)\b|\bly di\b|\b(?:dang |moi |da |sap )?(?:ly hon|ly than)\b|\bchi (?:co )?(?:\w+ ){0,2}(?:vo|chong) (?:ky|dung ten)\b|\b(?:mot minh|chi) (?:\w+ ){0,3}(?:dung ten|ky)\b(?=.*\b(?:vo|chong|ket hon)\b)",
                 r"doc than",
                 "Bán bất động sản là tài sản chung thì vợ chồng phải thỏa thuận bằng văn bản, kể cả khi sổ chỉ ghi tên một người.",
                 "Yêu cầu cả hai vợ chồng cùng ký, hoặc có giấy tờ chứng minh là tài sản riêng.", [(HN, "35", None), (HN, "34", "2"), (HN, "33", None)]),
    "dong_so_huu": ("canh_bao", "Nhà có nhiều người cùng sở hữu hoặc là di sản thừa kế",
                    r"\bdong (?:so huu|thua ke|chu)\b|\b(?:bo|me|ong|ba|cha|cu|to tien)(?: \w+){0,3} de lai\b|\bchua chia (?:cho|tai san|dat|nha|thua ke)\b|\bthua ke\b|\bdi san\b|\bdi chuc\b|\b(?:bo|me|ong|ba|cha)(?: \w+){0,4} (?:mat|qua doi|chet)\b|\b(?:anh em|anh chi em|may anh em|ca nha)(?: \w+){0,3} (?:chua|khong|cung|dung ten|dong so huu)\b",
                    r"\bmat (?:tien|so|bao|khoang|may|pho|cccd|giay)|chua mat|khong mat",
                    "Tài sản chung phải được các chủ sở hữu chung thỏa thuận thì mới bán được cả nhà. Phần tài sản của người đã mất trong tài sản chung là di sản, cần xác định người thừa kế trước.",
                    "Yêu cầu văn bản thỏa thuận phân chia di sản hoặc chữ ký của mọi người có quyền. Thiếu một người là có thể tranh chấp.", [(DS, "218", None), (DS, "612", None), (ND, "27", "3")]),
    "quy_hoach": ("canh_bao", "Có thể vướng quy hoạch, thu hồi đất",
                  r"\b(?:dinh|vuong|nam trong|thuoc|bi) (?:\w+ ){0,2}(?:quy hoach|giai toa|thu hoi|mo duong|mo rong duong|giai phong mat bang)\b|\bgiai toa\b|\bthu hoi dat\b|\bquy hoach (?:treo|mo duong|lam duong)\b",
                  rf"\b{_KHONG} (?:bi |dinh |vuong |thuoc |nam trong |co )+(?:\w+ ){{0,1}}(?:quy hoach|giai toa)",
                  "Nhà đã có quyết định thu hồi đất hoặc thông báo giải tỏa thì không đủ điều kiện mua bán. Đất trong kế hoạch phải thu hồi thì không được xây mới nhà.",
                  "Xin thông tin quy hoạch của đúng thửa đất tại cơ quan nhà nước trước khi đặt cọc, không dựa vào lời người bán.", [(NO, "160", "1"), (ND, "76", "6")]),
    "xay_trai_phep": ("canh_bao", "Xây dựng không phép hoặc lấn chiếm",
                      r"\b(?:xay|co noi|coi noi|lam them) (?:\w+ ){0,4}(?:khong|trai|sai|chua (?:co|xin)) (?:giay )?phep\b|\b(?:khong|trai|sai) phep\b|\blan chiem\b|\b(?:nha|tuong|cong|ban cong|mai|xay)(?: \w+)? lan (?:ra|sang|vao) (?:\w+ )?(?:ngo|duong|dat|via he|nha|loi di)\b|\bco[i]? noi\b|\bchua hoan cong\b|\bkhong co giay phep xay dung\b",
                      rf"\b{_KHONG} (?:bi |he |co )*(?:lan chiem|coi noi|trai phep|sai phep)",
                      "Luật cấm xây dựng, cải tạo nhà ở không phù hợp quy hoạch và cấm lấn chiếm phần diện tích chung hoặc của người khác.",
                      "Đối chiếu nhà thật với sổ và giấy phép xây dựng. Phần xây thêm không có trên sổ thì đừng tính tiền như phần hợp pháp.", [(NO, "3", "4"), (NO, "3", "5")]),
    "mat_coc": ("canh_bao", "Hủy cọc, mất cọc, đền cọc",
                r"\b(?:mat|bo|den|boi|phat|be|huy|rut|doi lai|tra lai|lay lai|hoan|an|om|quyt) (?:lai )?(?:tien |gap doi )?(?:dat )?coc\b|\bcoc (?:\w+ ){0,4}(?:khong (?:mua|ban)|doi y|be keo|gap doi)|\b(?:khong|chang) (?:mua|ban) nua\b|\bcoc\b.*\bban cho (?:nguoi|khach|ben) khac\b",
                None,
                "Bên đặt cọc từ chối ký thì mất cọc. Bên nhận cọc từ chối thì trả lại cọc và trả thêm một khoản bằng đúng số cọc. Thỏa thuận khác thì theo thỏa thuận.",
                "Xem lại giấy đặt cọc ghi gì về việc hủy, và giữ chứng từ chuyển tiền.", [(DS, "328", "2")]),
    "chuyen_hd": ("canh_bao", "Mua lại hợp đồng, căn chưa có sổ riêng",
                  r"\b(?:chuyen nhuong|sang ten|sang nhuong|mua lai|ban lai) (?:lai )?(?:hop dong|hdmb)\b|\bmoi (?:chi )?co (?:hdmb|hop dong mua ban)\b", None,
                  "Chuyển nhượng hợp đồng mua bán nhà chỉ được làm khi chưa nộp hồ sơ xin cấp sổ, hợp đồng không tranh chấp, và nhà không bị thế chấp, trừ khi bên nhận thế chấp đồng ý.",
                  "Hỏi chủ đầu tư xem căn này đã nộp hồ sơ cấp sổ chưa, còn nợ đợt nào, có thế chấp không.", [(KD, "50", "1")]),
    "tuong_lai": ("nhac", "Nhà chưa xây xong, mua của chủ đầu tư",
                  r"\bhinh thanh trong tuong lai\b|\bnha tren giay\b|\bchua xay xong\b|\bdang (?:xay|thi cong)\b(?=.*\b(?:mua|coc|du an)\b)|\b(?:mua|coc|ky)(?: \w+){0,6} chu dau tu\b|\bchu dau tu\b.{0,70}\b(?:coc|thu tien)\b|\b(?:do|lam|xong) mong\b(?=.*\b(?:chu dau tu|du an)\b)|\bmo ban (?:dot|du an)\b", None,
                  "Chủ đầu tư chỉ được thu cọc không quá 5% giá bán; lần thanh toán đầu không quá 30% giá trị hợp đồng gồm cả cọc; và phải được ngân hàng chấp thuận cấp bảo lãnh trước khi bán.",
                  "Hỏi văn bản nhà đủ điều kiện bán và cam kết bảo lãnh của ngân hàng.", [(KD, "23", "5"), (KD, "25", "1"), (KD, "26", "1")]),
    "cham_giao": ("nhac", "Chậm bàn giao nhà hoặc chậm cấp sổ",
                  r"\b(?:hen|hua) (?:\w+ )?giao nha .*\bchua giao\b|\b(?:(?:cham|tre|qua han|chua|khong) (?:\w+ ){0,2}(?:ban giao|giao nha|nhan nha|cap so|ra so)|(?:ban giao|giao nha|cap so|ra so) (?:cham|tre))\b(?=.*\b(?:lau|mai|nam|thang|hen|hua|phat|chu dau tu|xu ly|lam sao|the nao)\b)", r"\bkh ?0*\d{1,3}\b",
                  "Mức phạt và bồi thường khi chậm bàn giao do hai bên thỏa thuận và phải ghi trong hợp đồng. Khi chưa có sổ, bên bán không được thu quá 95% giá trị hợp đồng.",
                  "Mở hợp đồng xem điều khoản phạt chậm, gửi yêu cầu bằng văn bản và giữ lại bản có xác nhận.", [(KD, "48", "3"), (KD, "25", "3")]),
    "cham_dut": ("nhac", "Đơn phương chấm dứt hợp đồng", r"\b(?:don phuong )?(?:cham dut|huy) (?:\w+ ){0,2}(?:hop dong|hdmb)\b|\bpha hop dong\b", None,
                 "Một bên chỉ được đơn phương chấm dứt mà không phải bồi thường khi bên kia vi phạm nghiêm trọng, hoặc khi hai bên có thỏa thuận hay luật có quy định.",
                 "Thông báo cho bên kia ngay bằng văn bản và giữ bằng chứng.", [(DS, "428", None)]),
    "dat_nong_nghiep": ("nhac", "Đất nông nghiệp, chuyển lên đất ở",
                        r"\bdat (?:nong nghiep|trong lua|trong cay|vuon|ruong|rung)\b|\b(?:len|chuyen) tho cu\b|\bchuyen (?:doi )?muc dich\b|\bchua (?:len )?tho cu\b", None,
                        "Chuyển đất nông nghiệp, hoặc đất khác không phải đất ở, sang đất ở phải được cơ quan nhà nước cho phép.",
                        "Xem loại đất ghi trên sổ và hỏi thửa này có được chuyển mục đích không, đừng trả giá như đất ở khi chưa chuyển.", [(ND, "121", "1")]),
    "tach_thua": ("nhac", "Tách thửa", r"\btach (?:thua|so)\b|\bmua (?:mot|1) (?:phan|nua) (?:\w+ )?(?:dat|thua|lo)\b|\bcat (?:mot|1) phan\b", None,
                  "Thửa đất phải có Giấy chứng nhận, và các thửa sau khi tách phải đạt diện tích tối thiểu do Ủy ban nhân dân cấp tỉnh quy định.",
                  "Hỏi diện tích tách thửa tối thiểu ở nơi có đất trước khi đặt cọc phần đất chưa tách.", [(ND, "220", "1"), (ND, "220", "2")]),
    "nuoc_ngoai": ("nhac", "Người mua là người nước ngoài", r"\b(?:nguoi|khach|quoc tich) (?:\w+ )?(?:nuoc ngoai|han quoc|nhat ban|trung quoc|my|phap|anh quoc|dai loan)\b|\bquoc tich (?!viet nam)\w+|\bho chieu\b", r"viet kieu",
                   "Cá nhân nước ngoài được phép nhập cảnh thì được sở hữu nhà ở, nhưng bị giới hạn về số lượng, khu vực và thời hạn không quá 50 năm, được gia hạn một lần.",
                   "Kiểm tra căn nhà có thuộc dự án cho người nước ngoài mua và còn suất không.", [(NO, "17", "1"), (NO, "20", "2")]),
    "dat_coc": ("nhac", "Trước khi đặt cọc", r"\b(?:dat|chuyen|xuong|giao|dua|nop) (?:tien )?coc\b|\bxuong tien\b|\bcoc (?:truoc )?\d", r"\b(?:xem|mo|tim|lay|gui|soan|dien|in|lap|lam) (?:\w+ ){0,4}(?:hop dong|phieu|giay|bien nhan)\b|\bda (?:\w+ )?coc chua\b",
                "Bên đặt cọc đổi ý thì mất cọc; bên nhận cọc đổi ý thì trả cọc và thêm một khoản bằng số cọc, trừ khi hai bên thỏa thuận khác.",
                "Lập văn bản đặt cọc ghi rõ căn nhà, giá, số tiền cọc, hạn ký hợp đồng và cách xử lý khi hủy. Xem sổ gốc trước khi chuyển tiền.", [(DS, "328", "1"), (DS, "328", "2")]),
    "ky_hd": ("nhac", "Trước khi ký hợp đồng", r"\b(?:di|sap|chuan bi|hen|toi|mai|se) (?:\w+ ){0,3}ky (?:\w+ ){0,2}(?:hop dong|hdmb|mua ban)\b|\b(?:di|ra|hen|toi) (?:\w+ ){0,2}(?:phong )?cong chung\b", None,
              "Hợp đồng mua bán nhà ở giữa cá nhân phải công chứng hoặc chứng thực và có hiệu lực từ lúc hoàn thành việc đó.",
              "Mang bản gốc giấy tờ, kiểm tra lại tình trạng thế chấp và tranh chấp ngay trước khi ký.", _CC),
    "sang_ten": ("nhac", "Sau khi ký: thuế và đăng ký sang tên", r"\b(?:lam|di|thu tuc|chuan bi|nop) (?:\w+ ){0,3}sang ten\b|\bsang ten so\b", r"sang ten (?:ngay|trong ngay|nhanh|hop dong)",
                 "Phải đăng ký biến động trong 30 ngày kể từ ngày có biến động. Bên bán chịu thuế thu nhập cá nhân 2% giá chuyển nhượng, trừ trường hợp được miễn. Lệ phí trước bạ nhà, đất là 0,5%.",
                 "Thống nhất bằng văn bản bên nào nộp từng khoản.", [(ND, "133", "3"), (TN, "14", "1"), ("nd_10_2022", "8", "1")]),
}
THEO_CAN = ("vi_bang", "the_chap", "khong_so", "chuyen_hd", "tranh_chap", "quy_hoach")
TEN_CAN = {"khong_so": "Tin chưa nêu có sổ", "quy_hoach": "Tin có nhắc tới quy hoạch", "chuyen_hd": "Tin ghi hợp đồng mua bán, chưa nêu có sổ", "the_chap": "Sổ đang thế chấp theo tin rao", "vi_bang": "Mua bán bằng vi bằng theo tin rao"}
THEO_BUOC = {"dat_coc": "dat_coc", "ky_hd": "ky_hd", "nhan_nha": "sang_ten"}
TA = {"khong_so": "nhà đất chưa có hoặc không rõ sổ", "giay_tay": "mua bán giấy tay, bỏ qua công chứng", "vi_bang": "vi bằng", "the_chap": "nhà đang thế chấp, sổ đang ở ngân hàng",
      "tranh_chap": "tranh chấp, kiện tụng, kê biên", "uy_quyen": "người bán không phải chủ, ký thay", "dung_ten_ho": "nhờ người khác đứng tên", "hai_gia": "ghi giá hợp đồng khác giá thật, né thuế",
      "vo_chong": "bán mà vợ hoặc chồng chưa đồng ý, đang ly hôn", "dong_so_huu": "nhà thừa kế, chủ đã mất, nhiều người cùng sở hữu", "quy_hoach": "dính quy hoạch, giải tỏa", "xay_trai_phep": "xây không phép, lấn chiếm",
      "mat_coc": "đã cọc mà một bên đổi ý", "chuyen_hd": "mua lại hợp đồng mua bán, chưa có sổ riêng", "tuong_lai": "mua nhà chưa xây xong của chủ đầu tư", "cham_giao": "chậm bàn giao, chậm ra sổ",
      "cham_dut": "muốn chấm dứt hợp đồng", "dat_nong_nghiep": "đất nông nghiệp, đất vườn, lên thổ cư", "tach_thua": "tách thửa, mua một phần đất", "nuoc_ngoai": "người mua là người nước ngoài"}


def _kd(s):
    from luat_rag.kho import kd
    return re.sub(r"\s+", " ", kd(s))


def xet(tin):
    ra = []
    cau = [c for c in re.split(r"[.;!?\n]+|,", _kd(tin)) if c.strip()]
    ca = " ".join(cau)
    for ma, (_, _, mau, tru, *_x) in BANG.items():
        if any(re.search(mau, c) and not (tru and re.search(rf"(?:{tru})", c)) for c in cau) or ("(?=" in mau and re.search(mau, ca) and not (tru and re.search(tru, ca))):
            ra.append(ma)
    if "vi_bang" in ra:
        ra = [x for x in ra if x != "giay_tay"]
    if {"mat_coc"} & set(ra):
        ra = [x for x in ra if x != "dat_coc"]
    return sorted(ra, key=lambda m: BANG[m][0] != "canh_bao")


def xet_can(bds):
    ra = {}
    for b in bds or []:
        s, ma = _kd(f"{b.get('phap_ly') or ''}. " + " ".join(map(str, b.get("canh_bao") or []))), b.get("ma_bds")
        if "vi bang" in s:
            ra.setdefault("vi_bang", []).append(ma)
        if "dang the chap" in s:
            ra.setdefault("the_chap", []).append(ma)
        if re.search(r"hdmb|ghi hop dong mua ban", s):
            ra.setdefault("chuyen_hd", []).append(ma)
        if "khong neu giay to phap ly" in s or "khong noi ro co so" in s or "khong neu co so" in s and "vi bang" not in s:
            ra.setdefault("khong_so", []).append(ma)
        if "nhac toi quy hoach" in s:
            ra.setdefault("quy_hoach", []).append(ma)
    return ra


def _doan(k, vb, dieu, khoan, ngay):
    js = [j for j in k.theo_dieu.get((vb, dieu), []) if k.tu[j] <= ngay < k.den[j]]
    if khoan:
        js = [j for j in js if k.doan[j]["khoan"] == khoan]
    if not js:
        return None
    v, x = k.vb[vb], k.doan[js[0]]
    chu = "\n".join(k.doan[j]["chu"].strip() for j in js)
    ten = (f"Khoản {khoan} " if khoan else "") + f"Điều {dieu}, {v['ten']}"
    return ({"tieu_de": ten, "trich": chu, "vi_tri": f"{x['tep']}, trang {x['trang']}"},
            {"so_hieu": v["so_hieu"], "dieu": dieu, "khoan": khoan, "trich": chu, "hieu_luc_tu": x.get("tu") or v["tu"], "het_hieu_luc": x.get("den") or v["den"]})


def viet(ds, ngay, k=None, can=None, so_can=None, them=()):
    from luat_rag.tro_ly import MIEN_TRU, kho
    from tro_ly_chung.hop_dong import ket_qua
    k, can = k or kho(), can or {}
    khoi, nguon, luat, vt, doc = [], [], [], {}, {}
    for m in ds:
        muc, ten, _, _, nghia, lam, cc = BANG[m]
        so = []
        for c in cc:
            if c not in vt:
                r = _doan(k, *c, ngay)
                if r:
                    vt[c] = f"[L{len(nguon) + 1}]"
                    nguon.append({"ma": vt[c], **r[0]})
                    doc[vt[c]] = [j for j in k.theo_dieu[c[0], str(c[1]).lower()] if k.tu[j] <= ngay < k.den[j]]
                    luat.append(r[1])
            if c in vt:
                so.append(vt[c])
        c_ = [x for x in can.get(m, []) if x]
        ten = TEN_CAN.get(m, ten) if c_ else ten
        dau = f"{'Cảnh báo' if muc == 'canh_bao' else 'Lưu ý'}: {ten}" + (f" ({', '.join(c_[:6])}{f' và {len(c_) - 6} căn khác' if len(c_) > 6 else ''})" if c_ else "")
        if so:
            khoi.append(f"{dau}\n{nghia} {''.join(so)}\nNên làm: {lam}")
        else:
            khoi.append(f"{dau}\nCác quy định tôi có về việc này không còn hiệu lực tại ngày {'/'.join(reversed(ngay.split('-')))}, dữ liệu chưa có văn bản mới. Hãy hỏi luật sư trước khi làm tiếp.")
    if not khoi:
        return None
    het = {x["het_hieu_luc"] for x in luat if x["het_hieu_luc"]}
    cb = [f"Có căn cứ sẽ hết hiệu lực từ {'/'.join(reversed(h.split('-')))}." for h in sorted(het)]
    return ket_qua("luat", "\n\n".join([*khoi, *them]), nguon=nguon, canh_bao=[*cb, MIEN_TRU], phieu={"luat": luat},
                   them={"cach": "dấu hiệu", "doc_dieu": doc, "dau_hieu": list(ds), "muc": "canh_bao" if any(BANG[m][0] == "canh_bao" for m in ds) else "nhac"})
