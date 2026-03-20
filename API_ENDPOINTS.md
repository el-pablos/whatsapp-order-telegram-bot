# WhatsApp Order Bot - API Endpoints

## Updated Endpoints (v1.1.0)

### 1. GET /catalog
**WhatsApp-formatted catalog with emoji and bullet lists**

Response:
```json
{
  "success": true,
  "status": "ready" | "scraping" | "error",
  "message": "formatted WhatsApp text",
  "total_products": 10,
  "available_products": 8
}
```

**Status values:**
- `ready`: Data siap, message berisi katalog lengkap
- `scraping`: Lagi ambil data dari database, message berisi loading text
- `error`: Ada error, message berisi error text

**Features:**
- Grouped by product category
- Emoji indicators (✅ stok ready, ⚠️ stok terbatas, ❌ habis)
- Indonesian Rupiah formatting (Rp 40.000)
- Bullet list per variant
- "database TAM STORE" branding (no bot mention)

---

### 2. GET /product/{name}?format=whatsapp
**Product detail with WhatsApp formatting**

Query params:
- `format`: `json` (default) atau `whatsapp`

Response (format=whatsapp):
```json
{
  "success": true,
  "message": "formatted product detail",
  "product": { ... }
}
```

**Features:**
- Harga markup + harga modal
- Stok indicator
- Call-to-action sesuai ketersediaan
- "database TAM STORE" branding

---

### 3. POST /order?format=whatsapp
**Create order with QRIS instructions**

Query params:
- `format`: `json` (default) atau `whatsapp`

Request body:
```json
{
  "product": "Netflix",
  "quantity": 2,
  "customer_name": "Tama",
  "customer_phone": "081234567890"
}
```

Response (format=whatsapp):
```json
{
  "success": true,
  "message": "formatted order confirmation with QRIS instructions",
  "order_id": "TAM-ABC12345",
  "total": 80000,
  "qris_url": "/static/qris.jpg"
}
```

**Features:**
- Order ID generation (TAM-XXXXXXXX)
- Total calculation with markup
- QRIS path: `/static/qris.jpg` (verified working)
- Step-by-step payment instructions
- 1-hour confirmation reminder
- "TAM STORE" branding

---

## Message Templates

### Loading Message
```
⏳ *Tunggu sebentar ya...*

Lagi ambil data stok terbaru dari database TAM STORE 🔄
```

### Error Message
```
❌ *Oops, ada masalah!*

[error details]

Coba lagi nanti ya 🙏
```

### Out of Stock
```
❌ *Maaf, stok lagi kosong semua*

Coba cek lagi nanti ya! 🙏
```

---

## Testing

Run formatter tests:
```bash
python3 test_formatter.py
```

Test endpoints:
```bash
# Health check
curl http://localhost:8765/health

# Get WhatsApp catalog
curl http://localhost:8765/catalog

# Get product detail (WhatsApp format)
curl "http://localhost:8765/product/Netflix?format=whatsapp"

# Create order (WhatsApp format)
curl -X POST "http://localhost:8765/order?format=whatsapp" \
  -H "Content-Type: application/json" \
  -d '{"product":"Netflix","quantity":2}'

# Check QRIS image
curl -I http://localhost:8765/static/qris.jpg
```

---

## Changes Summary

### ✅ Added
1. **Endpoint GET /catalog** - WhatsApp formatted catalog with loading status
2. **message_formatter.py** - WhatsApp message formatting utilities
3. **Query param ?format=whatsapp** - pada endpoints /product dan /order
4. **Loading status support** - return "scraping" saat fetch data
5. **QRIS path verified** - `/static/qris.jpg` working correctly

### ✅ Updated
1. **Branding** - "database TAM STORE" instead of bot mention
2. **Error handling** - friendly WhatsApp-formatted errors
3. **Documentation** - updated root endpoint with new features

### ✅ Templates Created
- Catalog (grouped by category)
- Product detail (single item)
- Order confirmation (with QRIS)
- Loading message
- Error message

---

## Production Notes

- QRIS file: `./qris.jpg` (128K, mounted at `/static/qris.jpg`)
- All messages use WhatsApp markdown: `*bold*`, not `**bold**`
- Indonesian Rupiah formatting: `Rp 40.000` (dot separator)
- Emoji carefully placed for visual clarity
- No @premiumisme_bot mention in customer-facing messages
