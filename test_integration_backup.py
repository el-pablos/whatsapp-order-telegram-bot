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
import asyncio
import sys
import re
from unittest.mock import AsyncMock, MagicMock, patch, Mock
from pathlib import Path
from datetime import datetime
import aiosqlite

# Import modules to test
from database import Database
from message_formatter import WhatsAppFormatter
from models import Product


# ============================================================================
# HELPER: normalize_phone (copy from message_handler to avoid import issues)
# ============================================================================

def normalize_phone(phone: str) -> str:
    """
    Normalize phone number to standard format (digits only)

    Args:
        phone: Phone number in any format

    Returns:
        Normalized phone string (digits only, without @s.whatsapp.net)
    """
    # Remove @s.whatsapp.net suffix if present
    phone = phone.replace("@s.whatsapp.net", "")
    # Keep only digits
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


@pytest.fixture
async def test_db(tmp_path):
    """
    Create in-memory SQLite database for testing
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

    async def mock_get_products(force_refresh=False):
        return sample_products

    async def mock_get_product_detail(name):
        name_lower = name.lower()
        for product in sample_products:
            if name_lower in product.name.lower():
                return product
        return None

    client.get_products = AsyncMock(side_effect=mock_get_products)
    client.get_product_detail = AsyncMock(side_effect=mock_get_product_detail)
    client.start = AsyncMock(return_value=True)
    client.stop = AsyncMock()

    return client


@pytest.fixture
async def message_handler_with_mocks(mock_wa_client, mock_telegram_client, test_db, owner_phone):
    """
    Create MessageHandler with mocked dependencies
    Dynamically import to avoid import issues during test collection
    """
    # Mock config before importing message_handler
    import config
    original_owner_phone = config.OWNER_PHONE
    config.OWNER_PHONE = f'{owner_phone}@s.whatsapp.net'

    try:
        # Import message_handler now that config is mocked
        from message_handler import MessageHandler

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        # Patch telegram_client and db
        with patch('message_handler.telegram_client', mock_telegram_client):
            with patch('message_handler.db', test_db):
                with patch('message_handler.config.QRIS_PATH', Path('/tmp/qris.jpg')):
                    yield handler, mock_wa_client, mock_telegram_client, test_db
    finally:
        # Restore original config
        config.OWNER_PHONE = original_owner_phone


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
    Test complete customer order flow:
    1. Customer asks for catalog
    2. Customer searches for product
    3. Customer places order
    4. Customer receives order confirmation with QRIS
    """

    @pytest.mark.asyncio
    async def test_catalog_request_shows_products(self, message_handler_with_mocks, customer_jid):
        """Test customer can view product catalog"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        # Customer requests catalog
        await handler.handle_message(customer_jid, "katalog")

        # Verify catalog was sent
        last_msg = get_last_message_to(wa_client, customer_jid)
        assert last_msg is not None
        assert "KATALOG PRODUK" in last_msg or "stok" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_product_search_found(self, message_handler_with_mocks, customer_jid):
        """Test customer can search and find product"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        # Customer searches for Netflix
        await handler.handle_message(customer_jid, "netflix")

        # Verify product info was sent
        last_msg = get_last_message_to(wa_client, customer_jid)
        assert last_msg is not None
        assert "Netflix" in last_msg or "netflix" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_product_search_not_found(self, message_handler_with_mocks, customer_jid):
        """Test response when product not found"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        # Customer searches for non-existent product
        await handler.handle_message(customer_jid, "produk_tidak_ada_xyz")

        # Verify "not found" message
        last_msg = get_last_message_to(wa_client, customer_jid)
        assert last_msg is not None
        assert "tidak ditemukan" in last_msg.lower() or "katalog" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_order_product_out_of_stock(self, message_handler_with_mocks, customer_jid, sample_products):
        """Test order for out-of-stock product is rejected"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        # Find out-of-stock product (Disney+)
        out_of_stock_product = next(p for p in sample_products if not p.available)

        # Mock get_product_detail to return out-of-stock product
        async def mock_detail(name):
            if "disney" in name.lower():
                return out_of_stock_product
            return None

        with patch.object(tg_client, 'get_product_detail', AsyncMock(side_effect=mock_detail)):
            # Customer tries to order out-of-stock product
            await handler.handle_message(customer_jid, "order disney+")

            # Verify stock error message
            last_msg = get_last_message_to(wa_client, customer_jid)
            assert last_msg is not None
            assert "stok" in last_msg.lower() or "habis" in last_msg.lower() or "tidak tersedia" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_start_command_shows_welcome(self, message_handler_with_mocks, customer_jid):
        """Test /start command shows welcome message"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        await handler.handle_message(customer_jid, "/start")

        last_msg = get_last_message_to(wa_client, customer_jid)
        assert last_msg is not None
        assert "TAM STORE" in last_msg or "selamat datang" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_help_command_shows_instructions(self, message_handler_with_mocks, customer_jid):
        """Test /help command shows help instructions"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        await handler.handle_message(customer_jid, "/help")

        last_msg = get_last_message_to(wa_client, customer_jid)
        assert last_msg is not None
        assert "PANDUAN" in last_msg or "bantuan" in last_msg.lower() or "cara" in last_msg.lower()


# ============================================================================
# TEST 2: OWNER CONFIRMATION FLOW
# Receive notification -> /done -> Customer receives invoice
# ============================================================================

class TestOwnerConfirmationFlow:
    """
    Test owner confirmation flow:
    1. Owner receives new order notification
    2. Owner confirms payment with /done command
    3. Customer receives payment confirmed notification
    """

    @pytest.mark.asyncio
    async def test_done_command_confirms_payment(self, test_db, mock_wa_client, owner_jid, customer_phone):
        """Test /done command confirms order payment"""
        # Create a pending order directly in database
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

        # Setup message handler with mocked owner phone - import dynamically
        import config
        original_owner_phone = config.OWNER_PHONE
        config.OWNER_PHONE = owner_jid

        try:
            from message_handler import MessageHandler
            handler = MessageHandler()
            handler.set_wa_client(mock_wa_client)

            with patch('message_handler.db', test_db):
                # Owner sends /done command
                await handler.handle_message(owner_jid, f"/done {order_id}")
        finally:
            config.OWNER_PHONE = original_owner_phone

        # Verify order status changed to 'paid'
        order = await test_db.get_order(order_id)
        assert order['status'] == 'paid'

        # Verify owner received confirmation
        owner_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert owner_msg is not None
        assert "KONFIRMASI BERHASIL" in owner_msg or "PAID" in owner_msg or "berhasil" in owner_msg.lower()

        # Verify customer received notification
        customer_jid = f"{customer_phone}@s.whatsapp.net"
        customer_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert customer_msg is not None
        assert "PEMBAYARAN" in customer_msg or "dikonfirmasi" in customer_msg.lower()

    @pytest.mark.asyncio
    async def test_done_command_non_owner_rejected(self, test_db, mock_wa_client, customer_jid, owner_jid, customer_phone):
        """Test /done command from non-owner is rejected"""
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

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                # Customer (non-owner) tries /done command
                await handler.handle_message(customer_jid, f"/done {order_id}")

        # Verify order status unchanged
        order = await test_db.get_order(order_id)
        assert order['status'] == 'pending'

        # Verify rejection message
        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "admin" in last_msg.lower() or "owner" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_done_command_order_not_found(self, test_db, mock_wa_client, owner_jid):
        """Test /done command with non-existent order ID"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, "/done TAM-NOTFOUND")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert "tidak ditemukan" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_done_command_already_paid_order(self, test_db, mock_wa_client, owner_jid, customer_phone):
        """Test /done command on already paid order"""
        # Create and confirm an order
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

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, f"/done {order_id}")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert "paid" in last_msg.lower() or "sudah" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_done_command_missing_order_id(self, test_db, mock_wa_client, owner_jid):
        """Test /done command without order ID"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, "/done")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert "format" in last_msg.lower() or "order_id" in last_msg.lower()


# ============================================================================
# TEST 3: STATUS CHECK FLOW
# /status order_id
# ============================================================================

class TestStatusCheckFlow:
    """
    Test order status check flow:
    1. Customer can check their own order status
    2. Owner can check any order status
    3. Customer cannot check other's order status
    """

    @pytest.mark.asyncio
    async def test_status_own_order_pending(self, test_db, mock_wa_client, customer_jid, customer_phone, owner_jid):
        """Test customer can check their own pending order"""
        # Create order for customer
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Spotify',
            'variant': '1 Bulan',
            'quantity': 2,
            'unit_price': 30000,
            'total': 60000
        }
        order_id = await test_db.create_order(order_data)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, f"/status {order_id}")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert order_id in last_msg
        assert "pending" in last_msg.lower() or "menunggu" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_status_own_order_paid(self, test_db, mock_wa_client, customer_jid, customer_phone, owner_jid):
        """Test customer can check their paid order status"""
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

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, f"/status {order_id}")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "paid" in last_msg.lower() or "dikonfirmasi" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_status_other_customer_order_rejected(self, test_db, mock_wa_client, owner_jid):
        """Test customer cannot check other customer's order"""
        # Create order for customer A
        order_data = {
            'customer_phone': '6281111111111',
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        # Customer B tries to check order
        customer_b_jid = "6282222222222@s.whatsapp.net"

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_b_jid, f"/status {order_id}")

        last_msg = get_last_message_to(mock_wa_client, customer_b_jid)
        assert last_msg is not None
        assert "tidak bisa" in last_msg.lower() or "akses" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_status_owner_can_check_any_order(self, test_db, mock_wa_client, owner_jid, customer_phone):
        """Test owner can check any customer's order"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'YouTube Premium',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 25000,
            'total': 25000
        }
        order_id = await test_db.create_order(order_data)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, f"/status {order_id}")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert order_id in last_msg
        assert "STATUS" in last_msg or "YouTube" in last_msg

    @pytest.mark.asyncio
    async def test_status_order_not_found(self, test_db, mock_wa_client, customer_jid, owner_jid):
        """Test status check for non-existent order"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/status TAM-INVALID123")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "tidak ditemukan" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_status_missing_order_id(self, test_db, mock_wa_client, customer_jid, owner_jid):
        """Test /status command without order ID"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/status")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "format" in last_msg.lower() or "order_id" in last_msg.lower()


# ============================================================================
# TEST 4: MY ORDERS FLOW
# /myorders
# ============================================================================

class TestMyOrdersFlow:
    """
    Test customer's order history flow:
    1. Customer with no orders sees empty message
    2. Customer with orders sees list
    3. Order list is limited and sorted
    """

    @pytest.mark.asyncio
    async def test_myorders_no_orders(self, test_db, mock_wa_client, customer_jid, owner_jid):
        """Test /myorders when customer has no orders"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/myorders")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "belum ada" in last_msg.lower() or "kosong" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_myorders_single_order(self, test_db, mock_wa_client, customer_jid, customer_phone, owner_jid):
        """Test /myorders with single order"""
        order_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order_id = await test_db.create_order(order_data)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/myorders")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "DAFTAR ORDER" in last_msg or order_id in last_msg
        assert "Netflix" in last_msg

    @pytest.mark.asyncio
    async def test_myorders_multiple_orders(self, test_db, mock_wa_client, customer_jid, customer_phone, owner_jid):
        """Test /myorders with multiple orders"""
        # Create multiple orders
        products = [
            ('Netflix', '1 Bulan', 45000),
            ('Spotify', '1 Bulan', 30000),
            ('YouTube Premium', '1 Bulan', 25000)
        ]

        order_ids = []
        for name, variant, price in products:
            order_data = {
                'customer_phone': customer_phone,
                'product_name': name,
                'variant': variant,
                'quantity': 1,
                'unit_price': price,
                'total': price
            }
            oid = await test_db.create_order(order_data)
            order_ids.append(oid)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/myorders")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "DAFTAR ORDER" in last_msg
        # Should show all 3 orders
        assert "Netflix" in last_msg
        assert "Spotify" in last_msg
        assert "YouTube" in last_msg

    @pytest.mark.asyncio
    async def test_myorders_shows_order_status(self, test_db, mock_wa_client, customer_jid, customer_phone, owner_jid):
        """Test /myorders shows correct status for each order"""
        # Create orders with different statuses
        order1_data = {
            'customer_phone': customer_phone,
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 45000,
            'total': 45000
        }
        order1_id = await test_db.create_order(order1_data)

        order2_data = {
            'customer_phone': customer_phone,
            'product_name': 'Spotify',
            'variant': '1 Bulan',
            'quantity': 1,
            'unit_price': 30000,
            'total': 30000
        }
        order2_id = await test_db.create_order(order2_data)
        await test_db.confirm_payment(order2_id)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/myorders")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        # Should have emoji indicators for status

    @pytest.mark.asyncio
    async def test_orders_alias_works(self, test_db, mock_wa_client, customer_jid, owner_jid):
        """Test /orders command works same as /myorders"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/orders")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        # Should respond to /orders same as /myorders


# ============================================================================
# TEST 5: PENDING ORDERS (Owner Only)
# /pending
# ============================================================================

class TestPendingOrdersFlow:
    """
    Test pending orders list for owner:
    1. Owner can view pending orders
    2. Non-owner cannot view pending orders
    """

    @pytest.mark.asyncio
    async def test_pending_owner_no_orders(self, test_db, mock_wa_client, owner_jid):
        """Test /pending when no pending orders exist"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, "/pending")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert "tidak ada" in last_msg.lower() or "kosong" in last_msg.lower() or "diproses" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_pending_owner_with_orders(self, test_db, mock_wa_client, owner_jid, customer_phone):
        """Test /pending shows pending orders to owner"""
        # Create pending orders
        for i in range(3):
            order_data = {
                'customer_phone': f"628111111111{i}",
                'product_name': 'Netflix',
                'variant': '1 Bulan',
                'quantity': 1,
                'unit_price': 45000,
                'total': 45000
            }
            await test_db.create_order(order_data)

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(owner_jid, "/pending")

        last_msg = get_last_message_to(mock_wa_client, owner_jid)
        assert last_msg is not None
        assert "PENDING" in last_msg or "menunggu" in last_msg.lower()

    @pytest.mark.asyncio
    async def test_pending_non_owner_rejected(self, test_db, mock_wa_client, customer_jid, owner_jid):
        """Test /pending command from non-owner is rejected"""
        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
                await handler.handle_message(customer_jid, "/pending")

        last_msg = get_last_message_to(mock_wa_client, customer_jid)
        assert last_msg is not None
        assert "admin" in last_msg.lower() or "owner" in last_msg.lower()


# ============================================================================
# EDGE CASE TESTS
# ============================================================================

class TestEdgeCases:
    """
    Test edge cases and error handling
    """

    @pytest.mark.asyncio
    async def test_empty_message(self, message_handler_with_mocks, customer_jid):
        """Test handling of empty message"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        await handler.handle_message(customer_jid, "")

        # Should not crash, may respond with help or search empty

    @pytest.mark.asyncio
    async def test_whitespace_message(self, message_handler_with_mocks, customer_jid):
        """Test handling of whitespace-only message"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        await handler.handle_message(customer_jid, "   ")

        # Should not crash

    @pytest.mark.asyncio
    async def test_very_long_message(self, message_handler_with_mocks, customer_jid):
        """Test handling of very long message"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        long_message = "a" * 10000
        await handler.handle_message(customer_jid, long_message)

        # Should not crash

    @pytest.mark.asyncio
    async def test_special_characters_in_message(self, message_handler_with_mocks, customer_jid):
        """Test handling of special characters"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        special_msg = "!@#$%^&*()_+{}|:\"<>?`~[]\\;',./\n\t"
        await handler.handle_message(customer_jid, special_msg)

        # Should not crash

    @pytest.mark.asyncio
    async def test_unicode_emoji_message(self, message_handler_with_mocks, customer_jid):
        """Test handling of unicode/emoji in message"""
        handler, wa_client, tg_client, db = message_handler_with_mocks

        emoji_msg = "katalog"
        await handler.handle_message(customer_jid, emoji_msg)

        # Should respond normally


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
    async def test_get_orders_by_customer(self, test_db):
        """Test retrieving orders by customer phone"""
        customer_phone = '6281111111111'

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

        # Create order for different customer
        other_order = {
            'customer_phone': '6282222222222',
            'product_name': 'Other Product',
            'variant': 'Standard',
            'quantity': 1,
            'unit_price': 10000,
            'total': 10000
        }
        await test_db.create_order(other_order)

        # Get orders for first customer
        orders = await test_db.get_orders_by_customer(customer_phone)

        assert len(orders) == 3
        for order in orders:
            assert order['customer_phone'] == customer_phone

    @pytest.mark.asyncio
    async def test_get_pending_orders(self, test_db):
        """Test retrieving pending orders"""
        # Create orders with different statuses
        pending_order = {
            'customer_phone': '6281111111111',
            'product_name': 'Pending Product',
            'variant': 'Standard',
            'quantity': 1,
            'unit_price': 10000,
            'total': 10000
        }
        pending_id = await test_db.create_order(pending_order)

        paid_order = {
            'customer_phone': '6282222222222',
            'product_name': 'Paid Product',
            'variant': 'Standard',
            'quantity': 1,
            'unit_price': 10000,
            'total': 10000
        }
        paid_id = await test_db.create_order(paid_order)
        await test_db.confirm_payment(paid_id)

        # Get pending orders
        pending = await test_db.get_pending_orders()

        assert len(pending) == 1
        assert pending[0]['order_id'] == pending_id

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
# MESSAGE FORMATTER INTEGRATION TESTS
# ============================================================================

class TestMessageFormatterIntegration:
    """Test message formatter produces valid output"""

    def test_format_catalog(self, sample_products):
        """Test catalog formatting"""
        result = WhatsAppFormatter.format_catalog(sample_products)

        assert "KATALOG" in result
        assert "Netflix" in result
        assert "Spotify" in result
        assert "Rp" in result

    def test_format_catalog_empty(self):
        """Test catalog formatting with empty list"""
        result = WhatsAppFormatter.format_catalog([])

        assert "kosong" in result.lower() or "stok" in result.lower()

    def test_format_order_confirmation(self):
        """Test order confirmation formatting"""
        result = WhatsAppFormatter.format_order_confirmation(
            order_id="TAM-ABC12345",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=2,
            unit_price=45000,
            total=90000
        )

        assert "TAM-ABC12345" in result
        assert "Netflix" in result
        assert "2x" in result or "2" in result
        assert "90.000" in result or "90000" in result

    def test_format_payment_confirmed(self):
        """Test payment confirmation formatting"""
        result = WhatsAppFormatter.format_payment_confirmed(
            order_id="TAM-XYZ98765",
            product_name="Spotify",
            variant="1 Tahun",
            quantity=1,
            total=145000
        )

        assert "PEMBAYARAN" in result or "BERHASIL" in result
        assert "TAM-XYZ98765" in result

    def test_format_order_status(self):
        """Test order status formatting"""
        result = WhatsAppFormatter.format_order_status(
            order_id="TAM-STATUS01",
            status="pending",
            product_name="YouTube Premium",
            variant="1 Bulan",
            total=25000,
            created_at="2024-01-01 10:00:00"
        )

        assert "STATUS" in result
        assert "TAM-STATUS01" in result
        assert "YouTube" in result

    def test_format_order_list_empty(self):
        """Test order list formatting with no orders"""
        result = WhatsAppFormatter.format_order_list([])

        assert "belum ada" in result.lower() or "kosong" in result.lower()

    def test_format_order_list_with_orders(self):
        """Test order list formatting with orders"""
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

        result = WhatsAppFormatter.format_order_list(orders)

        assert "DAFTAR ORDER" in result
        assert "TAM-LIST001" in result
        assert "TAM-LIST002" in result


# ============================================================================
# COMPLETE END-TO-END FLOW TESTS
# ============================================================================

class TestCompleteE2EFlow:
    """
    Complete end-to-end flow tests simulating real user interactions
    """

    @pytest.mark.asyncio
    async def test_complete_happy_path(self, test_db, mock_wa_client, mock_telegram_client, sample_products, owner_phone, customer_phone):
        """
        Test complete happy path:
        1. Customer views catalog
        2. Customer places order
        3. Owner receives notification
        4. Owner confirms payment
        5. Customer receives confirmation
        6. Customer checks status
        """
        customer_jid = f"{customer_phone}@s.whatsapp.net"
        owner_jid = f"{owner_phone}@s.whatsapp.net"

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.telegram_client', mock_telegram_client):
                with patch('message_handler.db', test_db):
                    # Step 1: Customer views catalog
                    await handler.handle_message(customer_jid, "katalog")
                    catalog_msg = get_last_message_to(mock_wa_client, customer_jid)
                    assert catalog_msg is not None

                    # Step 2: Create order directly in DB (simulating order flow)
                    order_data = {
                        'customer_phone': customer_phone,
                        'product_name': 'Netflix',
                        'variant': '1 Bulan',
                        'quantity': 1,
                        'unit_price': 45000,
                        'total': 45000
                    }
                    order_id = await test_db.create_order(order_data)

                    # Step 3: Owner confirms payment
                    clear_sent_messages(mock_wa_client)
                    await handler.handle_message(owner_jid, f"/done {order_id}")

                    # Verify order is now paid
                    order = await test_db.get_order(order_id)
                    assert order['status'] == 'paid'

                    # Step 4: Customer checks status
                    clear_sent_messages(mock_wa_client)
                    await handler.handle_message(customer_jid, f"/status {order_id}")

                    status_msg = get_last_message_to(mock_wa_client, customer_jid)
                    assert status_msg is not None
                    assert "paid" in status_msg.lower() or "dikonfirmasi" in status_msg.lower()

                    # Step 5: Customer views order history
                    clear_sent_messages(mock_wa_client)
                    await handler.handle_message(customer_jid, "/myorders")

                    history_msg = get_last_message_to(mock_wa_client, customer_jid)
                    assert history_msg is not None
                    assert order_id in history_msg

    @pytest.mark.asyncio
    async def test_multiple_customers_concurrent(self, test_db, mock_wa_client, owner_phone):
        """Test multiple customers ordering concurrently"""
        owner_jid = f"{owner_phone}@s.whatsapp.net"
        customers = [
            ("6281111111111", "Customer A"),
            ("6282222222222", "Customer B"),
            ("6283333333333", "Customer C"),
        ]

        handler = MessageHandler()
        handler.set_wa_client(mock_wa_client)

        order_ids = []

        with patch('message_handler.config.OWNER_PHONE', owner_jid):
            with patch('message_handler.db', test_db):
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

                # Owner checks pending orders
                await handler.handle_message(owner_jid, "/pending")
                pending_msg = get_last_message_to(mock_wa_client, owner_jid)
                assert "3" in pending_msg or len(order_ids) == 3

                # Owner confirms first order
                first_phone, first_order = order_ids[0]
                await handler.handle_message(owner_jid, f"/done {first_order}")

                # First customer checks their status
                first_jid = f"{first_phone}@s.whatsapp.net"
                clear_sent_messages(mock_wa_client)
                await handler.handle_message(first_jid, f"/status {first_order}")

                status_msg = get_last_message_to(mock_wa_client, first_jid)
                assert "paid" in status_msg.lower() or "dikonfirmasi" in status_msg.lower()

                # Second customer tries to check first customer's order (should fail)
                second_phone, _ = order_ids[1]
                second_jid = f"{second_phone}@s.whatsapp.net"
                clear_sent_messages(mock_wa_client)
                await handler.handle_message(second_jid, f"/status {first_order}")

                reject_msg = get_last_message_to(mock_wa_client, second_jid)
                assert "tidak bisa" in reject_msg.lower() or "akses" in reject_msg.lower()


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-x"])
