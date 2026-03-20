# Changelog

All notable changes to TAM STORE BOT will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-03-21

### Added
- Core bot functionality dengan main.py dan models.py
- WhatsApp client integration menggunakan Baileys (Node.js)
- Telegram scraper untuk mengambil data produk
- Message handler dengan command done/status/help
- Product parser untuk parsing dan search produk
- Order manager dengan state machine dan SQLite storage
- Message formatter untuk WhatsApp message templates
- Webhook receiver untuk menerima pesan dari WhatsApp
- REST API bridge antara Node.js dan Python
- Notifikasi order baru ke owner
- Format payment confirmed dan notifikasi
- Helper function normalize_phone di message handler
- Unit tests untuk formatter, order manager, scraper, dan WhatsApp client
- Contoh implementasi order bot dalam JavaScript
- Script untuk running bot (run.sh dan start.sh)
- GitHub Actions CI/CD workflows
- Professional README dengan dokumentasi lengkap

### Security
- Credentials dipindahkan ke environment variables
- Gitignore untuk exclude file sensitif
- Template environment variables (.env.example)

### Updated
- Order manager menggunakan SQLite database untuk persistence
- WhatsApp client memanggil REST API Node.js
- Dependencies updated sesuai kebutuhan
- Main.py terintegrasi dengan webhook server
- Models.py dengan validasi Pydantic

### Documentation
- API documentation
- Implementation guide
- Order flow documentation
- Setup instructions
- QRIS payment image integration guide
