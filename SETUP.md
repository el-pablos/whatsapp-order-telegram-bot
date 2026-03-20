# TAM STORE BOT v1.0
WhatsApp Order Bot dengan integrasi Telegram untuk reseller akun premium

## 🎯 Fitur

- ✅ WhatsApp Bot untuk menerima order dari customer
- ✅ Integrasi Telegram untuk fetch produk dari @premiumisme_bot
- ✅ Auto-markup harga +5000
- ✅ Order management dengan QRIS payment
- ✅ Notifikasi order ke owner
- ✅ Logging lengkap

## 📋 Requirements

- Python 3.8+
- Telegram account (untuk scrape @premiumisme_bot)
- WhatsApp account (untuk bot)
- QRIS image untuk pembayaran

## 🚀 Installation

1. Clone repository
```bash
cd /root/.openclaw/workspace/whatsapp-order-telegram-bot/
```

2. Install dependencies
```bash
pip install -r requirements.txt
```

3. Setup Telegram client (first time only)
```bash
python telegram_client.py --login
# Enter phone number and OTP
```

4. Pair WhatsApp (choose one method)

**Method 1: QR Code**
```bash
python main.py --pair-qr
# Scan QR code with WhatsApp mobile app
```

**Method 2: Pairing Code**
```bash
python main.py --pair-code
# Enter phone number and pairing code
```

## 🎮 Usage

### Start Bot
```bash
python main.py
```

### CLI Commands
```bash
python main.py               # Run bot
python main.py --pair-qr     # Pair WhatsApp (QR)
python main.py --pair-code   # Pair WhatsApp (code)
```

### Customer Commands (WhatsApp)
- `katalog` - Lihat semua produk
- `<nama produk>` - Info detail produk
- `order <produk>` - Buat order
- `bantuan` - Panduan lengkap

## 📁 Project Structure

```
├── main.py                 # Main entry point dengan CLI
├── config.py              # Konfigurasi (API keys, paths)
├── wa_client.py           # WhatsApp client wrapper
├── message_handler.py     # Handle incoming messages
├── order_manager.py       # Order state management
├── telegram_client.py     # Scrape @premiumisme_bot
├── message_formatter.py   # Format WhatsApp messages
├── product_parser.py      # Parse Telegram responses
├── models.py             # Data models (Product, Order)
├── qris.jpg              # QRIS payment image
└── sessions/             # Session files
    ├── tam_store_session.session  # Telegram
    └── wa/                        # WhatsApp
```

## ⚙️ Configuration

Edit `config.py`:

```python
# Owner phone (untuk notifikasi order)
OWNER_PHONE = "6282210819939@s.whatsapp.net"

# QRIS image path
QRIS_PATH = BASE_DIR / "qris.jpg"

# Price markup
PRICE_MARKUP = 5000  # Rupiah

# Telegram credentials
TELEGRAM_API_ID = 18555351
TELEGRAM_API_HASH = "9227b60247cb82162d27c33d942088c1"
```

## 🔧 Module Overview

### wa_client.py
- WhatsApp connection & authentication
- Send/receive messages
- Send images (QRIS)

### message_handler.py
- Route incoming messages
- Command parsing
- Product search
- Order creation

### order_manager.py
- Order lifecycle management
- Order state tracking
- Statistics

### telegram_client.py
- Scrape products dari @premiumisme_bot
- Real-time stock & price
- Product caching (5 min TTL)

### message_formatter.py
- Format catalog untuk WhatsApp
- Format product details
- Format order confirmation
- WhatsApp-friendly text (emoji, bullets)

## 📊 Logging

Semua activity dicatat ke:
- `bot.log` - File log lengkap
- Console - Real-time output

Log format:
```
2026-03-21 01:00:00 - module - LEVEL - message
```

## 🛡️ Error Handling

- ✅ Graceful shutdown (SIGINT/SIGTERM)
- ✅ Automatic retry untuk Telegram API
- ✅ Error messages ke customer
- ✅ Owner notification untuk order baru

## 📝 TODO / Future Improvements

### WhatsApp Client Implementation
⚠️ **IMPORTANT**: `wa_client.py` currently contains placeholder code.

You need to implement actual WhatsApp Web API integration using one of:

1. **whatsapp-web.py** (Python library)
   ```bash
   pip install whatsapp-web.py
   ```

2. **pywa** (Modern Python WhatsApp API)
   ```bash
   pip install pywa
   ```

3. **Baileys** (Node.js - via subprocess)
   ```bash
   npm install @whiskeysockets/baileys
   ```

### Implementation Notes

The current `wa_client.py` provides these methods that need implementation:
- `initialize()` - Load session & connect
- `pair_with_qr()` - Generate QR for pairing
- `pair_with_code()` - Pairing via phone number
- `send_message()` - Send text message
- `send_image()` - Send image with caption
- `start_listening()` - Listen for incoming messages

All methods are documented with clear signatures.

### Other TODOs
- [ ] Payment verification (manual/auto)
- [ ] Order delivery automation
- [ ] Admin dashboard
- [ ] Multi-admin support
- [ ] Customer database
- [ ] Analytics & reporting

## 🤝 Support

Untuk pertanyaan atau bantuan, hubungi owner:
- WhatsApp: 6282210819939
- GitHub: @el-pablos

## 📄 License

Proprietary - TAM STORE © 2026
