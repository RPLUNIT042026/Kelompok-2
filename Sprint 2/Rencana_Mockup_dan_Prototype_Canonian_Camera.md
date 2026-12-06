# RENCANA MOCKUP DAN PROTOTYPE
## Canonian Camera: Aplikasi Web Toko Kamera Digital Berbasis Digital Twin

**Prototype Figma:** https://www.figma.com/proto/mUCl9eXD84m7Z2AI8juom5/Canonian-Camera---Mockup---Prototype-Sprint-2?node-id=1-2&t=oM6Vd2g4L42uAujd-1)

Cara melihat prototype: buka file di Figma, klik **Present** (ikon ▶), lalu pilih alur **Alur Pembeli** atau **Alur Admin**.

> Data produk, harga, dan nomor pesanan pada mockup adalah data contoh.

---

## 1. Tujuan

Mockup dibuat untuk menggambarkan tampilan dan alur penggunaan Canonian Camera sebelum development dimulai, terutama fitur digital twin (viewer 3D dan simulasi ISO, aperture, shutter speed). Rancangan mengacu pada Product Backlog Sprint 1 dan pemodelan sistem Sprint 2.

## 2. Daftar Halaman

| No | Halaman | Tujuan | Elemen UI utama | User Story | Status di Figma |
|---|---|---|---|---|---|
| 1 | Login & Registrasi | Autentikasi pengguna | Tab Masuk/Daftar, field email dan password, tombol Masuk | US-08 | Sudah dibuat |
| 2 | Beranda | Pintu masuk dan promosi | Navbar, kolom cari, banner digital twin, chip kategori, 4 produk unggulan | US-01 | Sudah dibuat |
| 3 | Katalog | Menelusuri kamera | Panel filter (merek, tipe, harga, resolusi, sensor), grid kartu produk, tombol "+ Bandingkan" | US-01, US-02 | Sudah dibuat |
| 4 | Detail Produk + Digital Twin | Info lengkap dan simulasi kamera | Viewer 3D (kontrol putar 360°, zoom, reset), galeri, spesifikasi, stok, panel slider ISO/aperture/shutter, pratinjau hasil, tombol keranjang | US-03, US-04, US-05 | Sudah dibuat |
| 5 | Keranjang | Mengelola belanjaan | Daftar item, ubah jumlah, hapus, ringkasan, tombol Checkout | US-07 | Sudah dibuat |
| 6 | Checkout | Alamat dan ongkir | Form alamat, pilihan ekspedisi (JNE, J&T, SiCepat), ringkasan pesanan | US-07 | Sudah dibuat |
| 7 | Pembayaran | Memilih metode bayar | QRIS, DANA, OVO, GoPay, Transfer Bank, total, tombol Bayar Sekarang (mode simulasi) | US-07 | Sudah dibuat |
| 8 | Konfirmasi Pesanan | Bukti pesanan | Ikon sukses, nomor pesanan, rincian status, metode, total | US-07, US-09 | Sudah dibuat |
| 9 | Admin: Kelola Produk | CRUD produk | Sidebar admin, tabel produk, form (merek, tipe, harga, stok, unggah foto, unggah GLB, preset ISO/aperture/shutter) | US-06 | Sudah dibuat |
| 10 | Perbandingan Kamera | Membandingkan 2–3 kamera | Tabel spesifikasi berdampingan | US-11 | Belum dibuat |
| 11 | Riwayat Pesanan | Memantau pesanan | Daftar pesanan, status, detail | US-12 | Belum dibuat |
| 12 | Dashboard Admin | Ringkasan operasional | Total penjualan, pesanan baru, stok menipis | US-13 | Belum dibuat |
| 13 | Admin: Kelola Pesanan | Verifikasi pembayaran dan status pesanan | Tabel pesanan, tombol verifikasi, ubah status | US-10 | Belum dibuat |

## 3. Alur Navigasi

**Alur Pembeli** (sudah terhubung sebagai prototype klik):

Beranda → Login → Katalog → Detail Produk → Keranjang → Checkout → Pembayaran → Konfirmasi → Beranda

Interaksi yang sudah terhubung:

| Elemen | Tujuan |
|---|---|
| Logo (navbar) | Beranda |
| Menu Katalog (navbar) | Katalog |
| Tombol Keranjang (navbar) | Keranjang |
| Tombol Login (navbar) | Login |
| Tombol "Lihat Katalog" (Beranda) | Katalog |
| Tombol "Masuk" (Login) | Katalog |
| Kartu produk (Beranda, Katalog) | Detail Produk |
| Tombol "Tambah ke Keranjang" | Keranjang |
| Tombol "Checkout" | Checkout |
| Tombol "Lanjut ke Pembayaran" | Pembayaran |
| Tombol "Bayar Sekarang" | Konfirmasi Pesanan |
| Tombol "Kembali ke Beranda" | Beranda |

**Alur Admin:** saat ini hanya satu layar (Kelola Produk), sehingga belum ada interaksi antar layar.

## 4. Panduan Visual

| Aspek | Keputusan |
|---|---|
| Ukuran frame | Desktop 1280 × 800 px |
| Font | Inter (Regular, Medium, Semi Bold, Bold) |
| Warna utama | Oranye `#D9612B` (aksi dan penekanan) |
| Warna latar | Krem `#FAF5ED`, kartu putih |
| Warna gelap | `#29211F` (viewer 3D, banner, sidebar admin) |
| Warna sukses | Hijau `#339966` |
| Gaya komponen | Sudut membulat (radius 8–20 px), garis tipis, bayangan minimal |

## 5. Keterbatasan Prototype

1. Viewer 3D hanya tampilan statis. Ilustrasi kamera berupa bentuk sederhana, bukan model GLB.
2. Slider ISO, aperture, dan shutter belum bisa digeser. Nilai dan pratinjau hasil hanya contoh.
3. Tombol "+ Bandingkan", "Lihat Riwayat Pesanan", dan menu admin belum terhubung karena layar tujuannya belum dibuat.
4. Kolom "Aksi" pada tabel admin agak mepet ke tepi kartu.
5. Wireframe v2 Sprint 1 memuat elemen di luar Product Backlog (flash sale, paket bundling, tukar tambah, kamera bekas, peta lokasi). Elemen tersebut tidak dimasukkan ke mockup ini.

## 6. Rencana Lanjutan

- Membuat halaman 10–13 (Perbandingan Kamera, Riwayat Pesanan, Dashboard Admin, Kelola Pesanan).
- Menambah varian kondisi gagal: stok habis dan pembayaran gagal.
- Menyesuaikan wireframe Sprint 1 agar memuat viewer 3D dan panel simulasi digital twin.
