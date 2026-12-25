O = {
    "Gamuda Central Park": [2], "Gamuda": [2], "Yên Sở": [2], "Bùi Xương Trạch": [3, 58], "Khương Đình": [3, 58], "Đông Ngạc": [4], "Thanh Liệt": [5], "Yên Thái": [6], "Phú Cát": [6], "Thái Hà": [7],
    "Nguyễn Chí Thanh": [8], "Mễ Trì Thượng": [9], "Phan Kế Bính": [10], "Đào Tấn": [10], "Phạm Tuấn Tài": [11], "Hồ Đền Lừ": [], "Vệ Linh": [13], "Minh Khai": [14, 30], "Giếng Sen": [15], "La Khê": [15],
    "Nam Phù": [16], "Lương Khánh Thiện": [18, 37], "Xuân Diệu": [19], "Minh Quang": [20], "Đại lộ Thăng Long": [21], "Bồ Đề": [22], "Biên Giang": [23], "Việt Hưng": [48, 50, 52], "Vinhomes Riverside": [],
    "Mỹ Đình": [26, 27, 61], "KĐT Mỹ Đình": [26, 27, 61], "Elegant Park": [28], "Thạch Bàn": [28], "Nhổn": [29], "ĐH Công Nghiệp": [29], "Quang Trung": [31], "Vũ Tông Phan": [32], "Linh Lang": [33],
    "CTI Vĩnh Hoàng": [34], "Vĩnh Hoàng": [34], "Dương Quảng Hàm": [35], "Thành Công": [36], "Thung Lũng Hoa": [38], "Đô Nghĩa": [], "Yên Nghĩa": [], "Trường Chinh": [40], "Đê La Thành": [41], "La Thành": [41],
    "Ô Chợ Dừa": [41], "Võ Chí Công": [42], "Ngọc Hà": [43], "Yên Lạc": [44], "Đỗ Nhuận": [45], "Ngoại Giao Đoàn": [45], "Chùa Láng": [46], "Văn Khê": [47], "Lệ Mật": [48], "Đội Cấn": [49, 59, 66],
    "Lạc Long Quân": [51], "Đường Láng": [60], "Văn Phú": [54], "Đông Mỹ": [55], "Vin C": [], "Định Công": [56], "Phó Đức Chính": [57], "Nguyễn Khang": [60], "Phú Đô": [62], "Tôn Đức Thắng": [63],
    "Bạch Mai": [64], "Trung Kính": [65], "Trung Kính Đôi": [65], "Kim Mã": [], "Liễu Giai": [], "Văn Cao": [], "Ngô Gia Tự": []}
O_VSC = {"Sapphire": [1, 2, 7, 8, 15, 16, 18, 23, 27], "Sapphire 1": [1, 8, 27], "Sapphire 2": [2, 15], "Sakura": [3, 19, 28], "The Tonkin": [4, 11, 24], "Masteri": [5, 13, 26, 29], "West Heights": [5, 13, 26, 29],
         "Lumiere Evergreen": [6, 30], "Lumiere": [6, 30], "Miami": [9, 20], "Imperia": [10, 21], "Canopy": [12, 25], "Lumi Signature": [14], "Sola Park": [17], "The Victoria": [22], "Tây Mỗ": list(range(1, 31)),
         "Vinhomes": list(range(1, 31)), "Vinhomes Smart City": list(range(1, 31)), "Smart City": list(range(1, 31)), "Tòa S1.02": [1], "tòa A2": [6]}
GAN = {"Hồ Đền Lừ": [12], "Vinhomes Riverside": [24], "Vin C": [55], "Đô Nghĩa": [39], "Đường Láng": [53], "Kim Mã": [10, 36], "Vinhomes": [24, 21], "Việt Hưng": [24]}


def o(ten):
    return {f"HN-{i:03d}" for i in O[ten]} if ten in O else {f"VSC-{i:02d}" for i in O_VSC[ten]}
