# WhatsApp Connection Guide

## Quick Start - WORKING METHOD ✅

### Using whatsapp-web.js (RECOMMENDED)

```bash
# 1. Install dependencies (already done)
npm install

# 2. Run connection script
node connect_wweb.js

# 3. Scan QR code dengan WhatsApp di HP kamu
#    - Buka WhatsApp > Settings > Linked Devices
#    - Scan QR yang muncul di terminal
#    - Tunggu sampai muncul "BERHASIL TERKONEKSI"

# 4. Session tersimpan otomatis, sekarang start bot
pm2 restart tam-wa-bridge
pm2 save
```

---

## Why whatsapp-web.js?

Baileys (library sebelumnya) **diblokir oleh WhatsApp** dari datacenter IPs. Error 405 terjadi di semua versi.

`whatsapp-web.js` menggunakan Puppeteer yang mensimulasi browser asli, jadi tidak kena block.

---

## Available Connection Scripts

| File | Method | Status | Use Case |
|------|--------|--------|----------|
| **connect_wweb.js** | QR Code (wweb) | ✅ WORKING | Production use |
| connect_wa_auto.js | Pairing Code (baileys) | ❌ Blocked | Reference only |
| connect_wa_pairing.js | Pairing Code (baileys) | ❌ Blocked | Reference only |
| connect_wa_qr.js | QR Code (baileys) | ❌ Blocked | Reference only |
| connect_wa_v7.mjs | Baileys v7 ESM | ❌ Blocked | Reference only |

---

## Troubleshooting

### QR Code tidak muncul
```bash
# Install Chrome dependencies
apt-get update && apt-get install -y \
    ca-certificates fonts-liberation libappindicator3-1 \
    libasound2 libatk-bridge2.0-0 libatk1.0-0 libc6 \
    libcairo2 libcups2 libdbus-1-3 libexpat1 libfontconfig1 \
    libgbm1 libgcc1 libglib2.0-0 libgtk-3-0 libnspr4 \
    libnss3 libpango-1.0-0 libpangocairo-1.0-0 libstdc++6 \
    libx11-6 libx11-xcb1 libxcb1 libxcomposite1 libxcursor1 \
    libxdamage1 libxext6 libxfixes3 libxi6 libxrandr2 \
    libxrender1 libxss1 libxtst6 lsb-release wget xdg-utils
```

### Session error
```bash
# Hapus session lama dan reconnect
rm -rf sessions/wweb/*
node connect_wweb.js
```

### PM2 service crash
```bash
# Check logs
pm2 logs tam-wa-bridge

# Restart
pm2 restart tam-wa-bridge
```

---

## Full Analysis Report

Lihat `docs/analysis/CONNECTION_ANALYSIS.md` untuk detail teknis dan root cause analysis.
