# Project: WhatsApp Order Bot dengan Telegram Bridge

## Overview
Buat sistem semi-otomatis untuk reselling produk digital. Customer chat via WhatsApp, sistem fetch data dari @premiumisme_bot via Telegram userbot, markup harga +5k, dan tampilkan ke customer dengan QRIS pembayaran.

## Tech Stack
- Python 3.x
- Telethon (Telegram Userbot)
- FastAPI (API bridge antara OpenClaw dan Telegram)
- asyncio

## Telegram Credentials
- API ID: 18555351
- API Hash: 9227b60247cb82162d27c33d942088c1

## Flow Sistem
```
Customer chat WA (OpenClaw)
        ↓
OpenClaw call API bridge (localhost:8765)
        ↓
API bridge call Telegram Userbot
        ↓
Userbot interact dengan @premiumisme_bot
        ↓
Parse response (produk, harga, stok)
        ↓
Return data ke OpenClaw
        ↓
OpenClaw tampilkan ke customer (harga +5k) + QRIS
```

## Fitur yang Dibutuhkan

### 1. Telegram Userbot Service
- Login dengan session (sekali OTP, lalu persist session)
- Fungsi untuk kirim message ke @premiumisme_bot
- Fungsi untuk parse response dari bot
- Handle berbagai command bot (@premiumisme_bot commands)

### 2. API Bridge (FastAPI)
Endpoints:
- `GET /health` - Health check
- `GET /products` - List semua produk + harga + stok
- `GET /product/{name}` - Detail produk spesifik
- `POST /order` - Initiate order (return QRIS + instruksi)

### 3. Product Parser
- Parse response text dari @premiumisme_bot
- Extract: nama produk, varian, harga, stok
- Handle berbagai format response

### 4. Price Markup
- Semua harga +5000 dari harga asli
- Simpan harga asli untuk referensi

### 5. QRIS Integration
- QRIS image path: /root/.openclaw/media/inbound/d88efbcb-9b8b-4585-92f4-b19323387239.jpg
- Copy ke project dir sebagai static asset

## File Structure
```
whatsapp-order-telegram-bot/
├── README.md
├── requirements.txt
├── config.py                 # Credentials & settings
├── main.py                   # FastAPI app entry
├── telegram_client.py        # Telethon userbot
├── product_parser.py         # Parse bot responses
├── models.py                 # Pydantic models
├── assets/
│   └── qris.jpg             # QRIS image
├── sessions/
│   └── .gitkeep             # Telegram session files
└── tests/
    └── test_parser.py
```

## Commands @premiumisme_bot yang perlu di-handle
- /start - Menu utama
- /produk atau inline buttons - List produk
- Pilih produk - Detail + harga + stok

## Expected API Response Format

### GET /products
```json
{
  "success": true,
  "products": [
    {
      "name": "Spotify Link",
      "variant": "1 Bulan – Student", 
      "original_price": 2000,
      "price": 7000,
      "stock": 740
    }
  ],
  "updated_at": "2026-03-19T22:00:00Z"
}
```

### POST /order
```json
{
  "product": "Spotify Link",
  "quantity": 1,
  "total": 7000,
  "qris_path": "/assets/qris.jpg",
  "instructions": "Transfer Rp 7.000 via QRIS, kirim bukti bayar"
}
```

## Deliverables
1. Working Telegram userbot yang bisa interact dengan @premiumisme_bot
2. FastAPI service running di port 8765
3. Session persistence (ga perlu OTP tiap restart)
4. Error handling proper
5. Logging untuk debugging
6. README dengan instruksi setup

## Notes
- Userbot harus bisa handle rate limiting dari Telegram
- Session file harus persist agar tidak perlu OTP berulang
- Markup harga fix +5000 untuk semua produk
- QRIS static, tidak generate per transaction
