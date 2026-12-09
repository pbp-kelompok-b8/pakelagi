# Spesifikasi Integrasi Flutter untuk Akun dan Profil Pakelagi

## 1. Tujuan dan batas dokumen

Dokumen ini menetapkan pekerjaan integrasi biodata profil antara backend Django di repositori `pakelagi/` dan aplikasi Flutter pada repositori saudara `pakelagi_mobile/`. Tujuannya adalah memastikan Flutter menggunakan kontrak DRF yang sudah tersedia, menjaga privasi data profil, dan melengkapi bagian klien/backend yang masih kurang.

Dokumen ini **bukan** instruksi untuk mengganti autentikasi website. Website tetap memakai sesi Django dan CSRF. Klien Flutter Android/native dan Flutter Web menggunakan token DRF melalui header `Authorization: Token <key>`.

Sumber kebenaran:

- Kontrak payload, field, validasi, dan status endpoint: [Spesifikasi API Akun dan Profil (DRF)](accounts-profiles-api-specification.md).
- Istilah domain: [`../../../CONTEXT.md`](../../../CONTEXT.md).
- Backend: `accounts/token_api.py`, `accounts/api.py`, `profiles/api.py`, `profiles/api_urls.py`, `pakelagi/settings.py`.
- Klien: `pakelagi_mobile/lib/core/api_session.dart`, `lib/core/api_config.dart`, `lib/profiles/models/profile.dart`, `lib/profiles/services/profile_service.dart`, dan `lib/profiles/screens/profile_form_page.dart`.

Bila ada perbedaan, spesifikasi API menjadi acuan bentuk request/response backend; dokumen ini menjadi acuan perilaku Flutter dan pekerjaan integrasi lintas repositori.

## 2. Keputusan dan istilah domain

- **Akun** adalah identitas untuk autentikasi. **Profil** adalah biodata/tampilan yang terkait dengan akun, bukan sinonim akun.
- **Member** adalah pengguna login dengan profil lengkap, yaitu `display_name` tidak kosong setelah trim. Login tanpa profil lengkap tidak memberi akses Member.
- **Email akun** adalah data privat akun, terpisah dari `contact_type=email`; jangan tampilkan sebagai kontak penjual.
- **Kontak penjual** terdiri dari metode/nilai kontak utama dan nomor telepon tambahan. Nilainya hanya boleh diperoleh/dilihat pemilik profil atau Member lengkap, tidak oleh Guest atau pengguna login yang belum onboarding.
- Foto avatar/sampul memakai URL HTTPS eksternal. Flutter tidak mengunggah file ke Pakelagi.
- Profil publik hanya memuat biodata publik dan kontak yang diizinkan server. Dokumen ini tidak menambahkan listing atau etalase barang ke JSON API.

## 3. Status implementasi yang sudah diverifikasi

Status berikut merupakan inventaris awal kode, bukan pengganti verifikasi akhir setelah pekerjaan:

| Kapabilitas | Status awal |
|---|---|
| Backend token login/register/logout | Sudah ada di `/api/v1/auth/token/`, `/api/v1/auth/register/`, `/api/v1/auth/logout/`; tes token tersedia di `accounts/test_token_api.py`. |
| API profil | Sudah ada: onboarding `POST /api/v1/profiles/`; profil sendiri `GET/PATCH /api/v1/profiles/me/`; profil publik `GET /api/v1/profiles/<user_id>/`. |
| Autentikasi token pada endpoint profil | Didukung; `AccountsAPIView` memprioritaskan `TokenAuthentication`, kemudian autentikasi sesi yang memeriksa CSRF. Tes membuat/mengubah profil memakai token. |
| Klien Flutter token dalam memori | Sudah ada di `ApiSession`; login/register mengisi token, request mengirim Authorization, logout mencoba mencabut token dan selalu membersihkan state lokal. Tidak ada persistensi lintas restart. |
| Onboarding dan form pemilik | Model input, service POST/PATCH, form, dan route guard awal sudah ada. |
| Data profil publik | Model dan `ProfileService.fetchPublic` sudah ada, tetapi belum ada screen Flutter yang menggunakannya untuk menampilkan profil. |
| CORS development | Regex localhost/127.0.0.1 tersedia untuk development. |
| CORS production Flutter Web | Belum membaca allowlist `CORS_ALLOWED_ORIGINS`; merupakan gap backend yang harus ditutup sebelum penerimaan Flutter Web production. |
| Dokumentasi Flutter | `pakelagi_mobile/README.md` masih menjelaskan cookie sesi/CSRF untuk klien umum, bertentangan dengan alur token yang sekarang dipakai Flutter. |
| Etalase listing JSON | Tidak tersedia di API profil; tidak termasuk pekerjaan spesifikasi ini. |
| Penghapusan akun dari Flutter | Terpisah dari integrasi profil. Service yang ada menggunakan transport sesi+CSRF; migrasi atau desain ulang tidak termasuk dokumen ini. |

Implementasi harus membedakan status **sudah ada**, **gap yang harus diselesaikan**, dan **tidak termasuk**. Jangan membuat ulang endpoint yang sudah ada hanya agar namanya sama dengan contoh Tutorial 10.

## 4. Target platform dan konfigurasi API

### 4.1 Android/native

- Aplikasi mengakses backend melalui URL HTTPS deployment.
- Untuk emulator Android terhadap backend lokal, gunakan host komputer `10.0.2.2`, misalnya `http://10.0.2.2:8000`.
- Perangkat Android fisik dapat memakai `adb reverse tcp:8000 tcp:8000` dan URL `http://localhost:8000`, atau alamat jaringan komputer yang dapat dijangkau.
- HTTP lokal hanya untuk development. Deployment harus HTTPS.
- CORS tidak berlaku pada transport native Android/iOS.

### 4.2 Flutter Web

- Development browser menggunakan URL backend lokal dan origin localhost yang diizinkan.
- Browser menerapkan CORS. Konfigurasi CORS bukan autentikasi dan tidak menghilangkan kebutuhan token.
- Production hanya mengizinkan origin exact yang disetujui dari environment `CORS_ALLOWED_ORIGINS`, daftar dipisahkan koma. Jangan memakai wildcard. Origin yang kosong/tidak terdaftar harus ditolak.
- Daftar production perlu memuat origin lengkap termasuk skema dan port bila bukan port default, tanpa path aplikasi.
- Jangan menyamakan `CSRF_TRUSTED_ORIGINS` dengan allowlist CORS: keduanya memiliki fungsi berbeda.

### 4.3 URL API

- Klien Flutter menggunakan konfigurasi base URL yang dapat diganti saat build/run. Jangan menanam kredensial atau token ke dalam URL.
- URL harus tanpa slash akhir jika konstruksi URI klien menggabungkan prefix `/api/v1`.
- Build lokal Android, browser, dan deployment harus diuji dengan konfigurasi URL masing-masing; jangan menyimpulkan bahwa base URL yang lolos di Android pasti benar di Web.

## 5. Kontrak autentikasi dan state klien

### 5.1 Endpoint token

| Operasi | Request | Respons/efek yang diharapkan |
|---|---|---|
| Login | `POST /api/v1/auth/token/` dengan JSON `username`, `password` | `200`; token, ringkasan account, `profile_complete`, dan `next`. Kredensial tidak valid/nonaktif menghasilkan `401` generik. Tidak membuat cookie sesi. |
| Registrasi | `POST /api/v1/auth/register/` dengan JSON username, password, password_confirmation, serta field registrasi opsional yang diterima backend | `201`; account dan token baru, status kelengkapan profil, serta `next`. Tidak membuat cookie sesi. |
| Logout | `POST /api/v1/auth/logout/` dengan header token | `204 No Content`; hanya token yang mengautentikasi request dicabut. |

Setiap operasi profil privat mengirim:

```http
Authorization: Token <key>
Accept: application/json
Content-Type: application/json
```

Tidak menggunakan `sessionid`, cookie `csrftoken`, atau header `X-CSRFToken` dalam alur Flutter token. Flutter Web tetap membutuhkan CORS yang benar.

### 5.2 Siklus hidup token

- Simpan token hanya di memori aplikasi, di state/session bersama yang ada (`ApiSession` atau padanan). Token tidak dipertahankan setelah aplikasi ditutup/restart; pengguna login lagi.
- Jangan masukkan token ke log, analytics, crash report, clipboard, URL, atau repository.
- Jangan meneruskan header Authorization ke origin lain atau mengikuti redirect yang dapat meneruskan kredensial. Pastikan URL request tetap pada origin API yang dikonfigurasi.
- Logout selalu menghapus token dan data akun lokal di `finally`, walaupun request pencabutan token gagal. Beri feedback aman bahwa token lokal sudah dihapus tetapi pencabutan server mungkin belum terkonfirmasi.
- Respons `401` dari endpoint yang memerlukan token menghapus state login lokal, memberi tahu UI, lalu meminta login lagi. Untuk aksi yang baru dicoba, pertahankan tujuan lokal yang aman bila memungkinkan agar bisa dilanjutkan setelah login.
- Jangan menyamakan semua `403` dengan sesi habis. `403` berkode `profile_incomplete` berarti token valid tetapi onboarding dibutuhkan; `403` lain dapat berarti izin ditolak atau CSRF pada jalur sesi.
- Server `next` hanya boleh dipakai sebagai petunjuk rute internal yang dikenali/di-allowlist. Jangan melakukan navigasi ke URL arbitrary yang diterima dari server atau parameter pengguna.
- API token bawaan DRF tidak memiliki expiry otomatis. Token yang dicabut dan akun nonaktif harus dianggap tidak autentik (umumnya `401`).

### 5.3 Route guard dan onboarding

- Guest yang memulai aksi Member diarahkan ke alur login atau registrasi.
- Setelah login/register, jika `profile_complete == false`, arahkan ke layar onboarding profil sebelum melanjutkan aksi Member.
- Untuk pengguna yang sudah login tetapi profilnya belum lengkap, route guard mengarahkan ke onboarding dan tidak mengizinkan aksi Member sampai onboarding sukses.
- Onboarding meminta sekurangnya `display_name`; field biodata lain opsional sesuai kontrak API. Pengguna boleh membatalkan, tetapi aplikasi tidak boleh menandainya sebagai Member atau menjalankan aksi yang memerlukan Member.
- Setelah onboarding berhasil, perbarui state `profileComplete` dan ringkasan display name di state aplikasi, kemudian kembalikan pengguna ke aksi/tujuan lokal awal bila konteks masih mounted dan tujuan masih valid.
- Tidak boleh ada loop guard antara login dan onboarding. Halaman publik, login/register, dan onboarding sendiri harus dapat dibuka tanpa guard yang memanggil dirinya berulang.

## 6. Kontrak profil dan pekerjaan klien

### 6.1 Profil sendiri

Endpoint:

- `POST /api/v1/profiles/` untuk membuat profil atau melengkapi profil yang belum lengkap.
- `GET /api/v1/profiles/me/` untuk mengambil profil sendiri.
- `PATCH /api/v1/profiles/me/` untuk mengubah profil sendiri secara parsial.

Model Flutter harus menangani atribut berikut:

| Field | Sifat di UI/model |
|---|---|
| `user_id` | Hanya-baca, numerik; identitas pemilik. |
| `display_name` | Wajib untuk onboarding, trim whitespace, maksimum 150 karakter. |
| `bio` | Opsional, maksimum 500 karakter. |
| `city` | Opsional, maksimum 100 karakter; jelaskan agar pengguna memasukkan kota/area umum, bukan alamat rumah. |
| `avatar_url`, `cover_url` | Opsional URL HTTPS eksternal, maksimum 2048 karakter; bukan upload. Sediakan hapus terpisah ketika edit. |
| `phone_number` | Opsional, dinormalisasi backend; tidak diverifikasi. Maksimum 16 karakter tersimpan. |
| `contact_type` | Opsional: `email`, `instagram`, atau `other`. |
| `contact_value` | Opsional dan harus kosong/terisi bersama `contact_type`, maksimum 254 karakter. |
| `email` pada `account` | Email akun privat, opsional dan belum diverifikasi; tampilkan hanya di form/area akun pemilik, tidak sebagai kontak penjual. |
| `username` pada `account` | Hanya-baca pada form profil. |
| `created_at`, `updated_at` | Hanya-baca, ISO 8601; boleh diparse untuk tampilan tetapi bukan field yang dapat diedit. |

Validasi klien dapat membantu UX, tetapi validasi backend selalu otoritatif. Tampilkan error backend per-field dekat field terkait dan pertahankan nilai aman yang sudah dimasukkan saat validasi gagal. Jangan hanya mengandalkan validasi regex klien untuk URL, telepon, kontak, atau alamat.

### 6.2 Semantik POST dan PATCH

- Onboarding/profil belum lengkap: kirim POST dengan `display_name` dan semua field opsional yang dimaksud. Sesuai kontrak onboarding penuh, field opsional yang tidak dikirim dianggap kosong; klien harus menghindari menghilangkan field yang telah diisi jika melakukan pelengkapan profil lama.
- Profil lengkap: kirim PATCH hanya untuk field yang berubah. Field yang tidak dikirim tidak boleh berubah.
- String kosong pada field opsional yang dikirim melalui PATCH mengosongkan field tersebut.
- `remove_avatar: true` dan `remove_cover: true` adalah aksi PATCH khusus; tidak dikembalikan sebagai atribut profil. Aksi penghapusan menang atas URL bersamaan dan hanya tersimpan bila keseluruhan PATCH valid.
- `POST` untuk profil yang sudah lengkap menghasilkan `409`; klien sebaiknya memuat ulang `GET /me/` dan mengarahkan ke edit, bukan mengulang POST tanpa batas.
- Penyimpanan profil dan email akun dilakukan atomik backend. Bila validasi gagal, tidak boleh ada perubahan parsial.

### 6.3 Profil publik

Endpoint: `GET /api/v1/profiles/<user_id>/`.

- Buat screen Flutter baca-saja yang memakai model/service publik yang telah tersedia. Screen menampilkan `display_name`, bio, kota, avatar, dan sampul jika tersedia; gunakan fallback gambar bila URL kosong/gagal dimuat.
- Jangan tampilkan form edit atau email akun di layar publik, termasuk ketika pemilik melihat endpoint publiknya sendiri. Pemilik mengelola data melalui profil sendiri.
- Profil yang tidak ada atau belum memiliki `display_name` menghasilkan `404` generik. Tampilkan keadaan tidak ditemukan yang aman; jangan tampilkan response mentah, path internal, atau stack trace.
- `contact` dapat berupa `null`. Jika null, tampilkan keadaan tanpa kontak; jangan mengambil nilai kontak dari cache lokal atau endpoint profil sendiri.
- `contact` hanya dirender dari respons terbaru server. Guest dan user login yang belum menjadi Member harus menerima `contact: null`; jangan pernah menyimpan/mengembalikan data kontak yang sebelumnya didapat saat hak akses berubah.
- Untuk kontak yang tersedia, render jenis, nilai, dan tautan berdasarkan field server (`url`) yang telah divalidasi. Tetap batasi pembukaan tautan ke skema yang sesuai seperti HTTPS/`mailto:` dan jangan membuat HTML dari teks kontak.
- Nomor telepon tidak boleh diberi klaim terverifikasi atau label WhatsApp.
- Layar profil publik **tidak** menampilkan listing, hitungan barang, tab Dijual/Terjual, atau CTA etalase berdasarkan asumsi; endpoint ini tidak menyediakan data listing. Integrasi listing/etalase tetap tanggung jawab modul terpisah.

## 7. Perilaku layar dan kegagalan

- Layar profil sendiri memiliki loading, error + retry, form, keadaan simpan, sukses, dan penanganan validasi server. Cegah pengiriman berulang selama request berlangsung.
- Saat memuat profil sendiri, gunakan `GET /profiles/me/`; jangan mengambil data privat dari profil publik.
- Setelah update sukses, gunakan objek response server sebagai state terbaru (termasuk normalisasi field) atau muat ulang bila response tidak dapat dipercaya.
- Jika sesi berubah saat request berjalan, abaikan hasil lama. Jangan menimpa profil akun baru dengan hasil request akun sebelumnya.
- Error koneksi/time-out dan `5xx` memakai pesan ramah pengguna dan retry yang aman. Jangan menampilkan HTML debug atau isi response mentah.
- Login gagal memakai pesan generik; jangan membocorkan apakah username terdaftar.
- `400` menampilkan error field/umum yang aman; `401` menutup state autentikasi; `403 profile_incomplete` membuka onboarding; `404` profil publik menjadi not-found; `409` konflik state memicu reload/arah ke edit.
- Request `POST/PATCH/logout` tidak boleh diulang otomatis setelah timeout dengan asumsi server belum melakukan perubahan. Untuk simpan, tawarkan muat ulang/periksa data sebelum mengirim ulang bila hasil tidak diketahui.
- Gambar gagal dimuat memakai placeholder dan tidak menyebabkan retry loop. Berikan teks alternatif/semantik yang sesuai.

## 8. Perubahan backend yang diperlukan

Endpoint token dan API profil sudah ada; perubahan berikut tidak boleh menduplikasi implementasinya.

1. **Produksi CORS Flutter Web**
   - Tambahkan pembacaan `CORS_ALLOWED_ORIGINS` sebagai daftar origin exact ketika `PRODUCTION=True`.
   - Bila nilainya kosong, jangan mengaktifkan wildcard atau mengizinkan origin Web sembarang.
   - Pertahankan regex localhost/127.0.0.1 hanya pada development sesuai kebijakan yang disetujui.
   - Jangan menganggap konfigurasi `CSRF_TRUSTED_ORIGINS` sebagai konfigurasi CORS.
   - Uji origin lokal yang diizinkan, origin production yang terdaftar, origin yang tidak terdaftar, dan konfigurasi kosong; uji preflight dan request `Authorization` dari browser.
   - Konfigurasikan environment deployment dengan origin Flutter Web yang benar sebelum merilis Web.
2. **Kompatibilitas API profil berbasis token**
   - Pertahankan `TokenAuthentication` sebelum session authenticator pada endpoint profil yang menggunakan kelas autentikasi global/kustom.
   - Pertahankan proteksi CSRF untuk endpoint yang diakses dengan sesi browser. Token valid tidak boleh dipaksa mengirim CSRF; token invalid tidak boleh menjadi alasan untuk menerima sesi lain.
   - Pertahankan response JSON, status code, privasi `Cache-Control: private, no-store` untuk profil publik yang bergantung pada viewer, dan semua aturan penyaringan kontak.
   - Tidak perlu mengganti endpoint kustom `/api/v1/auth/token/` dengan `obtain_auth_token` Tutorial 10; implementasi saat ini menambahkan metadata aplikasi yang dibutuhkan klien.
3. **Kontrak error**
   - Pastikan error token/profil tidak mengembalikan stack trace, password, password hash, atau detail database. Token hanya dikembalikan pada respons sukses login/register token.
   - Untuk perubahan backend berikutnya, pertahankan envelope error terstruktur yang sudah dipakai API akun/profil dan kompatibilitas parser Flutter.

## 9. Perubahan dokumentasi repositori

- Perbarui `pakelagi_mobile/README.md` agar menjelaskan token DRF untuk Flutter (endpoint, header Authorization, logout/revocation, penyimpanan dalam memori), konfigurasi URL Android/Web, serta batas CORS.
- Hapus atau perbaiki klaim lama bahwa `ApiSession` menyimpan cookie `sessionid`/`csrftoken` dan mengirim CSRF untuk seluruh request mobile.
- Jelaskan bahwa browser website Django tetap menggunakan sesi + CSRF; jangan mencampur alur tersebut dengan Flutter token.
- Pastikan dokumentasi backend `accounts-profiles-api-specification.md` tetap menyebut endpoint sesi dan endpoint token sebagai dua alur yang berbeda.

## 10. Di luar cakupan

- Penghapusan akun Flutter. Alur sensitif ini saat ini menggunakan transport sesi + CSRF terpisah dari token `ApiSession`; jangan mengubahnya sebagai bagian implementasi biodata ini. Penanganannya memerlukan keputusan dan spesifikasi/integrasi tersendiri.
- Penghapusan profil (`DELETE /api/v1/profiles/me/`), karena endpoint tersebut belum tersedia.
- Listing/storefront JSON, tab Dijual/Terjual, hitungan listing, favorite, atau CTA etalase pada screen profil publik.
- Upload file avatar/sampul ke backend; model saat ini menggunakan URL HTTPS eksternal.
- Persistensi token lintas restart/secure storage, refresh token, JWT/OAuth, expiry otomatis, dan beberapa perangkat/sesi token.
- Migrasi autentikasi website dari sesi/CSRF ke token.
- CI/CD baru atau job build APK sebagai deliverable fitur profil. Pemeriksaan otomatis lokal/CI tetap diharapkan sebagai validasi implementasi dan dapat mengikuti workflow repositori yang sudah ada.
- Verifikasi email/nomor telepon, OTP, reset password, dan perubahan password.

## 11. Rencana implementasi

1. **Konfirmasi kontrak API**: jalankan tes backend Accounts/Profiles/token dan pastikan URL, response, status, serta validasi sama dengan §4 di `accounts-profiles-api-specification.md`.
2. **Tutup gap CORS backend**: implementasikan exact-origin allowlist production dan tes konfigurasi/preflight.
3. **Selesaikan auth state Flutter**: pastikan login/register mengisi token/account/profile status di satu state; pastikan logout dan `401` membersihkan state meskipun pencabutan jaringan gagal.
4. **Periksa route guard/onboarding**: uji Guest → login/register → onboarding → aksi yang semula diminta; uji user login belum lengkap dan pembatalan onboarding.
5. **Verifikasi form profil sendiri**: uji field, validasi, POST onboarding, PATCH parsial, penghapusan URL avatar/cover, error backend, dan reload setelah sukses.
6. **Bangun layar profil publik**: gunakan `fetchPublic`; implementasikan tampilan null/non-null contact, 404, fallback gambar, dan tanpa listing.
7. **Sinkronkan README Flutter**: dokumentasikan token, platform base URL, dan CORS; bedakan sesi website.
8. **Validasi lintas platform**: jalankan Flutter analyze/test/build untuk target yang tersedia; tes integrasi manual Android emulator dan Flutter Web dengan backend development, serta Web terhadap origin production yang di-allowlist sebelum rilis.

## 12. Kriteria penerimaan

### Autentikasi dan route guard

- [ ] Login Flutter menggunakan `POST /api/v1/auth/token/`, tidak membuat/bergantung pada cookie sesi, dan hanya menyimpan token di memori.
- [ ] Registrasi Flutter memakai `/api/v1/auth/register/`, menyimpan token dari respons, dan mengarahkan akun baru ke onboarding bila belum lengkap.
- [ ] Request privat membawa `Authorization: Token <key>`; token/password tidak muncul di log, URL, atau error UI.
- [ ] Logout meminta pencabutan `/api/v1/auth/logout/` dan menghapus state lokal selalu, termasuk saat jaringan gagal.
- [ ] `401` mengakhiri state login lokal; aksi yang aman dapat dilanjutkan setelah login ulang. `403 profile_incomplete` membuka onboarding, bukan logout.
- [ ] Guest yang meminta aksi Member harus login; akun login tanpa profil lengkap harus onboarding; aksi baru dilanjutkan setelah profil lengkap.
- [ ] Restart aplikasi meminta login kembali karena token memang hanya disimpan dalam memori.

### Profil sendiri dan onboarding

- [ ] Flutter memodelkan seluruh field yang didukung: display name, bio, city, avatar/cover URL, phone, contact type/value, email akun, username, user ID, dan timestamp; data privat tidak dicampur dengan profil publik.
- [ ] Onboarding menggunakan POST; edit profil lengkap menggunakan PATCH parsial. Field yang tidak berubah tidak terkirim pada PATCH; field opsional yang sengaja dikosongkan dapat dibersihkan.
- [ ] `display_name` wajib untuk menjadi Member; field lain opsional. Validasi server tetap otoritatif dan error field ditampilkan tanpa menghapus input.
- [ ] `remove_avatar`/`remove_cover` hanya dikirim sebagai aksi PATCH, dan klien mengikuti response server setelah sukses.
- [ ] Email akun ditandai privat/tidak terverifikasi dan tidak otomatis menjadi email kontak.
- [ ] URL foto hanya HTTPS eksternal dan menggunakan preview/fallback; tidak ada upload file.
- [ ] `409` onboarding pada profil yang sudah lengkap memicu reload/route edit, bukan retry berulang.
- [ ] Request lama tidak dapat menimpa state setelah akun/sesi berubah.

### Profil publik dan privasi

- [ ] Screen baca-saja memuat `GET /api/v1/profiles/<user_id>/` dan menampilkan biodata publik.
- [ ] `contact: null` tidak menampilkan kontak; kontak hanya ditampilkan persis ketika respons backend mengizinkan.
- [ ] Guest dan user belum Member tidak menerima atau menampilkan kontak/telepon; email akun tidak pernah ditampilkan pada screen publik.
- [ ] Screen profil publik tidak memiliki edit action, listing, jumlah listing, tab Dijual/Terjual, atau klaim etalase dari API profil.
- [ ] Profil hilang/belum lengkap menangani `404` secara generik; gambar gagal dimuat menampilkan fallback.

### Backend, CORS, dan dokumentasi

- [ ] Endpoint token dan profil yang sudah tersedia tetap lolos tes kontrak termasuk tes token pada `accounts/test_token_api.py` dan tes profil pada `profiles/test_api.py`.
- [ ] Backend production memakai exact-origin `CORS_ALLOWED_ORIGINS`, tanpa wildcard; origin yang tak diizinkan/allowlist kosong ditolak. Development localhost tetap dapat digunakan sesuai kebijakan.
- [ ] Preflight Flutter Web mengizinkan header yang dibutuhkan, termasuk `Authorization` dan `Content-Type`, hanya pada origin yang diizinkan.
- [ ] Website berbasis sesi + CSRF tetap berfungsi setelah perubahan token/CORS.
- [ ] `pakelagi_mobile/README.md` tidak lagi menyatakan `ApiSession` menyimpan cookie dan CSRF; dokumentasi memisahkan Flutter token dari sesi website.
- [ ] Tidak ada perubahan atau klaim bahwa penghapusan akun telah dimigrasikan ke token; alur itu tetap terpisah.

### Pemeriksaan kualitas

- [ ] Flutter format/analyze/test dan build target tersedia berhasil.
- [ ] Tes mencakup serialisasi/deserialisasi model, metode dan header request, onboarding POST, PATCH diff/remove, route guard, pemetaan `401` vs `403 profile_incomplete`, error field, dan privasi screen publik.
- [ ] Integrasi manual mencakup Android emulator ke backend lokal dan Flutter Web ke backend lokal; Web production diuji dari origin yang terdaftar.
- [ ] Perubahan tidak menambah job CI/CD/APK baru sebagai syarat fitur ini.
