# Naskah2Video

Ubah naskah jadi video animasi 2D vertikal (9:16) lengkap dengan narator, musik, efek suara, subtitle, dan logo. Hasilnya MP4 1080×1920 siap upload ke TikTok atau Reels.

## Cara mendapatkan file .exe

1. Upload semua isi folder ini ke repo GitHub kamu, **termasuk folder `.github`**.
2. Buka tab **Actions** di repo. Proses "Build Naskah2Video.exe" jalan otomatis, kira-kira 5–8 menit.
3. Kalau sudah centang hijau, klik proses itu, lalu di bagian **Artifacts** unduh **Naskah2Video-windows**.
4. Ekstrak zip-nya, dan di dalamnya ada `Naskah2Video.exe`.

Saat pertama dibuka, Windows mungkin menampilkan "Windows protected your PC". Klik **More info**, lalu **Run anyway**. Ini muncul karena aplikasinya belum punya sertifikat berbayar, bukan karena ada virus.

**Kalau folder `.github` tidak ikut terupload:** di GitHub klik **Add file → Create new file**, isi nama file `.github/workflows/build.yml`, tempel isi file `build.yml` dari zip ini, lalu klik **Commit**.

**Mau versi rilis yang rapi?** Buat tag, misalnya `v1.0` (menu Releases → Draft a new release → tag `v1.0`). File .exe otomatis menempel di halaman Releases.

## Cara pakai

1. Klik dua kali `Naskah2Video.exe`. Aplikasi terbuka di browser dan muncul jendela kecil "Naskah2Video sedang berjalan". Tutup jendela kecil itu untuk keluar.
2. **Sekali saja:** klik **Pengaturan**, tempel API key Gemini (gratis di https://aistudio.google.com/apikey), lalu Simpan.
3. Tempel naskah. Satu paragraf jadi satu adegan. Arahan di [kurung siku] boleh ditulis bebas, contohnya `[pria; kamar; cermin; pagi]`.
4. Klik **Buat video otomatis**. AI menyusun adegan dan menggambar benda yang belum ada di koleksi.
5. Klik **Putar** untuk melihat pratinjau dengan suara narator.
6. Klik **Ekspor MP4 (1080×1920)**. Hasilnya tersimpan di folder `Videos\Naskah2Video`.

Proyek yang disimpan ada di `Documents\Naskah2Video`.

## Yang perlu diketahui

- **Butuh internet** untuk suara narator (Microsoft Edge: Ardi/Gadis) dan AI Gemini. Animasi, musik, dan ekspor jalan tanpa internet.
- **Suara Edge** adalah layanan Microsoft yang dipakai secara tidak resmi. Gratis dan bagus, tapi suatu saat bisa berhenti kalau Microsoft mengubahnya. Cadangannya: pilih "Narasi upload sendiri" dan pakai rekaman dari HP atau CapCut.
- **Gemini gratis** punya kuota harian. Data di paket gratis bisa dipakai Google untuk melatih AI-nya, jadi jangan masukkan data rahasia ke naskah.
- **Tanpa API key** pun aplikasi tetap jalan lewat tombol **Cepat tanpa AI**. Benda yang belum dikenal muncul sebagai label teks.
- **Lama ekspor** kira-kira 2 kali durasi video. Video 60 detik butuh sekitar 2 menit.

## Menjalankan dari kode (tanpa .exe)

Pasang Python 3.11 atau lebih baru, lalu klik dua kali `Jalankan dari kode.bat`.

## Struktur

```
app/main.py      jendela kecil + membuka browser
app/server.py    server lokal: suara Edge, Gemini, render MP4 (ffmpeg)
web/index.html   mesin animasi, editor adegan, pemutar
.github/workflows/build.yml   membangun Naskah2Video.exe otomatis
```
