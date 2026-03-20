#!/usr/bin/env python3
"""
End-to-end test untuk Order Manager dengan Database Integration

Test ini memverifikasi:
1. Database connection
2. Order creation dengan persistence
3. Order retrieval dari database
4. Status updates (confirm_payment, mark_delivered, cancel_order)
5. Statistics
"""
import asyncio
import pytest
import pytest_asyncio
import tempfile
from pathlib import Path

from database import Database
from order_manager import OrderManager
from models import Product

# Configure pytest-asyncio mode
pytestmark = pytest.mark.asyncio(loop_scope="function")


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def sample_product():
    """Sample product untuk testing"""
    return Product(
        name='Netflix',
        variant='1 Bulan',
        price=45000,
        original_price=40000,
        stock=10,
        available=True
    )


@pytest.fixture
def sample_customer():
    """Sample customer phone"""
    return "6281234567890"


@pytest_asyncio.fixture
async def test_db():
    """Create temporary test database"""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_orders.db"
        database = Database(db_path)
        await database.connect()
        yield database
        await database.disconnect()


@pytest_asyncio.fixture
async def order_manager_with_db(test_db, monkeypatch):
    """OrderManager dengan test database"""
    # Patch global db instance
    import order_manager as om_module
    monkeypatch.setattr(om_module, 'db', test_db)

    manager = OrderManager()
    yield manager


# ============================================================================
# DATABASE CONNECTION TESTS
# ============================================================================

class TestDatabaseConnection:
    """Test database connection dan table creation"""

    @pytest.mark.asyncio
    async def test_database_connect(self, test_db):
        """Test database connects successfully"""
        assert test_db.connection is not None

    @pytest.mark.asyncio
    async def test_database_tables_created(self, test_db):
        """Test orders table exists"""
        cursor = await test_db.connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='orders'"
        )
        row = await cursor.fetchone()
        assert row is not None
        assert row['name'] == 'orders'


# ============================================================================
# ORDER CREATION TESTS (dengan database)
# ============================================================================

class TestOrderCreationWithDB:
    """Test order creation dengan database persistence"""

    @pytest.mark.asyncio
    async def test_create_order_success(self, order_manager_with_db, sample_product, sample_customer):
        """Test successful order creation dan persisted ke database"""
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=2,
            customer_name="Test User"
        )

        assert order is not None
        assert order.order_id.startswith('TAM-')
        assert order.customer_phone == sample_customer
        assert order.customer_name == "Test User"
        assert order.product_name == 'Netflix'
        assert order.variant == '1 Bulan'
        assert order.quantity == 2
        assert order.unit_price == 45000
        assert order.total == 90000  # 45000 * 2
        assert order.status == 'pending'

    @pytest.mark.asyncio
    async def test_create_order_stock_validation(self, order_manager_with_db, sample_customer):
        """Test order creation fails if stock insufficient"""
        product_no_stock = Product(
            name='Empty',
            variant='N/A',
            price=10000,
            original_price=9000,
            stock=0,
            available=False
        )

        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=product_no_stock,
            quantity=1
        )

        assert order is None  # Should fail due to no stock

    @pytest.mark.asyncio
    async def test_create_order_quantity_exceeds_stock(self, order_manager_with_db, sample_product, sample_customer):
        """Test order creation fails if quantity > stock"""
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=999  # More than stock (10)
        )

        assert order is None


# ============================================================================
# ORDER RETRIEVAL TESTS
# ============================================================================

class TestOrderRetrievalWithDB:
    """Test order retrieval dari database"""

    @pytest.mark.asyncio
    async def test_get_order_existing(self, order_manager_with_db, sample_product, sample_customer):
        """Test get order by ID"""
        created_order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=1
        )

        retrieved = await order_manager_with_db.get_order(created_order.order_id)

        assert retrieved is not None
        assert retrieved['order_id'] == created_order.order_id
        assert retrieved['customer_phone'] == sample_customer
        assert retrieved['product_name'] == 'Netflix'

    @pytest.mark.asyncio
    async def test_get_order_non_existing(self, order_manager_with_db):
        """Test get non-existing order returns None"""
        order = await order_manager_with_db.get_order("TAM-NOTFOUND")

        assert order is None

    @pytest.mark.asyncio
    async def test_get_customer_orders(self, order_manager_with_db, sample_product, sample_customer):
        """Test get all orders by customer"""
        # Create 3 orders for same customer
        for i in range(3):
            await order_manager_with_db.create_order(
                customer_phone=sample_customer,
                product=sample_product,
                quantity=i + 1
            )

        orders = await order_manager_with_db.get_customer_orders(sample_customer)

        assert len(orders) == 3


# ============================================================================
# ORDER STATUS MANAGEMENT TESTS
# ============================================================================

class TestOrderStatusWithDB:
    """Test order status updates dengan database"""

    @pytest.mark.asyncio
    async def test_confirm_payment(self, order_manager_with_db, sample_product, sample_customer):
        """Test confirm payment updates status to 'paid'"""
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=1
        )

        result = await order_manager_with_db.confirm_payment(order.order_id)

        assert result is True

        # Verify in database
        updated = await order_manager_with_db.get_order(order.order_id)
        assert updated['status'] == 'paid'
        assert updated['confirmed_at'] is not None

    @pytest.mark.asyncio
    async def test_mark_delivered(self, order_manager_with_db, sample_product, sample_customer):
        """Test mark as delivered updates status"""
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=1
        )

        await order_manager_with_db.confirm_payment(order.order_id)
        result = await order_manager_with_db.mark_delivered(order.order_id)

        assert result is True

        updated = await order_manager_with_db.get_order(order.order_id)
        assert updated['status'] == 'delivered'
        assert updated['delivered_at'] is not None

    @pytest.mark.asyncio
    async def test_cancel_order(self, order_manager_with_db, sample_product, sample_customer):
        """Test cancel order updates status"""
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=1
        )

        result = await order_manager_with_db.cancel_order(order.order_id)

        assert result is True

        updated = await order_manager_with_db.get_order(order.order_id)
        assert updated['status'] == 'cancelled'

    @pytest.mark.asyncio
    async def test_status_update_non_existing_order(self, order_manager_with_db):
        """Test status update on non-existing order returns False"""
        result = await order_manager_with_db.confirm_payment("TAM-NOTFOUND")
        assert result is False

        result = await order_manager_with_db.mark_delivered("TAM-NOTFOUND")
        assert result is False

        result = await order_manager_with_db.cancel_order("TAM-NOTFOUND")
        assert result is False


# ============================================================================
# PENDING ORDERS TESTS
# ============================================================================

class TestPendingOrdersWithDB:
    """Test pending orders retrieval"""

    @pytest.mark.asyncio
    async def test_get_pending_orders(self, order_manager_with_db, sample_product):
        """Test get all pending orders"""
        # Create orders for different customers
        for i in range(5):
            await order_manager_with_db.create_order(
                customer_phone=f"628123456789{i}",
                product=sample_product,
                quantity=1
            )

        pending = await order_manager_with_db.get_pending_orders()

        assert len(pending) == 5
        for order in pending:
            assert order['status'] == 'pending'

    @pytest.mark.asyncio
    async def test_get_pending_excludes_paid(self, order_manager_with_db, sample_product):
        """Test get pending excludes paid orders"""
        order1 = await order_manager_with_db.create_order(
            customer_phone="6281111111111",
            product=sample_product,
            quantity=1
        )
        order2 = await order_manager_with_db.create_order(
            customer_phone="6282222222222",
            product=sample_product,
            quantity=1
        )

        # Mark one as paid
        await order_manager_with_db.confirm_payment(order1.order_id)

        pending = await order_manager_with_db.get_pending_orders()

        assert len(pending) == 1
        assert pending[0]['order_id'] == order2.order_id


# ============================================================================
# STATISTICS TESTS
# ============================================================================

class TestOrderStatsWithDB:
    """Test order statistics"""

    @pytest.mark.asyncio
    async def test_get_stats_empty(self, order_manager_with_db):
        """Test stats with no orders"""
        stats = await order_manager_with_db.get_stats()

        assert stats['total'] == 0
        assert stats['pending'] == 0
        assert stats['paid'] == 0
        assert stats['delivered'] == 0
        assert stats['cancelled'] == 0

    @pytest.mark.asyncio
    async def test_get_stats_mixed(self, order_manager_with_db, sample_product):
        """Test stats with mixed order statuses"""
        # Create 5 orders
        orders = []
        for i in range(5):
            order = await order_manager_with_db.create_order(
                customer_phone=f"62812345678{i}",
                product=sample_product,
                quantity=1
            )
            orders.append(order)

        # Update statuses: 2 pending, 1 paid, 1 delivered, 1 cancelled
        await order_manager_with_db.confirm_payment(orders[2].order_id)  # paid
        await order_manager_with_db.confirm_payment(orders[3].order_id)
        await order_manager_with_db.mark_delivered(orders[3].order_id)  # delivered
        await order_manager_with_db.cancel_order(orders[4].order_id)  # cancelled

        stats = await order_manager_with_db.get_stats()

        assert stats['total'] == 5
        assert stats['pending'] == 2  # orders[0], orders[1]
        assert stats['paid'] == 1     # orders[2]
        assert stats['delivered'] == 1 # orders[3]
        assert stats['cancelled'] == 1 # orders[4]


# ============================================================================
# FULL ORDER LIFECYCLE TEST
# ============================================================================

class TestFullOrderLifecycle:
    """Test complete order lifecycle end-to-end"""

    @pytest.mark.asyncio
    async def test_complete_order_flow(self, order_manager_with_db, sample_product, sample_customer):
        """Test: Create -> Pay -> Deliver"""
        # 1. Create order
        order = await order_manager_with_db.create_order(
            customer_phone=sample_customer,
            product=sample_product,
            quantity=2,
            customer_name="Test Customer"
        )

        assert order is not None
        assert order.status == 'pending'
        order_id = order.order_id

        # 2. Verify persisted
        db_order = await order_manager_with_db.get_order(order_id)
        assert db_order is not None
        assert db_order['status'] == 'pending'

        # 3. Confirm payment
        paid = await order_manager_with_db.confirm_payment(order_id)
        assert paid is True

        db_order = await order_manager_with_db.get_order(order_id)
        assert db_order['status'] == 'paid'

        # 4. Mark delivered
        delivered = await order_manager_with_db.mark_delivered(order_id)
        assert delivered is True

        db_order = await order_manager_with_db.get_order(order_id)
        assert db_order['status'] == 'delivered'

        # 5. Check stats
        stats = await order_manager_with_db.get_stats()
        assert stats['delivered'] == 1

        print(f"\n✅ Order {order_id} completed full lifecycle!")
        print(f"   Customer: {sample_customer}")
        print(f"   Product: {sample_product.name} ({sample_product.variant})")
        print(f"   Quantity: 2")
        print(f"   Total: Rp {order.total:,}")


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
