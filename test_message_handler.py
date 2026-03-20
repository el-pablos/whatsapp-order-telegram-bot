"""
Unit tests untuk Message Handler - TAM STORE BOT
Test all message handlers: routing, /done, /status, /myorders, /pending, catalog, order
Comprehensive coverage untuk semua handler functions dan edge cases
"""
import pytest
import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Mock dependencies before importing
sys.modules['telegram_client'] = MagicMock()
sys.modules['order_manager'] = MagicMock()
sys.modules['product_parser'] = MagicMock()

from message_handler import MessageHandler, normalize_phone, mask_phone
from database import DatabaseError, DatabaseOperationError
import config


class MockWAClient:
    """Mock WhatsApp client for testing"""

    def __init__(self):
        self.messages_sent = []
        self.images_sent = []

    async def send_message(self, to: str, message: str):
        self.messages_sent.append({"to": to, "message": message})
        return True

    async def send_image(self, to: str, image_path: str, caption: str = ""):
        self.images_sent.append({"to": to, "image": image_path, "caption": caption})
        return True


class MockDatabase:
    """Mock database for testing"""

    def __init__(self):
        self.orders = {}
        self.next_id = 1

    async def get_order(self, order_id: str):
        return self.orders.get(order_id)

    async def confirm_payment(self, order_id: str) -> bool:
        if order_id in self.orders:
            self.orders[order_id]['status'] = 'paid'
            return True
        return False

    async def get_orders_by_customer(self, customer_phone: str):
        return [order for order in self.orders.values()
                if order['customer_phone'] == customer_phone]

    async def get_pending_orders(self):
        return [order for order in self.orders.values()
                if order['status'] == 'pending']

    def add_test_order(self, order_data):
        """Helper to add test order"""
        self.orders[order_data['order_id']] = order_data


@pytest.fixture
def mock_wa_client():
    """Fixture for mock WhatsApp client"""
    return MockWAClient()


@pytest.fixture
def mock_db():
    """Fixture for mock database"""
    return MockDatabase()


@pytest.fixture
def handler(mock_wa_client):
    """Fixture for message handler with mock client"""
    handler = MessageHandler()
    handler.set_wa_client(mock_wa_client)
    return handler


# ==================== TEST normalize_phone ====================

def test_normalize_phone_with_suffix():
    """Test normalize_phone removes @s.whatsapp.net suffix"""
    assert normalize_phone("628221081993@s.whatsapp.net") == "628221081993"


def test_normalize_phone_without_suffix():
    """Test normalize_phone keeps digits only"""
    assert normalize_phone("628221081993") == "628221081993"


def test_normalize_phone_with_plus():
    """Test normalize_phone removes + prefix"""
    assert normalize_phone("+628221081993") == "628221081993"


def test_normalize_phone_with_formatting():
    """Test normalize_phone removes formatting"""
    assert normalize_phone("+62 822-1081-993") == "628221081993"


def test_normalize_phone_empty_string():
    """Test normalize_phone handles empty string"""
    assert normalize_phone("") == ""


def test_normalize_phone_only_special_chars():
    """Test normalize_phone with only special characters returns empty"""
    assert normalize_phone("+++---") == ""


# ==================== TEST mask_phone ====================

def test_mask_phone_with_suffix():
    """Test mask_phone masks middle digits with suffix"""
    result = mask_phone("628221081993@s.whatsapp.net")
    assert result == "6282****1993"


def test_mask_phone_without_suffix():
    """Test mask_phone masks middle digits without suffix"""
    result = mask_phone("628221081993")
    assert result == "6282****1993"


def test_mask_phone_short_number():
    """Test mask_phone handles short numbers"""
    result = mask_phone("12345")
    assert result == "****2345"


def test_mask_phone_very_short_number():
    """Test mask_phone handles very short numbers"""
    result = mask_phone("123")
    assert result == "****"


def test_mask_phone_exactly_8_chars():
    """Test mask_phone handles exactly 8 character numbers"""
    result = mask_phone("12345678")
    assert result == "****5678"


# ==================== TEST is_owner ====================

def test_is_owner_true(handler):
    """Test is_owner returns True for owner phone"""
    owner_phone = config.OWNER_PHONE
    assert handler.is_owner(owner_phone) is True


def test_is_owner_true_without_suffix(handler):
    """Test is_owner returns True for owner phone without suffix"""
    owner_phone = config.OWNER_PHONE.replace("@s.whatsapp.net", "")
    assert handler.is_owner(owner_phone) is True


def test_is_owner_false(handler):
    """Test is_owner returns False for non-owner phone"""
    assert handler.is_owner("628889999999@s.whatsapp.net") is False


def test_is_owner_with_formatted_phone(handler):
    """Test is_owner handles formatted phone numbers"""
    # Get owner digits only
    owner_digits = normalize_phone(config.OWNER_PHONE)
    # Format with dashes
    formatted = f"+{owner_digits[:2]}-{owner_digits[2:5]}-{owner_digits[5:]}"
    assert handler.is_owner(formatted) is True


# ==================== TEST _detect_command_type ====================

def test_detect_command_type_done(handler):
    """Test _detect_command_type detects /done command"""
    assert handler._detect_command_type("/done tam-123") == "CMD_DONE"
    assert handler._detect_command_type("done tam-123") == "CMD_DONE"


def test_detect_command_type_status(handler):
    """Test _detect_command_type detects /status command"""
    assert handler._detect_command_type("/status tam-123") == "CMD_STATUS"
    assert handler._detect_command_type("status tam-123") == "CMD_STATUS"


def test_detect_command_type_myorders(handler):
    """Test _detect_command_type detects /myorders command"""
    assert handler._detect_command_type("/myorders") == "CMD_MYORDERS"
    assert handler._detect_command_type("myorders") == "CMD_MYORDERS"
    assert handler._detect_command_type("/orders") == "CMD_MYORDERS"
    assert handler._detect_command_type("orders") == "CMD_MYORDERS"


def test_detect_command_type_pending(handler):
    """Test _detect_command_type detects /pending command"""
    assert handler._detect_command_type("/pending") == "CMD_PENDING"
    assert handler._detect_command_type("pending") == "CMD_PENDING"


def test_detect_command_type_help(handler):
    """Test _detect_command_type detects help commands"""
    assert handler._detect_command_type("/help") == "CMD_HELP"
    assert handler._detect_command_type("help") == "CMD_HELP"
    assert handler._detect_command_type("bantuan") == "CMD_HELP"
    assert handler._detect_command_type("?") == "CMD_HELP"


def test_detect_command_type_start(handler):
    """Test _detect_command_type detects start commands"""
    assert handler._detect_command_type("start") == "CMD_START"
    assert handler._detect_command_type("/start") == "CMD_START"
    assert handler._detect_command_type("hi") == "CMD_START"
    assert handler._detect_command_type("halo") == "CMD_START"
    assert handler._detect_command_type("hello") == "CMD_START"


def test_detect_command_type_catalog(handler):
    """Test _detect_command_type detects catalog commands"""
    assert handler._detect_command_type("katalog") == "CMD_CATALOG"
    assert handler._detect_command_type("catalog") == "CMD_CATALOG"
    assert handler._detect_command_type("produk") == "CMD_CATALOG"
    assert handler._detect_command_type("list") == "CMD_CATALOG"
    assert handler._detect_command_type("menu") == "CMD_CATALOG"


def test_detect_command_type_order(handler):
    """Test _detect_command_type detects order commands"""
    assert handler._detect_command_type("order netflix") == "CMD_ORDER"
    assert handler._detect_command_type("pesan spotify") == "CMD_ORDER"


def test_detect_command_type_query(handler):
    """Test _detect_command_type returns QUERY for unknown commands"""
    assert handler._detect_command_type("netflix") == "QUERY"
    assert handler._detect_command_type("random text") == "QUERY"


# ==================== TEST _handle_done ====================

@pytest.mark.asyncio
async def test_handle_done_success(handler, mock_wa_client, mock_db):
    """Test /done successfully confirms payment"""
    # Setup
    owner_jid = config.OWNER_PHONE
    order_id = "TAM-TEST0001"  # 12 characters: TAM- (4) + TEST0001 (8) = 12

    # Add test order
    mock_db.add_test_order({
        'order_id': order_id,
        'customer_phone': '628221081993',
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'pending'
    })

    # Patch database
    with patch('message_handler.db', mock_db):
        await handler._handle_done(owner_jid, f"/done {order_id}")

    # Verify
    assert len(mock_wa_client.messages_sent) == 2  # Owner confirmation + customer notification
    assert mock_db.orders[order_id]['status'] == 'paid'

    # Check owner message
    owner_msg = mock_wa_client.messages_sent[0]
    assert owner_msg['to'] == owner_jid
    assert 'KONFIRMASI BERHASIL' in owner_msg['message']
    assert order_id in owner_msg['message']

    # Check customer message
    customer_msg = mock_wa_client.messages_sent[1]
    assert '628221081993' in customer_msg['to']
    assert 'PEMBAYARAN BERHASIL DIKONFIRMASI' in customer_msg['message']


@pytest.mark.asyncio
async def test_handle_done_not_owner(handler, mock_wa_client):
    """Test /done rejected if not owner"""
    customer_jid = "628221081993@s.whatsapp.net"

    await handler._handle_done(customer_jid, "/done TAM-TEST001")

    # Verify rejection message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert msg['to'] == customer_jid
    assert 'hanya untuk admin/owner' in msg['message']


@pytest.mark.asyncio
async def test_handle_done_invalid_format(handler, mock_wa_client):
    """Test /done with invalid format shows help"""
    owner_jid = config.OWNER_PHONE

    await handler._handle_done(owner_jid, "/done")  # Missing order_id

    # Verify help message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'Format:' in msg['message']
    assert '/done <order_id>' in msg['message']


@pytest.mark.asyncio
async def test_handle_done_order_not_found(handler, mock_wa_client, mock_db):
    """Test /done with non-existent order"""
    owner_jid = config.OWNER_PHONE

    with patch('message_handler.db', mock_db):
        await handler._handle_done(owner_jid, "/done TAM-NOTEXIST")

    # Verify error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'tidak ditemukan' in msg['message']


@pytest.mark.asyncio
async def test_handle_done_already_paid(handler, mock_wa_client, mock_db):
    """Test /done on already paid order"""
    owner_jid = config.OWNER_PHONE
    order_id = "TAM-TEST0002"  # 12 characters

    # Add paid order
    mock_db.add_test_order({
        'order_id': order_id,
        'customer_phone': '628221081993',
        'product_name': 'Spotify Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 30000,
        'status': 'paid'  # Already paid
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_done(owner_jid, f"/done {order_id}")

    # Verify warning message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'sudah berstatus' in msg['message']
    assert 'paid' in msg['message']


# ==================== TEST _handle_status ====================

@pytest.mark.asyncio
async def test_handle_status_success(handler, mock_wa_client, mock_db):
    """Test /status successfully shows order status"""
    customer_jid = "628221081993@s.whatsapp.net"
    order_id = "TAM-TEST0003"  # 12 characters

    # Add test order
    mock_db.add_test_order({
        'order_id': order_id,
        'customer_phone': '628221081993',
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'paid',
        'created_at': '2026-03-21 10:00:00'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_status(customer_jid, f"/status {order_id}")

    # Verify status message sent
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert msg['to'] == customer_jid
    assert 'STATUS ORDER' in msg['message']
    assert order_id in msg['message']
    assert 'Netflix Premium' in msg['message']


@pytest.mark.asyncio
async def test_handle_status_invalid_format(handler, mock_wa_client):
    """Test /status with invalid format"""
    customer_jid = "628221081993@s.whatsapp.net"

    await handler._handle_status(customer_jid, "/status")  # Missing order_id

    # Verify help message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'Format:' in msg['message']


@pytest.mark.asyncio
async def test_handle_status_order_not_found(handler, mock_wa_client, mock_db):
    """Test /status with non-existent order"""
    customer_jid = "628221081993@s.whatsapp.net"

    with patch('message_handler.db', mock_db):
        await handler._handle_status(customer_jid, "/status TAM-NOTEXIST")

    # Verify error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'tidak ditemukan' in msg['message']


@pytest.mark.asyncio
async def test_handle_status_unauthorized(handler, mock_wa_client, mock_db):
    """Test /status rejected for other customer's order"""
    customer_jid = "628889999999@s.whatsapp.net"  # Different customer
    order_id = "TAM-TEST0004"  # 12 characters

    # Add order owned by different customer
    mock_db.add_test_order({
        'order_id': order_id,
        'customer_phone': '628221081993',  # Different owner
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'paid',
        'created_at': '2026-03-21 10:00:00'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_status(customer_jid, f"/status {order_id}")

    # Verify rejection message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'tidak bisa melihat order ini' in msg['message']


@pytest.mark.asyncio
async def test_handle_status_owner_can_see_all(handler, mock_wa_client, mock_db):
    """Test owner can see any order status"""
    owner_jid = config.OWNER_PHONE
    order_id = "TAM-TEST0005"  # 12 characters

    # Add order owned by customer
    mock_db.add_test_order({
        'order_id': order_id,
        'customer_phone': '628221081993',
        'product_name': 'Spotify Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 30000,
        'status': 'pending',
        'created_at': '2026-03-21 11:00:00'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_status(owner_jid, f"/status {order_id}")

    # Verify owner can see status
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'STATUS ORDER' in msg['message']


# ==================== TEST _handle_my_orders ====================

@pytest.mark.asyncio
async def test_handle_my_orders_success(handler, mock_wa_client, mock_db):
    """Test /myorders shows customer's orders"""
    customer_jid = "628221081993@s.whatsapp.net"
    customer_phone = "628221081993"

    # Add multiple orders for customer
    mock_db.add_test_order({
        'order_id': 'TAM-TEST006',
        'customer_phone': customer_phone,
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'paid'
    })

    mock_db.add_test_order({
        'order_id': 'TAM-TEST007',
        'customer_phone': customer_phone,
        'product_name': 'Spotify Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 30000,
        'status': 'pending'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_my_orders(customer_jid)

    # Verify orders list sent
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert msg['to'] == customer_jid
    assert 'DAFTAR ORDER KAMU' in msg['message']
    assert 'TAM-TEST006' in msg['message']
    assert 'TAM-TEST007' in msg['message']


@pytest.mark.asyncio
async def test_handle_my_orders_empty(handler, mock_wa_client, mock_db):
    """Test /myorders with no orders shows empty message"""
    customer_jid = "628889999999@s.whatsapp.net"

    with patch('message_handler.db', mock_db):
        await handler._handle_my_orders(customer_jid)

    # Verify empty message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'Belum ada order' in msg['message']


# ==================== TEST _handle_pending_orders ====================

@pytest.mark.asyncio
async def test_handle_pending_orders_success(handler, mock_wa_client, mock_db):
    """Test /pending shows all pending orders for owner"""
    owner_jid = config.OWNER_PHONE

    # Add pending orders
    mock_db.add_test_order({
        'order_id': 'TAM-TEST008',
        'customer_phone': '628221081993',
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'pending',
        'created_at': '2026-03-21 10:00:00'
    })

    mock_db.add_test_order({
        'order_id': 'TAM-TEST009',
        'customer_phone': '628889999999',
        'product_name': 'Spotify Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 30000,
        'status': 'pending',
        'created_at': '2026-03-21 11:00:00'
    })

    # Add paid order (should not appear)
    mock_db.add_test_order({
        'order_id': 'TAM-TEST010',
        'customer_phone': '628777888999',
        'product_name': 'Disney+ Hotstar',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 40000,
        'status': 'paid',
        'created_at': '2026-03-21 09:00:00'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_pending_orders(owner_jid)

    # Verify pending orders list
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert msg['to'] == owner_jid
    assert 'ORDER PENDING' in msg['message']
    assert 'TAM-TEST008' in msg['message']
    assert 'TAM-TEST009' in msg['message']
    assert 'TAM-TEST010' not in msg['message']  # Paid order shouldn't appear


@pytest.mark.asyncio
async def test_handle_pending_orders_not_owner(handler, mock_wa_client):
    """Test /pending rejected if not owner"""
    customer_jid = "628221081993@s.whatsapp.net"

    await handler._handle_pending_orders(customer_jid)

    # Verify rejection
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'hanya untuk admin/owner' in msg['message']


@pytest.mark.asyncio
async def test_handle_pending_orders_empty(handler, mock_wa_client, mock_db):
    """Test /pending with no pending orders"""
    owner_jid = config.OWNER_PHONE

    # Add only paid order
    mock_db.add_test_order({
        'order_id': 'TAM-TEST011',
        'customer_phone': '628221081993',
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'total': 50000,
        'status': 'paid',
        'created_at': '2026-03-21 10:00:00'
    })

    with patch('message_handler.db', mock_db):
        await handler._handle_pending_orders(owner_jid)

    # Verify empty message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'Tidak ada order pending' in msg['message']


# ==================== TEST handle_message routing ====================

@pytest.mark.asyncio
async def test_handle_message_routes_to_help(handler, mock_wa_client):
    """Test handle_message routes help commands correctly"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler.handle_message(sender_jid, "bantuan")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'PANDUAN TAM STORE BOT' in msg['message']


@pytest.mark.asyncio
async def test_handle_message_routes_to_start(handler, mock_wa_client):
    """Test handle_message routes start commands correctly"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler.handle_message(sender_jid, "halo")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'Selamat datang di TAM STORE' in msg['message']


@pytest.mark.asyncio
async def test_handle_message_routes_to_myorders(handler, mock_wa_client, mock_db):
    """Test handle_message routes /myorders correctly"""
    sender_jid = "628221081993@s.whatsapp.net"

    with patch('message_handler.db', mock_db):
        await handler.handle_message(sender_jid, "/myorders")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    # Should show empty orders or order list
    assert 'Belum ada order' in msg['message'] or 'DAFTAR ORDER' in msg['message']


@pytest.mark.asyncio
async def test_handle_message_routes_to_pending_owner(handler, mock_wa_client, mock_db):
    """Test handle_message routes /pending for owner"""
    owner_jid = config.OWNER_PHONE

    with patch('message_handler.db', mock_db):
        await handler.handle_message(owner_jid, "/pending")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'ORDER PENDING' in msg['message'] or 'Tidak ada order pending' in msg['message']


@pytest.mark.asyncio
async def test_handle_message_routes_to_pending_non_owner(handler, mock_wa_client):
    """Test handle_message rejects /pending for non-owner"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler.handle_message(sender_jid, "/pending")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'hanya untuk admin/owner' in msg['message']


@pytest.mark.asyncio
async def test_handle_message_invalid_empty_message(handler, mock_wa_client):
    """Test handle_message handles empty message"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler.handle_message(sender_jid, "")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'tidak valid' in msg['message'].lower()


@pytest.mark.asyncio
async def test_handle_message_invalid_none_message(handler, mock_wa_client):
    """Test handle_message handles None message"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler.handle_message(sender_jid, None)

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]
    assert 'tidak valid' in msg['message'].lower()


@pytest.mark.asyncio
async def test_handle_message_truncates_long_message(handler, mock_wa_client):
    """Test handle_message truncates overly long messages"""
    sender_jid = "628221081993@s.whatsapp.net"
    # Create a message longer than MAX_MESSAGE_LENGTH (1000)
    long_message = "a" * 1500

    # This should not raise an error, message should be truncated
    await handler.handle_message(sender_jid, long_message)

    # Should process as product query (unknown command)
    assert len(mock_wa_client.messages_sent) >= 1


# ==================== TEST _handle_help ====================

@pytest.mark.asyncio
async def test_handle_help_contains_required_sections(handler, mock_wa_client):
    """Test _handle_help contains all required sections"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler._handle_help(sender_jid)

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']

    # Check required sections
    assert 'PANDUAN TAM STORE BOT' in msg
    assert 'CARA LIHAT KATALOG' in msg
    assert 'CARA CEK PRODUK' in msg
    assert 'CARA ORDER' in msg
    assert 'PEMBAYARAN' in msg
    assert 'JAM OPERASIONAL' in msg


# ==================== TEST _handle_start ====================

@pytest.mark.asyncio
async def test_handle_start_welcome_message(handler, mock_wa_client):
    """Test _handle_start sends proper welcome message"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler._handle_start(sender_jid)

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']

    # Check welcome message content
    assert 'Halo!' in msg or 'Selamat datang' in msg
    assert 'TAM STORE' in msg
    assert 'katalog' in msg.lower()


# ==================== TEST _handle_catalog ====================

@pytest.mark.asyncio
async def test_handle_catalog_with_products(handler, mock_wa_client):
    """Test _handle_catalog shows products"""
    sender_jid = "628221081993@s.whatsapp.net"

    # Mock telegram_client.get_products to return products
    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.variant = "1 Bulan"
    mock_product.price = 50000
    mock_product.stock = 10
    mock_product.available = True

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(return_value=[mock_product])
        await handler._handle_catalog(sender_jid)

    # Should send loading message + catalog
    assert len(mock_wa_client.messages_sent) >= 1


@pytest.mark.asyncio
async def test_handle_catalog_empty_products(handler, mock_wa_client):
    """Test _handle_catalog handles empty product list"""
    sender_jid = "628221081993@s.whatsapp.net"

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(return_value=[])
        await handler._handle_catalog(sender_jid)

    # Should send loading + update message
    assert len(mock_wa_client.messages_sent) >= 1
    # Last message should mention catalog being updated
    last_msg = mock_wa_client.messages_sent[-1]['message']
    assert 'di-update' in last_msg or 'Katalog' in last_msg


@pytest.mark.asyncio
async def test_handle_catalog_error(handler, mock_wa_client):
    """Test _handle_catalog handles errors gracefully"""
    sender_jid = "628221081993@s.whatsapp.net"

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(side_effect=Exception("Network error"))
        await handler._handle_catalog(sender_jid)

    # Should send loading + error message
    assert len(mock_wa_client.messages_sent) >= 1
    last_msg = mock_wa_client.messages_sent[-1]['message']
    assert 'tidak tersedia' in last_msg.lower() or 'error' in last_msg.lower() or 'maaf' in last_msg.lower()


# ==================== TEST _handle_product_query ====================

@pytest.mark.asyncio
async def test_handle_product_query_single_match(handler, mock_wa_client):
    """Test _handle_product_query with single product match"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.variant = "1 Bulan"
    mock_product.price = 50000
    mock_product.stock = 10
    mock_product.available = True

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(return_value=[mock_product])
        await handler._handle_product_query(sender_jid, "netflix")

    # Should show product detail
    assert len(mock_wa_client.messages_sent) >= 1


@pytest.mark.asyncio
async def test_handle_product_query_multiple_matches(handler, mock_wa_client):
    """Test _handle_product_query with multiple product matches"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product1 = MagicMock()
    mock_product1.name = "Netflix Premium 1 Bulan"
    mock_product1.variant = "1 Bulan"
    mock_product1.price = 50000
    mock_product1.stock = 10
    mock_product1.available = True

    mock_product2 = MagicMock()
    mock_product2.name = "Netflix Premium 3 Bulan"
    mock_product2.variant = "3 Bulan"
    mock_product2.price = 120000
    mock_product2.stock = 5
    mock_product2.available = True

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(return_value=[mock_product1, mock_product2])
        await handler._handle_product_query(sender_jid, "netflix")

    # Should show list of matches
    assert len(mock_wa_client.messages_sent) >= 1
    msg = mock_wa_client.messages_sent[-1]['message']
    assert 'Ditemukan' in msg or '2 produk' in msg


@pytest.mark.asyncio
async def test_handle_product_query_no_match(handler, mock_wa_client):
    """Test _handle_product_query with no match"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.variant = "1 Bulan"

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_products = AsyncMock(return_value=[mock_product])
        await handler._handle_product_query(sender_jid, "spotify")

    # Should show not found message
    assert len(mock_wa_client.messages_sent) >= 1
    msg = mock_wa_client.messages_sent[-1]['message']
    assert 'tidak ditemukan' in msg.lower()


@pytest.mark.asyncio
async def test_handle_product_query_too_short(handler, mock_wa_client):
    """Test _handle_product_query with too short query"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler._handle_product_query(sender_jid, "a")

    # Should show minimum length message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'minimal' in msg.lower() or '2 karakter' in msg


# ==================== TEST _handle_order_command ====================

@pytest.mark.asyncio
async def test_handle_order_command_missing_product(handler, mock_wa_client):
    """Test _handle_order_command with missing product name"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler._handle_order_command(sender_jid, "order")

    # Should show format help
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Format:' in msg or 'order <nama produk>' in msg


@pytest.mark.asyncio
async def test_handle_order_command_product_not_found(handler, mock_wa_client):
    """Test _handle_order_command with non-existent product"""
    sender_jid = "628221081993@s.whatsapp.net"

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_product_detail = AsyncMock(return_value=None)
        await handler._handle_order_command(sender_jid, "order produk_tidak_ada")

    # Should show not found message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'tidak ditemukan' in msg.lower()


@pytest.mark.asyncio
async def test_handle_order_command_product_unavailable(handler, mock_wa_client):
    """Test _handle_order_command with unavailable product"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.available = False
    mock_product.stock = 0

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_product_detail = AsyncMock(return_value=mock_product)
        await handler._handle_order_command(sender_jid, "order netflix")

    # Should show out of stock message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'stok habis' in msg.lower() or 'habis' in msg.lower()


@pytest.mark.asyncio
async def test_handle_order_command_quantity_exceeds_max(handler, mock_wa_client):
    """Test _handle_order_command with quantity exceeding MAX_QUANTITY"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.available = True
    mock_product.stock = 200

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_product_detail = AsyncMock(return_value=mock_product)
        await handler._handle_order_command(sender_jid, "order netflix 150")

    # Should show max quantity error
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Maksimum' in msg or '100' in msg


@pytest.mark.asyncio
async def test_handle_order_command_quantity_exceeds_stock(handler, mock_wa_client):
    """Test _handle_order_command with quantity exceeding stock"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_product = MagicMock()
    mock_product.name = "Netflix Premium"
    mock_product.available = True
    mock_product.stock = 5

    with patch('message_handler.telegram_client') as mock_tg:
        mock_tg.get_product_detail = AsyncMock(return_value=mock_product)
        await handler._handle_order_command(sender_jid, "order netflix 10")

    # Should show insufficient stock message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Stok tidak cukup' in msg or 'Tersedia' in msg


# ==================== TEST error handling ====================

@pytest.mark.asyncio
async def test_handle_done_database_error(handler, mock_wa_client):
    """Test _handle_done handles database errors gracefully"""
    owner_jid = config.OWNER_PHONE

    mock_db = MagicMock()
    mock_db.get_order = AsyncMock(side_effect=DatabaseError("Connection failed"))

    with patch('message_handler.db', mock_db):
        await handler._handle_done(owner_jid, "/done TAM-TEST0001")

    # Should send user-friendly error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'gangguan sistem' in msg.lower() or 'error' in msg.lower()


@pytest.mark.asyncio
async def test_handle_status_database_error(handler, mock_wa_client):
    """Test _handle_status handles database errors gracefully"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_db = MagicMock()
    mock_db.get_order = AsyncMock(side_effect=DatabaseError("Connection failed"))

    with patch('message_handler.db', mock_db):
        await handler._handle_status(sender_jid, "/status TAM-TEST0001")

    # Should send user-friendly error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'gangguan sistem' in msg.lower() or 'error' in msg.lower()


@pytest.mark.asyncio
async def test_handle_my_orders_database_error(handler, mock_wa_client):
    """Test _handle_my_orders handles database errors gracefully"""
    sender_jid = "628221081993@s.whatsapp.net"

    mock_db = MagicMock()
    mock_db.get_orders_by_customer = AsyncMock(side_effect=DatabaseError("Connection failed"))

    with patch('message_handler.db', mock_db):
        await handler._handle_my_orders(sender_jid)

    # Should send user-friendly error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'gangguan sistem' in msg.lower() or 'error' in msg.lower()


@pytest.mark.asyncio
async def test_handle_pending_orders_database_error(handler, mock_wa_client):
    """Test _handle_pending_orders handles database errors gracefully"""
    owner_jid = config.OWNER_PHONE

    mock_db = MagicMock()
    mock_db.get_pending_orders = AsyncMock(side_effect=DatabaseError("Connection failed"))

    with patch('message_handler.db', mock_db):
        await handler._handle_pending_orders(owner_jid)

    # Should send user-friendly error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'gangguan sistem' in msg.lower() or 'error' in msg.lower()


@pytest.mark.asyncio
async def test_handle_message_generic_exception(handler, mock_wa_client):
    """Test handle_message handles generic exceptions gracefully"""
    sender_jid = "628221081993@s.whatsapp.net"

    # Make _handle_help raise an exception
    with patch.object(handler, '_handle_help', side_effect=Exception("Unexpected error")):
        await handler.handle_message(sender_jid, "bantuan")

    # Should send generic error message
    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'error' in msg.lower() or 'coba lagi' in msg.lower()


# ==================== TEST order_id validation edge cases ====================

@pytest.mark.asyncio
async def test_handle_done_invalid_order_id_format_no_prefix(handler, mock_wa_client):
    """Test _handle_done rejects order_id without TAM- prefix"""
    owner_jid = config.OWNER_PHONE

    await handler._handle_done(owner_jid, "/done ABC12345678")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Format Order ID tidak valid' in msg


@pytest.mark.asyncio
async def test_handle_done_invalid_order_id_format_wrong_length(handler, mock_wa_client):
    """Test _handle_done rejects order_id with wrong length"""
    owner_jid = config.OWNER_PHONE

    await handler._handle_done(owner_jid, "/done TAM-SHORT")  # Too short

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Format Order ID tidak valid' in msg


@pytest.mark.asyncio
async def test_handle_status_invalid_order_id_format(handler, mock_wa_client):
    """Test _handle_status rejects invalid order_id format"""
    sender_jid = "628221081993@s.whatsapp.net"

    await handler._handle_status(sender_jid, "/status INVALID123")

    assert len(mock_wa_client.messages_sent) == 1
    msg = mock_wa_client.messages_sent[0]['message']
    assert 'Format Order ID tidak valid' in msg


# ==================== TEST send_message without wa_client ====================

@pytest.mark.asyncio
async def test_send_message_without_client(handler):
    """Test _send_message handles missing wa_client gracefully"""
    handler.wa_client = None
    sender_jid = "628221081993@s.whatsapp.net"

    # Should not raise exception
    await handler._send_message(sender_jid, "Test message")


@pytest.mark.asyncio
async def test_send_image_without_client(handler):
    """Test _send_image handles missing wa_client gracefully"""
    handler.wa_client = None
    sender_jid = "628221081993@s.whatsapp.net"

    # Should not raise exception
    await handler._send_image(sender_jid, "/path/to/image.jpg", "Caption")


# ==================== RUN TESTS ====================

if __name__ == "__main__":
    print("🧪 Running Message Handler Tests...")
    print("=" * 60)
    pytest.main([__file__, "-v", "--tb=short"])
