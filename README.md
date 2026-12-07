# Jembatan Browser

Skrip Python yang menempel ke **Chrome asli yang sudah berjalan dan sudah login**
lewat Chrome DevTools Protocol (CDP, port 9222) — memakai profil asli, cookie
asli, dan IP asli perangkat itu. Bukan jendela headless baru.

Kenapa ini ada: browser cloud / pusat data sering diblokir Cloudflare saat
login ke situs yang dijaga (mis. Vapi, Superteam Earn). Dengan jembatan ini,
Cloudflare melihat Chrome manusia biasa — dan `navigator.webdriver` bernilai
`False` (teruji).

## File

- `bridge.py` — skrip jembatan (Patchright, fallback otomatis ke Playwright)
- `PANDUAN.md` — panduan lengkap: pasang di HP Android (Termux), jalankan
  tugas, dan matikan dengan aman setelah selesai
- `contoh-tugas.json` — satu contoh file tugas

## Cara cepat (HP Android + Termux)

```sh
# 1. Aktifkan "Wireless debugging" di Opsi Developer HP
# 2. Di Termux:
pkg install python android-tools
pip install patchright
adb pair <IP>:<PORT> <KODE>
adb connect <IP>:<PORT>
adb forward tcp:9222 localabstract:chrome_devtools_remote

# 3. Buka Chrome HP seperti biasa, lalu:
python3 bridge.py ping
python3 bridge.py run --task tugas.json --out hasil.json
```

Panduan lengkap (termasuk langkah `manual` untuk Turnstile/login yang harus
diselesaikan dengan tangan): baca **`PANDUAN.md`**.

## Keamanan

CDP = kendali **penuh** atas browser. Jalankan hanya saat dibutuhkan, lalu
matikan setelah selesai:

```sh
adb forward --remove tcp:9222
adb disconnect
```

Jangan pernah membuka port 9222 ke internet (selalu localhost saja). Skrip ini
tidak mengambil atau mengirim cookie ke mana pun.
