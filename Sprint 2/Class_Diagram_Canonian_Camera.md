> Sprint 2 · [Context](01-context.md) | [Use Case](02-usecase.md) | [Sequence](03-sequence.md) | **Class** | [State](05-state.md) · [README](README.md)

# Class Diagram — Canonian Camera

### 4.1 Diagram
```mermaid
classDiagram
    class User {
        <<abstract>>
        -int id
        -String nama
        -String email
        -String passwordHash
        -String noHp
        -Date createdAt
        +register() boolean
        +login() boolean
        +logout() void
    }
    class Pembeli {
        +cariKamera(keyword) List
        +filterKamera(kategori, merek, harga, resolusi, sensor) List
        +lihatDigitalTwin(produkId) DigitalTwin
        +simulasi(produkId, iso, aperture, shutter) HasilSimulasi
        +bandingkanKamera(produkIds) List
        +checkout(alamatId) Pesanan
        +bayar(pesananId, metode) Pembayaran
        +beriUlasan(produkId, rating, komentar) Ulasan
    }
    class Admin {
        +kelolaProduk() void
        +kelolaDigitalTwin(produkId) void
        +kelolaStok(produkId, jumlah) void
        +verifikasiPembayaran(pembayaranId) void
        +perbaruiStatusPesanan(pesananId, status) void
        +isiResi(pesananId, nomorResi) void
        +lihatLaporan(periode) Laporan
    }
    class Alamat {
        -int id
        -String penerima
        -String jalan
        -String kota
        -String provinsi
        -String kodePos
    }
    class KategoriKamera {
        <<enumeration>>
        MIRRORLESS
        DSLR
        POCKET
    }
    class Produk {
        -int id
        -String merek
        -String tipe
        -KategoriKamera kategori
        -String sensor
        -String resolusi
        -int harga
        -int stok
        -int beratGram
        -String deskripsi
        -String fotoUrl
        -boolean aktif
        +tampilDetail() String
        +cekStok(jumlah) boolean
        +kurangiStok(jumlah) void
        +tambahStok(jumlah) void
    }
    class DigitalTwin {
        -int id
        -String modelUrl
        -int isoMin
        -int isoMax
        -float apertureMin
        -float apertureMax
        -String shutterMin
        -String shutterMax
        +validasi(iso, aperture, shutter) boolean
        +simulasi(iso, aperture, shutter) HasilSimulasi
    }
    class Keranjang {
        -int id
        -Date createdAt
        +tambahItem(produk, jumlah) void
        +ubahJumlah(produk, jumlah) void
        +hapusItem(produk) void
        +hitungSubtotal() int
    }
    class ItemKeranjang {
        -int id
        -int jumlah
    }
    class Pesanan {
        -int id
        -int subtotal
        -int ongkir
        -int total
        -String status
        -Date createdAt
        +buat() void
        +hitungTotal() int
        +ubahStatus(status) void
        +batalkan() void
    }
    class ItemPesanan {
        -int id
        -int jumlah
        -int hargaSatuan
        -int subtotal
    }
    class Pembayaran {
        -int id
        -String metode
        -int jumlahBayar
        -String status
        -String referensiGateway
        -Date waktuBayar
        +buatTransaksi() void
        +terimaCallback(status) void
        +verifikasi() void
        +tolak() void
    }
    class Pengiriman {
        -int id
        -String ekspedisi
        -String nomorResi
        -String status
        -Date tanggalKirim
        +isiResi(nomor) void
        +cekStatus() String
    }
    class Ulasan {
        -int id
        -int rating
        -String komentar
        -Date createdAt
    }
    class Notifikasi {
        -int id
        -String kanal
        -String pesan
        -boolean terkirim
        -Date createdAt
        +kirim() void
    }

    User <|-- Pembeli
    User <|-- Admin
    Pembeli "1" --> "0..*" Alamat : memiliki
    Pembeli "1" --> "1" Keranjang : memiliki
    Keranjang "1" *-- "0..*" ItemKeranjang : berisi
    ItemKeranjang "0..*" --> "1" Produk : merujuk
    Pembeli "1" --> "0..*" Pesanan : membuat
    Pesanan "1" *-- "1..*" ItemPesanan : berisi
    ItemPesanan "0..*" --> "1" Produk : merujuk
    Pesanan "0..*" --> "1" Alamat : dikirim ke
    Pesanan "1" --> "1" Pembayaran : dibayar dengan
    Pesanan "1" --> "0..1" Pengiriman : dikirim lewat
    Produk "1" --> "1" DigitalTwin : memiliki
    Produk --> KategoriKamera : berkategori
    Pembeli "1" --> "0..*" Ulasan : menulis
    Ulasan "0..*" --> "1" Produk : menilai
    User "1" --> "0..*" Notifikasi : menerima
    Admin ..> Produk : mengelola
    Admin ..> DigitalTwin : mengelola
    Admin ..> Pembayaran : memverifikasi
    Admin ..> Pesanan : memproses
```

### 4.2 Penjelasan Relationship
| Relasi | Jenis | Keterangan |
|---|---|---|
| User → Pembeli, Admin | Inheritance | Dibedakan lewat kolom `role` pada tabel `users`; atribut login diwarisi dari User |
| Pembeli → Alamat | Association (1 ke 0..*) | Satu pembeli dapat menyimpan banyak alamat pengiriman |
| Pembeli → Keranjang | Association (1 ke 1) | Satu pembeli hanya punya satu keranjang aktif |
| Keranjang ◆— ItemKeranjang | Composition | ItemKeranjang tidak bisa ada tanpa Keranjang |
| ItemKeranjang → Produk | Association (0..* ke 1) | Setiap baris keranjang memuat satu model kamera dengan jumlah tertentu |
| Pembeli → Pesanan | Association (1 ke 0..*) | Satu pembeli dapat membuat banyak pesanan |
| Pesanan ◆— ItemPesanan | Composition | ItemPesanan tidak bisa ada tanpa Pesanan; `hargaSatuan` disimpan sebagai snapshot saat checkout |
| ItemPesanan → Produk | Association (0..* ke 1) | Satu model kamera bisa dibeli berulang kali selama `stok` masih ada |
| Pesanan → Alamat | Association (0..* ke 1) | Setiap pesanan punya satu alamat tujuan |
| Pesanan → Pembayaran | Association (1 ke 1) | Pembayaran dibuat saat checkout lewat payment gateway (sandbox), lalu diverifikasi admin |
| Pesanan → Pengiriman | Association (1 ke 0..1) | Pengiriman baru tercatat setelah admin mengisi nomor resi |
| Produk → DigitalTwin | Association (1 ke 1) | Satu model kamera punya satu paket model 3D dan preset simulasi |
| Produk → KategoriKamera | Association | Kategori Mirrorless, DSLR, atau Pocket untuk katalog dan filter |
| Pembeli → Ulasan, Ulasan → Produk | Association (1 ke 0..*, 0..* ke 1) | Satu pembeli menulis banyak ulasan; satu produk dinilai banyak kali |
| User → Notifikasi | Association (1 ke 0..*) | Satu pengguna menerima banyak notifikasi (in-app, email, WhatsApp) |
| Admin ⇢ Produk, DigitalTwin, Pembayaran, Pesanan | Dependency | Admin memakai class tersebut untuk kelola katalog, model 3D, verifikasi pembayaran, dan pesanan |

> **Digital twin** diwakili class `DigitalTwin`: satu objek = satu paket model 3D (GLB) beserta rentang `isoMin`–`isoMax`, `apertureMin`–`apertureMax`, dan `shutterMin`–`shutterMax` sesuai kemampuan kamera aslinya. Method `validasi()` memastikan simulasi tidak menawarkan pengaturan yang mustahil dilakukan kamera tersebut. Berbeda dengan sistem yang melacak tiap unit fisik, digital twin di Canonian Camera melekat pada **model produk**, bukan pada nomor seri unit.

> Status `Pesanan`: Menunggu Pembayaran, Menunggu Verifikasi, Diproses, Dikirim, Selesai, Dibatalkan (lihat [State Diagram](05-state.md)).

Class di atas selaras dengan rencana tabel database (users, produk, digital_twin, alamat, keranjang, item_keranjang, pesanan, item_pesanan, pembayaran, pengiriman, ulasan, notifikasi).

> Proyek ini adalah tugas perkuliahan. Nama "Canonian" tidak berafiliasi dengan Canon, dan proyek tidak memakai logo, nama model, atau aset resmi Canon.
