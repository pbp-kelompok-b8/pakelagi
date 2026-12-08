# Rancangan API — Fitur tambahan khusus mobile (12a–12e)

Status: **sudah diimplementasikan di backend** (app `listings`, `orders`, dan `chats`, lengkap dengan test). Dokumen ini awalnya ditulis sebagai rancangan sebelum sisi Flutter dikerjakan, dan tetap menjadi acuan kontrak API untuk aplikasi mobile.

Penanggung jawab modul: Nugraha Kautsarrizqi Caksana (Clothing Listings).

---

## 0. Keputusan desain

| Topik | Keputusan | Alasan |
|---|---|---|
| Siapa "moderator" | `is_superuser`, sama dengan halaman web `/moderation/` dan rancangan `feat/moderation-rest`. Klien membaca flag `is_moderator` dari respons login dan `profiles/me/`. | Satu aturan untuk semua moderasi. `is_staff` saja tidak cukup. |
| Penyimpanan foto upload | Disimpan di **database** (model `ListingPhoto`, kolom biner), lalu disajikan lewat endpoint publik. `image_url` listing diisi URL endpoint itu. | Deploy PWS memakai `git push`, sehingga file di disk server bisa hilang saat redeploy. PostgreSQL bertahan. Tanpa layanan eksternal dan tanpa kunci rahasia. |
| Ukuran foto | Maks 5 MB sebelum diproses. Server mengubah ukuran sisi terpanjang ke 1600 px, menyimpan ulang sebagai JPEG kualitas 85, dan **membuang metadata EXIF** (termasuk lokasi GPS). | Hemat database, cepat dimuat, dan menjaga privasi lokasi penjual. |
| Pembayaran | **Mode simulasi**. Tidak ada data kartu, tidak ada kunci produksi. Midtrans sandbox bisa ditambahkan belakangan sebagai metode baru tanpa mengubah alur. | Sesuai syarat bagian 12d. Bisa diuji penuh tanpa akun pihak ketiga. |
| Rebutan pembayaran | Status listing dicek dan diubah ke `Sold` di dalam `transaction.atomic()` + `select_for_update()`. Pembayar pertama menang; yang kedua mendapat `409` dan pesanannya dibatalkan otomatis. | Satu barang preloved hanya ada satu. |
| Chat | Polling (klien meminta pesan baru tiap 5 detik dengan `?after=<id>`). | Tidak butuh WebSocket/Channels di PWS. |
| URL absolut | Dibuat dengan skema `https` saat `PRODUCTION=True`. | `request.build_absolute_uri()` di PWS menghasilkan `http://` (di belakang proxy), dan Android menolak gambar `http`. |
| App Django baru | `orders` (keranjang + pesanan) dan `chats` (percakapan + pesan). Moderasi dan foto masuk app `listings`. | Model baru tidak mencampuri model listing. |

## 1. Aturan umum

- Semua path relatif terhadap `/api/v1/`. Autentikasi: header `Authorization: Token <key>` untuk aplikasi mobile (tanpa cookie dan CSRF), atau Django session + CSRF untuk web. Balasan selalu JSON, kecuali `GET listings/photos/<uuid>/` yang membalas gambar.
- **Member** = login + profil lengkap. Tamu atau profil belum lengkap → `403` (`{"detail": "Lengkapi profil ..."}` untuk profil belum lengkap).
- Sumber daya milik orang lain yang tidak boleh diakses → `404`, bukan `403`, supaya keberadaannya tidak bisa ditebak.
- Aturan lama tetap berlaku: katalog hanya `Available`, `Hidden` hanya untuk pemilik dan moderator, penjual/pembeli selalu dari akun login (tidak pernah dari input).
- Format error sama dengan API listing: `{"detail": "..."}` atau `{"nama_field": ["pesan"]}` (`non_field_errors` untuk error umum).
- Paginasi DRF `count`/`next`/`previous`/`results`, kecuali disebut lain.
- Pembatasan laju per akun: upload foto 20 per jam dan kirim pesan chat 30 per menit. Kelebihannya dibalas `429` (`{"detail": "Request was throttled..."}`).

---

## 12a. Moderasi listing oleh moderator

| Metode dan path | Akses | Input | Respons sukses | Error |
|---|---|---|---|---|
| `GET listings/moderation/` | Moderator | Opsional: `status` (`Available`, `Sold`, `Hidden`; kosong = semua), `q` (judul/brand/nama penjual), `page` | `200`, paginasi 20 (terbaru diubah dulu). Item = kartu listing + `updated_at`, `sold_at`, `seller` (`id`, `display_name`). Tambahan `counts` (`all`, `Available`, `Sold`, `Hidden`). | `403` bukan moderator |
| `POST listings/<id>/moderate/` | Moderator | `{"action": "hide"}` atau `{"action": "unhide"}` | `200` dengan detail listing terbaru. `hide` → `Hidden`; `unhide` → `Available`. `hide` pada listing yang sudah `Hidden` tetap `200` (idempoten). | `400` action tidak dikenal; `403` bukan moderator; `404` listing tidak ada; `409` `unhide` pada listing yang tidak `Hidden` |

Catatan:
- Moderator tetap tidak bisa memakai `POST listings/<id>/status/` (endpoint itu khusus pemilik). Pemilik tetap tidak bisa membatalkan `Hidden` (`409` seperti sekarang).
- Dari detail laporan, admin menyembunyikan listing lewat `POST moderation/reports/<uuid>/listing-action/` (rancangan `feat/moderation-rest`). Kedua endpoint memakai fungsi layanan yang sama, `listings.services.moderate_listing()`, supaya hasilnya konsisten.

## 12b. Upload foto listing

| Metode dan path | Akses | Input | Respons sukses | Error |
|---|---|---|---|---|
| `POST listings/photos/` | Member | `multipart/form-data`, field `image` | `201` `{"id": uuid, "url": "https://…/api/v1/listings/photos/<uuid>/", "width": n, "height": n, "size": bytes}` | `400` `{"image": [...]}` bila kosong, bukan gambar, format selain JPEG/PNG/WebP, > 5 MB, atau > 40 megapiksel; `403` bukan member |
| `GET listings/photos/<uuid>/` | Publik | — | `200` isi gambar (`image/jpeg`), `Cache-Control: public, max-age=31536000, immutable` | `404` tidak ada |

Alur di klien: pilih foto → kompres → `POST listings/photos/` → isi `image_url` di form dengan `url` dari respons → `POST listings/` seperti biasa. Opsi mengisi URL gambar manual tetap ada. `validate_http_url` sudah menerima URL ini.

Model `ListingPhoto`: `id` (UUID), `uploader` (FK user), `content` (biner), `content_type`, `width`, `height`, `size`, `created_at`. Validasi memakai Pillow (`Image.open` + `verify`, cek format, batas piksel). Dependensi baru: `Pillow` di `requirements.txt`.

## 12c. Keranjang

| Metode dan path | Akses | Input | Respons sukses | Error |
|---|---|---|---|---|
| `GET cart/` | Member | — | `200` `{"items": [...], "count": n, "total_available": rupiah}`. Item: `id`, `added_at`, `available` (bool), `unavailable_reason` (`sold`, `hidden`, atau `null`), `listing` (kartu listing + `seller.display_name`). | `403` |
| `POST cart/` | Member | `{"listing_id": n}` | `201` item baru; `200` item lama bila listing sudah ada di keranjang (idempoten) | `400` `{"listing_id": ["Tidak bisa memasukkan listing milikmu sendiri."]}`; `403`; `404` listing tidak ada atau `Hidden`; `409` listing `Sold` |
| `DELETE cart/<item_id>/` | Member (pemilik item) | — | `204` | `404` bukan item miliknya |

Model `CartItem`: `member`, `listing`, `added_at`, unik per (`member`, `listing`). Listing yang jadi `Sold`/`Hidden` setelah masuk keranjang tetap tampil, tetapi ditandai `available: false` dan tidak ikut checkout.

## 12d. Checkout dan pembayaran (simulasi)

Status pesanan: `pending_payment` (Menunggu pembayaran), `paid` (Dibayar), `cancelled` (Dibatalkan), `completed` (Selesai). Hasil percobaan bayar terakhir: `payment_result` = `null`, `success`, atau `failed`.

| Metode dan path | Akses | Input | Respons sukses | Error |
|---|---|---|---|---|
| `POST orders/checkout/` | Member | Opsional `{"cart_item_ids": [..]}` (default: semua item yang tersedia) | `201` detail pesanan `pending_payment`. Item yang di-checkout keluar dari keranjang. | `400` tidak ada item yang bisa di-checkout; `403`; `409` `{"detail": ..., "unavailable": [listing_id]}` bila ada item yang ternyata sudah tidak `Available` (tidak ada pesanan yang dibuat) |
| `POST orders/<id>/pay/` | Pembeli pesanan | `{"method": "bank_transfer"\|"e_wallet", "simulate": "success"\|"failure"}` | `200` detail pesanan. `success` → `paid`, semua listing jadi `Sold` (dengan `sold_at`), `paid_at` dan `payment_reference` (`SIM-…`) terisi. `failure` → tetap `pending_payment`, `payment_result: "failed"`. | `400` input tidak valid; `404` bukan pesanannya; `409` pesanan bukan `pending_payment`; `409` `{"detail": "Barang sudah dibeli orang lain.", "unavailable": [...]}` bila ada listing yang sudah tidak `Available` (pesanan otomatis `cancelled`) |
| `POST orders/<id>/cancel/` | Pembeli | — | `200`, status `cancelled` | `404`; `409` bukan `pending_payment` |
| `POST orders/<id>/complete/` | Pembeli | — | `200`, status `completed` (barang sudah diterima) | `404`; `409` bukan `paid` |
| `GET orders/` | Member | Opsional `status`, `page` | `200` riwayat pesanan pembeli, terbaru dulu, paginasi 12 | `403` |
| `GET orders/<id>/` | Pembeli | — | `200` `id`, `status`, `payment_result`, `payment_method`, `payment_reference`, `total`, `created_at`, `paid_at`, `items` (snapshot: `listing_id`, `title`, `price`, `image_url`, `seller` `{id, display_name}`) | `404` |
| `GET orders/sales/` | Member | Opsional `page` | `200` barang milikku yang terjual lewat aplikasi (`paid`/`completed`): `order_id`, `order_status`, `paid_at`, `buyer` `{id, display_name}`, snapshot listing | `403` |

Aturan penting:
- Checkout dan pembayaran mengunci baris listing (`select_for_update`) di dalam satu transaksi, lalu mengecek ulang `status == Available` dan `seller != pembeli`.
- Harga dan judul disalin ke `OrderItem` saat checkout, sehingga riwayat tidak berubah walaupun listing diedit atau dihapus.
- Listing yang terbayar otomatis `Sold`, sehingga "Listing saya" dan katalog ikut berubah tanpa endpoint tambahan.
- Server tidak pernah menerima atau menyimpan data kartu.

## 12e. Chat pembeli–penjual

| Metode dan path | Akses | Input | Respons sukses | Error |
|---|---|---|---|---|
| `GET chats/` | Member | Opsional `page` | `200` paginasi 20, terbaru diubah dulu. Item: `id`, `role` (`buyer`/`seller`), `listing` (`id`, `title`, `image_url`, `price`, `status`), `other` (`id`, `display_name`), `last_message` (`body`, `sender_id`, `created_at`) atau `null`, `unread_count`, `updated_at` | `403` |
| `POST chats/` | Member | `{"listing_id": n}` | `201` percakapan baru, atau `200` percakapan yang sudah ada (satu per listing + pembeli) | `400` listing milik sendiri; `403`; `404` listing tidak ada atau `Hidden`; `409` listing `Sold` dan belum ada percakapan |
| `GET chats/<id>/messages/` | Peserta | Opsional `after=<message_id>` (pesan baru, untuk polling) atau `before=<message_id>` (pesan lama) | `200` `{"results": [...], "has_more": bool}`, urut lama → baru, maks 30. Item: `id`, `sender_id`, `body`, `created_at`, `read_at` | `404` bukan peserta |
| `POST chats/<id>/messages/` | Peserta | `{"body": "..."}` (1–1.000 karakter setelah di-trim) | `201` pesan baru | `400` kosong atau terlalu panjang; `404` bukan peserta |
| `POST chats/<id>/read/` | Peserta | — | `200` `{"unread_count": 0}` (pesan dari lawan bicara diberi `read_at`) | `404` |
| `GET chats/unread/` | Member | — | `200` `{"unread": n}` untuk badge | `403` |

Model `Conversation` (`listing`, `buyer`, `seller`, `created_at`, `updated_at`, unik per `listing` + `buyer`) dan `Message` (`conversation`, `sender`, `body`, `created_at`, `read_at`). Isi pesan disimpan dan dikirim sebagai **teks biasa**. Klien menampilkannya dengan `Text`, tanpa HTML atau markdown.

## Tambahan pada endpoint lama

`GET listings/<id>/` (detail) menambah dua field opsional untuk viewer yang login: `cart_item_id` (id item keranjang atau `null`) dan `chat_id` (percakapan viewer sebagai pembeli atau `null`). Klien mobile memperlakukannya sebagai opsional supaya tetap aman terhadap PWS versi lama.

---

## 2. Rencana pengerjaan dan commit

Backend (`pakelagi`, branch `feat/listings-extras`, PR ke `dev`):
1. `docs(listings): design mobile extras API` — dokumen ini
2. `feat(listings): add listing moderation API for moderators` — 12a + test
3. `feat(listings): add photo upload API` — 12b, Pillow + test
4. `feat(orders): add cart API` — app `orders`, 12c + test
5. `feat(orders): add checkout and simulated payment` — 12d + test rebutan pembayaran
6. `feat(chats): add buyer-seller chat API` — app `chats`, 12e + test
7. `docs: update README scope and API table`

Mobile (`pakelagi_mobile`, branch `feat/listings`, PR ke `dev`): service + layar per fitur (moderasi, upload foto, keranjang, checkout dan riwayat pesanan, chat), test dengan backend palsu, lalu update README.

Endpoint baru baru aktif di PWS setelah `dev` di-merge ke `main` (workflow `deploy.yml`). Selama belum aktif, menu baru di mobile menampilkan pesan error biasa dan tidak crash.

## 3. Risiko

- **Ukuran database**: foto disimpan di PostgreSQL. Dengan kompresi, rata-rata < 400 KB per foto. Foto yang tidak pernah dipakai listing bisa dibersihkan dengan perintah manajemen di kemudian hari.
- **Perubahan cakupan produk**: keranjang, checkout, dan chat sebelumnya tertulis "di luar cakupan" di README web dan mobile. Kedua README diperbarui setelah fitur selesai.
- **Tenggat**: PAS 9 Desember 2026. Prioritas jika waktu kurang: 12a → 12b → 12c/12d → 12e.
