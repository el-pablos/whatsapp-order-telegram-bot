"""Test WhatsApp formatter with mock data"""
from message_formatter import WhatsAppFormatter
from models import Product

# Mock products
products = [
    Product.from_raw("Netflix", "1 Bulan UHD", 35000, 10),
    Product.from_raw("Netflix", "1 Bulan Standard", 25000, 5),
    Product.from_raw("Spotify", "1 Bulan Premium", 15000, 8),
    Product.from_raw("Spotify", "3 Bulan Premium", 40000, 3),
    Product.from_raw("YouTube Premium", "1 Bulan", 20000, 0),  # Out of stock
]

# Test catalog formatting
print("=" * 50)
print("TEST 1: CATALOG FORMAT")
print("=" * 50)
catalog = WhatsAppFormatter.format_catalog(products)
print(catalog)
print("\n")

# Test product detail
print("=" * 50)
print("TEST 2: PRODUCT DETAIL FORMAT")
print("=" * 50)
detail = WhatsAppFormatter.format_product_detail(products[0])
print(detail)
print("\n")

# Test order confirmation
print("=" * 50)
print("TEST 3: ORDER CONFIRMATION FORMAT")
print("=" * 50)
order = WhatsAppFormatter.format_order_confirmation(
    order_id="TAM-ABC12345",
    product_name="Netflix",
    variant="1 Bulan UHD",
    quantity=2,
    unit_price=40000,
    total=80000,
    qris_url="/static/qris.jpg"
)
print(order)
print("\n")

# Test loading message
print("=" * 50)
print("TEST 4: LOADING MESSAGE")
print("=" * 50)
loading = WhatsAppFormatter.format_loading()
print(loading)
print("\n")

# Test error message
print("=" * 50)
print("TEST 5: ERROR MESSAGE")
print("=" * 50)
error = WhatsAppFormatter.format_error("Koneksi terputus")
print(error)
print("\n")

# Test payment confirmed
print("=" * 50)
print("TEST 6: PAYMENT CONFIRMED FORMAT")
print("=" * 50)
payment = WhatsAppFormatter.format_payment_confirmed(
    order_id="TAM-ABC12345",
    product_name="Netflix",
    variant="1 Bulan UHD",
    quantity=2,
    total=80000
)
print(payment)
print("\n")

# Test new order notification
print("=" * 50)
print("TEST 7: NEW ORDER NOTIFICATION (for owner)")
print("=" * 50)
notification = WhatsAppFormatter.format_new_order_notification(
    order_id="TAM-ABC12345",
    customer_phone="+628123456789",
    product_name="Netflix",
    variant="1 Bulan UHD",
    quantity=2,
    total=80000
)
print(notification)
print("\n")

# Test order status
print("=" * 50)
print("TEST 8: ORDER STATUS FORMAT")
print("=" * 50)
status = WhatsAppFormatter.format_order_status(
    order_id="TAM-ABC12345",
    status="paid",
    product_name="Netflix",
    variant="1 Bulan UHD",
    total=80000,
    created_at="2026-03-21 10:30:00"
)
print(status)
print("\n")

# Test order list
print("=" * 50)
print("TEST 9: ORDER LIST FORMAT")
print("=" * 50)
mock_orders = [
    {
        "order_id": "TAM-ABC12345",
        "product_name": "Netflix",
        "variant": "1 Bulan UHD",
        "total": 80000,
        "status": "paid",
        "created_at": "2026-03-21 10:30:00"
    },
    {
        "order_id": "TAM-ABC12346",
        "product_name": "Spotify",
        "variant": "1 Bulan Premium",
        "total": 20000,
        "status": "pending",
        "created_at": "2026-03-21 11:00:00"
    },
    {
        "order_id": "TAM-ABC12347",
        "product_name": "Netflix",
        "variant": "1 Bulan Standard",
        "total": 30000,
        "status": "delivered",
        "created_at": "2026-03-20 15:00:00"
    }
]
order_list = WhatsAppFormatter.format_order_list(mock_orders)
print(order_list)
print("\n")

# Test pending orders
print("=" * 50)
print("TEST 10: PENDING ORDERS FORMAT (for owner)")
print("=" * 50)
pending_orders = [
    {
        "order_id": "TAM-ABC12346",
        "customer_phone": "+628123456789",
        "product_name": "Spotify",
        "variant": "1 Bulan Premium",
        "total": 20000,
        "created_at": "2026-03-21 11:00:00"
    },
    {
        "order_id": "TAM-ABC12348",
        "customer_phone": "+628987654321",
        "product_name": "YouTube Premium",
        "variant": "1 Bulan",
        "total": 25000,
        "created_at": "2026-03-21 12:00:00"
    }
]
pending = WhatsAppFormatter.format_pending_orders(pending_orders)
print(pending)
print("\n")

# Test help message (customer)
print("=" * 50)
print("TEST 11: HELP MESSAGE (customer)")
print("=" * 50)
help_customer = WhatsAppFormatter.format_help(is_owner=False)
print(help_customer)
print("\n")

# Test help message (owner)
print("=" * 50)
print("TEST 12: HELP MESSAGE (owner)")
print("=" * 50)
help_owner = WhatsAppFormatter.format_help(is_owner=True)
print(help_owner)
print("\n")

print("=" * 50)
print("✅ ALL TESTS COMPLETED!")
print("=" * 50)
