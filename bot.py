import os
import re
import json
import logging
from datetime import datetime, timedelta

import gspread
from google.oauth2.service_account import Credentials
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

# Opsional: muat .env kalau ada (buat testing di laptop)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
SHEET_ID = os.environ["GOOGLE_SHEET_ID"]
SHEET_NAME = os.environ.get("GOOGLE_SHEET_TAB", "Pengeluaran")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

HEADER = ["Tanggal", "Waktu", "Nominal", "Keterangan", "User", "ChatID"]


# ---------- Google Sheets helper ----------

_worksheet_cache = None


def get_sheet():
    """Ambil worksheet, cache di memory supaya tidak auth berulang-ulang."""
    global _worksheet_cache
    if _worksheet_cache is not None:
        return _worksheet_cache

    creds_json = os.environ["GOOGLE_CREDENTIALS_JSON"]
    creds_dict = json.loads(creds_json)
    creds = Credentials.from_service_account_info(creds_dict, scopes=SCOPES)
    client = gspread.authorize(creds)
    sh = client.open_by_key(SHEET_ID)

    try:
        worksheet = sh.worksheet(SHEET_NAME)
    except gspread.WorksheetNotFound:
        worksheet = sh.add_worksheet(title=SHEET_NAME, rows=2000, cols=len(HEADER))
        worksheet.append_row(HEADER)

    # Pastikan header ada
    first_row = worksheet.row_values(1)
    if first_row != HEADER:
        worksheet.update("A1", [HEADER])

    _worksheet_cache = worksheet
    return worksheet


# ---------- Parsing pesan ----------

AMOUNT_RE = re.compile(r"(\d[\d.,]*)\s*(rb|ribu|k|jt|juta)?", re.IGNORECASE)


def parse_expense(text: str):
    """
    Cari angka nominal di dalam teks bebas.
    Contoh yang bisa dikenali:
      "25000 makan siang"
      "makan siang 25rb"
      "beli bensin 50k"
      "20jt renovasi dapur"
    """
    text = text.strip()
    match = AMOUNT_RE.search(text)
    if not match:
        return None, None

    raw_num = match.group(1).replace(".", "").replace(",", "")
    try:
        amount = float(raw_num)
    except ValueError:
        return None, None

    unit = (match.group(2) or "").lower()
    if unit in ("rb", "ribu", "k"):
        amount *= 1_000
    elif unit in ("jt", "juta"):
        amount *= 1_000_000

    desc = (text[: match.start()] + text[match.end() :]).strip(" -,.")
    if not desc:
        desc = "Tanpa keterangan"

    return amount, desc


def format_rupiah(amount: float) -> str:
    return "Rp{:,.0f}".format(amount).replace(",", ".")


# ---------- Handlers ----------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Halo! Aku bot pencatat pengeluaran kamu.\n\n"
        "Cara pakai, tinggal kirim pesan biasa, contoh:\n"
        "• 25000 makan siang\n"
        "• beli bensin 50rb\n"
        "• 20rb parkir\n\n"
        "Perintah lain:\n"
        "/laporan — total pengeluaran hari ini\n"
        "/laporan minggu — total minggu ini\n"
        "/laporan bulan — total bulan ini\n"
        "/hapus — hapus catatan terakhir kamu\n"
    )


async def catat_pengeluaran(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    amount, desc = parse_expense(text)

    if amount is None:
        await update.message.reply_text(
            "Hmm, aku tidak nemu nominal di pesan itu.\n"
            "Coba format: '25000 makan siang' atau 'beli bensin 50rb'."
        )
        return

    now = datetime.now()
    user = update.effective_user
    username = user.username or user.full_name

    try:
        sheet = get_sheet()
        sheet.append_row(
            [
                now.strftime("%Y-%m-%d"),
                now.strftime("%H:%M:%S"),
                amount,
                desc,
                username,
                str(update.effective_chat.id),
            ]
        )
    except Exception:
        logger.exception("Gagal menyimpan ke Google Sheets")
        await update.message.reply_text(
            "Waduh, gagal menyimpan ke Google Sheets. Coba lagi sebentar lagi ya."
        )
        return

    await update.message.reply_text(
        f"Tercatat: {format_rupiah(amount)} — {desc}"
    )
def get_sheet():
    """Ambil worksheet Google Sheets."""
    global _worksheet_cache

    if _worksheet_cache is not None:
        return _worksheet_cache

    logger.info("Memulai koneksi ke Google Sheets...")

    # Cek environment variable
    creds_json = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    sheet_id = os.environ.get("GOOGLE_SHEET_ID")

    if not creds_json:
        raise RuntimeError("GOOGLE_CREDENTIALS_JSON tidak ditemukan di Railway Variables")

    if not sheet_id:
        raise RuntimeError("GOOGLE_SHEET_ID tidak ditemukan di Railway Variables")

    logger.info("GOOGLE_CREDENTIALS_JSON ditemukan")
    logger.info("GOOGLE_SHEET_ID ditemukan: %s", sheet_id)

    # Parse JSON credentials
    try:
        creds_dict = json.loads(creds_json)
    except json.JSONDecodeError as e:
        raise RuntimeError(
            f"GOOGLE_CREDENTIALS_JSON bukan JSON yang valid: {e}"
        )

    # Cek field penting
    required_fields = [
        "type",
        "project_id",
        "private_key",
        "client_email",
    ]

    missing = [field for field in required_fields if field not in creds_dict]

    if missing:
        raise RuntimeError(
            f"Field credential yang hilang: {', '.join(missing)}"
        )

    logger.info(
        "Service Account: %s",
        creds_dict["client_email"]
    )

    # Buat credential
    try:
        creds = Credentials.from_service_account_info(
            creds_dict,
            scopes=SCOPES
        )
    except Exception as e:
        raise RuntimeError(
            f"Gagal membuat Google credentials: {e}"
        )

    # Connect gspread
    try:
        client = gspread.authorize(creds)
    except Exception as e:
        raise RuntimeError(
            f"Gagal authorize Google Sheets: {e}"
        )

    # Buka spreadsheet
    try:
        sh = client.open_by_key(sheet_id)
    except Exception as e:
        raise RuntimeError(
            f"Gagal membuka Google Sheet dengan ID '{sheet_id}': {e}"
        )

    logger.info("Google Sheet berhasil dibuka")

    # Ambil / buat worksheet
    try:
        worksheet = sh.worksheet(SHEET_NAME)

        logger.info(
            "Worksheet '%s' ditemukan",
            SHEET_NAME
        )

    except gspread.WorksheetNotFound:

        logger.info(
            "Worksheet '%s' belum ada. Membuat worksheet baru...",
            SHEET_NAME
        )

        worksheet = sh.add_worksheet(
            title=SHEET_NAME,
            rows=2000,
            cols=len(HEADER)
        )

        worksheet.append_row(HEADER)

        logger.info(
            "Worksheet '%s' berhasil dibuat",
            SHEET_NAME
        )

    # Pastikan header
    try:
        first_row = worksheet.row_values(1)

        if first_row != HEADER:
            worksheet.update(
                "A1",
                [HEADER]
            )

            logger.info("Header berhasil diperbarui")

    except Exception as e:
        raise RuntimeError(
            f"Gagal mengecek/memperbarui header: {e}"
        )

    _worksheet_cache = worksheet

    logger.info("Koneksi Google Sheets siap")

    return worksheet

async def laporan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    period = (context.args[0].lower() if context.args else "hari").strip()
    now = datetime.now()

    if period in ("minggu", "week"):
        start_date = now - timedelta(days=now.weekday())
        label = "minggu ini"
    elif period in ("bulan", "month"):
        start_date = now.replace(day=1)
        label = "bulan ini"
    else:
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        label = "hari ini"

    start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

    try:
        sheet = get_sheet()
        records = sheet.get_all_records()
    except Exception:
        logger.exception("Gagal membaca dari Google Sheets")
        await update.message.reply_text("Gagal mengambil data dari Google Sheets.")
        return

    chat_id = str(update.effective_chat.id)
    total = 0.0
    count = 0
    for row in records:
        if str(row.get("ChatID")) != chat_id:
            continue
        try:
            tgl = datetime.strptime(row["Tanggal"], "%Y-%m-%d")
        except (KeyError, ValueError):
            continue
        if tgl >= start_date:
            total += float(row.get("Nominal") or 0)
            count += 1

    await update.message.reply_text(
        f"Laporan {label}:\n"
        f"Jumlah transaksi: {count}\n"
        f"Total pengeluaran: {format_rupiah(total)}"
    )


async def hapus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = str(update.effective_chat.id)
    try:
        sheet = get_sheet()
        records = sheet.get_all_records()
    except Exception:
        logger.exception("Gagal membaca dari Google Sheets")
        await update.message.reply_text("Gagal mengakses Google Sheets.")
        return

    last_row_index = None
    for i, row in enumerate(records, start=2):  # baris 1 = header
        if str(row.get("ChatID")) == chat_id:
            last_row_index = i

    if last_row_index is None:
        await update.message.reply_text("Belum ada catatan kamu yang bisa dihapus.")
        return

    sheet.delete_rows(last_row_index)
    await update.message.reply_text("Catatan terakhir kamu sudah dihapus.")


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("laporan", laporan))
    app.add_handler(CommandHandler("hapus", hapus))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, catat_pengeluaran))

    logger.info("Bot mulai jalan (polling)...")
    app.run_polling()


if __name__ == "__main__":
    main()
