# Bot Pencatat Pengeluaran (Telegram + Google Sheets)

Bot Telegram sederhana buat catat pengeluaran harian. Data otomatis masuk ke Google Sheets, jadi kamu tetap bisa buka/edit kayak Excel biasa, tapi input-nya tinggal chat dari HP.

## Cara pakai bot (setelah aktif)

Kirim pesan biasa ke bot, contoh:
```
25000 makan siang
beli bensin 50rb
20jt renovasi dapur
```

Perintah lain:
- `/laporan` — total pengeluaran hari ini
- `/laporan minggu` — total minggu ini
- `/laporan bulan` — total bulan ini
- `/hapus` — hapus catatan terakhir kamu

---

## Setup dari Nol

### 1. Buat Bot di Telegram (BotFather)
1. Buka Telegram, cari **@BotFather**.
2. Kirim `/newbot`, ikuti instruksi (nama bot bebas, username harus diakhiri `bot`, misal `catatanpengeluaran_bot`).
3. BotFather akan kasih **token**, formatnya seperti `123456789:AAExxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`. Simpan ini — nanti jadi `TELEGRAM_BOT_TOKEN`.

### 2. Buat Google Sheet
1. Buka [sheets.google.com](https://sheets.google.com), buat spreadsheet baru, kasih nama misalnya "Catatan Pengeluaran".
2. Lihat URL-nya, formatnya:
   `https://docs.google.com/spreadsheets/d/SHEET_ID_DISINI/edit`
3. Salin bagian `SHEET_ID_DISINI` — itu jadi `GOOGLE_SHEET_ID`. Bot akan otomatis bikin sheet/tab bernama "Pengeluaran" dan mengisi header saat pertama kali jalan.

### 3. Buat Service Account Google Cloud (biar bot bisa akses Sheet)
1. Buka [Google Cloud Console](https://console.cloud.google.com/).
2. Buat project baru (nama bebas).
3. Di search bar, cari **"Google Sheets API"** → klik **Enable**.
4. Di menu kiri: **IAM & Admin > Service Accounts** → **Create Service Account**.
   - Nama bebas, misal `expense-bot`.
   - Role tidak wajib diisi, langsung Done.
5. Klik service account yang baru dibuat → tab **Keys** → **Add Key** → **Create new key** → pilih **JSON** → download.
6. Buka file JSON itu dengan text editor, isinya nanti jadi `GOOGLE_CREDENTIALS_JSON` (harus dalam satu baris).
7. **Penting:** buka file JSON, cari `client_email` (formatnya `xxx@xxx.iam.gserviceaccount.com`). Buka Google Sheet dari langkah 2, klik **Share**, tempel email itu, kasih akses **Editor**.

### 4. Push kode ke GitHub
1. Buat repository baru di GitHub (bisa private).
2. Upload semua file di folder ini: `bot.py`, `requirements.txt`, `Procfile`.
3. **Jangan** upload file `.env` asli (kalau kamu buat) — itu cuma buat testing lokal.

### 5. Deploy ke Railway
1. Buka [railway.app](https://railway.app), login pakai GitHub.
2. **New Project** → **Deploy from GitHub repo** → pilih repo tadi.
3. Setelah project terbuat, buka tab **Variables**, tambahkan:
   | Key | Value |
   |---|---|
   | `TELEGRAM_BOT_TOKEN` | token dari BotFather |
   | `GOOGLE_SHEET_ID` | ID sheet dari langkah 2 |
   | `GOOGLE_CREDENTIALS_JSON` | isi file JSON dari langkah 3 (satu baris) |
   | `GOOGLE_SHEET_TAB` | `Pengeluaran` (opsional, ini defaultnya) |
4. Railway akan otomatis build & jalankan `python bot.py` sesuai `Procfile`. Cek tab **Deployments** untuk lihat log — pastikan muncul "Bot mulai jalan (polling)...".

### 6. Tes
Buka chat dengan bot kamu di Telegram, kirim `/start`, lalu coba kirim `25000 makan siang`. Cek Google Sheet, harus muncul baris baru.

---

## Testing di laptop dulu (opsional, sebelum deploy)

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env, isi TELEGRAM_BOT_TOKEN, GOOGLE_SHEET_ID, GOOGLE_CREDENTIALS_JSON
python bot.py
```

## Struktur data di Google Sheets

| Tanggal | Waktu | Nominal | Keterangan | User | ChatID |
|---|---|---|---|---|---|
| 2026-08-14 | 13:05:22 | 25000 | makan siang | budi | 123456789 |

Kolom `ChatID` dipakai bot untuk memisahkan laporan/hapus per orang, kalau bot dipakai lebih dari satu orang (misal keluarga) di sheet yang sama.

## Ide pengembangan lanjutan
- Tambah kategori otomatis (makan, transport, dll) berdasarkan kata kunci.
- Grafik pengeluaran bulanan dikirim balik sebagai gambar.
- Reminder harian kalau belum ada catatan pengeluaran hari itu.
