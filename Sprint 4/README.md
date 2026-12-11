# Canonian Camera — Sprint 4

Aplikasi Sprint 4 yang mandiri, meneruskan alur toko Sprint 3 dan menambahkan perbandingan dua atau tiga kamera, ulasan pembeli terverifikasi, serta dashboard pemilik untuk ringkasan penjualan, pesanan terbaru, dan stok menipis. Source backend, frontend, skema/seed database, tes, requirements, dan blueprint deploy tersedia seluruhnya dalam folder ini.

Produk, nama toko, harga, stok, pembayaran, dan ongkir merupakan data contoh fiktif. Digital twin berupa ilustrasi CSS, bukan model kamera resmi. Pembayaran tetap simulasi dan tidak menghubungi bank, e-wallet, atau gateway nyata.

## Jalankan lokal di Windows

Membutuhkan Python 3.10+.

```powershell
cd "Sprint 4"
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Buka <http://127.0.0.1:5000>, lalu daftar akun pembeli. Pendaftaran publik selalu membuat peran `buyer`. SQLite lokal dibuat di `instance/canonian.sqlite`; seed produk dijalankan secara idempoten.

Untuk login pemilik/admin lokal tanpa menyimpan kredensial dalam source, atur variabel environment sebelum memulai server:

```powershell
$env:FLASK_SECRET_KEY = "<secret-acak>"
$env:DEMO_OWNER_EMAIL = "owner@example.test"
$env:DEMO_OWNER_PASSWORD = "<password-acak-minimal-16-karakter>"
python app.py
```

Akun demo pembeli opsional dapat dibuat dengan `DEMO_BUYER_EMAIL` dan `DEMO_BUYER_PASSWORD` (minimal 12 karakter). Setiap pasangan email/password harus disediakan lengkap. Password demo di-hash memakai Werkzeug scrypt; akun yang dikonfigurasi hanya dibuat/diperbarui oleh environment, bukan melalui registrasi publik.

## Demo cepat + akses dari laptop lain

Jalankan satu perintah di PowerShell (pertama kali sebagai Administrator agar firewall terbuka):

```powershell
cd "Sprint 4"
powershell -ExecutionPolicy Bypass -File .\run_demo.ps1
```

Skrip menyiapkan venv, membuat akun demo, membuka port 5000 untuk jaringan Private, lalu mencetak alamat seperti `http://192.168.x.x:5000`. Buka alamat itu dari laptop lain **yang tersambung ke Wi-Fi/LAN yang sama**.

| Peran | Email | Kata sandi |
|---|---|---|
| Pembeli | `pembeli@canonian.test` | `PembeliDemo#2026` |
| Owner (dashboard) | `owner@canonian.test` | `OwnerDemo#2026-Canon` |

**Tanpa login/register:** karena `run_demo.ps1` mengatur `DEMO_MODE=1`, halaman awal menampilkan tombol **Masuk sebagai Customer** dan **Masuk sebagai Admin** (admin = peran owner, bisa membuka Dashboard). Sekali klik, tanpa mengetik email/password. Akun ini bersama untuk semua pengunjung demo. Tanpa `DEMO_MODE=1` (termasuk di `render.yaml`), tombol tidak muncul dan endpoint `/api/auth/demo` menjawab 404.

**Menambah kamera tanpa SQL:** masuk sebagai Admin → Dashboard → bagian **Tambah kamera baru**. Isi nama, merek, kategori, spesifikasi, harga, stok, dan rentang ISO/aperture; kamera langsung muncul di katalog beserta digital twin dan simulatornya. Endpoint `POST /api/admin/products` diverifikasi role-nya di server.

Akun ini hanya untuk demo lokal; jangan dipakai pada deploy publik. `APP_HOST=0.0.0.0` membuat server menerima koneksi dari jaringan; default tetap `127.0.0.1`. Digital twin: buka kamera mana pun dari katalog, geser untuk memutar, scroll untuk zoom, dan atur ISO/aperture/shutter di simulator.

## Peran dan fitur Sprint 4

- **Buyer:** katalog, viewer/simulator, membandingkan 2–3 kamera, cart, checkout, pembayaran lokal, notifikasi, dan ulasan setelah pesanan berstatus dibayar.
- **Owner/admin:** semua fitur buyer ditambah API dan halaman dashboard operasional. Dashboard menampilkan jumlah pesanan, nilai transaksi berhasil, pesanan diproses, stok menipis, dan pesanan terbaru.
- Endpoint `/api/admin/*` memverifikasi role dari database di server untuk setiap request. Menyembunyikan navigasi di browser bukan kontrol akses.
- Ulasan dibatasi satu per pembeli per kamera, rating 1–5, komentar 3–500 karakter, serta mensyaratkan pesanan dibayar untuk kamera tersebut.
- Keranjang, pesanan, notifikasi, dan ulasan terikat ke akun. Password dan sesi tidak disimpan dalam plaintext; perubahan API dilindungi token CSRF.

## Tes

```powershell
python -m unittest discover -s tests -v
```

Tes otomatis menggunakan SQLite sementara. PostgreSQL dipilih otomatis bila `DATABASE_URL` diawali `postgres://` atau `postgresql://`; koneksi Render (`postgres://`) dinormalisasi otomatis. `FLASK_SECRET_KEY` wajib disetel ketika PostgreSQL dipakai di luar mode tes.

## Deploy ke Render + PostgreSQL

Blueprint deploy berada di [`render.yaml`](render.yaml) dan membuat web service publik serta PostgreSQL. Di Render:

1. Pastikan perubahan repository ini tersedia pada branch GitHub yang dapat dibaca Render. Buat Blueprint baru dari repository dan pilih file Blueprint `Sprint 4/render.yaml` (path kustom); tinjau service serta database sebelum deploy.
2. Saat diminta, isi `DEMO_OWNER_EMAIL` dan `DEMO_OWNER_PASSWORD` sebagai secret/env pada Render. Gunakan password acak minimal 16 karakter yang tidak dipakai di tempat lain. Jangan menaruh password atau URL database pada source, ZIP publik, atau screenshot.
3. Env `FLASK_SECRET_KEY` dibuat otomatis oleh Blueprint. `DATABASE_URL` terhubung ke database Render, dan cookie secure diaktifkan untuk HTTPS. Demo buyer bersifat opsional.
4. Tunggu health check `/healthz` lulus. URL publik akan ditampilkan di halaman service Render; gunakan URL `onrender.com` itu untuk mengakses dari perangkat lain.
5. Untuk sesi publik yang selalu siap dan database dengan retensi berkelanjutan, pilih instance plan berbayar yang sesuai. Blueprint contoh menggunakan free plan; free web service dapat sleep dan free PostgreSQL memiliki batas retensi/masa berlaku yang ditentukan Render. Tinjau harga, masa retensi, backup, dan kebijakan terkini di Render sebelum mengandalkan data.

Bootstrap schema/seed berjalan saat app dimulai; produk contoh dimasukkan tanpa menimpa data yang sudah ada. Akun owner dibuat dari secret environment yang disediakan. Tidak ada password admin default. Saat `DEMO_OWNER_PASSWORD` dirotasi, hash akun tersebut diperbarui pada startup berikutnya.

> Belum ada URL live yang dijanjikan dari source lokal ini. Deployment nyata memerlukan Blueprint dibuat pada akun Render yang berwenang, env owner diisi dengan aman, dan deploy berhasil. Route health check hanya mengonfirmasi proses web dan koneksi database.

## Lingkup yang tidak termasuk

Tidak ada integrasi pembayaran, ongkir, email/WhatsApp, login sosial, upload gambar/model, CRUD produk admin lengkap (hanya tambah kamera yang tersedia; edit/hapus belum), moderasi ulasan, atau data produk kamera/merek dagang nyata. Proyek ini tugas perkuliahan dan tidak berafiliasi dengan Canon maupun menggunakan aset resminya.
