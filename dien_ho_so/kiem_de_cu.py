import collections
import datetime as dt

from dien_ho_so.de_cu import _ten, de_cu, de_cu_khach_moi, ho_so_khach, plain, q

SINH = {f"KH{i:03d}" for i in range(22, 30)}


def main():
    ds_kh = [r["ma_kh"] for r in q._q("SELECT ma_kh FROM khach_hang WHERE ma_can IS NOT NULL ORDER BY ma_kh")]
    moc_sai, loi = [], []
    trung = collections.defaultdict(lambda: [0, 0])
    thieu, thua, n, xa = collections.Counter(), collections.Counter(), 0, 0
    for ma in ds_kh:
        that = q._q("SELECT giai_doan, loai_giay, bat_buoc, duong_dan FROM tai_lieu WHERE ma_kh = %s AND giai_doan > 0 "
                    "AND duong_dan LIKE %s", ma, "%.docx")
        gom = {}
        cho = False
        for m in q.get_tien_do(ma)["moc"]:
            if cho:
                for nhom in ("bat_buoc", "theo_truong_hop", "bo_sung"):
                    for x in de_cu_khach_moi(m["buoc"], ho_so_khach(ma)[1])[nhom]:
                        gom.setdefault(x["giai_doan"], {})[x["id"]] = x
                xa += 1
                continue
            cho = m["ngay_thuc_te"] == q.NA
            d = m["ngay_thuc_te"] if m["ngay_thuc_te"] != q.NA else m["ngay_du_kien"]
            if not d:
                continue
            n += 1
            try:
                k = de_cu(ma, dt.date.fromisoformat(d) - dt.timedelta(days=1))
            except Exception as e:
                loi.append((ma, m["buoc"], repr(e)))
                continue
            if k["moc"] != m["buoc"]:
                moc_sai.append((ma, m["buoc"], k["moc"]))
            for nhom in ("bat_buoc", "theo_truong_hop", "bo_sung", "can_xem_lai_mau"):
                for x in k[nhom]:
                    gom.setdefault(x["giai_doan"], {})[x["id"]] = x
        nguon = "sinh" if ma in SINH else "goc"
        for r in that:
            if r["bat_buoc"] not in ("Cốt lõi", "Cần theo trường hợp"):
                continue
            p = r["duong_dan"].split("/")
            co = any(plain(x["duong_dan"].split("/")[-2]) in {plain(y) for y in p[2:-1]} or _ten(x["duong_dan"].split("/")[-1]) == _ten(p[-1])
                     for x in gom.get(r["giai_doan"], {}).values())
            trung[nguon, r["bat_buoc"]][co] += 1
            if not co:
                thieu[r["giai_doan"], r["loai_giay"]] += 1
        co_that = {(r["giai_doan"], plain(y)) for r in that for y in r["duong_dan"].split("/")[2:-1]}
        for st, g in gom.items():
            for x in g.values():
                if (x["bat_buoc"] or x["dieu_kien"]) and (st, plain(x["duong_dan"].split("/")[-2])) not in co_that:
                    thua[x["id"], x["ten"]] += 1
    print(f"{len(ds_kh)} khách, {n} lượt (khách × mốc), {xa} mốc còn xa | lỗi chạy {len(loi)} | sai mốc {len(moc_sai)}")
    for x in loi[:10] + moc_sai[:20]:
        print("  ", x)
    for (ng, bb), (k, c) in sorted(trung.items()):
        print(f"  hồ sơ {'gốc' if ng == 'goc' else 'do bộ sinh dựng'} – {bb}: {c}/{c + k} giấy thật có trong đề cử")
    print("Giấy thật KHÔNG được đề cử:", thieu.most_common(25))
    print("Đề cử nhưng hồ sơ thật không có thư mục đó (số khách):", thua.most_common(30))


if __name__ == "__main__":
    main()
