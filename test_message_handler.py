"""
Unit tests untuk Message Handler - TAM STORE BOT
Test all message handlers: /done, /status, /myorders, /pending
"""
import pytest
import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Mock dependencies before importing
sys.modules['telegram_client'] = MagicMock()
sys.modules['order_manager'] = MagicMock()
sys.modules['product_parser'] = MagicMock()

from message_handler import MessageHandler, normalize_phone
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


# ==================== TEST _handle_done ====================

@pytest.mark.asyncio
async def test_handle_done_success(handler, mock_wa_client, mock_db):
    """Test /done successfully confirms payment"""
    # Setup
    owner_jid = config.OWNER_PHONE
    order_id = "TAM-TEST001"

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
    order_id = "TAM-TEST002"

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
    order_id = "TAM-TEST003"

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
    order_id = "TAM-TEST004"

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
    order_id = "TAM-TEST005"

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


# ==================== RUN TESTS ====================

if __name__ == "__main__":
    print("🧪 Running Message Handler Tests...")
    print("=" * 60)
    pytest.main([__file__, "-v", "--tb=short"])
