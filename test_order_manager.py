#!/usr/bin/env python3
"""
Unit tests for OrderManager module

Test Coverage:
- Order ID generation (format and uniqueness)
- Order creation with database persistence
- Order retrieval (by ID, by customer phone)
- Order status management (paid, delivered, cancelled)
- Pending order management
- Order statistics
- Edge cases (non-existent orders, multiple orders per customer)
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from order_manager import OrderManager
from models import Product, Order


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def order_manager():
    """Fresh OrderManager instance for each test"""
    return OrderManager()


@pytest.fixture
def sample_product():
    """Sample product for testing"""
    return Product(
        name='Netflix',
        variant='1 Bulan',
        price=45000,
        original_price=40000,
        stock=10,
        available=True
    )


@pytest.fixture
def sample_product_expensive():
    """Higher priced product for testing calculations"""
    return Product(
        name='Spotify',
        variant='1 Tahun',
        price=150000,
        original_price=145000,
        stock=5,
        available=True
    )


@pytest.fixture
def sample_product_low_stock():
    """Product with low stock for stock validation tests"""
    return Product(
        name='Disney+',
        variant='1 Bulan',
        price=50000,
        original_price=45000,
        stock=1,
        available=True
    )


@pytest.fixture
def sample_product_out_of_stock():
    """Product with no stock"""
    return Product(
        name='HBO Max',
        variant='1 Bulan',
        price=60000,
        original_price=55000,
        stock=0,
        available=False
    )


@pytest.fixture
def sample_customer_phone():
    """Sample customer WhatsApp phone"""
    return "6281234567890"


@pytest.fixture
def sample_customer_phone_2():
    """Second customer WhatsApp phone"""
    return "6289876543210"


@pytest.fixture
def mock_db_order_dict():
    """Mock order dictionary as returned from database"""
    return {
        'id': 1,
        'order_id': 'TAM-ABCD1234',
        'customer_phone': '6281234567890',
        'customer_name': 'John Doe',
        'product_name': 'Netflix',
        'variant': '1 Bulan',
        'quantity': 1,
        'unit_price': 45000,
        'total': 45000,
        'status': 'pending',
        'created_at': '2026-03-21T10:00:00',
        'confirmed_at': None,
        'delivered_at': None,
        'notes': None
    }


# ============================================================================
# ORDER ID GENERATION TESTS
# ============================================================================

class TestOrderIdGeneration:
    """Tests for order ID generation"""

    def test_order_id_format_prefix(self, order_manager):
        """Test order ID starts with TAM- prefix"""
        order_id = order_manager.generate_order_id()
        assert order_id.startswith('TAM-'), f"Order ID should start with 'TAM-', got: {order_id}"

    def test_order_id_format_length(self, order_manager):
        """Test order ID has correct total length (TAM- + 8 chars = 12)"""
        order_id = order_manager.generate_order_id()
        assert len(order_id) == 12, f"Order ID should be 12 chars, got: {len(order_id)}"

    def test_order_id_format_uppercase(self, order_manager):
        """Test order ID suffix is uppercase"""
        order_id = order_manager.generate_order_id()
        suffix = order_id[4:]  # Remove 'TAM-' prefix
        assert suffix.isupper(), f"Order ID suffix should be uppercase, got: {suffix}"

    def test_order_id_format_alphanumeric(self, order_manager):
        """Test order ID suffix is alphanumeric (hex chars)"""
        order_id = order_manager.generate_order_id()
        suffix = order_id[4:]  # Remove 'TAM-' prefix
        assert all(c in '0123456789ABCDEF' for c in suffix), f"Order ID suffix should be hex, got: {suffix}"

    def test_generate_unique_order_ids_100(self, order_manager):
        """Test 100 generated order IDs are all unique"""
        ids = set()
        for _ in range(100):
            order_id = order_manager.generate_order_id()
            ids.add(order_id)

        assert len(ids) == 100, f"Expected 100 unique IDs, got {len(ids)} unique out of 100"

    def test_generate_unique_order_ids_1000(self, order_manager):
        """Test 1000 generated order IDs are all unique (stress test)"""
        ids = set()
        for _ in range(1000):
            order_id = order_manager.generate_order_id()
            ids.add(order_id)

        assert len(ids) == 1000, f"Expected 1000 unique IDs, got {len(ids)} unique out of 1000"


# ============================================================================
# ORDER CREATION TESTS
# ============================================================================

class TestOrderCreation:
    """Tests for order creation with database persistence"""

    @pytest.mark.asyncio
    async def test_create_order_success(self, order_manager, sample_product, sample_customer_phone, mock_db_order_dict):
        """Test successful order creation with valid data"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value=mock_db_order_dict)

            order = await order_manager.create_order(
                sample_customer_phone,
                sample_product,
                1,
                customer_name='John Doe'
            )

            assert order is not None
            assert isinstance(order, Order)
            assert order.customer_phone == sample_customer_phone
            assert order.product_name == sample_product.name
            assert order.quantity == 1
            assert order.status == "pending"

    @pytest.mark.asyncio
    async def test_create_order_total_calculation_single_item(self, order_manager, sample_product, sample_customer_phone):
        """Test total calculation for single quantity"""
        expected_total = sample_product.price * 1  # 45000 * 1

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': 1,
                'unit_price': sample_product.price,
                'total': expected_total,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(sample_customer_phone, sample_product, 1)

            assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    @pytest.mark.asyncio
    async def test_create_order_total_calculation_multiple_items(self, order_manager, sample_product, sample_customer_phone):
        """Test total calculation for multiple quantity"""
        quantity = 5
        expected_total = sample_product.price * quantity  # 45000 * 5 = 225000

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': quantity,
                'unit_price': sample_product.price,
                'total': expected_total,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(sample_customer_phone, sample_product, quantity)

            assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    @pytest.mark.asyncio
    async def test_create_order_total_calculation_expensive_product(self, order_manager, sample_product_expensive, sample_customer_phone):
        """Test total calculation with expensive product"""
        quantity = 2
        expected_total = sample_product_expensive.price * quantity  # 150000 * 2 = 300000

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': sample_product_expensive.name,
                'variant': sample_product_expensive.variant,
                'quantity': quantity,
                'unit_price': sample_product_expensive.price,
                'total': expected_total,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(sample_customer_phone, sample_product_expensive, quantity)

            assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    @pytest.mark.asyncio
    async def test_create_order_stock_validation_insufficient(self, order_manager, sample_product_low_stock, sample_customer_phone):
        """Test order creation fails when stock insufficient"""
        # Try to order 5 when stock is only 1
        order = await order_manager.create_order(sample_customer_phone, sample_product_low_stock, 5)

        assert order is None, "Order should be None when stock is insufficient"

    @pytest.mark.asyncio
    async def test_create_order_out_of_stock(self, order_manager, sample_product_out_of_stock, sample_customer_phone):
        """Test order creation fails when product is out of stock"""
        order = await order_manager.create_order(sample_customer_phone, sample_product_out_of_stock, 1)

        assert order is None, "Order should be None when product is out of stock"

    @pytest.mark.asyncio
    async def test_create_order_database_returns_order_object(self, order_manager, sample_product, sample_customer_phone):
        """Test create_order returns proper Order object"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': 'Test Customer',
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': 1,
                'unit_price': sample_product.price,
                'total': sample_product.price,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(
                sample_customer_phone,
                sample_product,
                1,
                customer_name='Test Customer'
            )

            assert isinstance(order, Order)
            assert order.order_id == 'TAM-ABCD1234'
            assert order.customer_name == 'Test Customer'

    @pytest.mark.asyncio
    async def test_create_order_database_error_returns_none(self, order_manager, sample_product, sample_customer_phone):
        """Test create_order returns None on database error"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(side_effect=Exception("Database error"))

            order = await order_manager.create_order(sample_customer_phone, sample_product, 1)

            assert order is None


# ============================================================================
# ORDER RETRIEVAL TESTS
# ============================================================================

class TestOrderRetrieval:
    """Tests for order retrieval methods"""

    @pytest.mark.asyncio
    async def test_get_order_existing(self, order_manager, mock_db_order_dict):
        """Test getting existing order by ID"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order = AsyncMock(return_value=mock_db_order_dict)

            retrieved_order = await order_manager.get_order('TAM-ABCD1234')

            assert retrieved_order is not None
            assert retrieved_order['order_id'] == 'TAM-ABCD1234'
            mock_db.get_order.assert_called_once_with('TAM-ABCD1234')

    @pytest.mark.asyncio
    async def test_get_order_non_existing(self, order_manager):
        """Test getting non-existing order returns None"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order = AsyncMock(return_value=None)

            retrieved_order = await order_manager.get_order("TAM-NONEXIST")

            assert retrieved_order is None

    @pytest.mark.asyncio
    async def test_get_order_invalid_id_format(self, order_manager):
        """Test getting order with invalid ID format returns None"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order = AsyncMock(return_value=None)

            retrieved_order = await order_manager.get_order("INVALID-FORMAT")

            assert retrieved_order is None

    @pytest.mark.asyncio
    async def test_get_order_empty_string(self, order_manager):
        """Test getting order with empty string returns None"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order = AsyncMock(return_value=None)

            retrieved_order = await order_manager.get_order("")

            assert retrieved_order is None

    @pytest.mark.asyncio
    async def test_get_customer_orders_existing(self, order_manager, sample_customer_phone, mock_db_order_dict):
        """Test getting orders for existing customer"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_orders_by_customer = AsyncMock(return_value=[mock_db_order_dict])

            orders = await order_manager.get_customer_orders(sample_customer_phone)

            assert len(orders) == 1
            assert orders[0]['customer_phone'] == sample_customer_phone

    @pytest.mark.asyncio
    async def test_get_customer_orders_non_existing(self, order_manager):
        """Test getting orders for non-existing customer returns empty list"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_orders_by_customer = AsyncMock(return_value=[])

            orders = await order_manager.get_customer_orders("6280000000000")

            assert orders == []

    @pytest.mark.asyncio
    async def test_get_customer_orders_multiple(self, order_manager, sample_customer_phone):
        """Test getting multiple orders for same customer"""
        mock_orders = [
            {'order_id': 'TAM-AAAA1111', 'customer_phone': sample_customer_phone, 'status': 'pending'},
            {'order_id': 'TAM-BBBB2222', 'customer_phone': sample_customer_phone, 'status': 'paid'},
            {'order_id': 'TAM-CCCC3333', 'customer_phone': sample_customer_phone, 'status': 'delivered'},
        ]

        with patch('order_manager.db') as mock_db:
            mock_db.get_orders_by_customer = AsyncMock(return_value=mock_orders)

            orders = await order_manager.get_customer_orders(sample_customer_phone)

            assert len(orders) == 3


# ============================================================================
# PENDING ORDER MANAGEMENT TESTS
# ============================================================================

class TestPendingOrderManagement:
    """Tests for pending order management"""

    @pytest.mark.asyncio
    async def test_get_pending_orders_success(self, order_manager, mock_db_order_dict):
        """Test getting all pending orders"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_pending_orders = AsyncMock(return_value=[mock_db_order_dict])

            pending_orders = await order_manager.get_pending_orders()

            assert len(pending_orders) == 1
            assert pending_orders[0]['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_get_pending_orders_empty(self, order_manager):
        """Test getting pending orders when none exist"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_pending_orders = AsyncMock(return_value=[])

            pending_orders = await order_manager.get_pending_orders()

            assert pending_orders == []

    @pytest.mark.asyncio
    async def test_get_pending_orders_multiple(self, order_manager):
        """Test getting multiple pending orders"""
        mock_orders = [
            {'order_id': 'TAM-AAAA1111', 'status': 'pending'},
            {'order_id': 'TAM-BBBB2222', 'status': 'pending'},
        ]

        with patch('order_manager.db') as mock_db:
            mock_db.get_pending_orders = AsyncMock(return_value=mock_orders)

            pending_orders = await order_manager.get_pending_orders()

            assert len(pending_orders) == 2


# ============================================================================
# ORDER STATUS MANAGEMENT TESTS
# ============================================================================

class TestOrderStatusManagement:
    """Tests for order status transitions"""

    # Confirm Payment Tests
    @pytest.mark.asyncio
    async def test_confirm_payment_success(self, order_manager):
        """Test confirming payment for order"""
        with patch('order_manager.db') as mock_db:
            mock_db.confirm_payment = AsyncMock(return_value=True)

            result = await order_manager.confirm_payment('TAM-ABCD1234')

            assert result is True
            mock_db.confirm_payment.assert_called_once_with('TAM-ABCD1234')

    @pytest.mark.asyncio
    async def test_confirm_payment_non_existing_order(self, order_manager):
        """Test confirming payment for non-existing order returns False"""
        with patch('order_manager.db') as mock_db:
            mock_db.confirm_payment = AsyncMock(return_value=False)

            result = await order_manager.confirm_payment("TAM-NONEXIST")

            assert result is False

    @pytest.mark.asyncio
    async def test_confirm_payment_database_error(self, order_manager):
        """Test confirm_payment returns False on database error"""
        with patch('order_manager.db') as mock_db:
            mock_db.confirm_payment = AsyncMock(side_effect=Exception("DB Error"))

            result = await order_manager.confirm_payment('TAM-ABCD1234')

            assert result is False

    # Mark as Delivered Tests
    @pytest.mark.asyncio
    async def test_mark_delivered_success(self, order_manager):
        """Test marking order as delivered"""
        with patch('order_manager.db') as mock_db:
            mock_db.mark_delivered = AsyncMock(return_value=True)

            result = await order_manager.mark_delivered('TAM-ABCD1234')

            assert result is True
            mock_db.mark_delivered.assert_called_once_with('TAM-ABCD1234')

    @pytest.mark.asyncio
    async def test_mark_delivered_non_existing_order(self, order_manager):
        """Test marking non-existing order as delivered returns False"""
        with patch('order_manager.db') as mock_db:
            mock_db.mark_delivered = AsyncMock(return_value=False)

            result = await order_manager.mark_delivered("TAM-NONEXIST")

            assert result is False

    @pytest.mark.asyncio
    async def test_mark_delivered_database_error(self, order_manager):
        """Test mark_delivered returns False on database error"""
        with patch('order_manager.db') as mock_db:
            mock_db.mark_delivered = AsyncMock(side_effect=Exception("DB Error"))

            result = await order_manager.mark_delivered('TAM-ABCD1234')

            assert result is False

    # Cancel Order Tests
    @pytest.mark.asyncio
    async def test_cancel_order_success(self, order_manager):
        """Test cancelling order"""
        with patch('order_manager.db') as mock_db:
            mock_db.cancel_order = AsyncMock(return_value=True)

            result = await order_manager.cancel_order('TAM-ABCD1234')

            assert result is True
            mock_db.cancel_order.assert_called_once_with('TAM-ABCD1234')

    @pytest.mark.asyncio
    async def test_cancel_order_non_existing(self, order_manager):
        """Test cancelling non-existing order returns False"""
        with patch('order_manager.db') as mock_db:
            mock_db.cancel_order = AsyncMock(return_value=False)

            result = await order_manager.cancel_order("TAM-NONEXIST")

            assert result is False

    @pytest.mark.asyncio
    async def test_cancel_order_database_error(self, order_manager):
        """Test cancel_order returns False on database error"""
        with patch('order_manager.db') as mock_db:
            mock_db.cancel_order = AsyncMock(side_effect=Exception("DB Error"))

            result = await order_manager.cancel_order('TAM-ABCD1234')

            assert result is False


# ============================================================================
# ORDER STATISTICS TESTS
# ============================================================================

class TestOrderStatistics:
    """Tests for order statistics"""

    @pytest.mark.asyncio
    async def test_get_stats_empty(self, order_manager):
        """Test stats with no orders"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order_stats = AsyncMock(return_value={
                'total': 0,
                'pending': 0,
                'paid': 0,
                'delivered': 0,
                'cancelled': 0
            })

            stats = await order_manager.get_stats()

            assert stats['total'] == 0
            assert stats['pending'] == 0
            assert stats['paid'] == 0
            assert stats['delivered'] == 0
            assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_stats_single_pending(self, order_manager):
        """Test stats with single pending order"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order_stats = AsyncMock(return_value={
                'total': 1,
                'pending': 1,
                'paid': 0,
                'delivered': 0,
                'cancelled': 0
            })

            stats = await order_manager.get_stats()

            assert stats['total'] == 1
            assert stats['pending'] == 1
            assert stats['paid'] == 0
            assert stats['delivered'] == 0

    @pytest.mark.asyncio
    async def test_get_stats_mixed_statuses(self, order_manager):
        """Test stats with orders in different statuses"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order_stats = AsyncMock(return_value={
                'total': 5,
                'pending': 2,
                'paid': 1,
                'delivered': 1,
                'cancelled': 1
            })

            stats = await order_manager.get_stats()

            assert stats['total'] == 5
            assert stats['pending'] == 2
            assert stats['paid'] == 1
            assert stats['delivered'] == 1
            assert stats['cancelled'] == 1

    @pytest.mark.asyncio
    async def test_get_stats_database_error_returns_zeros(self, order_manager):
        """Test stats returns zeros on database error"""
        with patch('order_manager.db') as mock_db:
            mock_db.get_order_stats = AsyncMock(side_effect=Exception("DB Error"))

            stats = await order_manager.get_stats()

            assert stats['total'] == 0
            assert stats['pending'] == 0
            assert stats['paid'] == 0
            assert stats['delivered'] == 0
            assert stats['cancelled'] == 0


# ============================================================================
# EDGE CASE TESTS
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and boundary conditions"""

    @pytest.mark.asyncio
    async def test_multiple_customers_independent_orders(self, order_manager, sample_product, sample_customer_phone, sample_customer_phone_2):
        """Test multiple customers have independent orders"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(side_effect=['TAM-AAAA1111', 'TAM-BBBB2222'])
            mock_db.get_order = AsyncMock(side_effect=[
                {
                    'order_id': 'TAM-AAAA1111',
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product.name,
                    'variant': sample_product.variant,
                    'quantity': 1,
                    'unit_price': sample_product.price,
                    'total': sample_product.price,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:00:00'
                },
                {
                    'order_id': 'TAM-BBBB2222',
                    'customer_phone': sample_customer_phone_2,
                    'customer_name': None,
                    'product_name': sample_product.name,
                    'variant': sample_product.variant,
                    'quantity': 2,
                    'unit_price': sample_product.price,
                    'total': sample_product.price * 2,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:01:00'
                }
            ])

            order1 = await order_manager.create_order(sample_customer_phone, sample_product, 1)
            order2 = await order_manager.create_order(sample_customer_phone_2, sample_product, 2)

            assert order1.order_id != order2.order_id
            assert order1.customer_phone == sample_customer_phone
            assert order2.customer_phone == sample_customer_phone_2

    @pytest.mark.asyncio
    async def test_product_with_zero_price(self, order_manager, sample_customer_phone):
        """Test order with product that has zero price"""
        free_product = Product(
            name='Free Sample',
            variant='Trial',
            price=0,
            original_price=0,
            stock=100,
            available=True
        )

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': free_product.name,
                'variant': free_product.variant,
                'quantity': 5,
                'unit_price': 0,
                'total': 0,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(sample_customer_phone, free_product, 5)

            assert order.total == 0

    @pytest.mark.asyncio
    async def test_very_long_customer_phone(self, order_manager, sample_product):
        """Test order with very long customer phone"""
        long_phone = "628123456789012345678901234567890"

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': long_phone,
                'customer_name': None,
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': 1,
                'unit_price': sample_product.price,
                'total': sample_product.price,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(long_phone, sample_product, 1)

            assert order.customer_phone == long_phone

    @pytest.mark.asyncio
    async def test_product_with_special_characters_in_name(self, order_manager, sample_customer_phone):
        """Test order with product containing special characters"""
        special_product = Product(
            name='Netflix (Premium+)',
            variant='1 Bulan - Promo 50%!',
            price=25000,
            original_price=20000,
            stock=10,
            available=True
        )

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': 'Netflix (Premium+)',
                'variant': '1 Bulan - Promo 50%!',
                'quantity': 1,
                'unit_price': 25000,
                'total': 25000,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })

            order = await order_manager.create_order(sample_customer_phone, special_product, 1)

            assert order.product_name == 'Netflix (Premium+)'
            assert order.variant == '1 Bulan - Promo 50%!'


# ============================================================================
# CONCURRENT OPERATIONS TESTS
# ============================================================================

class TestConcurrentOperations:
    """Tests simulating concurrent-like operations"""

    @pytest.mark.asyncio
    async def test_rapid_order_creation_same_customer(self, order_manager, sample_product, sample_product_expensive, sample_customer_phone):
        """Test rapid order creation from same customer"""
        order_ids = ['TAM-AAAA1111', 'TAM-BBBB2222', 'TAM-CCCC3333']

        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(side_effect=order_ids)
            mock_db.get_order = AsyncMock(side_effect=[
                {
                    'order_id': order_ids[0],
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product.name,
                    'variant': sample_product.variant,
                    'quantity': 1,
                    'unit_price': sample_product.price,
                    'total': sample_product.price,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:00:00'
                },
                {
                    'order_id': order_ids[1],
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product_expensive.name,
                    'variant': sample_product_expensive.variant,
                    'quantity': 2,
                    'unit_price': sample_product_expensive.price,
                    'total': sample_product_expensive.price * 2,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:01:00'
                },
                {
                    'order_id': order_ids[2],
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product.name,
                    'variant': sample_product.variant,
                    'quantity': 3,
                    'unit_price': sample_product.price,
                    'total': sample_product.price * 3,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:02:00'
                }
            ])

            orders = []
            products = [sample_product, sample_product_expensive, sample_product]
            quantities = [1, 2, 3]

            for product, qty in zip(products, quantities):
                order = await order_manager.create_order(sample_customer_phone, product, qty)
                orders.append(order)

            # All orders should be created
            assert len(orders) == 3
            assert all(o is not None for o in orders)

    @pytest.mark.asyncio
    async def test_interleaved_status_changes(self, order_manager):
        """Test interleaved status changes across multiple orders"""
        with patch('order_manager.db') as mock_db:
            mock_db.confirm_payment = AsyncMock(return_value=True)
            mock_db.mark_delivered = AsyncMock(return_value=True)
            mock_db.cancel_order = AsyncMock(return_value=True)

            # Interleaved operations
            result1 = await order_manager.confirm_payment('TAM-AAAA1111')
            result2 = await order_manager.mark_delivered('TAM-BBBB2222')
            result3 = await order_manager.confirm_payment('TAM-CCCC3333')
            result4 = await order_manager.mark_delivered('TAM-AAAA1111')
            result5 = await order_manager.cancel_order('TAM-CCCC3333')

            assert all([result1, result2, result3, result4, result5])


# ============================================================================
# INTEGRATION-LIKE TESTS
# ============================================================================

class TestIntegrationScenarios:
    """Tests for realistic usage scenarios"""

    @pytest.mark.asyncio
    async def test_full_order_lifecycle(self, order_manager, sample_product, sample_customer_phone):
        """Test complete order lifecycle from creation to delivery"""
        with patch('order_manager.db') as mock_db:
            # Setup mocks
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': 2,
                'unit_price': sample_product.price,
                'total': sample_product.price * 2,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })
            mock_db.confirm_payment = AsyncMock(return_value=True)
            mock_db.mark_delivered = AsyncMock(return_value=True)

            # Customer creates order
            order = await order_manager.create_order(sample_customer_phone, sample_product, 2)
            assert order.status == "pending"
            assert order.total == 90000  # 45000 * 2

            # Order is retrievable
            retrieved = await order_manager.get_order(order.order_id)
            assert retrieved is not None

            # Customer pays
            paid = await order_manager.confirm_payment(order.order_id)
            assert paid is True

            # Seller delivers
            delivered = await order_manager.mark_delivered(order.order_id)
            assert delivered is True

    @pytest.mark.asyncio
    async def test_order_cancellation_scenario(self, order_manager, sample_product, sample_customer_phone):
        """Test order cancellation scenario"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(return_value='TAM-ABCD1234')
            mock_db.get_order = AsyncMock(return_value={
                'order_id': 'TAM-ABCD1234',
                'customer_phone': sample_customer_phone,
                'customer_name': None,
                'product_name': sample_product.name,
                'variant': sample_product.variant,
                'quantity': 1,
                'unit_price': sample_product.price,
                'total': sample_product.price,
                'status': 'pending',
                'created_at': '2026-03-21T10:00:00'
            })
            mock_db.cancel_order = AsyncMock(return_value=True)

            # Customer creates order
            order = await order_manager.create_order(sample_customer_phone, sample_product, 1)

            # Customer changes mind
            result = await order_manager.cancel_order(order.order_id)

            assert result is True

    @pytest.mark.asyncio
    async def test_multiple_orders_single_customer_over_time(self, order_manager, sample_product, sample_product_expensive, sample_customer_phone):
        """Test customer making multiple orders over time"""
        with patch('order_manager.db') as mock_db:
            mock_db.create_order = AsyncMock(side_effect=['TAM-AAAA1111', 'TAM-BBBB2222'])
            mock_db.get_order = AsyncMock(side_effect=[
                {
                    'order_id': 'TAM-AAAA1111',
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product.name,
                    'variant': sample_product.variant,
                    'quantity': 1,
                    'unit_price': sample_product.price,
                    'total': sample_product.price,
                    'status': 'pending',
                    'created_at': '2026-03-21T10:00:00'
                },
                {
                    'order_id': 'TAM-BBBB2222',
                    'customer_phone': sample_customer_phone,
                    'customer_name': None,
                    'product_name': sample_product_expensive.name,
                    'variant': sample_product_expensive.variant,
                    'quantity': 1,
                    'unit_price': sample_product_expensive.price,
                    'total': sample_product_expensive.price,
                    'status': 'pending',
                    'created_at': '2026-03-21T11:00:00'
                }
            ])
            mock_db.confirm_payment = AsyncMock(return_value=True)
            mock_db.mark_delivered = AsyncMock(return_value=True)

            # First order - complete cycle
            order1 = await order_manager.create_order(sample_customer_phone, sample_product, 1)
            await order_manager.confirm_payment(order1.order_id)
            await order_manager.mark_delivered(order1.order_id)

            # Second order - new order after first delivered
            order2 = await order_manager.create_order(sample_customer_phone, sample_product_expensive, 1)

            # Both orders created
            assert order1.order_id == 'TAM-AAAA1111'
            assert order2.order_id == 'TAM-BBBB2222'


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
