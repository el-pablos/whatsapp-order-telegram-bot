#!/usr/bin/env python3
"""
Unit tests for OrderManager module

Test Coverage:
- Order ID generation (format and uniqueness)
- Order creation (success, with various quantities)
- Order retrieval (by ID, by customer JID)
- Order status management (paid, delivered, cancelled)
- Pending order management (get, clear)
- Order summary statistics
- Edge cases (non-existent orders, multiple orders per customer)
"""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

from order_manager import OrderManager, Order
from models import Product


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
def sample_customer_jid():
    """Sample customer WhatsApp JID"""
    return "6281234567890@s.whatsapp.net"


@pytest.fixture
def sample_customer_jid_2():
    """Second customer WhatsApp JID"""
    return "6289876543210@s.whatsapp.net"


# ============================================================================
# ORDER ID GENERATION TESTS
# ============================================================================

class TestOrderIdGeneration:
    """Tests for order ID generation"""

    def test_order_id_format_prefix(self, order_manager, sample_product, sample_customer_jid):
        """Test order ID starts with TAM- prefix"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        assert order.order_id.startswith('TAM-'), f"Order ID should start with 'TAM-', got: {order.order_id}"

    def test_order_id_format_length(self, order_manager, sample_product, sample_customer_jid):
        """Test order ID has correct total length (TAM- + 8 chars = 12)"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        assert len(order.order_id) == 12, f"Order ID should be 12 chars, got: {len(order.order_id)}"

    def test_order_id_format_uppercase(self, order_manager, sample_product, sample_customer_jid):
        """Test order ID suffix is uppercase"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        suffix = order.order_id[4:]  # Remove 'TAM-' prefix
        assert suffix.isupper(), f"Order ID suffix should be uppercase, got: {suffix}"

    def test_order_id_format_alphanumeric(self, order_manager, sample_product, sample_customer_jid):
        """Test order ID suffix is alphanumeric (hex chars)"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        suffix = order.order_id[4:]  # Remove 'TAM-' prefix
        assert all(c in '0123456789ABCDEF' for c in suffix), f"Order ID suffix should be hex, got: {suffix}"

    def test_generate_unique_order_ids_100(self, order_manager, sample_product):
        """Test 100 generated order IDs are all unique"""
        ids = set()
        for i in range(100):
            customer_jid = f"628{i:010d}@s.whatsapp.net"
            order = order_manager.create_order(customer_jid, sample_product, 1)
            ids.add(order.order_id)

        assert len(ids) == 100, f"Expected 100 unique IDs, got {len(ids)} unique out of 100"

    def test_generate_unique_order_ids_1000(self, order_manager, sample_product):
        """Test 1000 generated order IDs are all unique (stress test)"""
        ids = set()
        for i in range(1000):
            customer_jid = f"628{i:010d}@s.whatsapp.net"
            order = order_manager.create_order(customer_jid, sample_product, 1)
            ids.add(order.order_id)

        assert len(ids) == 1000, f"Expected 1000 unique IDs, got {len(ids)} unique out of 1000"


# ============================================================================
# ORDER CREATION TESTS
# ============================================================================

class TestOrderCreation:
    """Tests for order creation"""

    def test_create_order_success(self, order_manager, sample_product, sample_customer_jid):
        """Test successful order creation with valid data"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        assert order is not None
        assert isinstance(order, Order)
        assert order.customer_jid == sample_customer_jid
        assert order.product == sample_product
        assert order.quantity == 1
        assert order.status == "pending"

    def test_create_order_total_calculation_single_item(self, order_manager, sample_product, sample_customer_jid):
        """Test total calculation for single quantity"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        expected_total = sample_product.price * 1  # 45000 * 1

        assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    def test_create_order_total_calculation_multiple_items(self, order_manager, sample_product, sample_customer_jid):
        """Test total calculation for multiple quantity"""
        quantity = 5
        order = order_manager.create_order(sample_customer_jid, sample_product, quantity)
        expected_total = sample_product.price * quantity  # 45000 * 5 = 225000

        assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    def test_create_order_total_calculation_expensive_product(self, order_manager, sample_product_expensive, sample_customer_jid):
        """Test total calculation with expensive product"""
        quantity = 2
        order = order_manager.create_order(sample_customer_jid, sample_product_expensive, quantity)
        expected_total = sample_product_expensive.price * quantity  # 150000 * 2 = 300000

        assert order.total == expected_total, f"Expected total {expected_total}, got {order.total}"

    def test_create_order_stored_in_orders_dict(self, order_manager, sample_product, sample_customer_jid):
        """Test order is stored in orders dictionary"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        assert order.order_id in order_manager.orders
        assert order_manager.orders[order.order_id] == order

    def test_create_order_stored_in_pending_orders(self, order_manager, sample_product, sample_customer_jid):
        """Test order is stored in pending_orders dictionary"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        assert sample_customer_jid in order_manager.pending_orders
        assert order_manager.pending_orders[sample_customer_jid] == order

    def test_create_order_timestamp_set(self, order_manager, sample_product, sample_customer_jid):
        """Test order has created_at timestamp"""
        before = datetime.now()
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        after = datetime.now()

        assert order.created_at is not None
        assert before <= order.created_at <= after

    def test_create_order_replaces_pending_for_same_customer(self, order_manager, sample_product, sample_product_expensive, sample_customer_jid):
        """Test creating new order replaces pending order for same customer"""
        first_order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        second_order = order_manager.create_order(sample_customer_jid, sample_product_expensive, 2)

        # Pending should be the second order
        assert order_manager.pending_orders[sample_customer_jid] == second_order

        # Both orders should still exist in orders dict
        assert first_order.order_id in order_manager.orders
        assert second_order.order_id in order_manager.orders

    def test_create_order_zero_quantity(self, order_manager, sample_product, sample_customer_jid):
        """Test order creation with zero quantity (edge case)"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 0)

        assert order.quantity == 0
        assert order.total == 0

    def test_create_order_large_quantity(self, order_manager, sample_product, sample_customer_jid):
        """Test order creation with large quantity"""
        quantity = 9999
        order = order_manager.create_order(sample_customer_jid, sample_product, quantity)
        expected_total = sample_product.price * quantity

        assert order.quantity == quantity
        assert order.total == expected_total


# ============================================================================
# ORDER RETRIEVAL TESTS
# ============================================================================

class TestOrderRetrieval:
    """Tests for order retrieval methods"""

    def test_get_order_existing(self, order_manager, sample_product, sample_customer_jid):
        """Test getting existing order by ID"""
        created_order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        retrieved_order = order_manager.get_order(created_order.order_id)

        assert retrieved_order is not None
        assert retrieved_order == created_order
        assert retrieved_order.order_id == created_order.order_id

    def test_get_order_non_existing(self, order_manager):
        """Test getting non-existing order returns None"""
        retrieved_order = order_manager.get_order("TAM-NONEXIST")

        assert retrieved_order is None

    def test_get_order_invalid_id_format(self, order_manager):
        """Test getting order with invalid ID format returns None"""
        retrieved_order = order_manager.get_order("INVALID-FORMAT")

        assert retrieved_order is None

    def test_get_order_empty_string(self, order_manager):
        """Test getting order with empty string returns None"""
        retrieved_order = order_manager.get_order("")

        assert retrieved_order is None

    def test_get_pending_order_existing(self, order_manager, sample_product, sample_customer_jid):
        """Test getting pending order for customer"""
        created_order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        pending_order = order_manager.get_pending_order(sample_customer_jid)

        assert pending_order is not None
        assert pending_order == created_order

    def test_get_pending_order_non_existing_customer(self, order_manager):
        """Test getting pending order for non-existing customer returns None"""
        pending_order = order_manager.get_pending_order("6280000000000@s.whatsapp.net")

        assert pending_order is None

    def test_get_pending_order_after_delivery(self, order_manager, sample_product, sample_customer_jid):
        """Test pending order is cleared after delivery"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order_manager.mark_as_delivered(order.order_id)

        pending_order = order_manager.get_pending_order(sample_customer_jid)

        assert pending_order is None


# ============================================================================
# PENDING ORDER MANAGEMENT TESTS
# ============================================================================

class TestPendingOrderManagement:
    """Tests for pending order management"""

    def test_clear_pending_order_existing(self, order_manager, sample_product, sample_customer_jid):
        """Test clearing existing pending order"""
        order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_manager.clear_pending_order(sample_customer_jid)

        assert sample_customer_jid not in order_manager.pending_orders

    def test_clear_pending_order_non_existing(self, order_manager, sample_customer_jid):
        """Test clearing non-existing pending order (should not raise)"""
        # Should not raise any exception
        order_manager.clear_pending_order(sample_customer_jid)

        assert sample_customer_jid not in order_manager.pending_orders

    def test_clear_pending_order_preserves_order_in_orders_dict(self, order_manager, sample_product, sample_customer_jid):
        """Test clearing pending order does not remove order from main dict"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_manager.clear_pending_order(sample_customer_jid)

        assert order.order_id in order_manager.orders


# ============================================================================
# ORDER STATUS MANAGEMENT TESTS
# ============================================================================

class TestOrderStatusManagement:
    """Tests for order status transitions"""

    # Mark as Paid Tests
    def test_mark_as_paid_success(self, order_manager, sample_product, sample_customer_jid):
        """Test marking order as paid"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        result = order_manager.mark_as_paid(order.order_id)

        assert result is True
        assert order.status == "paid"

    def test_mark_as_paid_non_existing_order(self, order_manager):
        """Test marking non-existing order as paid returns False"""
        result = order_manager.mark_as_paid("TAM-NONEXIST")

        assert result is False

    def test_mark_as_paid_preserves_pending(self, order_manager, sample_product, sample_customer_jid):
        """Test marking as paid does not clear pending order"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_manager.mark_as_paid(order.order_id)

        assert sample_customer_jid in order_manager.pending_orders

    # Mark as Delivered Tests
    def test_mark_as_delivered_success(self, order_manager, sample_product, sample_customer_jid):
        """Test marking order as delivered"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        result = order_manager.mark_as_delivered(order.order_id)

        assert result is True
        assert order.status == "delivered"

    def test_mark_as_delivered_non_existing_order(self, order_manager):
        """Test marking non-existing order as delivered returns False"""
        result = order_manager.mark_as_delivered("TAM-NONEXIST")

        assert result is False

    def test_mark_as_delivered_clears_pending(self, order_manager, sample_product, sample_customer_jid):
        """Test marking as delivered clears pending order"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_manager.mark_as_delivered(order.order_id)

        assert sample_customer_jid not in order_manager.pending_orders

    # Cancel Order Tests
    def test_cancel_order_success(self, order_manager, sample_product, sample_customer_jid):
        """Test cancelling order"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        result = order_manager.cancel_order(order.order_id)

        assert result is True
        assert order.status == "cancelled"

    def test_cancel_order_non_existing(self, order_manager):
        """Test cancelling non-existing order returns False"""
        result = order_manager.cancel_order("TAM-NONEXIST")

        assert result is False

    def test_cancel_order_clears_pending(self, order_manager, sample_product, sample_customer_jid):
        """Test cancelling order clears pending order"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_manager.cancel_order(order.order_id)

        assert sample_customer_jid not in order_manager.pending_orders


# ============================================================================
# ORDER STATUS TRANSITION TESTS
# ============================================================================

class TestOrderStatusTransitions:
    """Tests for order status transition flows"""

    def test_status_flow_pending_to_paid_to_delivered(self, order_manager, sample_product, sample_customer_jid):
        """Test normal order flow: pending -> paid -> delivered"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        assert order.status == "pending"

        order_manager.mark_as_paid(order.order_id)
        assert order.status == "paid"

        order_manager.mark_as_delivered(order.order_id)
        assert order.status == "delivered"

    def test_status_flow_pending_to_cancelled(self, order_manager, sample_product, sample_customer_jid):
        """Test cancellation flow: pending -> cancelled"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        assert order.status == "pending"

        order_manager.cancel_order(order.order_id)
        assert order.status == "cancelled"

    def test_status_flow_paid_can_be_delivered(self, order_manager, sample_product, sample_customer_jid):
        """Test paid order can be marked as delivered"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order_manager.mark_as_paid(order.order_id)

        result = order_manager.mark_as_delivered(order.order_id)

        assert result is True
        assert order.status == "delivered"

    def test_status_flow_paid_can_be_cancelled(self, order_manager, sample_product, sample_customer_jid):
        """Test paid order can be cancelled"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order_manager.mark_as_paid(order.order_id)

        result = order_manager.cancel_order(order.order_id)

        assert result is True
        assert order.status == "cancelled"


# ============================================================================
# ORDER SUMMARY TESTS
# ============================================================================

class TestOrderSummary:
    """Tests for order summary generation"""

    def test_get_order_summary_empty(self, order_manager):
        """Test summary with no orders"""
        summary = order_manager.get_order_summary()

        assert "Total: 0" in summary
        assert "Pending: 0" in summary
        assert "Paid: 0" in summary
        assert "Delivered: 0" in summary

    def test_get_order_summary_single_pending(self, order_manager, sample_product, sample_customer_jid):
        """Test summary with single pending order"""
        order_manager.create_order(sample_customer_jid, sample_product, 1)

        summary = order_manager.get_order_summary()

        assert "Total: 1" in summary
        assert "Pending: 1" in summary
        assert "Paid: 0" in summary
        assert "Delivered: 0" in summary

    def test_get_order_summary_mixed_statuses(self, order_manager, sample_product):
        """Test summary with orders in different statuses"""
        # Create 5 orders
        order1 = order_manager.create_order("6281@s.whatsapp.net", sample_product, 1)  # pending
        order2 = order_manager.create_order("6282@s.whatsapp.net", sample_product, 1)  # will be paid
        order3 = order_manager.create_order("6283@s.whatsapp.net", sample_product, 1)  # will be delivered
        order4 = order_manager.create_order("6284@s.whatsapp.net", sample_product, 1)  # will be cancelled
        order5 = order_manager.create_order("6285@s.whatsapp.net", sample_product, 1)  # pending

        order_manager.mark_as_paid(order2.order_id)
        order_manager.mark_as_delivered(order3.order_id)
        order_manager.cancel_order(order4.order_id)

        summary = order_manager.get_order_summary()

        assert "Total: 5" in summary
        assert "Pending: 2" in summary  # order1 and order5
        assert "Paid: 1" in summary     # order2
        assert "Delivered: 1" in summary # order3
        # Cancelled not shown in summary

    def test_get_order_summary_format(self, order_manager):
        """Test summary has correct format with emoji"""
        summary = order_manager.get_order_summary()

        assert summary.startswith("📊 Order Summary:")
        assert "Total:" in summary
        assert "Pending:" in summary
        assert "Paid:" in summary
        assert "Delivered:" in summary


# ============================================================================
# ORDER STRING REPRESENTATION TESTS
# ============================================================================

class TestOrderStringRepresentation:
    """Tests for Order __str__ method"""

    def test_order_str_format(self, order_manager, sample_product, sample_customer_jid):
        """Test order string representation format"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 2)

        order_str = str(order)

        assert order.order_id in order_str
        assert "2x" in order_str
        assert sample_product.name in order_str
        assert sample_product.variant in order_str

    def test_order_str_contains_order_keyword(self, order_manager, sample_product, sample_customer_jid):
        """Test order string starts with 'Order'"""
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        order_str = str(order)

        assert order_str.startswith("Order ")


# ============================================================================
# EDGE CASE TESTS
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and boundary conditions"""

    def test_multiple_customers_independent_pending_orders(self, order_manager, sample_product, sample_customer_jid, sample_customer_jid_2):
        """Test multiple customers have independent pending orders"""
        order1 = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order2 = order_manager.create_order(sample_customer_jid_2, sample_product, 2)

        assert order_manager.get_pending_order(sample_customer_jid) == order1
        assert order_manager.get_pending_order(sample_customer_jid_2) == order2

    def test_clear_one_customer_pending_not_affect_other(self, order_manager, sample_product, sample_customer_jid, sample_customer_jid_2):
        """Test clearing one customer's pending order doesn't affect another"""
        order1 = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order2 = order_manager.create_order(sample_customer_jid_2, sample_product, 2)

        order_manager.clear_pending_order(sample_customer_jid)

        assert sample_customer_jid not in order_manager.pending_orders
        assert order_manager.get_pending_order(sample_customer_jid_2) == order2

    def test_product_with_zero_price(self, order_manager, sample_customer_jid):
        """Test order with product that has zero price"""
        free_product = Product(
            name='Free Sample',
            variant='Trial',
            price=0,
            original_price=0,
            stock=100,
            available=True
        )

        order = order_manager.create_order(sample_customer_jid, free_product, 5)

        assert order.total == 0

    def test_very_long_customer_jid(self, order_manager, sample_product):
        """Test order with very long customer JID"""
        long_jid = "6281234567890123456789012345678901234567890@s.whatsapp.net"

        order = order_manager.create_order(long_jid, sample_product, 1)

        assert order.customer_jid == long_jid
        assert order_manager.get_pending_order(long_jid) == order

    def test_product_with_special_characters_in_name(self, order_manager, sample_customer_jid):
        """Test order with product containing special characters"""
        special_product = Product(
            name='Netflix (Premium+)',
            variant='1 Bulan - Promo 50%!',
            price=25000,
            original_price=20000,
            stock=10,
            available=True
        )

        order = order_manager.create_order(sample_customer_jid, special_product, 1)

        assert order.product.name == 'Netflix (Premium+)'
        assert order.product.variant == '1 Bulan - Promo 50%!'


# ============================================================================
# CONCURRENT OPERATIONS TESTS
# ============================================================================

class TestConcurrentOperations:
    """Tests simulating concurrent-like operations"""

    def test_rapid_order_creation_same_customer(self, order_manager, sample_product, sample_product_expensive, sample_customer_jid):
        """Test rapid order creation from same customer"""
        orders = []
        products = [sample_product, sample_product_expensive, sample_product]

        for i, product in enumerate(products):
            order = order_manager.create_order(sample_customer_jid, product, i + 1)
            orders.append(order)

        # All orders should be stored
        assert len(order_manager.orders) == 3

        # Pending should be the last order
        assert order_manager.get_pending_order(sample_customer_jid) == orders[-1]

    def test_interleaved_status_changes(self, order_manager, sample_product):
        """Test interleaved status changes across multiple orders"""
        order1 = order_manager.create_order("6281@s.whatsapp.net", sample_product, 1)
        order2 = order_manager.create_order("6282@s.whatsapp.net", sample_product, 1)
        order3 = order_manager.create_order("6283@s.whatsapp.net", sample_product, 1)

        # Interleaved operations
        order_manager.mark_as_paid(order1.order_id)
        order_manager.mark_as_delivered(order2.order_id)
        order_manager.mark_as_paid(order3.order_id)
        order_manager.mark_as_delivered(order1.order_id)
        order_manager.cancel_order(order3.order_id)

        assert order1.status == "delivered"
        assert order2.status == "delivered"
        assert order3.status == "cancelled"


# ============================================================================
# INTEGRATION-LIKE TESTS
# ============================================================================

class TestIntegrationScenarios:
    """Tests for realistic usage scenarios"""

    def test_full_order_lifecycle(self, order_manager, sample_product, sample_customer_jid):
        """Test complete order lifecycle from creation to delivery"""
        # Customer creates order
        order = order_manager.create_order(sample_customer_jid, sample_product, 2)
        assert order.status == "pending"
        assert order.total == 90000  # 45000 * 2

        # Order is retrievable
        assert order_manager.get_order(order.order_id) == order
        assert order_manager.get_pending_order(sample_customer_jid) == order

        # Customer pays
        order_manager.mark_as_paid(order.order_id)
        assert order.status == "paid"

        # Seller delivers
        order_manager.mark_as_delivered(order.order_id)
        assert order.status == "delivered"

        # Pending cleared but order still accessible
        assert order_manager.get_pending_order(sample_customer_jid) is None
        assert order_manager.get_order(order.order_id) == order

    def test_order_cancellation_scenario(self, order_manager, sample_product, sample_customer_jid):
        """Test order cancellation scenario"""
        # Customer creates order
        order = order_manager.create_order(sample_customer_jid, sample_product, 1)

        # Customer changes mind
        result = order_manager.cancel_order(order.order_id)

        assert result is True
        assert order.status == "cancelled"
        assert order_manager.get_pending_order(sample_customer_jid) is None

    def test_multiple_orders_single_customer_over_time(self, order_manager, sample_product, sample_product_expensive, sample_customer_jid):
        """Test customer making multiple orders over time"""
        # First order - complete cycle
        order1 = order_manager.create_order(sample_customer_jid, sample_product, 1)
        order_manager.mark_as_paid(order1.order_id)
        order_manager.mark_as_delivered(order1.order_id)

        # Second order - new order after first delivered
        order2 = order_manager.create_order(sample_customer_jid, sample_product_expensive, 1)

        # Verify state
        assert order1.status == "delivered"
        assert order2.status == "pending"
        assert order_manager.get_pending_order(sample_customer_jid) == order2
        assert len(order_manager.orders) == 2


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
