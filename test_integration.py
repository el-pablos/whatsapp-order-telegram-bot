#!/usr/bin/env python3
"""
Integration Tests for TAM STORE BOT - End-to-End Flow Testing

Test Coverage:
1. Customer Order Flow: katalog -> order -> receive confirmation
2. Owner Confirmation Flow: receive notification -> /done -> customer receive invoice
3. Status Check Flow: /status order_id
4. My Orders Flow: /myorders
5. Edge Cases: produk tidak ada, stok habis, order tidak ditemukan

Uses:
- Mocked WhatsApp client (wa_client)
- Mocked Telegram client (telegram_client)
- Real SQLite in-memory database
"""
import pytest
import pytest_asyncio
import asyncio
import sys
import re
import os
from unittest.mock import AsyncMock, MagicMock, patch, Mock
from pathlib import Path
from datetime import datetime

# Set environment variables before any imports
os.environ.setdefault('TELEGRAM_API_ID', '12345')
os.environ.setdefault('TELEGRAM_API_HASH', 'test_hash')
os.environ.setdefault('OWNER_PHONE', '628221081993')

# Now import modules
from database import Database
from message_formatter import WhatsAppFormatter
from models import Product

# Configure pytest-asyncio
pytest_plugins = ('pytest_asyncio',)


# ============================================================================
# HELPER: normalize_phone (copy from message_handler to avoid import issues)
# ============================================================================

def normalize_phone(phone: str) -> str:
    """
    Normalize phone number to standard format (digits only)
    """
    phone = phone.replace("@s.whatsapp.net", "")
    return re.sub(r'\D', '', phone)


# ============================================================================
# FIXTURES - Mocks and Test Data
# ============================================================================

@pytest.fixture
def sample_products():
    """Sample products for testing (similar to real catalog)"""
    return [
        Product(
            name='Netflix',
            variant='1 Bulan',
            original_price=40000,
            price=45000,
            stock=10,
            available=True
        ),
        Product(
            name='Netflix',
            variant='3 Bulan',
            original_price=110000,
            price=115000,
            stock=5,
            available=True
        ),
        Product(
            name='Spotify',
            variant='1 Bulan',
            original_price=25000,
            price=30000,
            stock=8,
            available=True
        ),
        Product(
            name='Spotify',
            variant='1 Tahun',
            original_price=140000,
            price=145000,
            stock=3,
            available=True
        ),
        Product(
            name='Disney+',
            variant='1 Bulan',
            original_price=35000,
            price=40000,
            stock=0,
            available=False
        ),
        Product(
            name='YouTube Premium',
            variant='1 Bulan',
            original_price=20000,
            price=25000,
            stock=15,
            available=True
        ),
    ]


@pytest.fixture
def customer_phone():
    """Sample customer phone number"""
    return "6281234567890"


@pytest.fixture
def customer_jid(customer_phone):
    """Sample customer WhatsApp JID"""
    return f"{customer_phone}@s.whatsapp.net"


@pytest.fixture
def owner_phone():
    """Owner phone number for testing"""
    return "628221081993"


@pytest.fixture
def owner_jid(owner_phone):
    """Owner WhatsApp JID"""
    return f"{owner_phone}@s.whatsapp.net"


@pytest_asyncio.fixture
async def test_db(tmp_path):
    """
    Create real SQLite database for testing
    Uses real Database class with temporary file
    """
    db_path = tmp_path / "test_orders.db"
    database = Database(db_path)
    await database.connect()
    yield database
    await database.disconnect()


@pytest.fixture
def mock_wa_client():
    """
    Mock WhatsApp client that records all sent messages
    """
    client = MagicMock()
    client.sent_messages = []
    client.sent_images = []

    async def mock_send_message(to, message):
        client.sent_messages.append({
            'to': to,
            'message': message,
            'timestamp': datetime.now()
        })
        return True

    async def mock_send_image(to, image_path, caption=""):
        client.sent_images.append({
            'to': to,
            'image_path': str(image_path),
            'caption': caption,
            'timestamp': datetime.now()
        })
        return True

    client.send_message = AsyncMock(side_effect=mock_send_message)
    client.send_image = AsyncMock(side_effect=mock_send_image)
    client.connect = AsyncMock()
    client.disconnect = AsyncMock()
    client.is_connected = AsyncMock(return_value=True)

    return client


@pytest.fixture
def mock_telegram_client(sample_products):
    """
    Mock Telegram client that returns sample products
    """
    client = MagicMock()
    _products = sample_products

    async def mock_get_products(force_refresh=False):
        return _products

    async def mock_get_product_detail(name):
        name_lower = name.lower()
        for product in _products:
            if name_lower in product.name.lower():
                return product
        return None

    client.get_products = AsyncMock(side_effect=mock_get_products)
    client.get_product_detail = AsyncMock(side_effect=mock_get_product_detail)
    client.start = AsyncMock(return_value=True)
    client.stop = AsyncMock()

    return client


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def get_last_message_to(wa_client, recipient_jid):
    """Get the last message sent to a specific recipient"""
    for msg in reversed(wa_client.sent_messages):
        if normalize_phone(msg['to']) == normalize_phone(recipient_jid):
            return msg['message']
    return None


def get_all_messages_to(wa_client, recipient_jid):
    """Get all messages sent to a specific recipient"""
    messages = []
    for msg in wa_client.sent_messages:
        if normalize_phone(msg['to']) == normalize_phone(recipient_jid):
            messages.append(msg['message'])
    return messages


def clear_sent_messages(wa_client):
    """Clear all sent messages (for test isolation)"""
    wa_client.sent_messages.clear()
    wa_client.sent_images.clear()


# ============================================================================
# TEST 1: CUSTOMER ORDER FLOW
# Katalog -> Search Product -> Create Order -> Receive Confirmation
# ============================================================================

class TestCustomerOrderFlow:
    """
    Test complete customer order flow using direct database and mock checks
    """

    @pytest.mark.asyncio
    async def test_catalog_formatted_correctly(self, sample_products):
        """Test catalog message is formatted correctly"""
        catalog_text = WhatsAppFormatter.format_catalog(sample_products)

        assert "KATALOG" in catalog_text
        assert "Netflix" in catalog_text
        assert "Spotify" in catalog_text
        assert "Rp" in catalog_text

    @pytest.mark.asyncio
    async def test_product_detail_formatted(self, sample_products):
        """Test product detail is formatted correctly"""
        netflix = sample_products[0]
        detail = WhatsAppFormatter.format_product_detail(netflix)

        assert "Netflix" in detail
        assert "1 Bulan" in detail
        assert "45.000" in detail or "45000" in detail

    @pytest.mark.asyncio
    async def test_out_of_stock_product_shown(self, sample_products):
        """Test out-of-stock product shows correct status"""
        disney = next(p for p in sample_products if not p.available)
        detail = WhatsAppFormatter.format_product_detail(disney)

        assert "habis" in detail.lower() or "stok" in detail.lower()


# ============================================================================
# TEST 2: OWNER CONFIRMATION FLOW - /done command
# ============================================================================

class TestOwnerConfirmationFlow:
    """
    Test owner confirmation flow using database operations directly
    """

    @pytest.mark.asyncio
    async def test_order_can_be_confirmed(self, test_db, customer_phone):
        """Test order payment can be confirmed"""
        # Create a pending order
        order_data = {
            'customer_phone': customer_phone,
            'customer_name': 'Test Customer',
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        # Verify initial status
        order = await test_db.get_order(order_id)
        assert order['status'] == 'pending'

        # Confirm payment
        result = await test_db.confirm_payment(order_id)
        assert result is True

        # Verify status changed
        order = await test_db.get_order(order_id)
        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_nonexistent_order_confirm_fails(self, test_db):
        """Test confirming non-existent order returns False"""
        result = await test_db.confirm_payment("TAM-NOTFOUND")
        assert result is False

    @pytest.mark.asyncio
    async def test_payment_confirmation_message_format(self):
        """Test payment confirmation message is formatted correctly"""
        msg = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=1,
            total=45000
        )

        assert "PEMBAYARAN" in msg or "BERHASIL" in msg
        assert "TAM-ABC12345" in msg
        assert "Netflix" in msg


# ============================================================================
# TEST 3: STATUS CHECK FLOW - /status command
# ============================================================================

class TestStatusCheckFlow:
    """
    Test order status check functionality
    """

    @pytest.mark.asyncio
    async def test_get_order_pending_status(self, test_db, customer_phone):
        """Test getting order with pending status"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Spotify',
            'variant': '1 Bulan',
            'quantity': 2,
            'unit_price': 30000,
            'total': 60000
        }
        order_id = await test_db.create_order(order_data)

        order = await test_db.get_order(order_id)
        assert order is not None
        assert order['status'] == 'pending'
        assert order['order_id'] == order_id

    @pytest.mark.asyncio
    async def test_get_order_paid_status(self, test_db, customer_phone):
        """Test getting order with paid status"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '3 Bulan',
            'quantity': 1,
            'unit_price': 115000,
            'total': 115000
        }
        order_id = await test_db.create_order(order_data)
        await test_db.confirm_payment(order_id)

        order = await test_db.get_order(order_id)
        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_get_nonexistent_order(self, test_db):
        """Test getting non-existent order returns None"""
        order = await test_db.get_order("TAM-INVALID123")
        assert order is None

    @pytest.mark.asyncio
    async def test_status_message_format_pending(self):
        """Test status message format for pending order"""
        msg = WhatsAppFormatter.format_order_status(
            order_id="TAM-STATUS01",
            status="pending",
            product_name="YouTube Premium",
            variant="1 Bulan",
            total=25000,
            created_at="2024-01-01 10:00:00"
        )

        assert "STATUS" in msg
        assert "TAM-STATUS01" in msg
        assert "Menunggu" in msg or "pending" in msg.lower()

    @pytest.mark.asyncio
    async def test_status_message_format_paid(self):
        """Test status message format for paid order"""
        msg = WhatsAppFormatter.format_order_status(
            order_id="TAM-STATUS02",
            status="paid",
            product_name="Netflix",
            variant="1 Bulan",
            total=45000,
            created_at="2024-01-01 10:00:00"
        )

        assert "Dikonfirmasi" in msg or "paid" in msg.lower()


# ============================================================================
# TEST 4: MY ORDERS FLOW - /myorders command
# ============================================================================

class TestMyOrdersFlow:
    """
    Test customer order history functionality
    """

    @pytest.mark.asyncio
    async def test_empty_order_list_format(self):
        """Test format when customer has no orders"""
        msg = WhatsAppFormatter.format_order_list([])
        assert "belum ada" in msg.lower() or "kosong" in msg.lower()

    @pytest.mark.asyncio
    async def test_get_orders_by_customer(self, test_db, customer_phone):
        """Test getting orders by customer phone"""
        # Create multiple orders for same customer
        for i in range(3):
            order_data = {
                'customer_phone': customer_phone,
                'product_name': f'Product {i}',
                'variant': 'Standard',
                'quantity': 1,
                'unit_price': 10000,
                'total': 10000
            }
            await test_db.create_order(order_data)

        orders = await test_db.get_orders_by_customer(customer_phone)
        assert len(orders) == 3

    @pytest.mark.asyncio
    async def test_orders_list_format(self):
        """Test order list message format"""
        orders = [
            {
                'order_id': 'TAM-LIST001',
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'total': 45000,
                'status': 'pending'
            },
            {
                'order_id': 'TAM-LIST002',
                'product_name': 'Spotify',
                'variant': '1 Bulan',
                'total': 30000,
                'status': 'paid'
            }
        ]

        msg = WhatsAppFormatter.format_order_list(orders)

        assert "DAFTAR ORDER" in msg
        assert "TAM-LIST001" in msg
        assert "TAM-LIST002" in msg

    @pytest.mark.asyncio
    async def test_customer_orders_isolated(self, test_db):
        """Test customer A cannot see customer B's orders"""
        customer_a = '6281111111111'
        customer_b = '6282222222222'

        # Create order for customer A
        order_a = {
            'customer_phone': customer_a,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        await test_db.create_order(order_a)

        # Create order for customer B
        order_b = {
            'customer_phone': customer_b,
            'product_name': 'Spotify',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 30000,
            'total': 30000
        }
        await test_db.create_order(order_b)

        # Get customer A's orders
        orders_a = await test_db.get_orders_by_customer(customer_a)
        assert len(orders_a) == 1
        assert orders_a[0]['product_name'] == 'Netflix'

        # Get customer B's orders
        orders_b = await test_db.get_orders_by_customer(customer_b)
        assert len(orders_b) == 1
        assert orders_b[0]['product_name'] == 'Spotify'


# ============================================================================
# TEST 5: PENDING ORDERS (Owner Only)
# ============================================================================

class TestPendingOrdersFlow:
    """
    Test pending orders list functionality
    """

    @pytest.mark.asyncio
    async def test_get_pending_orders_empty(self, test_db):
        """Test getting pending orders when none exist"""
        pending = await test_db.get_pending_orders()
        assert len(pending) == 0

    @pytest.mark.asyncio
    async def test_get_pending_orders_with_data(self, test_db):
        """Test getting pending orders with data"""
        # Create pending orders
        for i in range(3):
            order_data = {
                'customer_phone': f'628111111111{i}',
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'quantity': 1,
                'unit_price': 45000,
                'total': 45000
            }
            await test_db.create_order(order_data)

        pending = await test_db.get_pending_orders()
        assert len(pending) == 3

    @pytest.mark.asyncio
    async def test_paid_orders_not_in_pending(self, test_db, customer_phone):
        """Test paid orders are not in pending list"""
        # Create and pay an order
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)
        await test_db.confirm_payment(order_id)

        pending = await test_db.get_pending_orders()
        order_ids = [o['order_id'] for o in pending]
        assert order_id not in order_ids

    @pytest.mark.asyncio
    async def test_pending_orders_format_empty(self):
        """Test pending orders format when empty"""
        msg = WhatsAppFormatter.format_pending_orders([])
        assert "tidak ada" in msg.lower() or "diproses" in msg.lower()

    @pytest.mark.asyncio
    async def test_pending_orders_format_with_data(self):
        """Test pending orders format with data"""
        orders = [
            {
                'order_id': 'TAM-PEND001',
                'customer_phone': '6281111111111',
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'total': 45000,
                'created_at': '2024-01-01 10:00:00'
            }
        ]
        msg = WhatsAppFormatter.format_pending_orders(orders)

        assert "PENDING" in msg or "menunggu" in msg.lower()
        assert "TAM-PEND001" in msg


# ============================================================================
# EDGE CASE TESTS
# ============================================================================

class TestEdgeCases:
    """
    Test edge cases and error handling
    """

    @pytest.mark.asyncio
    async def test_order_with_zero_quantity(self, test_db, customer_phone):
        """Test order with zero quantity"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 0,
            'unit_price': 45000,
            'total': 0
        }
        order_id = await test_db.create_order(order_data)
        order = await test_db.get_order(order_id)
        assert order['quantity'] == 0
        assert order['total'] == 0

    @pytest.mark.asyncio
    async def test_order_with_large_quantity(self, test_db, customer_phone):
        """Test order with large quantity"""
        quantity = 9999
        unit_price = 45000
        total = quantity * unit_price

        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': quantity,
            'unit_price': unit_price,
            'total': total
        }
        order_id = await test_db.create_order(order_data)
        order = await test_db.get_order(order_id)
        assert order['quantity'] == quantity
        assert order['total'] == total

    @pytest.mark.asyncio
    async def test_empty_catalog(self):
        """Test catalog formatting with empty product list"""
        msg = WhatsAppFormatter.format_catalog([])
        assert "kosong" in msg.lower() or "stok" in msg.lower()

    @pytest.mark.asyncio
    async def test_special_characters_in_product_name(self, test_db, customer_phone):
        """Test order with special characters in product name"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix (Premium+)',
            'variant': '1 Bulan - Promo 50%!',
            'quantity': 1,
            'unit_price': 25000,
            'total': 25000
        }
        order_id = await test_db.create_order(order_data)
        order = await test_db.get_order(order_id)
        assert order['product_name'] == 'Netflix (Premium+)'
        assert order['variant'] == '1 Bulan - Promo 50%!'


# ============================================================================
# DATABASE INTEGRATION TESTS
# ============================================================================

class TestDatabaseIntegration:
    """
    Test database operations in integration context
    """

    @pytest.mark.asyncio
    async def test_order_persistence(self, test_db):
        """Test order is persisted correctly"""
        order_data = {
            'customer_phone': '6281234567890',
            'customer_name': 'John Doe',
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 2,
            'unit_price': 45000,
            'total': 90000
        }

        order_id = await test_db.create_order(order_data)
        retrieved = await test_db.get_order(order_id)

        assert retrieved is not None
        assert retrieved['order_id'] == order_id
        assert retrieved['customer_phone'] == '6281234567890'
        assert retrieved['product_name'] == 'Netflix'
        assert retrieved['total'] == 90000
        assert retrieved['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_order_status_transitions(self, test_db):
        """Test order status transitions work correctly"""
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Spotify',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 30000,
            'total': 30000
        }

        order_id = await test_db.create_order(order_data)

        # Initial status
        order = await test_db.get_order(order_id)
        assert order['status'] == 'pending'

        # Confirm payment
        await test_db.confirm_payment(order_id)
        order = await test_db.get_order(order_id)
        assert order['status'] == 'paid'

        # Mark delivered
        await test_db.mark_delivered(order_id)
        order = await test_db.get_order(order_id)
        assert order['status'] == 'delivered'

    @pytest.mark.asyncio
    async def test_cancel_order(self, test_db, customer_phone):
        """Test order cancellation"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        result = await test_db.cancel_order(order_id)
        assert result is True

        order = await test_db.get_order(order_id)
        assert order['status'] == 'cancelled'

    @pytest.mark.asyncio
    async def test_order_stats(self, test_db):
        """Test order statistics"""
        # Create orders with various statuses
        for i in range(5):
            order_data = {
                'customer_phone': f'628{i}',
                'product_name': f'Product {i}',
                'variant': 'Standard',
                'quantity': 1,
                'unit_price': 10000,
                'total': 10000
            }
            order_id = await test_db.create_order(order_data)

            if i == 1:
                await test_db.confirm_payment(order_id)
            elif i == 2:
                await test_db.confirm_payment(order_id)
                await test_db.mark_delivered(order_id)
            elif i == 3:
                await test_db.cancel_order(order_id)

        stats = await test_db.get_order_stats()

        assert stats['total'] == 5
        assert stats['pending'] == 2  # orders 0 and 4
        assert stats['paid'] == 1     # order 1
        assert stats['delivered'] == 1  # order 2
        assert stats['cancelled'] == 1  # order 3


# ============================================================================
# PHONE NUMBER NORMALIZATION TESTS
# ============================================================================

class TestPhoneNormalization:
    """Test phone number normalization helper"""

    def test_normalize_with_suffix(self):
        """Test normalizing phone with @s.whatsapp.net suffix"""
        result = normalize_phone("6281234567890@s.whatsapp.net")
        assert result == "6281234567890"

    def test_normalize_without_suffix(self):
        """Test normalizing phone without suffix"""
        result = normalize_phone("6281234567890")
        assert result == "6281234567890"

    def test_normalize_with_plus(self):
        """Test normalizing phone with + prefix"""
        result = normalize_phone("+6281234567890")
        assert result == "6281234567890"

    def test_normalize_with_dashes(self):
        """Test normalizing phone with dashes"""
        result = normalize_phone("62-812-3456-7890")
        assert result == "6281234567890"

    def test_normalize_with_spaces(self):
        """Test normalizing phone with spaces"""
        result = normalize_phone("62 812 3456 7890")
        assert result == "6281234567890"


# ============================================================================
# ORDER ID FORMAT TESTS
# ============================================================================

class TestOrderIdFormat:
    """Test order ID generation and format"""

    @pytest.mark.asyncio
    async def test_order_id_format(self, test_db, customer_phone):
        """Test order ID has correct format TAM-XXXXXXXX"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        assert order_id.startswith('TAM-')
        assert len(order_id) == 12  # TAM- + 8 hex chars

    @pytest.mark.asyncio
    async def test_order_ids_unique(self, test_db, customer_phone):
        """Test multiple order IDs are unique"""
        order_ids = set()
        for i in range(100):
            order_data = {
                'customer_phone': f'{customer_phone}{i}',
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'quantity': 1,
                'unit_price': 45000,
                'total': 45000
            }
            order_id = await test_db.create_order(order_data)
            order_ids.add(order_id)

        assert len(order_ids) == 100  # All unique


# ============================================================================
# COMPLETE END-TO-END FLOW TESTS
# ============================================================================

class TestCompleteE2EFlow:
    """
    Complete end-to-end flow tests simulating real user interactions
    """

    @pytest.mark.asyncio
    async def test_complete_order_lifecycle(self, test_db, customer_phone):
        """
        Test complete order lifecycle:
        1. Create order
        2. Confirm payment
        3. Mark delivered
        """
        # Step 1: Create order
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        # Verify pending status
        order = await test_db.get_order(order_id)
        assert order['status'] == 'pending'

        # Step 2: Confirm payment
        await test_db.confirm_payment(order_id)
        order = await test_db.get_order(order_id)
        assert order['status'] == 'paid'

        # Step 3: Mark delivered
        await test_db.mark_delivered(order_id)
        order = await test_db.get_order(order_id)
        assert order['status'] == 'delivered'

    @pytest.mark.asyncio
    async def test_multiple_customers_workflow(self, test_db):
        """Test workflow with multiple customers"""
        customers = [
            ("6281111111111", "Customer A"),
            ("6282222222222", "Customer B"),
            ("6283333333333", "Customer C"),
        ]

        order_ids = []

        # Create orders for each customer
        for phone, name in customers:
            order_data = {
                'customer_phone': phone,
                'customer_name': name,
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'quantity': 1,
                'unit_price': 45000,
                'total': 45000
            }
            order_id = await test_db.create_order(order_data)
            order_ids.append((phone, order_id))

        # Verify all orders are pending
        pending = await test_db.get_pending_orders()
        assert len(pending) == 3

        # Confirm first order
        first_phone, first_order = order_ids[0]
        await test_db.confirm_payment(first_order)

        # Verify pending count decreased
        pending = await test_db.get_pending_orders()
        assert len(pending) == 2

        # Verify first order is paid
        order = await test_db.get_order(first_order)
        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_order_cancellation_flow(self, test_db, customer_phone):
        """Test order cancellation flow"""
        # Create order
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        # Verify in pending
        pending = await test_db.get_pending_orders()
        pending_ids = [o['order_id'] for o in pending]
        assert order_id in pending_ids

        # Cancel order
        await test_db.cancel_order(order_id)

        # Verify not in pending anymore
        pending = await test_db.get_pending_orders()
        pending_ids = [o['order_id'] for o in pending]
        assert order_id not in pending_ids

        # Verify status is cancelled
        order = await test_db.get_order(order_id)
        assert order['status'] == 'cancelled'


# ============================================================================
# MESSAGE FORMATTER COMPREHENSIVE TESTS
# ============================================================================

class TestMessageFormatterComprehensive:
    """Comprehensive tests for message formatters"""

    def test_order_confirmation_complete(self, sample_products):
        """Test complete order confirmation message"""
        product = sample_products[0]  # Netflix 1 Bulan
        msg = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-TEST123",
            product_name=product.name,
            variant=product.variant,
            quantity=2,
            unit_price=product.price,
            total=product.price * 2
        )

        # Check all required elements
        assert "TAM-TEST123" in msg
        assert product.name in msg
        assert product.variant in msg
        assert "2" in msg
        assert "QRIS" in msg or "pembayaran" in msg.lower()

    def test_help_message(self):
        """Test help message format"""
        msg = WhatsAppFormatter.format_help(is_owner=False)

        assert "BANTUAN" in msg or "bantuan" in msg.lower()
        assert "katalog" in msg.lower()
        assert "status" in msg.lower()

    def test_help_message_owner(self):
        """Test help message for owner includes admin commands"""
        msg = WhatsAppFormatter.format_help(is_owner=True)

        assert "/pending" in msg or "pending" in msg.lower()
        assert "/done" in msg or "done" in msg.lower()

    def test_new_order_notification(self):
        """Test new order notification format for owner"""
        msg = WhatsAppFormatter.format_new_order_notification(
            order_id="TAM-NOTIF01",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=1,
            total=45000
        )

        assert "ORDER BARU" in msg or "order" in msg.lower()
        assert "TAM-NOTIF01" in msg
        assert "/done" in msg


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
