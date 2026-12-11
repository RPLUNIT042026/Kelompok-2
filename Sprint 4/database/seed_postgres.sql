INSERT INTO products
    (id, slug, name, brand, category, description, sensor, resolution_mp, video, feature, price, stock)
VALUES
    (1, 'lensa-kawan-m1', 'Lensa Kawan M1', 'Nusa Foto', 'Mirrorless',
     'Kamera mirrorless serbaguna untuk belajar fotografi dan membuat konten harian. Nama dan spesifikasi adalah data contoh fiktif.',
     'APS-C', 24.2, '4K 30 fps', 'Autofokus hibrida 121 titik', 12490000, 8),
    (2, 'ruang-foto-d7', 'Ruang Foto D7', 'Ruang Optik', 'DSLR',
     'Kamera DSLR latihan dengan jendela bidik optik dan kontrol manual yang mudah dipahami. Produk ini sepenuhnya fiktif.',
     'APS-C', 24.0, 'Full HD 60 fps', 'Fokus fase 45 titik', 8990000, 5),
    (3, 'saku-ceria-p3', 'Saku Ceria P3', 'Saku Visual', 'Pocket',
     'Kamera compact ringan dengan zoom optik untuk jalan-jalan, vlog, dan dokumentasi keluarga. Produk ini sepenuhnya fiktif.',
     '1 inci', 20.1, '4K 30 fps', 'Zoom optik 5×', 5690000, 12)
ON CONFLICT (id) DO NOTHING;

INSERT INTO digital_twins
    (product_id, iso_min, iso_max, aperture_min, aperture_max, shutter_speeds)
VALUES
    (1, 100, 25600, 1.8, 22.0, '["30s","1s","1/4s","1/30s","1/125s","1/500s","1/2000s"]'),
    (2, 100, 12800, 2.8, 22.0, '["30s","1s","1/4s","1/30s","1/125s","1/500s","1/2000s"]'),
    (3, 100, 6400, 2.0, 8.0, '["30s","1s","1/4s","1/30s","1/125s","1/500s","1/2000s"]')
ON CONFLICT (product_id) DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('users', 'id'),
    COALESCE((SELECT MAX(id) FROM users), 1),
    (SELECT COUNT(*) > 0 FROM users)
);
