# Jembatan Browser — Panduan Pemasangan (Luis)

Skrip `bridge.py` menempel ke Chrome yang **sudah berjalan dan sudah login** lewat
CDP port 9222. Cloudflare melihat Chrome asli kamu — profil asli, cookie asli,
IP asli — bukan browser headless dari pusat data.

## Yang penting dipahami dulu

- Skrip harus jalan **di perangkat yang sama dengan browsernya**. Skrip di mesin
  asisten TIDAK bisa menjangkau Chrome di HP kamu (tidak ada jalur jaringan ke sana).
- Jadi alurnya: asisten menyiapkan file tugas (`tugas.json`), kamu menjalankannya
  di Termux HP, lalu hasilnya (teks halaman + screenshot) kamu kirim balik ke
  asisten. Untuk login yang butuh Turnstile, pakai langkah `"manual"`: skrip
  berhenti, kamu selesaikan sendiri di layar, tekan Enter, skrip lanjut.
- Chrome Android **tidak** membuka port 9222 sendiri. Jalurnya lewat `adb`
  (wireless debugging). Itu resmi dari Android, bukan hack.

## A. Di HP (Termux) — sekali saja

1. **Aktifkan Wireless debugging** di HP:
   Pengaturan → Tentang ponsel → ketuk "Nomor build" 7x → kembali →
   Opsi Developer → nyalakan "Wireless debugging".
2. **Di Termux**, install alatnya (Termux dari F-Droid/GitHub, sudah kamu punya
   APK-nya dari langkah sebelumnya):
   ```
   pkg update && pkg install python android-tools
   pip install patchright
   ```
   Kalau `pip install patchright` gagal, gantinya `pip install playwright`
   (skrip otomatis pakai playwright bila patchright tidak ada).
3. **Sambungkan adb ke Chrome HP sendiri** (lakukan tiap kali HP restart /
   tiap sesi baru):
   ```
   adb pair <IP_HP>:<PORT_PAIRING> <KODE>
   adb connect <IP_HP>:<PORT>
   adb forward tcp:9222 localabstract:chrome_devtools_remote
   ```
   IP + port + kode pairing tampil di layar "Wireless debugging" HP.
   Cek sambungan: `curl -s http://localhost:9222/json/version` — harus
   keluar JSON berisi versi Chrome.
4. **Buka Chrome HP** seperti biasa (pastikan sudah login ke situs yang dituju),
   lalu di Termux jalankan:
   ```
   cd ~/browser-bridge
   python3 bridge.py ping
   ```
   Kalau keluar daftar tab kamu, jembatan JALAN.

## B. Menjalankan tugas

1. Asisten kirim file `tugas.json` (atau kamu tulis sendiri — contoh:
   `contoh-tugas.json`).
2. Di Termux:
   ```
   python3 bridge.py run --task tugas.json --out hasil.json
   ```
3. Hasil: `hasil.json` (teks + status tiap langkah) dan screenshot di folder
   `hasil/`. Kirim file itu ke asisten.

## C. Aksi yang didukung file tugas

| aksi | isi | fungsi |
|---|---|---|
| `goto` | `url` | buka alamat |
| `wait` | `ms` | tunggu sekian ms |
| `wait_selector` | `selector` | tunggu elemen muncul |
| `click` | `selector` | klik (CSS selector) |
| `fill` | `selector`, `text` | isi kolom teks |
| `press` | `key` | tekan tombol (`Enter`, `Tab`, ...) |
| `eval` | `js` | jalankan JavaScript, kembalikan nilainya |
| `text` | `selector`, `max` | ambil teks halaman |
| `title` / `url` | — | judul / alamat tab aktif |
| `screenshot` | `path` | simpan tangkapan layar |
| `new_tab` | `url` | buka tab baru |
| `manual` | `message` | JEDA: kamu kerjakan sendiri di layar, tekan Enter untuk lanjut (untuk login / Turnstile) |

Langkah boleh ditambah `"optional": true` supaya kegagalan satu langkah tidak
menghentikan seluruh tugas.

## D. Setelah selesai — WAJIB

```
adb forward --remove tcp:9222
adb disconnect
```
Lalu matikan "Wireless debugging" di Opsi Developer. Jangan biarkan port
debugging terbuka saat tidak dipakai: siapa pun yang bisa mencapai port itu
bisa mengendalikan penuh browser kamu.

## E. Di PC/laptop (kalau suatu saat pakai komputer)

Jalankan Chrome dengan: `chrome --remote-debugging-port=9222`
Lalu jalankan `bridge.py` di komputer itu dengan cara yang sama.
