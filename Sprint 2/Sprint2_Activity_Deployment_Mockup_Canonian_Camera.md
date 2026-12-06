# PEMODELAN SISTEM SPRINT 2
## Canonian Camera: Aplikasi Web Toko Kamera Digital Berbasis Digital Twin

Isi dokumen: **Diagram Activity**, **Diagram Deployment**, dan **Rencana Mockup**.

> **Catatan render:** diagram Activity memakai **PlantUML**, sehingga perlu dirender di https://www.plantuml.com/plantuml atau ekstensi PlantUML di VS Code. Diagram Deployment memakai **Mermaid** dan tampil otomatis di GitHub.

---

## 1. Diagram Activity

### 1.1 Activity: Pemesanan Kamera (Pembeli)

Alur mengikuti flowchart Sprint 1, ditambah swimlane dan tahap digital twin.

```plantuml
@startuml
|Pembeli|
start
:Buka website Canonian Camera;
if (Sudah punya akun?) then (tidak)
  :Registrasi akun;
endif
repeat
  :Input email dan password;
  |Sistem|
  :Validasi login;
  |Pembeli|
repeat while (Login berhasil?) is (tidak)
->ya;
:Lihat katalog kamera;
:Cari, filter, atau bandingkan kamera;
repeat
  :Pilih kamera dan lihat detail;
  :Putar/zoom model 3D & atur simulasi\n(opsional);
  :Tambahkan ke keranjang;
repeat while (Tambah kamera lain?) is (ya)
->tidak;
:Checkout pesanan;
:Isi alamat pengiriman;
|Sistem|
:Cek stok;
:Hitung ongkir;
|Pembeli|
repeat
  :Pilih metode pembayaran;
  |Sistem|
  :Proses pembayaran;
  |Pembeli|
repeat while (Pembayaran berhasil?) is (tidak)
->ya;
|Sistem|
:Simpan pesanan (paid), kurangi stok;
:Kirim notifikasi;
|Pembeli|
:Lihat konfirmasi pesanan;
|Admin|
:Verifikasi pembayaran;
:Update status (dikirim → selesai);
stop
@enduml
```

### 1.2 Activity: Admin Mengelola Produk

```plantuml
@startuml
|Admin|
start
:Login sebagai admin;
|Sistem|
:Validasi role = admin;
|Admin|
:Buka halaman Kelola Produk;
if (Aksi?) then (tambah)
  :Isi form produk\n(merek, tipe, harga, stok);
  :Unggah foto & model 3D (GLB);
  :Isi preset ISO/aperture/shutter;
else (ubah/hapus)
  :Pilih produk dari tabel;
  :Ubah data atau hapus produk;
endif
:Simpan;
|Sistem|
:Validasi data;
if (Data valid?) then (ya)
  :Simpan ke tabel produk & digital_twin;
  :Simpan file ke assets/models;
  :Tampilkan pesan berhasil;
else (tidak)
  :Tampilkan pesan kesalahan;
endif
|Admin|
:Lihat hasil di katalog;
stop
@enduml
```

---

## 2. Diagram Deployment

```mermaid
graph TB
    subgraph CLIENT_P[Perangkat Pembeli]
        BP[Browser<br/>HTML + CSS + JS + Three.js/model-viewer]
    end
    subgraph CLIENT_A[Perangkat Admin]
        BA[Browser<br/>Halaman Admin]
    end
    subgraph SERVER[Server Aplikasi - Lokal/Hosting]
        FL[Flask App<br/>Python]
        DB[(SQLite<br/>canonian.db)]
        FS[(assets/models<br/>file GLB dan foto)]
    end
    subgraph EXT[Layanan Eksternal]
        PAY[Simulasi Pembayaran<br/>future: Midtrans/Xendit]
        ONG[API Ongkir<br/>future: RajaOngkir]
        EM[Email<br/>future]
    end

    BP -->|HTTP/HTTPS| FL
    BA -->|HTTP/HTTPS| FL
    FL -->|SQL| DB
    FL -->|baca/tulis| FS
    FL -->|REST| PAY
    FL -.->|REST| ONG
    FL -.->|SMTP| EM
```

| Node | Teknologi | Fungsi |
|---|---|---|
| Perangkat Pembeli | Browser, HTML, CSS, JavaScript, Three.js/model-viewer | Menampilkan katalog, viewer 3D, keranjang, dan riwayat |
| Perangkat Admin | Browser | Mengelola produk, pesanan, dan melihat laporan |
| Flask App | Python, Flask, Werkzeug | Autentikasi, logika order dan stok, API `/api/produk`, `/api/order`, `/api/twin` |
| SQLite | `canonian.db` | Menyimpan users, kategori, produk, digital_twin, orders, order_items, payments |
| assets/models | Penyimpanan file | Menyimpan model 3D (GLB) dan foto produk |
| Simulasi Pembayaran | Dummy | Memproses pembayaran untuk demo (future: Midtrans/Xendit) |
| API Ongkir, Email | Future | Hitung ongkir (RajaOngkir) dan notifikasi email |

Garis putus-putus menandakan komponen *future* (belum diimplementasikan pada tahap awal).

---

## 3. Rencana Mockup

| No | Halaman | Tujuan | Elemen UI utama | Terkait |
|---|---|---|---|---|
| 1 | Beranda | Pintu masuk dan promosi | Topbar, logo, kolom cari, Akun/Keranjang/Login, menu kategori, banner utama, produk unggulan, footer | Wireframe v2 (sudah ada) |
| 2 | Registrasi & Login | Autentikasi | Form nama, email, password, tombol masuk/daftar | US-08 |
| 3 | Katalog | Menelusuri kamera | Filter (merek, tipe, harga, resolusi, sensor), kolom cari, kartu produk, tombol "Bandingkan" | US-01, US-02 |
| 4 | Detail Produk | Info lengkap dan digital twin | Galeri foto, spesifikasi, stok, harga, **viewer 3D**, **panel slider ISO/aperture/shutter + pratinjau hasil**, tombol keranjang, ulasan | US-03 s.d. US-05 |
| 5 | Perbandingan Kamera | Membandingkan 2–3 kamera | Tabel spesifikasi berdampingan | US-11 |
| 6 | Keranjang | Mengelola belanjaan | Daftar item, ubah jumlah, hapus, subtotal | US-07 |
| 7 | Checkout | Alamat dan ongkir | Form alamat, ongkir, ringkasan pesanan | US-07 |
| 8 | Pembayaran | Memilih metode bayar | QRIS, DANA, OVO, GoPay, Transfer Bank, status | US-07 |
| 9 | Konfirmasi Pesanan | Bukti pesanan | Nomor pesanan, rincian, status | US-07, US-09 |
| 10 | Riwayat Pesanan | Memantau pesanan | Daftar pesanan, status, detail | US-12 |
| 11 | Dashboard Admin | Ringkasan | Total penjualan, pesanan baru, stok menipis | US-13 |
| 12 | Kelola Produk | CRUD produk | Tabel produk, form (merek, tipe, harga, stok, foto, **unggah GLB**, **preset ISO/aperture/shutter**) | US-06 |
| 13 | Kelola Pesanan | Verifikasi dan status | Tabel pesanan, tombol verifikasi, ubah status | US-10 |

**Alur navigasi pembeli:** Beranda → Login → Katalog → Detail (+ digital twin) → Keranjang → Checkout → Pembayaran → Konfirmasi → Riwayat.

**Prioritas pembuatan mockup:** halaman 4 (Detail Produk + digital twin) lebih dulu karena belum ada di wireframe v2, lalu halaman 3, 6–8, dan 12.

### Catatan terhadap Wireframe v2
- Belum memuat viewer 3D dan panel simulasi digital twin.
- Elemen flash sale, paket bundling, tukar tambah, kamera bekas, lensa/aksesoris, dan peta lokasi belum ada di Product Backlog. Hapus atau tandai sebagai pengembangan lanjutan.
