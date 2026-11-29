> Sprint 2 · **Context** | [Use Case](02-usecase.md) | [Sequence](03-sequence.md) | [Class](04-class.md) | [State](05-state.md) · [README](README.md)

# Context Diagram — Canonian Camera

### 1.1 Tujuan
Menunjukkan Canonian Camera sebagai satu sistem utuh beserta entitas eksternal yang berinteraksi dengannya dan aliran data di antaranya.

### 1.2 Diagram
```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Helvetica, Arial, sans-serif","fontSize":"15px","lineColor":"#2b2b2b","edgeLabelBackground":"#ffffff"},"flowchart":{"curve":"linear","nodeSpacing":70,"rankSpacing":150,"padding":18}}}%%
flowchart LR
    PB["<b>Pembeli</b><br/><i>aktor</i>"]
    PG["<b>Payment Gateway</b><br/><i>sistem eksternal</i>"]
    CC(("<b>Canonian Camera</b><br/>Sistem Toko<br/>Kamera Digital"))
    AD["<b>Admin</b><br/><i>aktor</i>"]
    NF["<b>Layanan Notifikasi</b><br/><i>sistem eksternal</i>"]
    OE["<b>Layanan Ongkir<br/>dan Ekspedisi</b><br/><i>sistem eksternal</i>"]

    PB -- "Registrasi, login, pencarian dan filter,<br/>pengaturan simulasi digital twin,<br/>pesanan, alamat, ulasan, konfirmasi terima" --> CC
    CC -- "Katalog kamera, model 3D dan hasil simulasi,<br/>perbandingan, rekomendasi, invoice,<br/>status pesanan, nomor resi" --> PB

    CC -- "Permintaan pembayaran" --> PG
    PG -- "Status pembayaran" --> CC

    CC -- "Daftar pesanan,<br/>laporan penjualan dan stok" --> AD
    AD -- "Data produk (harga, stok, foto, model 3D),<br/>verifikasi pembayaran, update status pesanan" --> CC

    CC -- "Permintaan kirim notifikasi<br/>(email, WhatsApp)" --> NF
    NF -- "Status pengiriman notifikasi" --> CC

    CC -- "Permintaan ongkos kirim dan<br/>pengiriman (alamat, berat paket)" --> OE
    OE -- "Tarif ongkir, nomor resi,<br/>status pengiriman" --> CC

    classDef aktor fill:#D3E3F3,stroke:#2b2b2b,stroke-width:1.5px,color:#1b1b1b
    classDef eksternal fill:#F6E6B4,stroke:#2b2b2b,stroke-width:1.5px,color:#1b1b1b
    classDef sistem fill:#D8EBD0,stroke:#2b2b2b,stroke-width:2.5px,color:#1b1b1b
    class PB,AD aktor
    class PG,NF,OE eksternal
    class CC sistem
    linkStyle default stroke:#2b2b2b,stroke-width:1.5px
```

### 1.3 Penjelasan Entitas Eksternal
| Entitas | Peran | Input ke sistem | Output dari sistem |
|---|---|---|---|
| Pembeli | Pengguna yang mencari, mencoba, dan membeli kamera digital | Registrasi, login, pencarian dan filter, pengaturan simulasi (ISO, aperture, shutter speed), checkout, alamat pengiriman, ulasan, konfirmasi pesanan diterima | Katalog, model 3D dan hasil simulasi, perbandingan, rekomendasi, invoice, status pesanan, nomor resi |
| Admin | Pengelola toko | Data produk (harga, stok, foto, model 3D), verifikasi pembayaran, update status pesanan | Daftar pesanan, laporan penjualan dan stok |
| Payment Gateway | Layanan pembayaran pihak ketiga (sandbox pada tahap pengembangan) | Status pembayaran | Permintaan pembayaran |
| Layanan Notifikasi | Pengirim notifikasi status pesanan dan pembayaran | Status pengiriman notifikasi | Permintaan kirim notifikasi (email, WhatsApp) |
| Layanan Ongkir dan Ekspedisi | Penyedia tarif ongkos kirim dan pengantar paket ke alamat pembeli | Tarif ongkir, nomor resi, status pengiriman | Permintaan ongkos kirim dan pengiriman (alamat dan berat paket) |

### 1.4 Batas Sistem
- **Di dalam sistem:** katalog kamera digital (mirrorless, DSLR, pocket/compact), digital twin (viewer 3D dan simulator ISO, aperture, shutter speed), pencarian dan filter, perbandingan 2–3 kamera, rekomendasi, rating dan ulasan, keranjang, checkout, alamat pengiriman, verifikasi pembayaran, pengelolaan status pesanan, notifikasi in-app, dashboard admin dan laporan.
- **Di luar sistem:** proses di bank/e-wallet, pengantaran fisik paket oleh ekspedisi, penyedia email dan WhatsApp.

> Catatan: Proyek ini adalah tugas perkuliahan. Nama "Canonian" tidak berafiliasi dengan Canon, dan tidak memakai logo atau aset resmi Canon.
