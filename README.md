# Ekstensi Browser: Simpan Link TXT

Ekstensi browser (Chrome, Edge, Brave, Chromium) untuk mencatat dan menyimpan link melalui **klik kanan** langsung ke file database teks:

`C:\Users\USER\Documents\hc\HACKATHON_LINK\ex\links.txt`

## Fitur
- **Klik kanan tepat pada link**: Pilih **Simpan Link ke Database TXT** untuk menyimpan hanya link yang sedang diklik kanan ke `links.txt` (link halaman utama tidak ikut disimpan).
- **Popup Pengelola Link**: Klik ikon ekstensi untuk melihat daftar link tersimpan, mencari link, menyalin URL, atau menghapus baris dari `links.txt`.
- **Format `links.txt` rapi** (1 link per baris):
  `https://contoh.com`

## Cara Pasang (2 Langkah)

1. **Daftarkan Native Messaging Host** (agar browser boleh menulis langsung ke `links.txt`):
   - Jalankan (klik dua kali) `native-host\install_host.bat`
   - Atau via PowerShell: `.\native-host\install_host.ps1`

2. **Muat Ekstensi di Browser** (Chrome / Edge / Brave):
   - Buka `chrome://extensions` (atau `edge://extensions`)
   - Aktifkan **Developer mode**
   - Klik **Load unpacked**
   - Pilih folder `C:\Users\USER\Documents\hc\HACKATHON_LINK\ex`

## Cara Pakai
- Arahkan kursor dan klik kanan tepat di atas sebuah link (`<a>`).
- Klik **Simpan Link ke Database TXT**.
- Link tersebut langsung ditambahkan ke `C:\Users\USER\Documents\hc\HACKATHON_LINK\ex\links.txt`.

## Cek & Bersihkan Link Mati (Python Real-Time)
Jalankan perintah berikut untuk memantau `links.txt` secara **real-time** dan mengecek setiap link baru secara otomatis:

```powershell
python cek_link.py
```

- Selama terminal ini dibuka, link baru yang masuk ke `links.txt` langsung dicek otomatis.
- Link yang tidak tersambung otomatis dihapus dari `links.txt`.
- Hasil pengecekan dicatat ke `ping_cache.json`, sehingga link yang sudah pernah dicek tidak di-ping ulang.
- Opsi tambahan: `--once` (cek sekali lalu keluar), `--force` (ping ulang semua link saat mulai), `--interval 0.5` (ubah jeda pantau).
