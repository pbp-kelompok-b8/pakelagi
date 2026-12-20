# Pakelagi

Platform web listing pakaian preloved untuk komunitas Indonesia — Proyek Tengah Semester PBP 2026.

---

## 1. Deskripsi Aplikasi

**Pakelagi** adalah platform web tempat masyarakat Indonesia dapat menemukan dan memasang iklan pakaian *preloved* (bekas layak pakai) dengan harga terjangkau.

Ceritanya sederhana: banyak orang punya pakaian yang sudah tidak dipakai tetapi masih bagus, sementara di sisi lain banyak orang mencari pakaian murah yang sesuai ukuran, kondisi, dan lokasinya. Keduanya sulit bertemu. Penjual individu tidak punya tempat sederhana untuk memajang barangnya, dan pembeli kesulitan menyaring pilihan berdasarkan harga, ukuran, kondisi, serta kota. Di saat yang sama, informasi tentang penggunaan kembali pakaian nyaris tidak pernah muncul dalam pengalaman belanja biasa.

Pakelagi mempertemukan keduanya lewat katalog listing yang bisa dicari dan difilter, dilengkapi informasi kondisi barang, tag keberlanjutan, dan *sustainable guide*.

Penting untuk dicatat: situs web Pakelagi adalah **platform listing, bukan toko online penuh**. Pengguna menemukan barang dan menghubungi penjual melalui kontak yang dipilih penjual, sedangkan transaksi, pembayaran, pengiriman, dan serah terima berlangsung di luar aplikasi.

Aplikasi mobile menambahkan fitur khusus mobile lewat API: moderasi listing oleh moderator, upload foto listing, keranjang, checkout dengan **pembayaran simulasi** (tanpa data kartu atau payment gateway sungguhan), dan chat pembeli–penjual. Rinciannya ada di [`docs/feat/listings/mobile-extras-api.md`](docs/feat/listings/mobile-extras-api.md).

### Manfaat bagi masyarakat

- **Ekonomi** — pakaian layak pakai jadi lebih terjangkau, dan penjual individu punya lapak gratis tanpa perlu membuka toko online.
- **Lingkungan** — memperpanjang usia pakai pakaian dan mengurangi limbah tekstil dari budaya *fast fashion*.
- **Edukasi** — *sustainable guide* mengajarkan perawatan, perbaikan, *reuse*, dan belanja yang lebih sadar.
- **Lokal** — filter kota membantu pengguna menemukan penjual terdekat sehingga serah terima lebih mudah.
- **Kepercayaan** — informasi kondisi barang yang transparan, kontak penjual hanya untuk member terdaftar, serta fitur pelaporan dan moderasi.

### Yang **tidak** termasuk MVP

Untuk **situs web**: pembayaran/checkout/keranjang, pemesanan dan status transaksi, chat internal, dan upload berkas gambar (web memakai URL gambar eksternal dengan placeholder lokal jika gambar gagal dimuat). Untuk **web maupun mobile**: integrasi kurir, payment gateway sungguhan, kalkulator emisi karbon, dan alamat pickup presisi.

Keranjang, checkout dengan pembayaran simulasi, chat, dan upload foto tersedia khusus di aplikasi mobile (lihat paragraf di atas).

---

## 2. Anggota Kelompok

| No | Nama                                     | NPM            | Modul                |
| -- | ---------------------------------------- | -------------- | -------------------- |
| 1  | _Nugraha Kautsarrizqi Caksana_         | `2506541250` | Clothing Listings    |
| 2  | _Victoriano Iman Santosa_              | `2506544353` | User Profiles        |
| 3  | _David Liman_                          | `2506601956` | Saved Favorites      |
| 4  | _Muhammad Raihan Al Qadri Kusumaputra_ | `2506602334` | Sustainable Guides   |
| 5  | _Clevraldo Limuel_                     | `2506656583` | Reports & Moderation |

---

## 3. Daftar Modul dan Pembagian Kerja

Setiap modul wajib memiliki Models, Views, Templates, Forms, operasi yang sesuai dengan hak aksesnya, filter autentikasi, dan **minimal satu interaksi sisi klien** melalui HTMX atau respons parsial.

### Modul 1 — Clothing Listings (Anggota 1)

Model `Listing`. Inti aplikasi: katalog listing pakaian preloved dengan pencarian (judul/brand), filter (kategori, ukuran, kondisi, rentang harga, kota, tag keberlanjutan), dan pagination. Member mengelola listing miliknya sendiri (buat, lihat, ubah, hapus, ubah status `Available`/`Sold`); admin dapat memoderasi dan menyembunyikan (`Hidden`) semua listing. Termasuk integrasi Nominatim pada form listing dan filter katalog berbasis HTMX.

### Modul 2 — User Profiles (Anggota 2)

Model `Profile` (relasi 1–1 dengan Django `User`). Member membuat profil jika belum ada, membaca dan mengubah display name, bio singkat, kota umum, serta metode kontak (`email` / `instagram` / `other`), dan dapat menghapus data profilnya tanpa menghapus akun atau listing. Profil juga menyediakan tab ringkasan listing **Dijual** (status `Available`) dan **Terjual** (status `Sold`) milik pengguna. Ringkasan dapat dilihat publik, tetapi listing berstatus `Hidden` atau yang disembunyikan moderator tidak ditampilkan. Aturan privasi: contact value **hanya** ditampilkan kepada member yang sudah login, dan tidak boleh berisi alamat rumah.

### Modul 3 — Saved Favorites (Anggota 3)

Model `Favorite`. Member menambah listing ke favorit, melihat daftarnya, menulis catatan pribadi, dan menghapusnya. Daftar favorit bersifat privat per member, dan kombinasi `user`+`listing` harus unik. Tombol favorite bekerja via HTMX tanpa reload halaman.

### Modul 4 — Sustainable Guides (Anggota 4)

Model `Guide`. Member dapat mengirim draf tips perawatan pakaian dan melihat draf yang mereka kirim. Draf berstatus `Pending` dapat diedit atau dihapus oleh pengirim sebelum keputusan moderator. Admin meninjau dan menyetujui atau menolak draf; persetujuan tidak langsung menerbitkan guide—admin tetap menentukan kapan guide dipublikasikan. Admin juga dapat membuat dan mengelola artikel tentang slow fashion, perawatan pakaian, perbaikan, *reuse*, dan *conscious shopping*. Guest dan member dapat membaca guide yang sudah dipublikasikan (`is_published`).

### Modul 5 — Reports & Moderation (Anggota 5)

Model `Report`. Member melaporkan listing bermasalah (`Counterfeit`, `Misleading`, `Offensive`, `Prohibited Item`, `Other`), melihat report miliknya, serta memperbarui/menghapus report yang masih terbuka. Admin membaca semua report, memperbarui status (`Open` → `Reviewing` → `Resolved`/`Rejected`), menambahkan catatan moderasi privat, dan mengambil tindakan pada listing terkait.

### Pemetaan operasi CRUD per modul

Tabel ini menjelaskan aksi Create, Read, Update, dan Delete beserta letak/alur UI-nya. Path di bawah adalah URL yang direncanakan untuk implementasi; detail route dan batas akses dicatat juga di [spesifikasi bagian 8](docs/pakelagi-specification.md#8-halaman-dan-url-yang-direncanakan).

| Modul/data | Create — membuat | Read — melihat | Update — mengubah | Delete — menghapus |
|---|---|---|---|---|
| **Clothing Listings** (`Listing`) | Member mengisi form `/listings/create/`. | Publik melihat katalog `/listings/` dan detail `/listings/<id>/`; pemilik melihat semua listing miliknya melalui `/listings/mine/`. | Pemilik mengedit melalui `/listings/<id>/edit/` atau mengubah status `Available`/`Sold`; admin dapat mengubah status menjadi `Hidden` melalui moderasi. | Pemilik atau admin menghapus melalui `/listings/<id>/delete/`. |
| **User Profiles** (`Profile`) | Member membuat profil melalui `/profile/create/` (bila belum memiliki profil). | Member membaca profil sendiri di `/profile/`; publik membaca profil dan ringkasan listing melalui `/profile/<user_id>/`. Contact value hanya terlihat oleh member login. | Pemilik mengubah display name, bio, kota, dan kontak melalui `/profile/edit/`. | Pemilik menghapus data profilnya melalui `/profile/delete/`. Akun dan listing tidak ikut dihapus; profil publik tidak menampilkan informasi profil yang sudah dihapus. |
| **Saved Favorites** (`Favorite`) | Member menambahkan listing dari halaman detail atau katalog dengan tombol favorite HTMX (POST). | Member melihat daftar privat melalui `/favorites/`. | Pemilik mengubah catatan pribadi melalui `/favorites/<id>/edit/`. | Pemilik menghapus favorite melalui aksi hapus di `/favorites/` atau endpoint `/favorites/<id>/delete/`. |
| **Sustainable Guides** (`Guide`) | Member mengirim draf di `/guides/submit/`; admin membuat guide dari `/moderation/guides/create/`. | Pengirim melihat drafnya melalui `/guides/my-submissions/`; admin membaca semua guide/draf di `/moderation/guides/`; publik membaca guide terbit di `/guides/` dan `/guides/<slug>/`. | Pengirim mengubah draf hanya saat `Pending` melalui `/guides/submissions/<id>/edit/`; admin meninjau status draf dan mengedit konten/publikasi melalui halaman moderasi. | Pengirim menghapus drafnya hanya saat `Pending`; admin menghapus guide melalui `/moderation/guides/<id>/delete/`. |
| **Reports & Moderation** (`Report`) | Member membuat report pada listing melalui `/reports/create/<listing_id>/`. | Member membaca report sendiri di `/reports/`; admin membaca semua report di `/moderation/reports/`. | Pelapor mengubah report selama `Open` di `/reports/<id>/edit/`; admin mengubah status dan catatan moderasi melalui `/moderation/reports/<id>/`. | Pelapor menghapus report selama `Open` melalui `/reports/<id>/delete/`. Admin menangani report dengan status, bukan menghapus jejak moderasi. |

**Catatan profil:** penghapusan profil menghapus data `Profile` saja, bukan akun Django atau data listing/favorite/report. Profil dapat dibuat kembali. Untuk `Favorite`, tombol toggle yang sama dapat membuat favorite jika belum ada dan menghapusnya jika sudah ada; operasi tersebut tetap tunduk pada aturan unik user-listing.

> Kategori, ukuran, kondisi, status, alasan report, dan tag keberlanjutan memakai pilihan terkontrol (*choices*) pada model/form — tidak perlu modul terpisah.

---

## 4. Public API yang Digunakan

**Nominatim (OpenStreetMap) — Search API**

| Item            | Tautan                                                   |
| --------------- | -------------------------------------------------------- |
| Dokumentasi API | https://nominatim.org/release-docs/latest/api/Search/    |
| Usage Policy    | https://operations.osmfoundation.org/policies/nominatim/ |

**Cara pakai.** Pada form listing, seller mengetik kota atau area pickup umum. Server Django mengirim query ke Search API dengan `format=jsonv2` dan `countrycodes=id` (dibatasi Indonesia) serta jumlah hasil kecil. Seller memilih hasil yang sesuai, lalu aplikasi menyimpan **nama area, latitude, dan longitude** pada listing. Katalog memakai field kota untuk filter; koordinat tidak dipakai untuk menunjukkan alamat presisi.

Pencarian lokasi menerapkan *debouncing* di sisi klien agar query hanya dikirim setelah pengguna berhenti mengetik sejenak. Integrasi di server menerapkan pembatasan request dan caching. Jika API lambat, tidak tersedia, atau koneksi bermasalah, pengguna tetap dapat mengisi nama kota secara manual sehingga pembuatan listing dan filter katalog tidak terhenti.

**Kepatuhan terhadap Usage Policy:**

- Request dikirim dari server Django dengan User-Agent/Referer yang mengidentifikasi Pakelagi.
- Rate limit maksimal **satu request per detik** dijaga di sisi server.
- Hasil query di-cache agar query yang sama tidak dikirim berulang.
- Atribusi OpenStreetMap/Nominatim ditampilkan di UI.
- **Fallback:** jika Nominatim tidak tersedia, seller tetap bisa mengisi kota secara manual tanpa alamat lengkap. Dalam testing, respons Nominatim di-*mock* agar test tidak bergantung pada internet.

### Gambar listing

Listing menggunakan satu URL gambar eksternal (tidak ada upload gambar pada MVP). Template harus menangani URL yang tidak valid atau gambar yang gagal dimuat dengan menampilkan **placeholder lokal yang relevan**, agar katalog dan halaman detail tetap memiliki tampilan yang utuh. URL gambar pada data demo perlu diperiksa agar dapat diakses.

### Keamanan request HTMX

Template dasar `base.html` harus mengatur header token CSRF untuk request HTMX secara global. Dengan begitu, request yang mengubah data tetap lolos perlindungan CSRF Django, termasuk saat demo di PWS, tanpa perlu mengatur header berulang di setiap komponen.

---

## 5. Jenis / Peran Pengguna

| Peran            | Kebutuhan                                              | Akses utama                                                                                                                                          |
| ---------------- | ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Guest**  | Menemukan pakaian dan membaca informasi slow fashion   | Melihat listing berstatus `Available`, ringkasan listing publik pada profil, membaca guide yang dipublikasikan, dan membuka halaman detail. **Tidak** dapat melihat kontak penjual. |
| **Member** | Menjual pakaian, menyimpan pilihan, melaporkan masalah | Semua akses guest; CRUD listing miliknya, profile, favorite, dan report; dapat melihat kontak penjual serta mengirim dan mengelola draf guide miliknya yang masih `Pending`. |
| **Admin**  | Menjaga kualitas dan keamanan konten                   | Mengelola semua listing, guide dan moderasi draf guide, report, serta user melalui halaman moderasi. |

Satu akun member berperan sekaligus sebagai penjual dan pencari barang — **tidak ada** akun buyer dan seller yang terpisah.

---

## 6. Tautan Deployment PWS

```
PWS: http://david-liman-pakelagi.pws.cs.ui.ac.id
```

---

## 7. Tautan Desain Figma

```
Figma: https://www.figma.com/design/dCekkdFnlpwdcTY6vaXyrX/Web-Design?m=auto&t=WEkEhoembXHyU27W-1
```

---

## 8. Cara Menjalankan Project

### Prasyarat

- Python 3.11+ (lingkungan pengembangan memakai 3.14)
- `pip`

### Instalasi lokal

```bash
# 1. Clone repository
git clone https://github.com/pbp-kelompok-b8/pakelagi.git
cd pakelagi

# 2. Buat dan aktifkan virtual environment
python -m venv env

# Windows (Git Bash)
source env/Scripts/activate
# Windows (PowerShell)
env\Scripts\Activate.ps1
# macOS/Linux
source env/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Buat SECRET_KEY dan aktifkan DEBUG lokal di .env (cukup sekali saat setup)
python -c "from django.core.management.utils import get_random_secret_key; from dotenv import set_key; set_key('.env', 'SECRET_KEY', get_random_secret_key())"
python -c "from dotenv import set_key; set_key('.env', 'DEBUG', 'True')"

# 5. Jalankan migration (lokal memakai SQLite)
python manage.py migrate

# 6. Isi data contoh: 5 penjual contoh dengan 50 listing tersedia + 10 terjual (lihat bagian "Seed data")
python manage.py seed_listings

# 7. (Opsional) buat superuser untuk akses admin/moderasi
python manage.py createsuperuser

# 8. Jalankan development server
python manage.py runserver
```

Aplikasi berjalan di `http://127.0.0.1:8000/`.

`SECRET_KEY` wajib diatur melalui environment server atau file `.env` di root proyek. Environment server diprioritaskan atas `.env`. Gunakan key berbeda untuk lokal dan production, simpan tetap antar-restart, dan jangan commit nilainya. File `.env*` sudah diabaikan Git. Jika `SECRET_KEY` belum diatur, aplikasi akan gagal startup.

`DEBUG` dibaca dari environment dengan default `False`. Gunakan `DEBUG=True` untuk development lokal dan `DEBUG=False` di PWS. Nilai `true` tidak membedakan huruf besar-kecil; nilai lainnya menonaktifkan debug.

Saat `PRODUCTION=true`, cookie session dan CSRF otomatis memakai atribut `Secure`, sehingga browser hanya mengirimkannya melalui HTTPS. Akses PWS lewat HTTPS; development lokal dengan `PRODUCTION=false` tetap mendukung HTTP.

Secara default (`PRODUCTION` tidak diset atau `false`), project memakai **SQLite** (`db.sqlite3`) agar mudah dijalankan lokal tanpa setup PostgreSQL. Di production/PWS, atur `SECRET_KEY` baru sebelum deploy, lalu `PRODUCTION=true` beserta `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` agar aplikasi memakai **PostgreSQL**. File `.env.prod` tidak otomatis dibaca; gunakan environment server atau file bernama `.env`.

Untuk demo Flutter Web ke PWS, production mengizinkan origin tepat `http://localhost:54510`. Jalankan mobile dengan `flutter run -d chrome --web-port=54510`, atau gunakan `-d web-server --web-port=54510` untuk preview VS Code. Origin lain dapat ditambahkan melalui environment `CORS_ALLOWED_ORIGINS` (dipisahkan koma); konfigurasi ini tidak menggantikan origin demo bawaan. Port/host lain tidak otomatis diizinkan di production. Autentikasi, permission, dan CSRF untuk sesi web tetap berlaku.

### Seed data

```bash
python manage.py seed_listings
```

Perintah ini membuat data contoh untuk deployment pertama (spesifikasi §14):

| Isi | Jumlah |
|---|---|
| Akun penjual contoh (`sample_nina`, `sample_raka`, `sample_tika`, `sample_bagas`, `sample_dewi`) beserta profilnya | 5 |
| Listing **tersedia**, tepat 10 per kategori (Top, Bottom, Dress, Outerwear, Modest Wear) | 50 |
| Listing **terjual**, untuk mengisi cuplikan "Baru saja terjual" di etalase profil | 10 |

- **Aman dijalankan berulang.** Listing dikenali dari penjual dan judulnya, jadi menjalankannya lagi memperbarui data yang sama, tidak menggandakannya.
- `python manage.py seed_listings --reset` menghapus dulu semua listing milik akun contoh lalu membuatnya ulang. Listing pengguna asli tidak pernah disentuh.
- Akun contoh **tidak punya kata sandi** (tidak bisa dipakai login), dan kontaknya memakai `@example.com` (domain yang memang dicadangkan untuk contoh), jadi tidak ada data pribadi anggota kelompok.
- Data sengaja bervariasi: ukuran XS sampai XXL, keempat kondisi, 12 kota, harga Rp 45.000 sampai Rp 450.000, dan beragam tag keberlanjutan. Koordinat kota sudah dibulatkan sekitar 1 km.
- Foto memakai URL [Unsplash](https://unsplash.com/license) yang sudah dicek bisa diakses. Kalau suatu saat gagal dimuat, kartu menampilkan placeholder "Foto tidak tersedia".
- Data dan fotonya didefinisikan di `listings/seed_data.py`.

### Menjalankan test

```bash
python manage.py test
```

Test **tidak membutuhkan internet**: respons Nominatim di-mock. Untuk melihat cakupan (target kelompok minimal 80%):

```bash
pip install coverage
coverage run manage.py test
coverage report --include="listings/*,profiles/*,accounts/*" --omit="*/test_*.py,*/tests.py,*/migrations/*"
```

---

## 9. API Pakelagi (Django REST Framework)

API JSON untuk klien mobile tersedia di bawah prefix `/api/v1/`. Gunakan garis miring di akhir URL, `Accept: application/json`, dan `Content-Type: application/json` saat mengirim body JSON.

Setelah server lokal berjalan, coba endpoint publik tanpa login:

```bash
curl -H 'Accept: application/json' 'http://127.0.0.1:8000/api/v1/categories/'
```

### Endpoint per modul

Path di tabel relatif terhadap `/api/v1/`. Lihat dokumentasi tiap modul untuk payload, filter, bentuk respons, dan aturan akses.

| Modul | Metode dan path | Dokumentasi |
| --- | --- | --- |
| Akun | `POST` ke `accounts/register/`, `accounts/login/`, `accounts/logout/`, atau `accounts/delete/` | [Akun dan profil](docs/feat/profile/accounts-profiles-api-specification.md) |
| Profil | `POST profiles/`; `GET` dan `PATCH profiles/me/`; `GET profiles/<user_id>/` | [Akun dan profil](docs/feat/profile/accounts-profiles-api-specification.md) |
| Kategori | `GET categories/` | [Kategori](docs/feat/category/api.md) |
| Listing | `GET` dan `POST listings/`; `GET`, `PATCH`, dan `DELETE listings/<id>/`; `POST listings/<id>/status/`; `GET listings/mine/`, `GET listings/locations/`, dan `GET listings/sellers/<user_id>/` (etalase) | [Listing](docs/feat/listings/api.md) |
| Moderasi listing | `GET listings/moderation/`; `POST listings/<id>/moderate/` (hanya moderator/superuser) | [Fitur mobile](docs/feat/listings/mobile-extras-api.md) |
| Foto listing | `POST listings/photos/` (multipart); `GET listings/photos/<uuid>/` | [Fitur mobile](docs/feat/listings/mobile-extras-api.md) |
| Keranjang | `GET` dan `POST cart/`; `DELETE cart/<id>/` | [Fitur mobile](docs/feat/listings/mobile-extras-api.md) |
| Pesanan | `POST orders/checkout/`; `GET orders/` dan `GET orders/<id>/`; `POST orders/<id>/pay/`, `cancel/`, `complete/`; `GET orders/sales/` | [Fitur mobile](docs/feat/listings/mobile-extras-api.md) |
| Chat | `GET` dan `POST chats/`; `GET chats/unread/`; `GET` dan `POST chats/<id>/messages/`; `POST chats/<id>/read/` | [Fitur mobile](docs/feat/listings/mobile-extras-api.md) |
| Favorit | `GET` dan `POST favorites/`; `GET`, `PATCH`, dan `DELETE favorites/<id>/` | [Favorit](docs/feat/favorites/api.md) |
| Panduan | `GET` dan `POST guides/`; `GET guides/my-submissions/`; `GET`, `PUT`, `PATCH`, dan `DELETE guides/<id>/` | [Panduan](docs/feat/sustainable-guides/api.md) |
| Laporan | `GET` dan `POST reports/`; `GET`, `PUT`, `PATCH`, dan `DELETE reports/<uuid>/` | [Laporan](docs/feat/reports/api.md) |

### Login token untuk Flutter (mobile dan web)

Jalankan `python manage.py migrate` setelah memperbarui dependency dan kode backend untuk membuat tabel token DRF.

1. Kirim `POST /api/v1/auth/token/` dengan JSON `username` dan `password`, atau `POST /api/v1/auth/register/` dengan `username`, `password`, dan `password_confirmation` untuk akun baru.
2. Respons berisi `token`, `account`, `profile_complete`, dan `next`. Simpan token di memori, jangan mencetak atau memasukkannya ke repository.
3. Kirim header `Authorization: Token <token>` untuk request privat. Alur token tidak membutuhkan cookie maupun `X-CSRFToken`.
4. Jika `profile_complete: false`, kirim `POST /api/v1/profiles/` dengan `display_name` yang tidak kosong. Profil sendiri tersedia melalui `GET/PATCH /api/v1/profiles/me/`.
5. Kirim `POST /api/v1/auth/logout/` dengan header token untuk mencabut token. Token yang telah dicabut tidak dapat dipakai kembali.

Gunakan HTTPS untuk deployment. Token DRF bawaan tidak memiliki expiry otomatis; logout mencabut token tersebut. Token Flutter hanya disimpan di memori sehingga restart aplikasi membutuhkan login kembali.

Untuk menjalankan Flutter Web terhadap backend lokal dari direktori `pakelagi_mobile`:

```powershell
flutter run -d chrome --web-hostname=127.0.0.1 --web-port=3000 --dart-define=PAKELAGI_API_URL=http://127.0.0.1:8000
```

### Login sesi dan CSRF (kompatibilitas website)

1. Panggil `GET /accounts/login/` (halaman web, di luar prefix API) untuk memperoleh cookie `csrftoken`.
2. Kirim `POST /api/v1/accounts/login/` dengan JSON berisi `username` dan `password`, cookie `csrftoken`, serta header `X-CSRFToken` dengan nilai cookie tersebut. Saat memakai HTTPS, kirim `Origin` atau `Referer` dari origin yang sama dengan server untuk request yang mengubah data, termasuk login.
3. Simpan `sessionid` dan **`csrftoken` terbaru** dari respons login. Kirim cookie sesi untuk request privat. Untuk `POST`, `PUT`, `PATCH`, dan `DELETE`, kirim juga cookie CSRF dan header `X-CSRFToken` dengan nilai token terbaru.
4. Jika respons login berisi `profile_complete: false`, lengkapi profil lewat `POST /api/v1/profiles/` dengan `display_name` yang tidak kosong sebelum memakai endpoint khusus member.

---

## Informasi Tambahan

- **Repository Git:** [github.com/pbp-kelompok-b8/pakelagi](https://github.com/pbp-kelompok-b8/pakelagi)
- **Target deployment:** PWS dengan PostgreSQL
- **Seed data:** minimal 50 listing (10 per kategori) pada deployment pertama
- **Target test coverage:** 80%, fokus pada permission dan alur CRUD

### Milestone

| Waktu                                | Hasil                                                                                   |
| ------------------------------------ | --------------------------------------------------------------------------------------- |
| Checkpoint 1 — 16 September 2026    | Repository bersama, README awal, ide, peran, modul, API, pembagian anggota              |
| Checkpoint 2 — 28 Sep – 2 Okt 2026 | Template dasar, design system, integrasi awal, deployment pertama ke PWS                |
| Pengumpulan akhir — 23 Oktober 2026 | Semua modul terintegrasi, ≥50 listing, testing lulus, deployment aktif, README lengkap |

---

_Spesifikasi lengkap: [Pakelagi — Spesifikasi Produk dan Teknis](docs/pakelagi-specification.md)_
