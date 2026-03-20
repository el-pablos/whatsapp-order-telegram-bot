```
╔════════════════════════════════════════════════════════════════════════════════╗
║                                                                                ║
║   ████████╗ █████╗ ███╗   ███╗    ███████╗████████╗ ██████╗ ██████╗ ███████╗   ║
║   ╚══██╔══╝██╔══██╗████╗ ████║    ██╔════╝╚══██╔══╝██╔═══██╗██╔══██╗██╔════╝   ║
║      ██║   ███████║██╔████╔██║    ███████╗   ██║   ██║   ██║██████╔╝█████╗     ║
║      ██║   ██╔══██║██║╚██╔╝██║    ╚════██║   ██║   ██║   ██║██╔══██╗██╔══╝     ║
║      ██║   ██║  ██║██║ ╚═╝ ██║    ███████║   ██║   ╚██████╔╝██║  ██║███████╗   ║
║      ╚═╝   ╚═╝  ╚═╝╚═╝     ╚═╝    ╚══════╝   ╚═╝    ╚═════╝ ╚═╝  ╚═╝╚══════╝   ║
║                                                                                ║
║                    WhatsApp Order Bot + Telegram Scraper                       ║
║                                                                                ║
╚════════════════════════════════════════════════════════════════════════════════╝
```

![Build Status](https://img.shields.io/badge/build-passing-brightgreen)
![Version](https://img.shields.io/badge/version-1.0.0-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Python](https://img.shields.io/badge/python-3.10+-yellow)
![Node.js](https://img.shields.io/badge/node-18+-green)

---

## Deskripsi

**TAM STORE BOT** adalah sistem otomasi penjualan akun premium berbasis WhatsApp dengan integrasi Telegram scraper. Bot ini memungkinkan customer untuk melihat katalog, melakukan order, dan membayar via QRIS secara otomatis melalui WhatsApp.

Sistem menggunakan arsitektur hybrid **Python + Node.js**:
- **Python Backend**: REST API, Telegram scraper, order management, database
- **Node.js (Baileys)**: WhatsApp client untuk kirim/terima pesan

---

## Fitur Utama

| Fitur | Deskripsi |
|-------|-----------|
| **Auto Scrape** | Scrape katalog real-time dari `@premiumisme_bot` Telegram |
| **WhatsApp Order** | Customer order via WhatsApp dengan Baileys multi-device |
| **Payment QRIS** | Generate order dengan instruksi pembayaran QRIS otomatis |
| **SQLite Database** | Persistent storage untuk orders dengan state tracking |
| **Real-time Notification** | Notifikasi order baru ke owner via WhatsApp |
| **Dual Authentication** | Support pairing code & QR code untuk WhatsApp |
| **Session Persistence** | Login sekali, tidak perlu scan ulang |
| **Auto Reconnect** | Otomatis reconnect jika koneksi terputus |
| **Price Markup** | Otomatis markup harga dari supplier (+Rp 5.000) |
| **Cache System** | Cache produk dengan TTL 5 menit untuk performa |

---

## Arsitektur Sistem

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              TAM STORE BOT ARCHITECTURE                         │
└─────────────────────────────────────────────────────────────────────────────────┘

                                  ┌──────────────┐
                                  │   Customer   │
                                  │  (WhatsApp)  │
                                  └──────┬───────┘
                                         │
                                         ▼
┌────────────────────────────────────────────────────────────────────────────────┐
│                              WHATSAPP LAYER (Node.js)                          │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │  wa_client.js (Baileys)                                                 │   │
│  │  - Receive messages                                                     │   │
│  │  - Send text & images                                                   │   │
│  │  - QR/Pairing code auth                                                 │   │
│  │  - Session persistence                                                  │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
└────────────────────────────────────────┬───────────────────────────────────────┘
                                         │ HTTP REST API
                                         ▼
┌────────────────────────────────────────────────────────────────────────────────┐
│                              PYTHON BACKEND                                    │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────────┐  │
│  │  main.py         │  │ message_handler  │  │  order_manager.py            │  │
│  │  - Entry point   │  │ - Route messages │  │  - Create/update orders      │  │
│  │  - CLI interface │  │ - Command parser │  │  - State machine             │  │
│  │  - Startup flow  │  │ - Format replies │  │  - Payment tracking          │  │
│  └──────────────────┘  └──────────────────┘  └──────────────────────────────┘  │
│                                                                                │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────────────┐  │
│  │ telegram_client  │  │ product_parser   │  │  formatter.py                │  │
│  │ - Telethon       │  │ - Parse products │  │  - WhatsApp markdown         │  │
│  │ - Scrape catalog │  │ - Price markup   │  │  - Catalog template          │  │
│  │ - Cache products │  │ - Stock parsing  │  │  - Order confirmation        │  │
│  └────────┬─────────┘  └──────────────────┘  └──────────────────────────────┘  │
└───────────┼────────────────────────────────────────────────────────────────────┘
            │
            ▼
┌───────────────────────┐                    ┌────────────────────────────────────┐
│  @premiumisme_bot     │                    │           SQLite Database          │
│  (Telegram Supplier)  │                    │  - orders table                    │
│  - Product catalog    │                    │  - State tracking                  │
│  - Real-time stock    │                    │  - Payment history                 │
│  - Original prices    │                    │  - Customer data                   │
└───────────────────────┘                    └────────────────────────────────────┘
```

---

## Database Schema (ERD)

```
┌─────────────────────────────────────────────────────────────────┐
│                           ORDERS                                │
├─────────────────────────────────────────────────────────────────┤
│  id              INTEGER     PRIMARY KEY AUTOINCREMENT          │
│  order_id        TEXT        UNIQUE NOT NULL (TAM-XXXXXXXX)     │
│  customer_phone  TEXT        NOT NULL (WhatsApp phone number)   │
│  customer_name   TEXT                                           │
│  product_name    TEXT        NOT NULL                           │
│  variant         TEXT        NOT NULL                           │
│  quantity        INTEGER     NOT NULL DEFAULT 1                 │
│  unit_price      INTEGER     NOT NULL (with markup)             │
│  total           INTEGER     NOT NULL (unit_price * quantity)   │
│  status          TEXT        NOT NULL DEFAULT 'pending'         │
│  created_at      TIMESTAMP   DEFAULT CURRENT_TIMESTAMP          │
│  confirmed_at    TIMESTAMP                                      │
│  delivered_at    TIMESTAMP                                      │
│  notes           TEXT                                           │
├─────────────────────────────────────────────────────────────────┤
│  INDEX idx_orders_status ON orders(status)                      │
│  INDEX idx_orders_customer ON orders(customer_phone)            │
│  INDEX idx_orders_created ON orders(created_at DESC)            │
└─────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────┐
│                        ORDER STATUSES                           │
├─────────────────────────────────────────────────────────────────┤
│  pending    │  Order created, waiting for payment               │
│  paid       │  Payment confirmed by owner                       │
│  delivered  │  Product delivered to customer                    │
│  cancelled  │  Order cancelled (by customer or owner)           │
└─────────────────────────────────────────────────────────────────┘
```

---

## Order Flow

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                            ORDER FLOW DIAGRAM                                   │
└─────────────────────────────────────────────────────────────────────────────────┘

  Customer                    TAM STORE BOT                         Owner
     │                              │                                 │
     │  "katalog"                   │                                 │
     │─────────────────────────────▶│                                 │
     │                              │                                 │
     │  Katalog + Harga             │                                 │
     │◀─────────────────────────────│                                 │
     │                              │                                 │
     │  "netflix"                   │                                 │
     │─────────────────────────────▶│                                 │
     │                              │                                 │
     │  Detail Produk               │                                 │
     │◀─────────────────────────────│                                 │
     │                              │                                 │
     │  "order netflix 1"           │                                 │
     │─────────────────────────────▶│                                 │
     │                              │  [Create Order]                 │
     │                              │  [Generate Order ID]            │
     │                              │                                 │
     │  Order Confirmation          │                                 │
     │  + QRIS Image                │                                 │
     │◀─────────────────────────────│                                 │
     │                              │  Notifikasi Order Baru          │
     │                              │────────────────────────────────▶│
     │                              │                                 │
     │  [Bayar via QRIS]            │                                 │
     │                              │                                 │
     │  Kirim Bukti Bayar           │                                 │
     │─────────────────────────────▶│                                 │
     │                              │  [Update State]                 │
     │                              │                                 │
     │  Konfirmasi Diterima         │                                 │
     │◀─────────────────────────────│                                 │
     │                              │  Bukti + Request Fulfill        │
     │                              │────────────────────────────────▶│
     │                              │                                 │
     │                              │                   [Manual Fulfill]
     │                              │                                 │
     │                              │  /done <order_id>               │
     │                              │◀────────────────────────────────│
     │                              │                                 │
     │  Akun Premium Dikirim        │                                 │
     │◀─────────────────────────────│                                 │
     │                              │                                 │
     ▼                              ▼                                 ▼
```

---

## Instalasi

### Prerequisites

- Python 3.10+
- Node.js 18+
- npm atau yarn
- Akun Telegram dengan API ID/Hash
- Nomor WhatsApp untuk bot

### Langkah 1: Clone Repository

```bash
git clone https://github.com/tamstore/whatsapp-order-telegram-bot.git
cd whatsapp-order-telegram-bot
```

### Langkah 2: Install Python Dependencies

```bash
pip install -r requirements.txt
```

Dependencies:
- `telethon` - Telegram client
- `fastapi` + `uvicorn` - REST API
- `pydantic` - Data validation
- `aiosqlite` - Async SQLite
- `httpx` + `aiohttp` - HTTP client
- `python-dotenv` - Environment variables

### Langkah 3: Install Node.js Dependencies

```bash
npm install
```

Dependencies:
- `@whiskeysockets/baileys` - WhatsApp Web API
- `@hapi/boom` - HTTP error handling
- `pino` - Logging
- `qrcode-terminal` - QR code display

### Langkah 4: Setup Environment Variables

Buat file `.env`:

```bash
# Telegram Credentials
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
TARGET_BOT=@premiumisme_bot

# WhatsApp Config
WA_SESSION_DIR=./sessions
WA_SESSION_NAME=tam_store

# Pricing
PRICE_MARKUP=5000

# Owner Notification
OWNER_PHONE=6281234567890

# Server
API_PORT=8765
LOG_LEVEL=INFO
```

### Langkah 5: Login Telegram

```bash
python telegram_client.py --login
```

1. Masukkan nomor telepon (+62xxx)
2. Masukkan OTP dari Telegram
3. Masukkan 2FA password (jika ada)

### Langkah 6: Pair WhatsApp

**Metode QR Code:**
```bash
python main.py --pair-qr
```

**Metode Pairing Code:**
```bash
python main.py --pair-code
# Input nomor WA (628xxx)
# Masukkan kode di WhatsApp > Linked Devices
```

### Langkah 7: Jalankan Bot

```bash
# Cara 1: Script all-in-one
./start.sh

# Cara 2: Manual
python main.py
```

---

## Penggunaan

### Customer Commands (via WhatsApp)

| Command | Deskripsi |
|---------|-----------|
| `start` / `halo` | Pesan pembuka |
| `katalog` / `produk` | Lihat semua produk |
| `netflix` / `spotify` | Cari produk by name |
| `order netflix` | Order produk (1 unit) |
| `order netflix 2` | Order produk (2 unit) |
| `bantuan` / `help` | Panduan lengkap |

### Owner Commands (via WhatsApp)

| Command | Deskripsi |
|---------|-----------|
| `/status` | Lihat status bot |
| `/orders` | Lihat pending orders |
| `/done <order_id>` | Selesaikan order |
| `/cancel <order_id>` | Batalkan order |
| `/refresh` | Refresh katalog dari Telegram |

### CLI Commands

```bash
# Jalankan bot normal
python main.py

# Pair WhatsApp dengan QR
python main.py --pair-qr

# Pair WhatsApp dengan kode
python main.py --pair-code

# Login Telegram
python telegram_client.py --login

# Test scraper
python test_scraper.py

# Test WhatsApp client
node test_wa_client.js
```

---

## API Endpoints

### Health Check

```http
GET /health
```

Response:
```json
{
  "status": "healthy",
  "telegram_connected": true,
  "uptime_seconds": 3600.5,
  "version": "1.0.0"
}
```

### Get Catalog

```http
GET /catalog
```

Response:
```json
{
  "success": true,
  "status": "ready",
  "message": "... formatted catalog ...",
  "total_products": 67,
  "available_products": 52
}
```

### Get Product Detail

```http
GET /product/{name}?format=whatsapp
```

Response:
```json
{
  "success": true,
  "message": "... product detail ...",
  "product": {
    "name": "Netflix",
    "variant": "Private 1 Bulan",
    "original_price": 50000,
    "price": 55000,
    "stock": 15,
    "available": true
  }
}
```

### Create Order

```http
POST /order?format=whatsapp
Content-Type: application/json

{
  "product": "Netflix",
  "quantity": 2,
  "customer_name": "John",
  "customer_phone": "6281234567890"
}
```

Response:
```json
{
  "success": true,
  "message": "... order confirmation ...",
  "order_id": "TAM-ABC12345",
  "total": 110000,
  "qris_url": "/static/qris.jpg"
}
```

### QRIS Image

```http
GET /static/qris.jpg
```

---

## Struktur Direktori

```
whatsapp-order-telegram-bot/
├── main.py                 # Entry point, CLI handler
├── config.py               # Configuration loader
├── models.py               # Pydantic data models
├── message_handler.py      # WhatsApp message router
├── message_formatter.py    # WhatsApp message templates
├── order_manager.py        # Order state machine & database
├── telegram_client.py      # Telegram scraper (Telethon)
├── product_parser.py       # Product parsing & search
├── formatter.py            # Advanced formatting utilities
├── wa_client.js            # WhatsApp client (Baileys)
├── wa_client.py            # Python wrapper for Node.js client
├── test_wa_client.js       # WhatsApp client test
├── test_scraper.py         # Telegram scraper test
├── test_formatter.py       # Formatter test
├── start.sh                # Startup script
├── run.sh                  # Development runner
├── package.json            # Node.js dependencies
├── requirements.txt        # Python dependencies
├── qris.jpg                # QRIS payment image
├── .env                    # Environment variables
├── .gitignore              # Git ignore rules
├── sessions/               # WhatsApp & Telegram sessions
│   ├── creds.json          # Baileys credentials
│   └── tam_store.session   # Telethon session
├── API_ENDPOINTS.md        # API documentation
├── ORDER_FLOW.md           # Order flow documentation
├── SETUP.md                # Setup guide
├── IMPLEMENTATION.md       # Implementation details
└── README.md               # This file
```

---

## Environment Variables

| Variable | Default | Deskripsi |
|----------|---------|-----------|
| `TELEGRAM_API_ID` | - | Telegram API ID dari my.telegram.org |
| `TELEGRAM_API_HASH` | - | Telegram API Hash |
| `TARGET_BOT` | `@premiumisme_bot` | Bot supplier untuk scrape |
| `SESSION_DIR` | `./sessions` | Direktori session files |
| `SESSION_NAME` | `tam_store` | Nama session file |
| `WA_SESSION_DIR` | `./sessions` | WhatsApp session directory |
| `WA_SESSION_NAME` | `tam_store` | WhatsApp session name |
| `PRICE_MARKUP` | `5000` | Markup harga (Rupiah) |
| `OWNER_PHONE` | - | Nomor WhatsApp owner |
| `API_PORT` | `8765` | Port REST API |
| `LOG_LEVEL` | `INFO` | Level logging |
| `LOG_FILE` | `bot.log` | File log output |

---

## Troubleshooting

### Telegram "Not authorized"

```bash
# Hapus session lama & login ulang
rm -rf sessions/tam_store.session
python telegram_client.py --login
```

### WhatsApp "Session not found"

```bash
# Pair ulang WhatsApp
python main.py --pair-qr
# atau
python main.py --pair-code
```

### "FloodWaitError" dari Telegram

Bot terlalu sering request ke Telegram. Tunggu sesuai durasi yang diberikan (biasanya beberapa menit).

### WhatsApp disconnect terus-menerus

1. Pastikan koneksi internet stabil
2. Hapus sessions dan login ulang:
```bash
rm -rf sessions/
python main.py --pair-qr
```

### Produk tidak muncul di katalog

1. Pastikan Telegram sudah login: `python telegram_client.py --login`
2. Test scraper manual: `python test_scraper.py`
3. Cek koneksi ke `@premiumisme_bot`

---

## Tech Stack

- **Python 3.10+**: Backend logic, Telegram scraper, REST API
- **Node.js 18+**: WhatsApp client (Baileys)
- **Telethon**: Telegram userbot library
- **Baileys**: WhatsApp Web multi-device API
- **FastAPI**: REST API framework
- **SQLite**: Persistent storage (via aiosqlite)
- **Pydantic**: Data validation & serialization
- **Pino**: Node.js logging

---

## 🔧 Development

### Running Tests

```bash
# Test semua komponen
python test_scraper.py      # Test Telegram scraper
python test_formatter.py    # Test message formatter
node test_wa_client.js      # Test WhatsApp client

# Test koneksi semua services
python main.py --test
```

### Project Structure

```
.
├── Core Modules
│   ├── main.py              # Entry point & CLI
│   ├── config.py            # Configuration loader
│   ├── models.py            # Data models (Pydantic)
│   └── database.py          # SQLite async operations
│
├── Business Logic
│   ├── message_handler.py   # Message routing & commands
│   ├── order_manager.py     # Order state machine
│   ├── message_formatter.py # WhatsApp message templates
│   └── product_parser.py    # Product parsing & search
│
├── External Integrations
│   ├── telegram_client.py   # Telegram scraper (Telethon)
│   ├── wa_client.js         # WhatsApp client (Baileys)
│   └── wa_client.py         # Python wrapper for Node.js
│
├── Tests
│   ├── test_scraper.py      # Telegram scraper tests
│   ├── test_formatter.py    # Formatter tests
│   └── test_wa_client.js    # WhatsApp client tests
│
└── Scripts
    ├── start.sh             # Production startup
    └── run.sh               # Development runner
```

### Code Style

- **Python**: Follow PEP 8 style guide
- **JavaScript**: Use ES6+ syntax, prefer `const`/`let` over `var`
- **Docstrings**: Google-style docstrings untuk semua functions
- **Comments**: Bahasa Indonesia untuk comments, English untuk code

### Logging

```python
# Python logging
import logging
logger = logging.getLogger(__name__)

logger.info("Normal operation")
logger.warning("Something unexpected")
logger.error(f"Error occurred: {e}")
```

```javascript
// Node.js logging (pino)
const pino = require('pino');
const logger = pino({ level: 'info' });

logger.info('Normal operation');
logger.warn('Something unexpected');
logger.error({ err }, 'Error occurred');
```

---

## 🤝 Contributing

Kontribusi sangat diterima! Berikut cara berkontribusi ke project ini:

### Cara Berkontribusi

1. **Fork Repository**
   ```bash
   # Fork via GitHub, lalu clone fork kamu
   git clone https://github.com/YOUR_USERNAME/whatsapp-order-telegram-bot.git
   cd whatsapp-order-telegram-bot
   ```

2. **Buat Branch Baru**
   ```bash
   git checkout -b feature/fitur-baru
   # atau
   git checkout -b fix/bug-fix
   ```

3. **Setup Development Environment**
   ```bash
   # Python dependencies
   pip install -r requirements.txt

   # Node.js dependencies
   npm install

   # Copy environment template
   cp .env.example .env
   # Edit .env dengan credentials kamu
   ```

4. **Buat Perubahan**
   - Tulis code sesuai style guide
   - Tambahkan tests untuk fitur baru
   - Update dokumentasi jika diperlukan

5. **Test Perubahan**
   ```bash
   # Run all tests
   python test_scraper.py
   python test_formatter.py
   python main.py --test
   ```

6. **Commit Perubahan**
   ```bash
   git add .
   git commit -m "feat: tambah fitur X"
   # atau
   git commit -m "fix: perbaiki bug Y"
   ```

7. **Push & Create Pull Request**
   ```bash
   git push origin feature/fitur-baru
   # Buat Pull Request via GitHub
   ```

### Commit Message Convention

Gunakan format berikut untuk commit messages:

| Prefix | Deskripsi | Contoh |
|--------|-----------|--------|
| `feat:` | Fitur baru | `feat: tambah command /status` |
| `fix:` | Bug fix | `fix: perbaiki parsing harga` |
| `docs:` | Dokumentasi | `docs: update README` |
| `style:` | Formatting | `style: fix indentation` |
| `refactor:` | Refactoring | `refactor: simplify order flow` |
| `test:` | Testing | `test: tambah unit test` |
| `chore:` | Maintenance | `chore: update dependencies` |

### Pull Request Guidelines

- PR title harus jelas dan deskriptif
- Sertakan deskripsi perubahan di body PR
- Link ke issue terkait (jika ada)
- Pastikan semua tests pass
- Request review dari maintainer

### Reporting Issues

Gunakan GitHub Issues untuk melaporkan bug atau request fitur:

1. **Bug Report**: Sertakan steps to reproduce, expected behavior, actual behavior
2. **Feature Request**: Jelaskan use case dan benefit dari fitur yang diajukan

### Code of Conduct

- Be respectful dan professional
- Konstruktif dalam memberikan feedback
- Bantu newcomers yang bertanya
- Tidak ada diskriminasi dalam bentuk apapun

---

## 📞 Support

- **GitHub Issues**: Untuk bug reports dan feature requests
- **WhatsApp**: Hubungi admin untuk pertanyaan teknis

---

## Lisensi

MIT License

```
Copyright (c) 2026 TAM STORE

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

**Built with by TAM STORE Team**

Status: Production-ready | Version: 1.0.0 | Last Updated: 2026-03-21
