# API penghapusan profil

`DELETE /api/v1/profiles/me/` menghapus record profil milik akun yang diautentikasi. Endpoint tidak menerima ID target dari path atau body. Tidak ada operasi hapus pada URL profil publik.

## Autentikasi

- Flutter memakai `Authorization: Token <key>` tanpa cookie/CSRF. Flutter Web tetap tunduk pada CORS; origin browser harus diizinkan konfigurasi backend. Android/native tidak menerapkan CORS.
- Website/browser berbasis sesi tetap wajib cookie sesi dan CSRF valid untuk DELETE. CORS tidak menggantikan CSRF atau autentikasi.
- Profil lengkap, belum lengkap, maupun akun tanpa profil boleh memanggil endpoint.

## Respons dan efek

- Sukses: `204 No Content`, body kosong. Idempoten: profil yang sudah tidak ada tetap menghasilkan 204.
- Guest/token tidak valid: `401`. Sesi tanpa CSRF valid: `403`. Method yang tidak didukung: `405`.
- Target hanya `request.user`; penghapusan tidak mengubah akun, email akun, password, token/sesi, listing, favorite, guide, report, atau profil pengguna lain.
- Seluruh biodata profil beserta timestamp dan referensi URL gambar dihapus. File gambar pada host eksternal tidak dihapus.
- Setelah sukses, `GET /api/v1/profiles/me/` menghasilkan `403 profile_incomplete`; profil publik menghasilkan `404`. `POST /api/v1/profiles/` dapat membuat profil kembali.

Ini **bukan hapus akun**. `POST /api/v1/accounts/delete/` adalah operasi permanen terpisah dengan konfirmasi username/password dan dampak data lebih luas; dokumen ini tidak menyatakan pekerjaan penghapusan akun telah selesai.

## Perilaku Flutter

Konfirmasi diperlukan sebelum DELETE. Setelah 204, token dan identitas akun dipertahankan, status Member/ringkasan nama dibersihkan, serta model/draf profil lama diinvalidasi. Pengguna kembali ke halaman akun non-Member dengan pilihan onboarding.

Error bukan bukti sukses: 401 membersihkan autentikasi; 403 DELETE adalah kegagalan izin/keamanan, bukan instruksi onboarding. Jika koneksi terputus atau respons server gagal sehingga hasil tidak diketahui, jangan mengulang DELETE otomatis. Tawarkan pemeriksaan melalui GET profil sendiri yang aman. Respons `profile_incomplete` pada GET tersebut menyinkronkan state ke belum lengkap, tanpa mengklaim mengetahui apakah profil dihapus oleh request sebelumnya.

Tes kontrak: `python manage.py test profiles.test_profile_deletion_api`. Verifikasi browser terhadap origin deployment yang sebenarnya tetap diperlukan sebelum rilis Web.
