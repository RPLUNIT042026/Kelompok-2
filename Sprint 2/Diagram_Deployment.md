# DIAGRAM DEPLOYMENT
## Canonian Camera: Aplikasi Web Toko Kamera Digital Berbasis Digital Twin

## 1. Diagram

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

Garis putus-putus menandakan komponen *future* (belum diimplementasikan pada tahap awal).

## 2. Penjelasan Node

| Node | Teknologi | Fungsi |
|---|---|---|
| Perangkat Pembeli | Browser, HTML, CSS, JavaScript, Three.js/model-viewer | Menampilkan katalog, viewer 3D, keranjang, dan riwayat pesanan |
| Perangkat Admin | Browser | Mengelola produk, pesanan, dan melihat laporan |
| Flask App | Python, Flask, Werkzeug | Autentikasi, logika order dan stok, API `/api/produk`, `/api/order`, `/api/twin` |
| SQLite | `canonian.db` | Menyimpan tabel users, kategori, produk, digital_twin, orders, order_items, payments |
| assets/models | Penyimpanan file | Menyimpan model 3D (GLB) dan foto produk |
| Simulasi Pembayaran | Dummy | Memproses pembayaran untuk demo (future: Midtrans/Xendit) |
| API Ongkir | REST API (future) | Menghitung ongkos kirim (RajaOngkir) |
| Email | SMTP (future) | Mengirim notifikasi status pesanan |

## 3. Penjelasan Koneksi

| Dari | Ke | Protokol | Keterangan |
|---|---|---|---|
| Browser Pembeli | Flask App | HTTP/HTTPS | Mengakses halaman dan memanggil API |
| Browser Admin | Flask App | HTTP/HTTPS | Mengelola produk, pesanan, dan laporan |
| Flask App | SQLite | SQL | Menyimpan dan mengambil data |
| Flask App | assets/models | Akses file | Membaca dan menyimpan file GLB dan foto |
| Flask App | Simulasi Pembayaran | REST | Meminta dan menerima status pembayaran |
| Flask App | API Ongkir | REST (future) | Meminta biaya ongkir |
| Flask App | Email | SMTP (future) | Mengirim notifikasi |
