DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['cau_hinh','can_ho','khach_hang','tinh_trang','hop_dong','thanh_toan','moc_tien_do',
                             'khoan_vay','su_kien_bo_sung','tai_lieu'] LOOP
        EXECUTE format('CREATE TRIGGER nk_%1$s AFTER INSERT OR UPDATE OR DELETE ON %1$I
                        FOR EACH ROW EXECUTE FUNCTION ghi_nhat_ky()', t);
    END LOOP;
END $$;

