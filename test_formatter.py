"""
Unit Tests for WhatsApp Message Formatter - TAM STORE
Comprehensive test coverage for all formatter methods
"""
import pytest
from message_formatter import WhatsAppFormatter
from models import Product


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def product_available():
    """Product with stock available (stock > 5)"""
    return Product.from_raw("Netflix", "1 Bulan UHD", 35000, 10)


@pytest.fixture
def product_low_stock():
    """Product with low stock (1-5)"""
    return Product.from_raw("Spotify", "1 Bulan Premium", 15000, 3)


@pytest.fixture
def product_out_of_stock():
    """Product with zero stock"""
    return Product.from_raw("YouTube Premium", "1 Bulan", 20000, 0)


@pytest.fixture
def products_mixed():
    """Mixed products: available, low stock, out of stock"""
    return [
        Product.from_raw("Netflix", "1 Bulan UHD", 35000, 10),
        Product.from_raw("Netflix", "1 Bulan Standard", 25000, 5),
        Product.from_raw("Spotify", "1 Bulan Premium", 15000, 8),
        Product.from_raw("Spotify", "3 Bulan Premium", 40000, 3),
        Product.from_raw("YouTube Premium", "1 Bulan", 20000, 0),  # Out of stock
    ]


@pytest.fixture
def products_all_available():
    """All products available"""
    return [
        Product.from_raw("Netflix", "1 Bulan UHD", 35000, 10),
        Product.from_raw("Spotify", "1 Bulan Premium", 15000, 8),
    ]


@pytest.fixture
def products_all_out_of_stock():
    """All products out of stock"""
    return [
        Product.from_raw("Netflix", "1 Bulan UHD", 35000, 0),
        Product.from_raw("Spotify", "1 Bulan Premium", 15000, 0),
    ]


@pytest.fixture
def mock_orders():
    """Mock orders for order list testing"""
    return [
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


@pytest.fixture
def mock_pending_orders():
    """Mock pending orders for owner"""
    return [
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


# =============================================================================
# TEST format_catalog()
# =============================================================================

class TestFormatCatalog:
    """Tests for format_catalog method"""

    def test_catalog_with_mixed_products_returns_valid_format(self, products_mixed):
        """Test catalog dengan produk campuran: available dan out of stock"""
        result = WhatsAppFormatter.format_catalog(products_mixed)

        # Header check
        assert "KATALOG PRODUK TAM STORE" in result
        assert "=" * 35 in result

        # Available products should appear
        assert "Netflix" in result
        assert "Spotify" in result

        # Out of stock product should NOT appear
        assert "YouTube Premium" not in result

    def test_catalog_with_empty_list_returns_error_message(self):
        """Test catalog dengan list kosong"""
        result = WhatsAppFormatter.format_catalog([])

        assert "Maaf, stok lagi kosong semua" in result
        assert "Coba cek lagi nanti" in result

    def test_catalog_with_all_out_of_stock_returns_error_message(self, products_all_out_of_stock):
        """Test catalog ketika semua produk habis"""
        result = WhatsAppFormatter.format_catalog(products_all_out_of_stock)

        assert "Maaf, stok lagi kosong semua" in result

    def test_catalog_contains_price_in_rupiah_format(self, products_all_available):
        """Test format harga Rupiah dengan separator titik"""
        result = WhatsAppFormatter.format_catalog(products_all_available)

        # Price should be formatted as "Rp X.XXX"
        assert "Rp 40.000" in result  # Netflix 35000 + 5000 markup
        assert "Rp 20.000" in result  # Spotify 15000 + 5000 markup

    def test_catalog_shows_stock_emoji_correctly(self, products_mixed):
        """Test emoji stok: checkmark untuk >5, warning untuk <=5"""
        result = WhatsAppFormatter.format_catalog(products_mixed)

        # Should contain stock emojis
        assert "stok" in result.lower()

    def test_catalog_contains_order_instructions(self, products_all_available):
        """Test instruksi order ada di footer"""
        result = WhatsAppFormatter.format_catalog(products_all_available)

        assert "Cara Order" in result
        assert "Ketik nama produk" in result
        assert "Pembayaran via QRIS" in result

    def test_catalog_groups_products_by_name(self, products_mixed):
        """Test produk dikelompokkan berdasarkan nama"""
        result = WhatsAppFormatter.format_catalog(products_mixed)

        # Each product name should appear once as header
        # Netflix variants should be under one Netflix header
        lines = result.split('\n')
        netflix_headers = [l for l in lines if 'Netflix' in l and '*' in l and '.' in l]
        spotify_headers = [l for l in lines if 'Spotify' in l and '*' in l and '.' in l]

        assert len(netflix_headers) == 1
        assert len(spotify_headers) == 1

    def test_catalog_contains_emoji_product_icon(self, products_all_available):
        """Test emoji produk box ada"""
        result = WhatsAppFormatter.format_catalog(products_all_available)

        assert chr(0x1F4E6) in result  # emoji box

    def test_catalog_contains_emoji_price_icon(self, products_all_available):
        """Test emoji harga ada"""
        result = WhatsAppFormatter.format_catalog(products_all_available)

        assert chr(0x1F4B0) in result  # emoji money bag


# =============================================================================
# TEST format_product_detail()
# =============================================================================

class TestFormatProductDetail:
    """Tests for format_product_detail method"""

    def test_product_detail_available_shows_ready_to_order(self, product_available):
        """Test produk available menampilkan siap order"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        assert "Siap order sekarang" in result
        assert "Cara Order" in result
        assert "QRIS" in result

    def test_product_detail_out_of_stock_shows_unavailable(self, product_out_of_stock):
        """Test produk habis menampilkan pesan stok habis"""
        result = WhatsAppFormatter.format_product_detail(product_out_of_stock)

        assert "Maaf, stok habis" in result
        assert "Cek produk lain" in result

    def test_product_detail_contains_name_and_variant(self, product_available):
        """Test nama dan varian produk ditampilkan"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        assert product_available.name in result
        assert product_available.variant in result

    def test_product_detail_shows_price_with_markup(self, product_available):
        """Test harga dengan markup ditampilkan"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        # Price with markup: 35000 + 5000 = 40000
        assert "Rp 40.000" in result

    def test_product_detail_shows_original_price(self, product_available):
        """Test harga modal (original price) ditampilkan"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        # Original price without markup: 35000
        assert "Rp 35.000" in result
        assert "Harga modal" in result

    def test_product_detail_shows_stock_count(self, product_available):
        """Test jumlah stok ditampilkan"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        assert "10 tersedia" in result

    def test_product_detail_available_has_checkmark_emoji(self, product_available):
        """Test produk available punya emoji checkmark"""
        result = WhatsAppFormatter.format_product_detail(product_available)

        assert chr(0x2705) in result  # checkmark emoji

    def test_product_detail_out_of_stock_has_cross_emoji(self, product_out_of_stock):
        """Test produk habis punya emoji cross"""
        result = WhatsAppFormatter.format_product_detail(product_out_of_stock)

        assert chr(0x274C) in result  # cross emoji


# =============================================================================
# TEST format_order_confirmation()
# =============================================================================

class TestFormatOrderConfirmation:
    """Tests for format_order_confirmation method"""

    def test_order_confirmation_contains_order_id(self):
        """Test order ID ditampilkan dengan benar"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "TAM-ABC12345" in result

    def test_order_confirmation_contains_product_details(self):
        """Test detail produk ditampilkan"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "Netflix" in result
        assert "1 Bulan UHD" in result
        assert "2x" in result

    def test_order_confirmation_shows_unit_price_correctly(self):
        """Test harga satuan ditampilkan dengan format Rupiah"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "Rp 40.000" in result

    def test_order_confirmation_shows_total_correctly(self):
        """Test total pembayaran ditampilkan dengan format Rupiah"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "Rp 80.000" in result
        assert "TOTAL BAYAR" in result

    def test_order_confirmation_contains_payment_instructions(self):
        """Test instruksi pembayaran ditampilkan"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "CARA PEMBAYARAN" in result
        assert "Scan QRIS" in result
        assert "Transfer sesuai total" in result
        assert "Kirim bukti bayar" in result

    def test_order_confirmation_contains_qris_section(self):
        """Test section QRIS ada"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "QRIS TAM STORE" in result

    def test_order_confirmation_contains_time_limit(self):
        """Test batas waktu konfirmasi ditampilkan"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "1 jam" in result

    def test_order_confirmation_header_shows_success(self):
        """Test header menunjukkan order berhasil"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            unit_price=40000,
            total=80000
        )

        assert "ORDER BERHASIL DIBUAT" in result

    def test_order_confirmation_with_large_amount(self):
        """Test format Rupiah untuk jumlah besar"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-XYZ99999",
            product_name="Paket Bundle",
            variant="1 Tahun Full",
            quantity=5,
            unit_price=500000,
            total=2500000
        )

        assert "Rp 500.000" in result
        assert "Rp 2.500.000" in result


# =============================================================================
# TEST format_payment_confirmed()
# =============================================================================

class TestFormatPaymentConfirmed:
    """Tests for format_payment_confirmed method"""

    def test_payment_confirmed_header_shows_success(self):
        """Test header menunjukkan pembayaran berhasil"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "PEMBAYARAN BERHASIL DIKONFIRMASI" in result

    def test_payment_confirmed_contains_order_id(self):
        """Test order ID ditampilkan"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "TAM-ABC12345" in result

    def test_payment_confirmed_contains_product_details(self):
        """Test detail produk ditampilkan"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "Netflix" in result
        assert "1 Bulan UHD" in result
        assert "2x" in result

    def test_payment_confirmed_shows_total_in_rupiah(self):
        """Test total ditampilkan dalam format Rupiah"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "Rp 80.000" in result

    def test_payment_confirmed_contains_thank_you_message(self):
        """Test pesan terima kasih ada"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "Terima kasih" in result

    def test_payment_confirmed_contains_processing_info(self):
        """Test info proses pesanan ada"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "sedang diproses" in result
        assert "konfirmasi pengiriman" in result


# =============================================================================
# TEST format_new_order_notification()
# =============================================================================

class TestFormatNewOrderNotification:
    """Tests for format_new_order_notification method"""

    def test_new_order_notification_header(self):
        """Test header notifikasi order baru"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "ORDER BARU MASUK" in result

    def test_new_order_notification_contains_customer_phone(self):
        """Test nomor customer ditampilkan"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "+628123456789" in result
        assert "Customer" in result

    def test_new_order_notification_contains_order_details(self):
        """Test detail order ditampilkan"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "TAM-ABC12345" in result
        assert "Netflix" in result
        assert "1 Bulan UHD" in result
        assert "2x" in result

    def test_new_order_notification_shows_total_in_rupiah(self):
        """Test total ditampilkan dalam format Rupiah"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "Rp 80.000" in result

    def test_new_order_notification_contains_done_command(self):
        """Test command /done dengan order_id ada"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert "/done TAM-ABC12345" in result

    def test_new_order_notification_has_bell_emoji(self):
        """Test emoji bell untuk notifikasi"""
        result = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-ABC12345",
            customer_phone="+628123456789",
            product_name="Netflix",
            variant="1 Bulan UHD",
            quantity=2,
            total=80000
        )

        assert chr(0x1F514) in result  # bell emoji


# =============================================================================
# TEST format_order_status()
# =============================================================================

class TestFormatOrderStatus:
    """Tests for format_order_status method"""

    def test_order_status_pending_shows_correct_emoji(self):
        """Test status pending menampilkan emoji hourglass"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="pending",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert chr(0x23F3) in result  # hourglass emoji
        assert "Menunggu Pembayaran" in result

    def test_order_status_paid_shows_correct_emoji(self):
        """Test status paid menampilkan emoji checkmark"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert chr(0x2705) in result  # checkmark emoji
        assert "Pembayaran Dikonfirmasi" in result

    def test_order_status_delivered_shows_correct_emoji(self):
        """Test status delivered menampilkan emoji package"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="delivered",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert chr(0x1F4E6) in result  # package emoji
        assert "Sudah Dikirim" in result

    def test_order_status_cancelled_shows_correct_emoji(self):
        """Test status cancelled menampilkan emoji cross"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="cancelled",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert chr(0x274C) in result  # cross emoji
        assert "Dibatalkan" in result

    def test_order_status_unknown_shows_question_emoji(self):
        """Test status tidak dikenal menampilkan emoji question"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="unknown_status",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert chr(0x2753) in result  # question emoji

    def test_order_status_contains_order_id(self):
        """Test order ID ditampilkan"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert "TAM-ABC12345" in result

    def test_order_status_contains_product_details(self):
        """Test detail produk ditampilkan"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert "Netflix" in result
        assert "1 Bulan UHD" in result

    def test_order_status_shows_total_in_rupiah(self):
        """Test total ditampilkan dalam format Rupiah"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert "Rp 80.000" in result

    def test_order_status_contains_created_at(self):
        """Test tanggal order ditampilkan"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-ABC12345",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan UHD",
            total=80000,
            created_at="2026-03-21 10:30:00"
        )

        assert "2026-03-21 10:30:00" in result
        assert "Tanggal Order" in result


# =============================================================================
# TEST format_order_list()
# =============================================================================

class TestFormatOrderList:
    """Tests for format_order_list method"""

    def test_order_list_empty_shows_no_orders_message(self):
        """Test list kosong menampilkan pesan belum ada order"""
        result = WhatsAppFormatter.format_order_list([])

        assert "Belum ada order" in result
        assert "belum pernah order" in result
        assert "katalog" in result.lower()

    def test_order_list_with_orders_shows_header(self, mock_orders):
        """Test list dengan order menampilkan header"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        assert "DAFTAR ORDER KAMU" in result

    def test_order_list_shows_order_ids(self, mock_orders):
        """Test semua order ID ditampilkan"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        assert "TAM-ABC12345" in result
        assert "TAM-ABC12346" in result
        assert "TAM-ABC12347" in result

    def test_order_list_shows_status_emojis(self, mock_orders):
        """Test emoji status ditampilkan untuk setiap order"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        # paid, pending, delivered should have different emojis
        assert chr(0x2705) in result  # paid - checkmark
        assert chr(0x23F3) in result  # pending - hourglass
        assert chr(0x1F4E6) in result  # delivered - package

    def test_order_list_shows_product_names(self, mock_orders):
        """Test nama produk ditampilkan"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        assert "Netflix" in result
        assert "Spotify" in result

    def test_order_list_shows_totals_in_rupiah(self, mock_orders):
        """Test total ditampilkan dalam format Rupiah"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        assert "Rp 80.000" in result
        assert "Rp 20.000" in result
        assert "Rp 30.000" in result

    def test_order_list_contains_status_command_hint(self, mock_orders):
        """Test hint command /status ada"""
        result = WhatsAppFormatter.format_order_list(mock_orders)

        assert "/status" in result

    def test_order_list_limits_to_10_orders(self):
        """Test list dibatasi 10 order"""
        # Create 15 orders
        many_orders = [
            {
                "order_id": f"TAM-TEST{i:04d}",
                "product_name": "Test Product",
                "variant": "Standard",
                "total": 10000 * i,
                "status": "pending",
                "created_at": "2026-03-21 10:00:00"
            }
            for i in range(1, 16)
        ]

        result = WhatsAppFormatter.format_order_list(many_orders)

        # Only first 10 should be shown
        assert "TAM-TEST0001" in result
        assert "TAM-TEST0010" in result
        assert "TAM-TEST0011" not in result

        # Should show count of remaining
        assert "5 order lainnya" in result

    def test_order_list_with_missing_fields_handles_gracefully(self):
        """Test order dengan field yang hilang ditangani dengan baik"""
        incomplete_orders = [
            {
                "order_id": "TAM-INCOMPLETE",
                # missing product_name, variant, total, status
            }
        ]

        result = WhatsAppFormatter.format_order_list(incomplete_orders)

        assert "TAM-INCOMPLETE" in result
        # Should not crash, should use default values


# =============================================================================
# TEST format_pending_orders()
# =============================================================================

class TestFormatPendingOrders:
    """Tests for format_pending_orders method"""

    def test_pending_orders_empty_shows_no_pending_message(self):
        """Test list kosong menampilkan pesan tidak ada pending"""
        result = WhatsAppFormatter.format_pending_orders([])

        assert "Tidak ada order pending" in result
        assert "Semua order sudah diproses" in result

    def test_pending_orders_with_orders_shows_header(self, mock_pending_orders):
        """Test list dengan order menampilkan header"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "ORDER PENDING" in result

    def test_pending_orders_shows_count(self, mock_pending_orders):
        """Test jumlah order pending ditampilkan"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "Total: 2 order" in result

    def test_pending_orders_shows_customer_phones(self, mock_pending_orders):
        """Test nomor customer ditampilkan"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "+628123456789" in result
        assert "+628987654321" in result

    def test_pending_orders_shows_order_ids(self, mock_pending_orders):
        """Test order ID ditampilkan"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "TAM-ABC12346" in result
        assert "TAM-ABC12348" in result

    def test_pending_orders_shows_product_details(self, mock_pending_orders):
        """Test detail produk ditampilkan"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "Spotify" in result
        assert "YouTube Premium" in result
        assert "1 Bulan Premium" in result

    def test_pending_orders_shows_totals_in_rupiah(self, mock_pending_orders):
        """Test total ditampilkan dalam format Rupiah"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "Rp 20.000" in result
        assert "Rp 25.000" in result

    def test_pending_orders_shows_created_at(self, mock_pending_orders):
        """Test tanggal order ditampilkan"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "2026-03-21 11:00:00" in result
        assert "2026-03-21 12:00:00" in result

    def test_pending_orders_contains_done_command_hint(self, mock_pending_orders):
        """Test hint command /done ada"""
        result = WhatsAppFormatter.format_pending_orders(mock_pending_orders)

        assert "/done [order_id]" in result


# =============================================================================
# TEST format_help()
# =============================================================================

class TestFormatHelp:
    """Tests for format_help method"""

    def test_help_customer_shows_customer_commands(self):
        """Test help customer menampilkan command pelanggan"""
        result = WhatsAppFormatter.format_help(is_owner=False)

        assert "Command Pelanggan" in result
        assert "katalog" in result
        assert "/status" in result
        assert "/orders" in result
        assert "/help" in result

    def test_help_customer_does_not_show_admin_commands(self):
        """Test help customer TIDAK menampilkan command admin"""
        result = WhatsAppFormatter.format_help(is_owner=False)

        assert "Command Admin" not in result
        assert "/pending" not in result
        assert "/done" not in result
        assert "/cancel" not in result
        assert "/stats" not in result

    def test_help_owner_shows_customer_commands(self):
        """Test help owner menampilkan command pelanggan"""
        result = WhatsAppFormatter.format_help(is_owner=True)

        assert "Command Pelanggan" in result
        assert "katalog" in result
        assert "/status" in result
        assert "/orders" in result

    def test_help_owner_shows_admin_commands(self):
        """Test help owner menampilkan command admin"""
        result = WhatsAppFormatter.format_help(is_owner=True)

        assert "Command Admin" in result
        assert "/pending" in result
        assert "/done" in result
        assert "/cancel" in result
        assert "/stats" in result

    def test_help_contains_header(self):
        """Test header bantuan ada"""
        result = WhatsAppFormatter.format_help()

        assert "BANTUAN TAM STORE" in result

    def test_help_contains_contact_info(self):
        """Test info kontak ada"""
        result = WhatsAppFormatter.format_help()

        assert "Butuh bantuan" in result
        assert "chat" in result.lower()

    def test_help_default_is_customer_mode(self):
        """Test default adalah customer mode"""
        result = WhatsAppFormatter.format_help()  # No argument

        assert "Command Pelanggan" in result
        assert "Command Admin" not in result


# =============================================================================
# TEST format_loading()
# =============================================================================

class TestFormatLoading:
    """Tests for format_loading method"""

    def test_loading_contains_wait_message(self):
        """Test pesan tunggu ada"""
        result = WhatsAppFormatter.format_loading()

        assert "Tunggu sebentar" in result

    def test_loading_contains_fetching_info(self):
        """Test info pengambilan data ada"""
        result = WhatsAppFormatter.format_loading()

        assert "data stok" in result.lower()
        assert "database" in result.lower()

    def test_loading_has_hourglass_emoji(self):
        """Test emoji hourglass ada"""
        result = WhatsAppFormatter.format_loading()

        assert chr(0x23F3) in result  # hourglass emoji


# =============================================================================
# TEST format_error()
# =============================================================================

class TestFormatError:
    """Tests for format_error method"""

    def test_error_contains_error_message(self):
        """Test pesan error ditampilkan"""
        result = WhatsAppFormatter.format_error("Koneksi terputus")

        assert "Koneksi terputus" in result

    def test_error_contains_header(self):
        """Test header error ada"""
        result = WhatsAppFormatter.format_error("Test error")

        assert "Oops, ada masalah" in result

    def test_error_contains_retry_suggestion(self):
        """Test saran coba lagi ada"""
        result = WhatsAppFormatter.format_error("Test error")

        assert "Coba lagi" in result

    def test_error_has_cross_emoji(self):
        """Test emoji cross ada"""
        result = WhatsAppFormatter.format_error("Test error")

        assert chr(0x274C) in result  # cross emoji


# =============================================================================
# EDGE CASES AND BOUNDARY TESTS
# =============================================================================

class TestEdgeCases:
    """Edge case and boundary tests"""

    def test_format_price_zero(self):
        """Test format harga 0"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-FREE0001",
            product_name="Free Item",
            variant="Promo",
            quantity=1,
            unit_price=0,
            total=0
        )

        assert "Rp 0" in result

    def test_format_price_large_number(self):
        """Test format harga sangat besar"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-LARGE001",
            product_name="Premium Bundle",
            variant="1 Tahun",
            quantity=1,
            unit_price=99999999,
            total=99999999
        )

        assert "Rp 99.999.999" in result

    def test_format_quantity_large(self):
        """Test quantity besar"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-BULK0001",
            product_name="Bulk Item",
            variant="Standard",
            quantity=999,
            unit_price=1000,
            total=999000
        )

        assert "999x" in result

    def test_product_name_with_special_characters(self):
        """Test nama produk dengan karakter spesial"""
        product = Product.from_raw("Netflix (Premium)", "1 Bulan - UHD", 35000, 10)
        result = WhatsAppFormatter.format_product_detail(product)

        assert "Netflix (Premium)" in result
        assert "1 Bulan - UHD" in result

    def test_empty_error_message(self):
        """Test error message kosong"""
        result = WhatsAppFormatter.format_error("")

        assert "Oops" in result
        assert "Coba lagi" in result

    def test_order_list_with_zero_total(self):
        """Test order list dengan total 0"""
        orders = [
            {
                "order_id": "TAM-FREE0001",
                "product_name": "Free Item",
                "variant": "Promo",
                "total": 0,
                "status": "paid",
                "created_at": "2026-03-21 10:00:00"
            }
        ]

        result = WhatsAppFormatter.format_order_list(orders)

        assert "Rp 0" in result


# =============================================================================
# INTEGRATION TEST - Full Flow
# =============================================================================

class TestIntegrationFlow:
    """Integration tests for complete order flow"""

    def test_complete_order_flow_messages(self, product_available):
        """Test semua message dalam flow order lengkap"""
        # 1. Customer melihat katalog
        catalog = WhatsAppFormatter.format_catalog([product_available])
        assert "KATALOG PRODUK" in catalog
        assert product_available.name in catalog

        # 2. Customer melihat detail produk
        detail = WhatsAppFormatter.format_product_detail(product_available)
        assert product_available.name in detail
        assert product_available.variant in detail

        # 3. Customer membuat order
        order_confirm = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-FLOW0001",
            product_name=product_available.name,
            variant=product_available.variant,
            quantity=1,
            unit_price=product_available.price,
            total=product_available.price
        )
        assert "ORDER BERHASIL DIBUAT" in order_confirm
        assert "TAM-FLOW0001" in order_confirm

        # 4. Owner menerima notifikasi
        notification = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-FLOW0001",
            customer_phone="+628123456789",
            product_name=product_available.name,
            variant=product_available.variant,
            quantity=1,
            total=product_available.price
        )
        assert "ORDER BARU MASUK" in notification

        # 5. Customer cek status (pending)
        status_pending = WhatsAppFormatter.format_order_status(
            order_id="TAM-FLOW0001",
            status="pending",
            product_name=product_available.name,
            variant=product_available.variant,
            total=product_available.price,
            created_at="2026-03-21 10:00:00"
        )
        assert "Menunggu Pembayaran" in status_pending

        # 6. Pembayaran dikonfirmasi
        payment_confirm = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-FLOW0001",
            product_name=product_available.name,
            variant=product_available.variant,
            quantity=1,
            total=product_available.price
        )
        assert "PEMBAYARAN BERHASIL DIKONFIRMASI" in payment_confirm

        # 7. Customer cek status (paid)
        status_paid = WhatsAppFormatter.format_order_status(
            order_id="TAM-FLOW0001",
            status="paid",
            product_name=product_available.name,
            variant=product_available.variant,
            total=product_available.price,
            created_at="2026-03-21 10:00:00"
        )
        assert "Pembayaran Dikonfirmasi" in status_paid
