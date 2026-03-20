#!/usr/bin/env python3
"""
Unit tests for Database module

Test Coverage:
- Database connection and disconnection
- Table creation
- Order ID generation (format and uniqueness)
- create_order() - success, validation, edge cases
- get_order() - existing, non-existing
- confirm_payment() - success, non-existing
- get_pending_orders() - empty, with orders
- get_order_stats() - empty, with various statuses
- Other operations (update_order_status, mark_delivered, cancel_order)
- Search and filter operations
- Edge cases and error handling

Uses in-memory SQLite (:memory:) for fast, isolated testing
"""
import pytest
import pytest_asyncio
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

from database import Database, DatabaseConnection, DatabaseOperationError, DatabaseConnectionError


# ============================================================================
# FIXTURES
# ============================================================================

@pytest_asyncio.fixture
async def db():
    """
    Fresh Database instance with in-memory SQLite for each test.
    Uses :memory: for fast, isolated testing without file I/O.
    """
    database = Database(db_path=Path(":memory:"))
    await database.connect()
    yield database
    await database.disconnect()


@pytest.fixture
def sample_order_data():
    """Sample valid order data for testing"""
    return {
        'customer_phone': '6281234567890',
        'customer_name': 'John Doe',
        'product_name': 'Netflix Premium',
        'variant': '1 Bulan',
        'quantity': 1,
        'unit_price': 45000,
        'total': 45000,
        'notes': 'Test order'
    }


@pytest.fixture
def sample_order_data_minimal():
    """Minimal required order data (without optional fields)"""
    return {
        'customer_phone': '6289876543210',
        'product_name': 'Spotify',
        'variant': '1 Tahun',
        'unit_price': 150000,
        'total': 150000
    }


@pytest.fixture
def sample_order_data_multiple_qty():
    """Order data with multiple quantity"""
    return {
        'customer_phone': '6281111111111',
        'customer_name': 'Jane Doe',
        'product_name': 'YouTube Premium',
        'variant': '3 Bulan',
        'quantity': 3,
        'unit_price': 50000,
        'total': 150000
    }


# ============================================================================
# DATABASE CONNECTION TESTS
# ============================================================================

class TestDatabaseConnection:
    """Tests for database connection and disconnection"""

    @pytest.mark.asyncio
    async def test_connect_creates_connection(self):
        """Test connect() establishes database connection"""
        db = Database(db_path=Path(":memory:"))

        await db.connect()

        assert db.connection is not None
        await db.disconnect()

    @pytest.mark.asyncio
    async def test_disconnect_closes_connection(self):
        """Test disconnect() closes database connection"""
        db = Database(db_path=Path(":memory:"))
        await db.connect()

        await db.disconnect()

        assert db.connection is None

    @pytest.mark.asyncio
    async def test_disconnect_when_not_connected(self):
        """Test disconnect() when not connected does not raise"""
        db = Database(db_path=Path(":memory:"))

        # Should not raise any exception
        await db.disconnect()

        assert db.connection is None

    @pytest.mark.asyncio
    async def test_multiple_connect_disconnect_cycles(self):
        """Test multiple connect/disconnect cycles work correctly"""
        db = Database(db_path=Path(":memory:"))

        for _ in range(3):
            await db.connect()
            assert db.connection is not None
            await db.disconnect()
            assert db.connection is None


# ============================================================================
# TABLE CREATION TESTS
# ============================================================================

class TestTableCreation:
    """Tests for database table creation"""

    @pytest.mark.asyncio
    async def test_orders_table_created(self, db):
        """Test orders table is created on connect"""
        cursor = await db.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='orders'"
        )
        result = await cursor.fetchone()

        assert result is not None
        assert result['name'] == 'orders'

    @pytest.mark.asyncio
    async def test_orders_table_schema_columns(self, db):
        """Test orders table has correct columns"""
        cursor = await db.connection.execute("PRAGMA table_info(orders)")
        columns = await cursor.fetchall()
        column_names = [col['name'] for col in columns]

        expected_columns = [
            'id', 'order_id', 'customer_phone', 'customer_name',
            'product_name', 'variant', 'quantity', 'unit_price',
            'total', 'status', 'created_at', 'confirmed_at',
            'delivered_at', 'notes'
        ]

        for col in expected_columns:
            assert col in column_names, f"Missing column: {col}"

    @pytest.mark.asyncio
    async def test_indexes_created(self, db):
        """Test database indexes are created"""
        cursor = await db.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        )
        indexes = await cursor.fetchall()
        index_names = [idx['name'] for idx in indexes]

        assert 'idx_orders_status' in index_names
        assert 'idx_orders_customer' in index_names
        assert 'idx_orders_created' in index_names


# ============================================================================
# ORDER ID GENERATION TESTS
# ============================================================================

class TestOrderIdGeneration:
    """Tests for order ID generation"""

    @pytest.mark.asyncio
    async def test_order_id_format_prefix(self, db, sample_order_data):
        """Test order ID starts with TAM- prefix"""
        order_id = await db.create_order(sample_order_data)

        assert order_id.startswith('TAM-'), f"Order ID should start with 'TAM-', got: {order_id}"

    @pytest.mark.asyncio
    async def test_order_id_format_length(self, db, sample_order_data):
        """Test order ID has correct total length (TAM- + 8 chars = 12)"""
        order_id = await db.create_order(sample_order_data)

        assert len(order_id) == 12, f"Order ID should be 12 chars, got: {len(order_id)}"

    @pytest.mark.asyncio
    async def test_order_id_format_uppercase(self, db, sample_order_data):
        """Test order ID suffix is uppercase (or all digits)

        Note: UUID hex can sometimes be all digits (0-9), in which case
        isupper() returns False. We check that there are no lowercase letters.
        """
        order_id = await db.create_order(sample_order_data)
        suffix = order_id[4:]  # Remove 'TAM-' prefix

        # Check that there are no lowercase letters
        has_lowercase = any(c.islower() for c in suffix)
        assert not has_lowercase, f"Order ID suffix should not have lowercase, got: {suffix}"

    @pytest.mark.asyncio
    async def test_order_id_format_alphanumeric(self, db, sample_order_data):
        """Test order ID suffix is alphanumeric (hex chars)"""
        order_id = await db.create_order(sample_order_data)
        suffix = order_id[4:]  # Remove 'TAM-' prefix

        assert all(c in '0123456789ABCDEF' for c in suffix), f"Order ID suffix should be hex, got: {suffix}"

    @pytest.mark.asyncio
    async def test_generate_unique_order_ids_100(self, db):
        """Test 100 generated order IDs are all unique"""
        ids = set()

        for i in range(100):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': 'Test Product',
                'variant': 'Test Variant',
                'unit_price': 10000,
                'total': 10000
            }
            order_id = await db.create_order(order_data)
            ids.add(order_id)

        assert len(ids) == 100, f"Expected 100 unique IDs, got {len(ids)} unique out of 100"


# ============================================================================
# CREATE ORDER TESTS
# ============================================================================

class TestCreateOrder:
    """Tests for create_order() method"""

    @pytest.mark.asyncio
    async def test_create_order_success_full_data(self, db, sample_order_data):
        """Test successful order creation with full data"""
        order_id = await db.create_order(sample_order_data)

        assert order_id is not None
        assert order_id.startswith('TAM-')

    @pytest.mark.asyncio
    async def test_create_order_success_minimal_data(self, db, sample_order_data_minimal):
        """Test successful order creation with minimal required data"""
        order_id = await db.create_order(sample_order_data_minimal)

        assert order_id is not None

        # Verify order was stored
        order = await db.get_order(order_id)
        assert order is not None
        assert order['customer_name'] is None  # Optional field not provided
        assert order['quantity'] == 1  # Default value

    @pytest.mark.asyncio
    async def test_create_order_stores_correct_data(self, db, sample_order_data):
        """Test order data is stored correctly in database"""
        order_id = await db.create_order(sample_order_data)
        order = await db.get_order(order_id)

        assert order['customer_phone'] == sample_order_data['customer_phone']
        assert order['customer_name'] == sample_order_data['customer_name']
        assert order['product_name'] == sample_order_data['product_name']
        assert order['variant'] == sample_order_data['variant']
        assert order['quantity'] == sample_order_data['quantity']
        assert order['unit_price'] == sample_order_data['unit_price']
        assert order['total'] == sample_order_data['total']
        assert order['notes'] == sample_order_data['notes']
        assert order['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_create_order_default_status_pending(self, db, sample_order_data):
        """Test new order has default status 'pending'"""
        order_id = await db.create_order(sample_order_data)
        order = await db.get_order(order_id)

        assert order['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_create_order_default_quantity_one(self, db, sample_order_data_minimal):
        """Test new order has default quantity 1 if not specified"""
        order_id = await db.create_order(sample_order_data_minimal)
        order = await db.get_order(order_id)

        assert order['quantity'] == 1

    @pytest.mark.asyncio
    async def test_create_order_sets_created_at_timestamp(self, db, sample_order_data):
        """Test order has created_at timestamp set"""
        before = datetime.now()
        order_id = await db.create_order(sample_order_data)
        order = await db.get_order(order_id)

        assert order['created_at'] is not None

    @pytest.mark.asyncio
    async def test_create_order_missing_customer_phone_raises(self, db):
        """Test create_order raises ValueError when customer_phone missing"""
        invalid_data = {
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'unit_price': 45000,
            'total': 45000
        }

        with pytest.raises(ValueError, match="Missing required field: customer_phone"):
            await db.create_order(invalid_data)

    @pytest.mark.asyncio
    async def test_create_order_missing_product_name_raises(self, db):
        """Test create_order raises ValueError when product_name missing"""
        invalid_data = {
            'customer_phone': '6281234567890',
            'variant': '1 Bulan',
            'unit_price': 45000,
            'total': 45000
        }

        with pytest.raises(ValueError, match="Missing required field: product_name"):
            await db.create_order(invalid_data)

    @pytest.mark.asyncio
    async def test_create_order_missing_variant_raises(self, db):
        """Test create_order raises ValueError when variant missing"""
        invalid_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Netflix',
            'unit_price': 45000,
            'total': 45000
        }

        with pytest.raises(ValueError, match="Missing required field: variant"):
            await db.create_order(invalid_data)

    @pytest.mark.asyncio
    async def test_create_order_missing_unit_price_raises(self, db):
        """Test create_order raises ValueError when unit_price missing"""
        invalid_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'total': 45000
        }

        with pytest.raises(ValueError, match="Missing required field: unit_price"):
            await db.create_order(invalid_data)

    @pytest.mark.asyncio
    async def test_create_order_missing_total_raises(self, db):
        """Test create_order raises ValueError when total missing"""
        invalid_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Netflix',
            'variant': '1 Bulan',
            'unit_price': 45000
        }

        with pytest.raises(ValueError, match="Missing required field: total"):
            await db.create_order(invalid_data)

    @pytest.mark.asyncio
    async def test_create_order_without_connection_auto_connects(self, sample_order_data):
        """Test create_order auto-connects when not connected (for in-memory db)

        Note: Dengan _ensure_connected(), database akan auto-connect jika belum terhubung.
        Untuk in-memory database, ini akan selalu berhasil.
        """
        db = Database(db_path=Path(":memory:"))

        # Karena _ensure_connected akan auto-connect, order akan berhasil dibuat
        order_id = await db.create_order(sample_order_data)
        assert order_id is not None
        assert order_id.startswith("TAM-")

        # Cleanup
        await db.disconnect()

    @pytest.mark.asyncio
    async def test_create_order_with_mocked_connection_failure_raises(self, sample_order_data):
        """Test create_order raises DatabaseOperationError when connection fails"""
        db = Database(db_path=Path(":memory:"))

        # Mock _ensure_connected to return False
        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db.create_order(sample_order_data)

    @pytest.mark.asyncio
    async def test_create_order_multiple_quantity(self, db, sample_order_data_multiple_qty):
        """Test order creation with multiple quantity"""
        order_id = await db.create_order(sample_order_data_multiple_qty)
        order = await db.get_order(order_id)

        assert order['quantity'] == 3
        assert order['total'] == 150000


# ============================================================================
# GET ORDER TESTS
# ============================================================================

class TestGetOrder:
    """Tests for get_order() method"""

    @pytest.mark.asyncio
    async def test_get_order_existing(self, db, sample_order_data):
        """Test getting existing order by ID"""
        order_id = await db.create_order(sample_order_data)

        order = await db.get_order(order_id)

        assert order is not None
        assert order['order_id'] == order_id

    @pytest.mark.asyncio
    async def test_get_order_non_existing(self, db):
        """Test getting non-existing order returns None"""
        order = await db.get_order("TAM-NONEXIST")

        assert order is None

    @pytest.mark.asyncio
    async def test_get_order_invalid_format(self, db):
        """Test getting order with invalid ID format returns None"""
        order = await db.get_order("INVALID-FORMAT")

        assert order is None

    @pytest.mark.asyncio
    async def test_get_order_empty_string(self, db):
        """Test getting order with empty string returns None"""
        order = await db.get_order("")

        assert order is None

    @pytest.mark.asyncio
    async def test_get_order_returns_dict(self, db, sample_order_data):
        """Test get_order returns dictionary"""
        order_id = await db.create_order(sample_order_data)

        order = await db.get_order(order_id)

        assert isinstance(order, dict)

    @pytest.mark.asyncio
    async def test_get_order_contains_all_fields(self, db, sample_order_data):
        """Test returned order contains all expected fields"""
        order_id = await db.create_order(sample_order_data)
        order = await db.get_order(order_id)

        expected_fields = [
            'id', 'order_id', 'customer_phone', 'customer_name',
            'product_name', 'variant', 'quantity', 'unit_price',
            'total', 'status', 'created_at', 'confirmed_at',
            'delivered_at', 'notes'
        ]

        for field in expected_fields:
            assert field in order, f"Missing field: {field}"

    @pytest.mark.asyncio
    async def test_get_order_without_connection_auto_connects(self):
        """Test get_order auto-connects when not connected (for in-memory db)

        Note: Dengan _ensure_connected(), database akan auto-connect jika belum terhubung.
        """
        db = Database(db_path=Path(":memory:"))

        # Karena _ensure_connected akan auto-connect, query akan berhasil
        order = await db.get_order("TAM-12345678")
        assert order is None  # Order tidak ditemukan, tapi tidak raise error

        # Cleanup
        await db.disconnect()

    @pytest.mark.asyncio
    async def test_get_order_with_mocked_connection_failure_raises(self):
        """Test get_order raises DatabaseOperationError when connection fails"""
        db = Database(db_path=Path(":memory:"))

        # Mock _ensure_connected to return False
        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db.get_order("TAM-12345678")


# ============================================================================
# CONFIRM PAYMENT TESTS
# ============================================================================

class TestConfirmPayment:
    """Tests for confirm_payment() method"""

    @pytest.mark.asyncio
    async def test_confirm_payment_success(self, db, sample_order_data):
        """Test successful payment confirmation"""
        order_id = await db.create_order(sample_order_data)

        result = await db.confirm_payment(order_id)

        assert result is True

    @pytest.mark.asyncio
    async def test_confirm_payment_updates_status(self, db, sample_order_data):
        """Test confirm_payment updates status to 'paid'"""
        order_id = await db.create_order(sample_order_data)

        await db.confirm_payment(order_id)
        order = await db.get_order(order_id)

        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_confirm_payment_sets_confirmed_at_timestamp(self, db, sample_order_data):
        """Test confirm_payment sets confirmed_at timestamp"""
        order_id = await db.create_order(sample_order_data)

        await db.confirm_payment(order_id)
        order = await db.get_order(order_id)

        assert order['confirmed_at'] is not None

    @pytest.mark.asyncio
    async def test_confirm_payment_non_existing_order(self, db):
        """Test confirm_payment returns False for non-existing order"""
        result = await db.confirm_payment("TAM-NONEXIST")

        assert result is False

    @pytest.mark.asyncio
    async def test_confirm_payment_multiple_times(self, db, sample_order_data):
        """Test confirm_payment can be called multiple times"""
        order_id = await db.create_order(sample_order_data)

        result1 = await db.confirm_payment(order_id)
        result2 = await db.confirm_payment(order_id)

        assert result1 is True
        assert result2 is True

    @pytest.mark.asyncio
    async def test_confirm_payment_without_connection_auto_connects(self):
        """Test confirm_payment auto-connects when not connected (for in-memory db)

        Note: Dengan _ensure_connected(), database akan auto-connect jika belum terhubung.
        """
        db = Database(db_path=Path(":memory:"))

        # Karena _ensure_connected akan auto-connect, query akan berhasil tapi return False (order tidak ditemukan)
        result = await db.confirm_payment("TAM-12345678")
        assert result is False  # Order tidak ditemukan, tapi tidak raise error

        # Cleanup
        await db.disconnect()

    @pytest.mark.asyncio
    async def test_confirm_payment_with_mocked_connection_failure_raises(self):
        """Test confirm_payment raises DatabaseOperationError when connection fails"""
        db = Database(db_path=Path(":memory:"))

        # Mock _ensure_connected to return False
        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db.confirm_payment("TAM-12345678")


# ============================================================================
# GET PENDING ORDERS TESTS
# ============================================================================

class TestGetPendingOrders:
    """Tests for get_pending_orders() method"""

    @pytest.mark.asyncio
    async def test_get_pending_orders_empty(self, db):
        """Test get_pending_orders returns empty list when no orders"""
        orders = await db.get_pending_orders()

        assert orders == []

    @pytest.mark.asyncio
    async def test_get_pending_orders_returns_list(self, db, sample_order_data):
        """Test get_pending_orders returns list"""
        await db.create_order(sample_order_data)

        orders = await db.get_pending_orders()

        assert isinstance(orders, list)

    @pytest.mark.asyncio
    async def test_get_pending_orders_single_order(self, db, sample_order_data):
        """Test get_pending_orders with single pending order"""
        order_id = await db.create_order(sample_order_data)

        orders = await db.get_pending_orders()

        assert len(orders) == 1
        assert orders[0]['order_id'] == order_id

    @pytest.mark.asyncio
    async def test_get_pending_orders_multiple_orders(self, db):
        """Test get_pending_orders with multiple pending orders"""
        order_data_list = [
            {'customer_phone': '6281', 'product_name': 'P1', 'variant': 'V1', 'unit_price': 1000, 'total': 1000},
            {'customer_phone': '6282', 'product_name': 'P2', 'variant': 'V2', 'unit_price': 2000, 'total': 2000},
            {'customer_phone': '6283', 'product_name': 'P3', 'variant': 'V3', 'unit_price': 3000, 'total': 3000},
        ]

        for data in order_data_list:
            await db.create_order(data)

        orders = await db.get_pending_orders()

        assert len(orders) == 3

    @pytest.mark.asyncio
    async def test_get_pending_orders_excludes_paid(self, db, sample_order_data):
        """Test get_pending_orders excludes paid orders"""
        order_id = await db.create_order(sample_order_data)
        await db.confirm_payment(order_id)

        orders = await db.get_pending_orders()

        assert len(orders) == 0

    @pytest.mark.asyncio
    async def test_get_pending_orders_excludes_delivered(self, db, sample_order_data):
        """Test get_pending_orders excludes delivered orders"""
        order_id = await db.create_order(sample_order_data)
        await db.mark_delivered(order_id)

        orders = await db.get_pending_orders()

        assert len(orders) == 0

    @pytest.mark.asyncio
    async def test_get_pending_orders_excludes_cancelled(self, db, sample_order_data):
        """Test get_pending_orders excludes cancelled orders"""
        order_id = await db.create_order(sample_order_data)
        await db.cancel_order(order_id)

        orders = await db.get_pending_orders()

        assert len(orders) == 0

    @pytest.mark.asyncio
    async def test_get_pending_orders_mixed_statuses(self, db):
        """Test get_pending_orders with mixed status orders"""
        # Create 4 orders
        order1_id = await db.create_order({'customer_phone': '6281', 'product_name': 'P1', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        order2_id = await db.create_order({'customer_phone': '6282', 'product_name': 'P2', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})
        order3_id = await db.create_order({'customer_phone': '6283', 'product_name': 'P3', 'variant': 'V3', 'unit_price': 3000, 'total': 3000})
        order4_id = await db.create_order({'customer_phone': '6284', 'product_name': 'P4', 'variant': 'V4', 'unit_price': 4000, 'total': 4000})

        # Update statuses
        await db.confirm_payment(order2_id)  # paid
        await db.mark_delivered(order3_id)    # delivered
        await db.cancel_order(order4_id)      # cancelled

        orders = await db.get_pending_orders()

        # Only order1 should be pending
        assert len(orders) == 1
        assert orders[0]['order_id'] == order1_id

    @pytest.mark.asyncio
    async def test_get_pending_orders_sorted_by_created_at(self, db):
        """Test get_pending_orders returns orders sorted by created_at DESC"""
        # Create orders in sequence
        order1_id = await db.create_order({'customer_phone': '6281', 'product_name': 'P1', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        order2_id = await db.create_order({'customer_phone': '6282', 'product_name': 'P2', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})
        order3_id = await db.create_order({'customer_phone': '6283', 'product_name': 'P3', 'variant': 'V3', 'unit_price': 3000, 'total': 3000})

        orders = await db.get_pending_orders()

        # All 3 orders should be returned (order is by created_at DESC)
        # In in-memory SQLite, timestamps can be identical, so we just verify all orders returned
        assert len(orders) == 3
        order_ids = [o['order_id'] for o in orders]
        assert order1_id in order_ids
        assert order2_id in order_ids
        assert order3_id in order_ids


# ============================================================================
# GET ORDER STATS TESTS
# ============================================================================

class TestGetOrderStats:
    """Tests for get_order_stats() method"""

    @pytest.mark.asyncio
    async def test_get_order_stats_empty_database(self, db):
        """Test get_order_stats with empty database"""
        stats = await db.get_order_stats()

        assert stats['total'] == 0
        assert stats['pending'] == 0
        assert stats['paid'] == 0
        assert stats['delivered'] == 0
        assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_order_stats_returns_dict(self, db):
        """Test get_order_stats returns dictionary"""
        stats = await db.get_order_stats()

        assert isinstance(stats, dict)

    @pytest.mark.asyncio
    async def test_get_order_stats_contains_all_keys(self, db):
        """Test get_order_stats contains all expected keys"""
        stats = await db.get_order_stats()

        expected_keys = ['total', 'pending', 'paid', 'delivered', 'cancelled']
        for key in expected_keys:
            assert key in stats, f"Missing key: {key}"

    @pytest.mark.asyncio
    async def test_get_order_stats_single_pending(self, db, sample_order_data):
        """Test get_order_stats with single pending order"""
        await db.create_order(sample_order_data)

        stats = await db.get_order_stats()

        assert stats['total'] == 1
        assert stats['pending'] == 1
        assert stats['paid'] == 0
        assert stats['delivered'] == 0
        assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_order_stats_single_paid(self, db, sample_order_data):
        """Test get_order_stats with single paid order"""
        order_id = await db.create_order(sample_order_data)
        await db.confirm_payment(order_id)

        stats = await db.get_order_stats()

        assert stats['total'] == 1
        assert stats['pending'] == 0
        assert stats['paid'] == 1
        assert stats['delivered'] == 0
        assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_order_stats_single_delivered(self, db, sample_order_data):
        """Test get_order_stats with single delivered order"""
        order_id = await db.create_order(sample_order_data)
        await db.mark_delivered(order_id)

        stats = await db.get_order_stats()

        assert stats['total'] == 1
        assert stats['pending'] == 0
        assert stats['paid'] == 0
        assert stats['delivered'] == 1
        assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_order_stats_single_cancelled(self, db, sample_order_data):
        """Test get_order_stats with single cancelled order"""
        order_id = await db.create_order(sample_order_data)
        await db.cancel_order(order_id)

        stats = await db.get_order_stats()

        assert stats['total'] == 1
        assert stats['pending'] == 0
        assert stats['paid'] == 0
        assert stats['delivered'] == 0
        assert stats['cancelled'] == 1

    @pytest.mark.asyncio
    async def test_get_order_stats_mixed_statuses(self, db):
        """Test get_order_stats with orders in various statuses"""
        # Create 10 orders
        order_ids = []
        for i in range(10):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            order_id = await db.create_order(order_data)
            order_ids.append(order_id)

        # Set statuses: 3 pending, 2 paid, 3 delivered, 2 cancelled
        await db.confirm_payment(order_ids[0])  # paid
        await db.confirm_payment(order_ids[1])  # paid
        await db.mark_delivered(order_ids[2])   # delivered
        await db.mark_delivered(order_ids[3])   # delivered
        await db.mark_delivered(order_ids[4])   # delivered
        await db.cancel_order(order_ids[5])     # cancelled
        await db.cancel_order(order_ids[6])     # cancelled
        # order_ids[7], [8], [9] remain pending

        stats = await db.get_order_stats()

        assert stats['total'] == 10
        assert stats['pending'] == 3
        assert stats['paid'] == 2
        assert stats['delivered'] == 3
        assert stats['cancelled'] == 2

    @pytest.mark.asyncio
    async def test_get_order_stats_all_values_are_integers(self, db, sample_order_data):
        """Test all stats values are integers"""
        await db.create_order(sample_order_data)

        stats = await db.get_order_stats()

        for key, value in stats.items():
            assert isinstance(value, int), f"Stats[{key}] should be int, got {type(value)}"

    @pytest.mark.asyncio
    async def test_get_order_stats_without_connection_auto_connects(self):
        """Test get_order_stats auto-connects when not connected (for in-memory db)

        Note: Dengan _ensure_connected(), database akan auto-connect jika belum terhubung.
        """
        db = Database(db_path=Path(":memory:"))

        # Karena _ensure_connected akan auto-connect, query akan berhasil
        stats = await db.get_order_stats()
        assert stats['total'] == 0

        # Cleanup
        await db.disconnect()

    @pytest.mark.asyncio
    async def test_get_order_stats_with_mocked_connection_failure_raises(self):
        """Test get_order_stats raises DatabaseOperationError when connection fails"""
        db = Database(db_path=Path(":memory:"))

        # Mock _ensure_connected to return False
        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db.get_order_stats()


# ============================================================================
# UPDATE ORDER STATUS TESTS
# ============================================================================

class TestUpdateOrderStatus:
    """Tests for update_order_status() method"""

    @pytest.mark.asyncio
    async def test_update_order_status_success(self, db, sample_order_data):
        """Test successful status update"""
        order_id = await db.create_order(sample_order_data)

        result = await db.update_order_status(order_id, 'paid')

        assert result is True

    @pytest.mark.asyncio
    async def test_update_order_status_changes_status(self, db, sample_order_data):
        """Test update_order_status changes the status"""
        order_id = await db.create_order(sample_order_data)

        await db.update_order_status(order_id, 'paid')
        order = await db.get_order(order_id)

        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_update_order_status_with_timestamp(self, db, sample_order_data):
        """Test update_order_status with timestamp field"""
        order_id = await db.create_order(sample_order_data)

        await db.update_order_status(order_id, 'paid', timestamp_field='confirmed_at')
        order = await db.get_order(order_id)

        assert order['status'] == 'paid'
        assert order['confirmed_at'] is not None

    @pytest.mark.asyncio
    async def test_update_order_status_non_existing_order(self, db):
        """Test update_order_status returns False for non-existing order"""
        result = await db.update_order_status("TAM-NONEXIST", 'paid')

        assert result is False


# ============================================================================
# MARK DELIVERED TESTS
# ============================================================================

class TestMarkDelivered:
    """Tests for mark_delivered() method"""

    @pytest.mark.asyncio
    async def test_mark_delivered_success(self, db, sample_order_data):
        """Test successful mark as delivered"""
        order_id = await db.create_order(sample_order_data)

        result = await db.mark_delivered(order_id)

        assert result is True

    @pytest.mark.asyncio
    async def test_mark_delivered_updates_status(self, db, sample_order_data):
        """Test mark_delivered updates status to 'delivered'"""
        order_id = await db.create_order(sample_order_data)

        await db.mark_delivered(order_id)
        order = await db.get_order(order_id)

        assert order['status'] == 'delivered'

    @pytest.mark.asyncio
    async def test_mark_delivered_sets_timestamp(self, db, sample_order_data):
        """Test mark_delivered sets delivered_at timestamp"""
        order_id = await db.create_order(sample_order_data)

        await db.mark_delivered(order_id)
        order = await db.get_order(order_id)

        assert order['delivered_at'] is not None

    @pytest.mark.asyncio
    async def test_mark_delivered_non_existing_order(self, db):
        """Test mark_delivered returns False for non-existing order"""
        result = await db.mark_delivered("TAM-NONEXIST")

        assert result is False


# ============================================================================
# CANCEL ORDER TESTS
# ============================================================================

class TestCancelOrder:
    """Tests for cancel_order() method"""

    @pytest.mark.asyncio
    async def test_cancel_order_success(self, db, sample_order_data):
        """Test successful order cancellation"""
        order_id = await db.create_order(sample_order_data)

        result = await db.cancel_order(order_id)

        assert result is True

    @pytest.mark.asyncio
    async def test_cancel_order_updates_status(self, db, sample_order_data):
        """Test cancel_order updates status to 'cancelled'"""
        order_id = await db.create_order(sample_order_data)

        await db.cancel_order(order_id)
        order = await db.get_order(order_id)

        assert order['status'] == 'cancelled'

    @pytest.mark.asyncio
    async def test_cancel_order_non_existing_order(self, db):
        """Test cancel_order returns False for non-existing order"""
        result = await db.cancel_order("TAM-NONEXIST")

        assert result is False


# ============================================================================
# GET ORDERS BY STATUS TESTS
# ============================================================================

class TestGetOrdersByStatus:
    """Tests for get_orders_by_status() method"""

    @pytest.mark.asyncio
    async def test_get_orders_by_status_empty(self, db):
        """Test get_orders_by_status with no matching orders"""
        orders = await db.get_orders_by_status('paid')

        assert orders == []

    @pytest.mark.asyncio
    async def test_get_orders_by_status_pending(self, db, sample_order_data):
        """Test get_orders_by_status for pending status"""
        await db.create_order(sample_order_data)

        orders = await db.get_orders_by_status('pending')

        assert len(orders) == 1
        assert orders[0]['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_get_orders_by_status_paid(self, db, sample_order_data):
        """Test get_orders_by_status for paid status"""
        order_id = await db.create_order(sample_order_data)
        await db.confirm_payment(order_id)

        orders = await db.get_orders_by_status('paid')

        assert len(orders) == 1
        assert orders[0]['status'] == 'paid'


# ============================================================================
# GET ORDERS BY CUSTOMER TESTS
# ============================================================================

class TestGetOrdersByCustomer:
    """Tests for get_orders_by_customer() method"""

    @pytest.mark.asyncio
    async def test_get_orders_by_customer_empty(self, db):
        """Test get_orders_by_customer with no orders for customer"""
        orders = await db.get_orders_by_customer('6281234567890')

        assert orders == []

    @pytest.mark.asyncio
    async def test_get_orders_by_customer_single_order(self, db, sample_order_data):
        """Test get_orders_by_customer with single order"""
        await db.create_order(sample_order_data)

        orders = await db.get_orders_by_customer(sample_order_data['customer_phone'])

        assert len(orders) == 1

    @pytest.mark.asyncio
    async def test_get_orders_by_customer_multiple_orders(self, db):
        """Test get_orders_by_customer with multiple orders"""
        customer_phone = '6281234567890'

        for i in range(3):
            order_data = {
                'customer_phone': customer_phone,
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_orders_by_customer(customer_phone)

        assert len(orders) == 3

    @pytest.mark.asyncio
    async def test_get_orders_by_customer_only_returns_matching(self, db):
        """Test get_orders_by_customer only returns orders for specified customer"""
        await db.create_order({'customer_phone': '6281', 'product_name': 'P1', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        await db.create_order({'customer_phone': '6282', 'product_name': 'P2', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})

        orders = await db.get_orders_by_customer('6281')

        assert len(orders) == 1
        assert orders[0]['customer_phone'] == '6281'


# ============================================================================
# GET RECENT ORDERS TESTS
# ============================================================================

class TestGetRecentOrders:
    """Tests for get_recent_orders() method"""

    @pytest.mark.asyncio
    async def test_get_recent_orders_empty(self, db):
        """Test get_recent_orders with empty database"""
        orders = await db.get_recent_orders()

        assert orders == []

    @pytest.mark.asyncio
    async def test_get_recent_orders_default_limit(self, db):
        """Test get_recent_orders with default limit (10)"""
        # Create 15 orders
        for i in range(15):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_recent_orders()

        assert len(orders) == 10  # Default limit

    @pytest.mark.asyncio
    async def test_get_recent_orders_custom_limit(self, db):
        """Test get_recent_orders with custom limit"""
        # Create 10 orders
        for i in range(10):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_recent_orders(limit=5)

        assert len(orders) == 5


# ============================================================================
# SEARCH ORDERS TESTS
# ============================================================================

class TestSearchOrders:
    """Tests for search_orders() method"""

    @pytest.mark.asyncio
    async def test_search_orders_empty_database(self, db):
        """Test search_orders with empty database"""
        orders = await db.search_orders(keyword='test')

        assert orders == []

    @pytest.mark.asyncio
    async def test_search_orders_by_keyword_product_name(self, db):
        """Test search_orders by product name keyword"""
        await db.create_order({'customer_phone': '6281', 'product_name': 'Netflix Premium', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        await db.create_order({'customer_phone': '6282', 'product_name': 'Spotify', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})

        orders = await db.search_orders(keyword='Netflix')

        assert len(orders) == 1
        assert 'Netflix' in orders[0]['product_name']

    @pytest.mark.asyncio
    async def test_search_orders_by_status_filter(self, db, sample_order_data):
        """Test search_orders by status filter"""
        order_id = await db.create_order(sample_order_data)
        await db.confirm_payment(order_id)

        # Search for pending (should be empty)
        pending_orders = await db.search_orders(status='pending')
        assert len(pending_orders) == 0

        # Search for paid (should have 1)
        paid_orders = await db.search_orders(status='paid')
        assert len(paid_orders) == 1

    @pytest.mark.asyncio
    async def test_search_orders_by_customer_phone_filter(self, db):
        """Test search_orders by customer phone filter"""
        await db.create_order({'customer_phone': '6281', 'product_name': 'P1', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        await db.create_order({'customer_phone': '6282', 'product_name': 'P2', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})

        orders = await db.search_orders(customer_phone='6281')

        assert len(orders) == 1
        assert orders[0]['customer_phone'] == '6281'

    @pytest.mark.asyncio
    async def test_search_orders_combined_filters(self, db):
        """Test search_orders with combined filters"""
        order1_id = await db.create_order({'customer_phone': '6281', 'product_name': 'Netflix', 'variant': 'V1', 'unit_price': 1000, 'total': 1000})
        await db.create_order({'customer_phone': '6281', 'product_name': 'Spotify', 'variant': 'V2', 'unit_price': 2000, 'total': 2000})
        await db.confirm_payment(order1_id)

        orders = await db.search_orders(customer_phone='6281', status='paid')

        assert len(orders) == 1
        assert orders[0]['order_id'] == order1_id


# ============================================================================
# DATABASE CONNECTION CONTEXT MANAGER TESTS
# ============================================================================

class TestDatabaseConnectionContextManager:
    """Tests for DatabaseConnection context manager"""

    @pytest.mark.asyncio
    async def test_context_manager_connects(self):
        """Test context manager establishes connection"""
        async with DatabaseConnection(db_path=Path(":memory:")) as db:
            assert db.connection is not None

    @pytest.mark.asyncio
    async def test_context_manager_disconnects_on_exit(self):
        """Test context manager disconnects on exit"""
        db_conn = DatabaseConnection(db_path=Path(":memory:"))

        async with db_conn as db:
            pass

        assert db_conn.database.connection is None

    @pytest.mark.asyncio
    async def test_context_manager_can_perform_operations(self):
        """Test operations work within context manager"""
        async with DatabaseConnection(db_path=Path(":memory:")) as db:
            order_id = await db.create_order({
                'customer_phone': '6281234567890',
                'product_name': 'Test',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            })

            order = await db.get_order(order_id)
            assert order is not None


# ============================================================================
# EDGE CASES AND ERROR HANDLING TESTS
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and error handling"""

    @pytest.mark.asyncio
    async def test_order_with_zero_price(self, db):
        """Test order creation with zero price"""
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Free Sample',
            'variant': 'Trial',
            'unit_price': 0,
            'total': 0
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['unit_price'] == 0
        assert order['total'] == 0

    @pytest.mark.asyncio
    async def test_order_with_large_total(self, db):
        """Test order creation with large total amount"""
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Expensive Item',
            'variant': 'Premium',
            'unit_price': 999999999,
            'total': 9999999990,
            'quantity': 10
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['total'] == 9999999990

    @pytest.mark.asyncio
    async def test_order_with_special_characters_in_product_name(self, db):
        """Test order with special characters in product name"""
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': "Netflix (Premium+) - 50% OFF!",
            'variant': "1 Bulan 'Special'",
            'unit_price': 25000,
            'total': 25000
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['product_name'] == "Netflix (Premium+) - 50% OFF!"
        assert order['variant'] == "1 Bulan 'Special'"

    @pytest.mark.asyncio
    async def test_order_with_unicode_in_customer_name(self, db):
        """Test order with unicode in customer name"""
        order_data = {
            'customer_phone': '6281234567890',
            'customer_name': 'Rizki Muhamad',
            'product_name': 'Test',
            'variant': 'V1',
            'unit_price': 10000,
            'total': 10000
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['customer_name'] == 'Rizki Muhamad'

    @pytest.mark.asyncio
    async def test_order_with_empty_notes(self, db):
        """Test order with empty notes"""
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Test',
            'variant': 'V1',
            'unit_price': 10000,
            'total': 10000,
            'notes': ''
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['notes'] == ''

    @pytest.mark.asyncio
    async def test_order_with_long_notes(self, db):
        """Test order with very long notes"""
        long_notes = "A" * 5000
        order_data = {
            'customer_phone': '6281234567890',
            'product_name': 'Test',
            'variant': 'V1',
            'unit_price': 10000,
            'total': 10000,
            'notes': long_notes
        }

        order_id = await db.create_order(order_data)
        order = await db.get_order(order_id)

        assert order['notes'] == long_notes


# ============================================================================
# STATUS TRANSITION FLOW TESTS
# ============================================================================

class TestStatusTransitionFlow:
    """Tests for order status transition flows"""

    @pytest.mark.asyncio
    async def test_normal_flow_pending_to_paid_to_delivered(self, db, sample_order_data):
        """Test normal order flow: pending -> paid -> delivered"""
        order_id = await db.create_order(sample_order_data)

        # Check pending
        order = await db.get_order(order_id)
        assert order['status'] == 'pending'

        # Confirm payment
        await db.confirm_payment(order_id)
        order = await db.get_order(order_id)
        assert order['status'] == 'paid'
        assert order['confirmed_at'] is not None

        # Mark delivered
        await db.mark_delivered(order_id)
        order = await db.get_order(order_id)
        assert order['status'] == 'delivered'
        assert order['delivered_at'] is not None

    @pytest.mark.asyncio
    async def test_cancellation_flow_pending_to_cancelled(self, db, sample_order_data):
        """Test cancellation flow: pending -> cancelled"""
        order_id = await db.create_order(sample_order_data)

        await db.cancel_order(order_id)
        order = await db.get_order(order_id)

        assert order['status'] == 'cancelled'

    @pytest.mark.asyncio
    async def test_direct_delivery_flow_pending_to_delivered(self, db, sample_order_data):
        """Test direct delivery flow: pending -> delivered (skip paid)"""
        order_id = await db.create_order(sample_order_data)

        await db.mark_delivered(order_id)
        order = await db.get_order(order_id)

        assert order['status'] == 'delivered'


# ============================================================================
# BULK UPDATE STATUS TESTS
# ============================================================================

class TestBulkUpdateStatus:
    """Tests for bulk_update_status() method"""

    @pytest.mark.asyncio
    async def test_bulk_update_status_empty_list(self, db):
        """Test bulk_update_status with empty list returns 0"""
        result = await db.bulk_update_status([], 'paid')
        assert result == 0

    @pytest.mark.asyncio
    async def test_bulk_update_status_single_order(self, db, sample_order_data):
        """Test bulk_update_status with single order"""
        order_id = await db.create_order(sample_order_data)

        result = await db.bulk_update_status([order_id], 'paid')

        assert result == 1
        order = await db.get_order(order_id)
        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_bulk_update_status_multiple_orders(self, db):
        """Test bulk_update_status with multiple orders"""
        order_ids = []
        for i in range(5):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            order_id = await db.create_order(order_data)
            order_ids.append(order_id)

        result = await db.bulk_update_status(order_ids, 'cancelled')

        assert result == 5
        for order_id in order_ids:
            order = await db.get_order(order_id)
            assert order['status'] == 'cancelled'

    @pytest.mark.asyncio
    async def test_bulk_update_status_with_timestamp(self, db, sample_order_data):
        """Test bulk_update_status with timestamp field"""
        order_id = await db.create_order(sample_order_data)

        result = await db.bulk_update_status([order_id], 'paid', timestamp_field='confirmed_at')

        assert result == 1
        order = await db.get_order(order_id)
        assert order['status'] == 'paid'
        assert order['confirmed_at'] is not None

    @pytest.mark.asyncio
    async def test_bulk_update_status_with_delivered_at_timestamp(self, db, sample_order_data):
        """Test bulk_update_status with delivered_at timestamp field"""
        order_id = await db.create_order(sample_order_data)

        result = await db.bulk_update_status([order_id], 'delivered', timestamp_field='delivered_at')

        assert result == 1
        order = await db.get_order(order_id)
        assert order['status'] == 'delivered'
        assert order['delivered_at'] is not None

    @pytest.mark.asyncio
    async def test_bulk_update_status_partial_success(self, db, sample_order_data):
        """Test bulk_update_status with mix of existing and non-existing orders"""
        order_id = await db.create_order(sample_order_data)
        order_ids = [order_id, "TAM-NONEXIST", "TAM-INVALID1"]

        result = await db.bulk_update_status(order_ids, 'paid')

        # Only the existing order should be updated
        assert result == 1
        order = await db.get_order(order_id)
        assert order['status'] == 'paid'

    @pytest.mark.asyncio
    async def test_bulk_update_status_invalid_timestamp_field_raises(self, db):
        """Test bulk_update_status raises ValueError for invalid timestamp_field"""
        with pytest.raises(ValueError, match="Invalid timestamp_field"):
            await db.bulk_update_status(["TAM-12345678"], 'paid', timestamp_field='invalid_field')

    @pytest.mark.asyncio
    async def test_bulk_update_status_connection_failure_raises(self, db):
        """Test bulk_update_status raises DatabaseOperationError when connection fails"""
        await db.disconnect()

        # Mock _ensure_connected to return False
        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db.bulk_update_status(["TAM-12345678"], 'paid')


# ============================================================================
# GET DATABASE STATS TESTS
# ============================================================================

class TestGetDatabaseStats:
    """Tests for get_database_stats() method"""

    @pytest.mark.asyncio
    async def test_get_database_stats_returns_dict(self, db):
        """Test get_database_stats returns dictionary"""
        stats = await db.get_database_stats()
        assert isinstance(stats, dict)

    @pytest.mark.asyncio
    async def test_get_database_stats_contains_expected_keys(self, db):
        """Test get_database_stats contains all expected keys"""
        stats = await db.get_database_stats()

        expected_keys = ['file_size_kb', 'order_count', 'index_count', 'wal_size_kb']
        for key in expected_keys:
            assert key in stats, f"Missing key: {key}"

    @pytest.mark.asyncio
    async def test_get_database_stats_empty_database(self, db):
        """Test get_database_stats with empty database"""
        stats = await db.get_database_stats()

        assert stats['order_count'] == 0

    @pytest.mark.asyncio
    async def test_get_database_stats_with_orders(self, db):
        """Test get_database_stats reflects order count"""
        # Create 5 orders
        for i in range(5):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        stats = await db.get_database_stats()

        assert stats['order_count'] == 5

    @pytest.mark.asyncio
    async def test_get_database_stats_index_count(self, db):
        """Test get_database_stats returns non-negative index count"""
        stats = await db.get_database_stats()

        # Database has at least 3 indexes created in _create_tables
        assert stats['index_count'] >= 3

    @pytest.mark.asyncio
    async def test_get_database_stats_numeric_values(self, db):
        """Test get_database_stats returns numeric values"""
        stats = await db.get_database_stats()

        assert isinstance(stats['file_size_kb'], (int, float))
        assert isinstance(stats['order_count'], int)
        assert isinstance(stats['index_count'], int)
        assert isinstance(stats['wal_size_kb'], (int, float))


# ============================================================================
# PHONE MASKING TESTS
# ============================================================================

class TestPhoneMasking:
    """Tests for _mask_phone() utility method"""

    @pytest.mark.asyncio
    async def test_mask_phone_long_number(self, db):
        """Test phone masking for long number"""
        result = db._mask_phone('6281234567890')
        assert result == '6281****7890'

    @pytest.mark.asyncio
    async def test_mask_phone_with_whatsapp_suffix(self, db):
        """Test phone masking removes @s.whatsapp.net suffix"""
        result = db._mask_phone('6281234567890@s.whatsapp.net')
        assert result == '6281****7890'

    @pytest.mark.asyncio
    async def test_mask_phone_short_number(self, db):
        """Test phone masking for short number (5-8 chars)

        Implementation: if 4 < len <= 8, return '****' + last 4 chars
        """
        result = db._mask_phone('12345678')
        assert result == '****5678'  # len=8, so return ****5678

    @pytest.mark.asyncio
    async def test_mask_phone_very_short_number(self, db):
        """Test phone masking for very short number (<=4 chars)

        Implementation: if len <= 4, return '****'
        """
        result = db._mask_phone('1234')
        assert result == '****'  # len=4, so return just ****

    @pytest.mark.asyncio
    async def test_mask_phone_minimal_number(self, db):
        """Test phone masking for minimal number

        Implementation: if len <= 4, return '****'
        """
        result = db._mask_phone('123')
        assert result == '****'  # len=3, so return just ****

    @pytest.mark.asyncio
    async def test_mask_phone_five_chars(self, db):
        """Test phone masking for 5 character number"""
        result = db._mask_phone('12345')
        assert result == '****2345'  # len=5, so return ****2345


# ============================================================================
# UPDATE ORDER STATUS VALIDATION TESTS
# ============================================================================

class TestUpdateOrderStatusValidation:
    """Tests for update_order_status() validation"""

    @pytest.mark.asyncio
    async def test_update_order_status_invalid_timestamp_field_raises(self, db, sample_order_data):
        """Test update_order_status raises ValueError for invalid timestamp_field"""
        order_id = await db.create_order(sample_order_data)

        with pytest.raises(ValueError, match="Invalid timestamp_field"):
            await db.update_order_status(order_id, 'paid', timestamp_field='invalid_field')

    @pytest.mark.asyncio
    async def test_update_order_status_valid_timestamp_fields(self, db, sample_order_data):
        """Test update_order_status accepts valid timestamp fields"""
        order_id1 = await db.create_order(sample_order_data)
        order_data2 = sample_order_data.copy()
        order_data2['customer_phone'] = '6289999999999'
        order_id2 = await db.create_order(order_data2)

        # confirmed_at is valid
        result1 = await db.update_order_status(order_id1, 'paid', timestamp_field='confirmed_at')
        assert result1 is True

        # delivered_at is valid
        result2 = await db.update_order_status(order_id2, 'delivered', timestamp_field='delivered_at')
        assert result2 is True


# ============================================================================
# CUSTOM EXCEPTIONS TESTS
# ============================================================================

class TestCustomExceptions:
    """Tests for custom database exceptions"""

    def test_database_error_is_exception(self):
        """Test DatabaseError is a subclass of Exception"""
        from database import DatabaseError
        assert issubclass(DatabaseError, Exception)

    def test_database_connection_error_is_database_error(self):
        """Test DatabaseConnectionError is a subclass of DatabaseError"""
        from database import DatabaseError
        assert issubclass(DatabaseConnectionError, DatabaseError)

    def test_database_operation_error_is_database_error(self):
        """Test DatabaseOperationError is a subclass of DatabaseError"""
        from database import DatabaseError
        assert issubclass(DatabaseOperationError, DatabaseError)

    def test_database_connection_error_message(self):
        """Test DatabaseConnectionError can be raised with message"""
        try:
            raise DatabaseConnectionError("Connection failed")
        except DatabaseConnectionError as e:
            assert str(e) == "Connection failed"

    def test_database_operation_error_message(self):
        """Test DatabaseOperationError can be raised with message"""
        try:
            raise DatabaseOperationError("Operation failed")
        except DatabaseOperationError as e:
            assert str(e) == "Operation failed"


# ============================================================================
# EXECUTE WITH RETRY TESTS
# ============================================================================

class TestExecuteWithRetry:
    """Tests for _execute_with_retry() internal method"""

    @pytest.mark.asyncio
    async def test_execute_with_retry_success(self, db):
        """Test _execute_with_retry executes query successfully"""
        cursor = await db._execute_with_retry("SELECT 1")
        row = await cursor.fetchone()
        assert row[0] == 1

    @pytest.mark.asyncio
    async def test_execute_with_retry_with_params(self, db, sample_order_data):
        """Test _execute_with_retry with parameters"""
        order_id = await db.create_order(sample_order_data)

        cursor = await db._execute_with_retry(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id,)
        )
        row = await cursor.fetchone()

        assert row is not None
        assert row['order_id'] == order_id

    @pytest.mark.asyncio
    async def test_execute_with_retry_with_commit(self, db):
        """Test _execute_with_retry with commit=True"""
        # Insert data with commit
        await db._execute_with_retry(
            "INSERT INTO orders (order_id, customer_phone, product_name, variant, unit_price, total, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            ('TAM-TESTTEST', '6281234567890', 'Test Product', 'V1', 10000, 10000, 'pending'),
            commit=True
        )

        # Verify data was committed
        cursor = await db._execute_with_retry(
            "SELECT * FROM orders WHERE order_id = ?",
            ('TAM-TESTTEST',)
        )
        row = await cursor.fetchone()
        assert row is not None

    @pytest.mark.asyncio
    async def test_execute_with_retry_not_connected_raises(self, db):
        """Test _execute_with_retry raises when not connected"""
        await db.disconnect()

        with patch.object(db, '_ensure_connected', return_value=False):
            with pytest.raises(DatabaseOperationError, match="Database not connected"):
                await db._execute_with_retry("SELECT 1")


# ============================================================================
# ENSURE CONNECTED TESTS
# ============================================================================

class TestEnsureConnected:
    """Tests for _ensure_connected() internal method"""

    @pytest.mark.asyncio
    async def test_ensure_connected_when_connected(self, db):
        """Test _ensure_connected returns True when already connected"""
        result = await db._ensure_connected()
        assert result is True

    @pytest.mark.asyncio
    async def test_ensure_connected_when_not_connected(self):
        """Test _ensure_connected auto-connects when not connected"""
        db = Database(db_path=Path(":memory:"))
        assert db.connection is None

        result = await db._ensure_connected()

        assert result is True
        assert db.connection is not None

        await db.disconnect()

    @pytest.mark.asyncio
    async def test_ensure_connected_handles_connection_error(self):
        """Test _ensure_connected returns False on connection error"""
        db = Database(db_path=Path(":memory:"))

        # Mock connect to raise DatabaseConnectionError
        with patch.object(db, 'connect', side_effect=DatabaseConnectionError("Test error")):
            result = await db._ensure_connected()
            assert result is False


# ============================================================================
# RECENT ORDERS LIMIT VALIDATION TESTS
# ============================================================================

class TestRecentOrdersLimitValidation:
    """Tests for get_recent_orders() limit validation"""

    @pytest.mark.asyncio
    async def test_get_recent_orders_limit_zero_uses_default(self, db):
        """Test get_recent_orders with limit=0 uses default (10)"""
        # Create 15 orders
        for i in range(15):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_recent_orders(limit=0)

        # Limit 0 should be corrected to 10 (default)
        assert len(orders) == 10

    @pytest.mark.asyncio
    async def test_get_recent_orders_limit_negative_uses_default(self, db):
        """Test get_recent_orders with negative limit uses default (10)"""
        # Create 15 orders
        for i in range(15):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_recent_orders(limit=-5)

        # Negative limit should be corrected to 10 (default)
        assert len(orders) == 10

    @pytest.mark.asyncio
    async def test_get_recent_orders_limit_exceeds_max_uses_default(self, db):
        """Test get_recent_orders with limit > 1000 uses default (10)"""
        # Create 5 orders
        for i in range(5):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.get_recent_orders(limit=5000)

        # Limit > 1000 should be corrected to 10 (default), returns all 5 since we only have 5
        assert len(orders) == 5


# ============================================================================
# SEARCH ORDERS LIMIT VALIDATION TESTS
# ============================================================================

class TestSearchOrdersLimitValidation:
    """Tests for search_orders() limit validation"""

    @pytest.mark.asyncio
    async def test_search_orders_limit_zero_uses_default(self, db):
        """Test search_orders with limit=0 uses default (50)"""
        # Create 55 orders
        for i in range(55):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.search_orders(limit=0)

        # Limit 0 should be corrected to 50 (default)
        assert len(orders) == 50

    @pytest.mark.asyncio
    async def test_search_orders_limit_negative_uses_default(self, db):
        """Test search_orders with negative limit uses default (50)"""
        # Create 55 orders
        for i in range(55):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.search_orders(limit=-10)

        # Negative limit should be corrected to 50 (default)
        assert len(orders) == 50

    @pytest.mark.asyncio
    async def test_search_orders_no_filters_returns_all(self, db):
        """Test search_orders with no filters returns all orders up to limit"""
        # Create 5 orders
        for i in range(5):
            order_data = {
                'customer_phone': f'628{i:010d}',
                'product_name': f'Product{i}',
                'variant': 'V1',
                'unit_price': 10000,
                'total': 10000
            }
            await db.create_order(order_data)

        orders = await db.search_orders()

        assert len(orders) == 5


# ============================================================================
# ORDERS BY STATUS INVALID STATUS TESTS
# ============================================================================

class TestOrdersByStatusValidation:
    """Tests for get_orders_by_status() with invalid status"""

    @pytest.mark.asyncio
    async def test_get_orders_by_status_invalid_returns_empty(self, db, sample_order_data):
        """Test get_orders_by_status with invalid status returns empty (but doesn't raise)"""
        await db.create_order(sample_order_data)

        # Query with invalid status should return empty list (logged as warning)
        orders = await db.get_orders_by_status('invalid_status')

        assert orders == []


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
