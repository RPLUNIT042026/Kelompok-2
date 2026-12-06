# PEMODELAN SISTEM (SPRINT 2)
## Canonian Camera: Aplikasi Web Toko Kamera Digital Berbasis Digital Twin

Dokumen ini berisi hasil Sprint 2: Diagram Konteks, Use Case, Activity, Sequence, Deployment, dan Rencana Mockup. Seluruh pemodelan mengacu pada hasil Sprint 1 (Function Point, Product Backlog, Flowchart, Arsitektur, ERD, dan Wireframe).

> **Catatan render:** diagram **Mermaid** tampil otomatis di GitHub. Diagram **PlantUML** (Use Case dan Activity) perlu dirender di https://www.plantuml.com/plantuml atau ekstensi PlantUML di VS Code.

---

## 1. Diagram Konteks

```mermaid
graph LR
    P[Pembeli]
    A[Admin]
    S((0<br/>Sistem Canonian Camera))
    PAY[Simulasi Pembayaran<br/>future: Midtrans/Xendit]
    ONG[API Ongkir<br/>future: RajaOngkir]
    EM[Notifikasi Email<br/>future]

    P -->|data registrasi, login, pencarian, keranjang, alamat, metode bayar, setting simulasi kamera| S
    S -->|katalog, detail produk, model 3D, hasil simulasi, konfirmasi pesanan, riwayat, notifikasi| P
    A -->|login, data produk, stok, foto, model 3D, verifikasi bayar, update status| S
    S -->|data pesanan, laporan transaksi, dashboard penjualan dan stok| A
    S -->|permintaan pembayaran| PAY
    PAY -->|status pembayaran| S
    S -.->|alamat tujuan, berat| ONG
    ONG -.->|biaya ongkir| S
    S -.->|pesan status pesanan| EM
```

Entitas eksternal: **Pembeli** dan **Admin** (sesuai kolom `role` pada ERD), serta layanan eksternal pembayaran, ongkir, dan email. Garis putus-putus menandakan fitur *future*.

---

## 2. Diagram Use Case

```plantuml
@startuml
left to right direction
actor Pembeli
actor Admin
actor "Simulasi Pembayaran" as PAY

rectangle "Sistem Canonian Camera" {
  usecase "Registrasi" as UC01
  usecase "Login" as UC02
  usecase "Lihat Katalog" as UC03
  usecase "Cari & Filter Kamera" as UC04
  usecase "Lihat Detail Produk" as UC05
  usecase "Putar & Zoom Model 3D" as UC06
  usecase "Atur Simulasi ISO/Aperture/Shutter" as UC07
  usecase "Bandingkan Kamera" as UC08
  usecase "Kelola Keranjang" as UC09
  usecase "Checkout" as UC10
  usecase "Hitung Ongkir" as UC11
  usecase "Pembayaran" as UC12
  usecase "Lihat Riwayat Pesanan" as UC13
  usecase "Terima Notifikasi" as UC14
  usecase "Beri Rating & Ulasan" as UC15
  usecase "Lihat Rekomendasi" as UC16
  usecase "Kelola Produk" as UC17
  usecase "Kelola Model 3D & Preset" as UC18
  usecase "Verifikasi Pembayaran &\nUpdate Status Pesanan" as UC19
  usecase "Lihat Dashboard & Laporan" as UC20
}

Pembeli --> UC01
Pembeli --> UC02
Pembeli --> UC03
Pembeli --> UC05
Pembeli --> UC08
Pembeli --> UC09
Pembeli --> UC10
Pembeli --> UC13
Pembeli --> UC15
Pembeli --> UC16
Admin --> UC02
Admin --> UC17
Admin --> UC19
Admin --> UC20

UC03 <.. UC04 : <<extend>>
UC05 <.. UC06 : <<extend>>
UC06 <.. UC07 : <<extend>>
UC10 ..> UC02 : <<include>>
UC10 ..> UC11 : <<include>>
UC10 ..> UC12 : <<include>>
UC17 ..> UC18 : <<include>>
UC19 ..> UC14 : <<include>>
UC12 -- PAY
@enduml
```

### Pemetaan ke Product Backlog

| Use Case | User Story |
|---|---|
| UC03 | US-01 |
| UC04 | US-02 |
| UC05 | US-03 |
| UC06 | US-04 |
| UC07 | US-05 |
| UC17, UC18 | US-06 |
| UC09, UC10, UC12 | US-07 |
| UC01, UC02 | US-08 |
| UC14 | US-09 |
| UC19 | US-10 |
| UC08 | US-11 |
| UC13 | US-12 |
| UC20 | US-13 |
| UC15 | US-14 |
| UC16 | US-15 |

### Deskripsi Use Case Utama: Checkout

| Elemen | Isi |
|---|---|
| Aktor | Pembeli (sekunder: Simulasi Pembayaran) |
| Prasyarat | Sudah login dan keranjang berisi minimal 1 kamera |
| Alur utama | Pembeli klik Checkout, lalu mengisi alamat kirim. Sistem menghitung ongkir, pembeli memilih metode bayar (QRIS, DANA, OVO, GoPay, Transfer Bank), dan sistem memproses pembayaran. Setelah sukses, status pesanan menjadi `paid`, stok berkurang, dan konfirmasi pesanan tampil. |
| Alur alternatif | (a) Stok tidak cukup: pesanan ditolak dan pembeli diminta mengubah jumlah. (b) Pembayaran gagal: pembeli kembali memilih metode bayar. |
| Pascakondisi | Data tersimpan di `orders`, `order_items`, dan `payments` |

---

## 3. Diagram Activity (Alur Pemesanan)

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

---

## 4. Diagram Sequence

### 4.1 Login (semua pengguna)

```mermaid
sequenceDiagram
    actor U as Pengguna
    participant B as Browser
    participant F as Flask
    participant S as SQLite

    U->>B: Isi email dan password
    B->>F: POST /api/login
    F->>S: SELECT user WHERE email
    S-->>F: data user (password_hash, role)
    F->>F: Verifikasi hash (Werkzeug)
    alt valid
        F-->>B: JSON (token/session, role)
        B-->>U: Arahkan ke katalog / dashboard admin
    else tidak valid
        F-->>B: JSON (error)
        B-->>U: Pesan login gagal
    end
```

### 4.2 Checkout dan pembayaran

```mermaid
sequenceDiagram
    actor U as Pembeli
    participant B as Browser
    participant F as Flask
    participant S as SQLite
    participant P as Simulasi Pembayaran

    U->>B: Isi alamat, klik Checkout
    B->>F: POST /api/order (item, alamat)
    F->>S: Cek stok produk
    S-->>F: Stok tersedia
    F->>S: INSERT orders dan order_items (status: pending)
    F-->>B: Ringkasan + ongkir
    U->>B: Pilih metode bayar (QRIS/DANA/OVO/GoPay/Transfer)
    B->>F: POST /api/order/id/bayar
    F->>P: Minta pembayaran
    P-->>F: Status sukses
    F->>S: INSERT payments (sukses), UPDATE orders (paid), UPDATE produk (stok)
    F-->>B: JSON (detail pesanan)
    B-->>U: Konfirmasi pesanan
```

### 4.3 Digital twin dan simulasi kamera

```mermaid
sequenceDiagram
    actor U as Pembeli
    participant B as Browser
    participant F as Flask
    participant S as SQLite
    participant M as assets/models

    U->>B: Buka detail kamera
    B->>F: GET /api/twin/id
    F->>S: SELECT digital_twin WHERE produk_id
    S-->>F: model_url, rentang ISO/aperture/shutter
    F-->>B: JSON data digital twin
    B->>M: Muat file GLB
    M-->>B: Model 3D
    B-->>U: Tampilkan kamera 3D (putar dan zoom)
    U->>B: Atur ISO, aperture, shutter speed
    B->>B: Hitung perkiraan hasil foto
    B-->>U: Tampilkan pratinjau simulasi
```

### 4.4 Admin menambah produk

```mermaid
sequenceDiagram
    actor A as Admin
    participant B as Browser
    participant F as Flask
    participant S as SQLite
    participant M as assets/models

    A->>B: Isi form produk + unggah foto dan GLB
    B->>F: POST /api/produk
    F->>F: Validasi role = admin
    F->>M: Simpan file model 3D
    F->>S: INSERT produk dan digital_twin
    F-->>B: JSON (berhasil)
    B-->>A: Kamera tampil di katalog
```

---

## 5. Diagram Deployment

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

---

## 6. Rencana Mockup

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

---

## 7. Catatan Ketidaksesuaian dengan Sprint 1

1. **Wireframe v2 belum memuat digital twin**, padahal itu fitur utama. Perlu wireframe Halaman Detail Produk dengan viewer 3D dan panel simulasi.
2. **Beberapa elemen wireframe di luar scope backlog**: flash sale, paket bundling, tukar tambah, kamera bekas, lensa/aksesoris, peta lokasi. Sebaiknya dihapus, ditandai "pengembangan lanjutan", atau ditambahkan ke Product Backlog.
3. **Flowchart mewajibkan login sebelum melihat katalog**, sedangkan wireframe menampilkan katalog di beranda. Perlu disepakati apakah katalog boleh dilihat tanpa login (lazimnya login diminta saat checkout). Diagram di atas mengikuti flowchart.
4. **Tabel `payments` ada di ERD tetapi belum di dokumen arsitektur**, sehingga sebaiknya disamakan.
