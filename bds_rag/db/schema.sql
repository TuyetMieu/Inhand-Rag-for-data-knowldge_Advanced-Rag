DROP TABLE IF EXISTS nhat_ky, tai_lieu, su_kien_bo_sung, khoan_vay, moc_tien_do, thanh_toan, hop_dong,
    tinh_trang, khach_hang, can_ho, cau_hinh CASCADE;
DROP FUNCTION IF EXISTS ghi_nhat_ky() CASCADE;

CREATE TABLE cau_hinh (
    khoa      text PRIMARY KEY,
    gia_tri   text NOT NULL,
    ghi_chu   text
);

CREATE TABLE can_ho (
    ma_can          text PRIMARY KEY,
    du_an           text,
    phan_khu        text,
    truc_duong      text,
    loai_hinh       text,
    loai_can        text,
    tcbg            text,
    dt_dat_m2       numeric(10,2) CHECK (dt_dat_m2 IS NULL OR dt_dat_m2 > 0),
    dtxd_m2         numeric(10,2) CHECK (dtxd_m2 IS NULL OR dtxd_m2 > 0),
    gia_truoc_vat   numeric(15,0) CHECK (gia_truoc_vat IS NULL OR gia_truoc_vat > 0),
    vat             numeric(15,0) CHECK (vat IS NULL OR vat >= 0),
    kpbt            numeric(15,0) CHECK (kpbt IS NULL OR kpbt >= 0),
    gia_gom_vat_kpbt numeric(15,0) CHECK (gia_gom_vat_kpbt IS NULL OR gia_gom_vat_kpbt > 0),
    gia_tts         numeric(15,0),
    don_gia_tts_m2  numeric(15,0),
    tinh_trang      text,
    nguon           text NOT NULL
);

CREATE TABLE khach_hang (
    ma_kh               text PRIMARY KEY CHECK (ma_kh ~ '^KH\d{3}$'),
    ho_ten              text NOT NULL,
    ho_ten_khong_dau    text NOT NULL,
    gioi_tinh           text CHECK (gioi_tinh IN ('Nam', 'Nữ')),
    cccd_che            text,
    noi_cap_cccd        text,
    sdt_che             text,
    tinh_trang_hon_nhan text,
    ho_ten_vo_chong     text,
    cccd_vo_chong_che   text,
    co_uy_quyen         boolean NOT NULL DEFAULT false,
    nguoi_duoc_uy_quyen text,
    so_van_ban_uy_quyen text,
    ma_can              text REFERENCES can_ho(ma_can),
    nguon               text NOT NULL
);

CREATE TABLE tinh_trang (
    ma_kh            text PRIMARY KEY REFERENCES khach_hang(ma_kh),
    nhom             text NOT NULL CHECK (nhom IN ('P','A','B','C','D','E1','E2','E3','E4','E5')),
    trang_thai_ho_so text NOT NULL,
    nhom_trang_thai  text NOT NULL,
    buoc_dang_dung   text,
    ly_do_vuong      text,
    viec_can_lam     text,
    da_nop_den_dot   smallint CHECK (da_nop_den_dot BETWEEN 0 AND 5),
    nguon            text NOT NULL,
    CHECK ((nhom LIKE 'E%') = (ly_do_vuong IS NOT NULL))
);

CREATE TABLE hop_dong (
    id          serial PRIMARY KEY,
    ma_kh       text NOT NULL REFERENCES khach_hang(ma_kh),
    loai        text NOT NULL CHECK (loai IN ('giu_cho', 'dat_coc', 'hdmb')),
    so_hieu     text NOT NULL,
    ngay_ky     date NOT NULL,
    gia_tri     numeric(15,0) CHECK (gia_tri IS NULL OR gia_tri > 0),
    qua_moi_gioi boolean,
    dai_ly      text,
    moi_gioi    text,
    nguon       text NOT NULL,
    UNIQUE (ma_kh, loai),
    UNIQUE (so_hieu)
);

CREATE TABLE thanh_toan (
    ma_kh       text NOT NULL REFERENCES khach_hang(ma_kh),
    dot         smallint NOT NULL CHECK (dot BETWEEN 1 AND 5),
    ten_dot     text NOT NULL,
    ty_le       numeric(5,4) CHECK (ty_le > 0 AND ty_le <= 1),
    so_tien     numeric(15,0) NOT NULL CHECK (so_tien > 0),
    da_nop      boolean NOT NULL,
    han_thanh_toan date,
    ngay_tra    date,
    lich_ap_dung text,
    nguon       text NOT NULL,
    PRIMARY KEY (ma_kh, dot)
);

CREATE TABLE moc_tien_do (
    ma_kh        text NOT NULL REFERENCES khach_hang(ma_kh),
    thu_tu       smallint NOT NULL,
    buoc         text NOT NULL CHECK (buoc IN ('giu_cho','dat_coc','ky_hdmb','ban_giao','nop_ho_so_sang_ten','nhan_gcn')),
    ten_buoc     text NOT NULL,
    ngay_thuc_te date,
    ngay_du_kien date,
    so_giay      text,
    ghi_chu      text,
    nguon        text NOT NULL,
    PRIMARY KEY (ma_kh, buoc),
    CHECK (ngay_thuc_te IS NOT NULL OR ngay_du_kien IS NOT NULL OR buoc IN ('ban_giao','nop_ho_so_sang_ten','nhan_gcn'))
);

CREATE TABLE khoan_vay (
    ma_kh       text PRIMARY KEY REFERENCES khach_hang(ma_kh),
    ngan_hang   text NOT NULL,
    ty_le_vay   numeric(5,4) CHECK (ty_le_vay > 0 AND ty_le_vay <= 1),
    so_tien_vay numeric(15,0) CHECK (so_tien_vay > 0),
    nguon       text NOT NULL
);

CREATE TABLE su_kien_bo_sung (
    id          serial PRIMARY KEY,
    ma_kh       text NOT NULL,
    tinh_huong  text,
    nhom_thong_tin text,
    truong      text NOT NULL,
    gia_tri     text,
    ghi_chu     text,
    nguon       text NOT NULL
);

CREATE TABLE tai_lieu (
    id           text PRIMARY KEY,
    ma_kh        text NOT NULL REFERENCES khach_hang(ma_kh),
    duong_dan    text NOT NULL,
    giai_doan    smallint CHECK (giai_doan BETWEEN 0 AND 5),
    dot          text,
    loai_giay    text,
    ngay_metadata text,
    ngay_giay    date,
    da_phat_sinh boolean,
    bat_buoc     text,
    trang_thai   text,
    sha256       text,
    nguon        text NOT NULL
);

CREATE INDEX ON hop_dong (ma_kh);
CREATE INDEX ON moc_tien_do (ngay_du_kien);
CREATE INDEX ON moc_tien_do (ngay_thuc_te);
CREATE INDEX ON tai_lieu (ma_kh, giai_doan);
CREATE INDEX ON su_kien_bo_sung (ma_kh);
CREATE INDEX ON khach_hang (ho_ten_khong_dau);

CREATE TABLE nhat_ky (
    id         bigserial PRIMARY KEY,
    thoi_gian  timestamptz NOT NULL DEFAULT now(),
    nguoi      text NOT NULL DEFAULT current_user,
    bang       text NOT NULL,
    thao_tac   text NOT NULL,
    khoa       text,
    cu         jsonb,
    moi        jsonb
);

CREATE FUNCTION ghi_nhat_ky() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    r jsonb := to_jsonb(COALESCE(NEW, OLD));
BEGIN
    INSERT INTO nhat_ky (bang, thao_tac, khoa, cu, moi)
    VALUES (TG_TABLE_NAME, TG_OP, COALESCE(r->>'ma_kh', r->>'ma_can', r->>'id', r->>'khoa'),
            CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END,
            CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END);
    RETURN COALESCE(NEW, OLD);
END $$;

GRANT USAGE ON SCHEMA public TO bds_doc;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO bds_doc;
REVOKE ALL ON nhat_ky FROM bds_doc;
