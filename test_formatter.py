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
