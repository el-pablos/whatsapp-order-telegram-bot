"""
Unit Tests untuk Models (models.py)
Test coverage meliputi:
- Product model validation
- Order model validation
- Status enum validation (pending, paid, delivered, cancelled)
- Order ID pattern validation (TAM-XXXXXXXX)
- Total calculation validation
- Edge cases (invalid status, missing fields)
- ProductListResponse, ProductDetailResponse, OrderRequest, OrderResponse
- HealthResponse model
"""
import os
import sys
from datetime import datetime
from typing import Optional

import pytest
from pydantic import ValidationError

# Set environment variables sebelum import models (untuk config)
os.environ.setdefault("TELEGRAM_API_ID", "12345")
os.environ.setdefault("TELEGRAM_API_HASH", "test_hash_abc123")
os.environ.setdefault("OWNER_PHONE", "6281234567890")

from models import (
    Product,
    ProductListResponse,
    ProductDetailResponse,
    OrderRequest,
    OrderResponse,
    HealthResponse,
    Order,
    OrderStatus,
)


# ============================================================================
# Test Product Model
# ============================================================================
class TestProductModel:
    """Test Product model validation"""

    def test_product_valid_data(self):
        """Product dengan data valid harus berhasil"""
        product = Product(
            name="Netflix Premium",
            variant="1 Bulan",
            original_price=50000,
            price=55000,
            stock=10,
            available=True
        )
        assert product.name == "Netflix Premium"
        assert product.variant == "1 Bulan"
        assert product.original_price == 50000
        assert product.price == 55000
        assert product.stock == 10
        assert product.available is True

    def test_product_name_cannot_be_empty(self):
        """Product name tidak boleh kosong"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="",
                variant="1 Bulan",
                original_price=50000,
                price=55000,
                stock=10
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('name',) for e in errors)

    def test_product_variant_cannot_be_empty(self):
        """Product variant tidak boleh kosong"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="Netflix",
                variant="",
                original_price=50000,
                price=55000,
                stock=10
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('variant',) for e in errors)

    def test_product_original_price_cannot_be_negative(self):
        """Original price tidak boleh negatif"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=-1000,
                price=5000,
                stock=10
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('original_price',) for e in errors)

    def test_product_price_cannot_be_negative(self):
        """Price tidak boleh negatif"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=50000,
                price=-1000,
                stock=10
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('price',) for e in errors)

    def test_product_price_must_be_gte_original(self):
        """Price harus >= original_price (markup applied)"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=50000,
                price=40000,  # Less than original
                stock=10
            )
        errors = exc_info.value.errors()
        assert any('price must be >= original_price' in str(e) for e in errors)

    def test_product_price_equal_to_original_is_valid(self):
        """Price sama dengan original_price adalah valid (no markup)"""
        product = Product(
            name="Netflix",
            variant="1 Bulan",
            original_price=50000,
            price=50000,  # Same as original
            stock=10
        )
        assert product.price == product.original_price

    def test_product_stock_cannot_be_negative(self):
        """Stock tidak boleh negatif"""
        with pytest.raises(ValidationError) as exc_info:
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=50000,
                price=55000,
                stock=-5
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('stock',) for e in errors)

    def test_product_stock_zero_is_valid(self):
        """Stock 0 adalah valid"""
        product = Product(
            name="Netflix",
            variant="1 Bulan",
            original_price=50000,
            price=55000,
            stock=0
        )
        assert product.stock == 0

    def test_product_available_default_true(self):
        """Available default adalah True"""
        product = Product(
            name="Netflix",
            variant="1 Bulan",
            original_price=50000,
            price=55000,
            stock=10
        )
        assert product.available is True

    def test_product_from_raw_with_markup(self):
        """from_raw() harus membuat product dengan markup otomatis"""
        product = Product.from_raw(
            name="Netflix Premium",
            variant="1 Bulan",
            price=50000,
            stock=10,
            markup=5000
        )
        assert product.name == "Netflix Premium"
        assert product.variant == "1 Bulan"
        assert product.original_price == 50000
        assert product.price == 55000  # 50000 + 5000
        assert product.stock == 10
        assert product.available is True

    def test_product_from_raw_default_markup(self):
        """from_raw() dengan default markup (5000)"""
        product = Product.from_raw(
            name="Netflix",
            variant="1 Bulan",
            price=50000,
            stock=10
        )
        assert product.price == 55000  # Default markup 5000

    def test_product_from_raw_zero_stock_unavailable(self):
        """from_raw() harus set available=False jika stock 0"""
        product = Product.from_raw(
            name="Netflix",
            variant="1 Bulan",
            price=50000,
            stock=0
        )
        assert product.available is False

    def test_product_from_raw_positive_stock_available(self):
        """from_raw() harus set available=True jika stock > 0"""
        product = Product.from_raw(
            name="Netflix",
            variant="1 Bulan",
            price=50000,
            stock=1
        )
        assert product.available is True

    def test_product_from_raw_custom_markup(self):
        """from_raw() dengan custom markup"""
        product = Product.from_raw(
            name="Netflix",
            variant="1 Bulan",
            price=50000,
            stock=10,
            markup=10000
        )
        assert product.price == 60000  # 50000 + 10000

    def test_product_from_raw_zero_markup(self):
        """from_raw() dengan zero markup"""
        product = Product.from_raw(
            name="Netflix",
            variant="1 Bulan",
            price=50000,
            stock=10,
            markup=0
        )
        assert product.price == 50000  # No markup


# ============================================================================
# Test ProductListResponse Model
# ============================================================================
class TestProductListResponse:
    """Test ProductListResponse model"""

    def test_product_list_response_valid(self):
        """ProductListResponse dengan data valid"""
        products = [
            Product(name="P1", variant="V1", original_price=10000, price=15000, stock=5),
            Product(name="P2", variant="V2", original_price=20000, price=25000, stock=10),
        ]
        response = ProductListResponse(
            success=True,
            products=products,
            total_products=2,
            updated_at=datetime.now()
        )
        assert response.success is True
        assert len(response.products) == 2
        assert response.total_products == 2

    def test_product_list_response_empty_products(self):
        """ProductListResponse dengan products kosong"""
        response = ProductListResponse(
            success=True,
            products=[],
            total_products=0,
            updated_at=datetime.now()
        )
        assert response.products == []
        assert response.total_products == 0

    def test_product_list_response_requires_all_fields(self):
        """ProductListResponse requires semua field"""
        with pytest.raises(ValidationError):
            ProductListResponse(success=True, products=[])  # Missing total_products, updated_at


# ============================================================================
# Test ProductDetailResponse Model
# ============================================================================
class TestProductDetailResponse:
    """Test ProductDetailResponse model"""

    def test_product_detail_response_success(self):
        """ProductDetailResponse dengan product"""
        product = Product(name="Netflix", variant="1 Bulan", original_price=50000, price=55000, stock=10)
        response = ProductDetailResponse(
            success=True,
            product=product
        )
        assert response.success is True
        assert response.product is not None
        assert response.error is None

    def test_product_detail_response_error(self):
        """ProductDetailResponse dengan error"""
        response = ProductDetailResponse(
            success=False,
            error="Product not found"
        )
        assert response.success is False
        assert response.product is None
        assert response.error == "Product not found"

    def test_product_detail_response_defaults(self):
        """ProductDetailResponse default values"""
        response = ProductDetailResponse(success=True)
        assert response.product is None
        assert response.error is None


# ============================================================================
# Test OrderRequest Model
# ============================================================================
class TestOrderRequest:
    """Test OrderRequest model validation"""

    def test_order_request_valid(self):
        """OrderRequest dengan data valid"""
        request = OrderRequest(
            product="Netflix Premium - 1 Bulan",
            quantity=2,
            customer_name="Budi",
            customer_phone="+6281234567890"
        )
        assert request.product == "Netflix Premium - 1 Bulan"
        assert request.quantity == 2
        assert request.customer_name == "Budi"
        assert request.customer_phone == "+6281234567890"

    def test_order_request_minimal(self):
        """OrderRequest dengan minimal data (product only)"""
        request = OrderRequest(product="Netflix Premium")
        assert request.product == "Netflix Premium"
        assert request.quantity == 1  # Default
        assert request.customer_name is None
        assert request.customer_phone is None

    def test_order_request_product_cannot_be_empty(self):
        """Product field tidak boleh kosong"""
        with pytest.raises(ValidationError) as exc_info:
            OrderRequest(product="")
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('product',) for e in errors)

    def test_order_request_quantity_default_one(self):
        """Quantity default adalah 1"""
        request = OrderRequest(product="Netflix")
        assert request.quantity == 1

    def test_order_request_quantity_must_be_positive(self):
        """Quantity harus >= 1"""
        with pytest.raises(ValidationError) as exc_info:
            OrderRequest(product="Netflix", quantity=0)
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('quantity',) for e in errors)

    def test_order_request_quantity_negative_invalid(self):
        """Quantity negatif tidak valid"""
        with pytest.raises(ValidationError) as exc_info:
            OrderRequest(product="Netflix", quantity=-1)
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('quantity',) for e in errors)

    def test_order_request_phone_valid_formats(self):
        """Phone number formats yang valid"""
        valid_phones = [
            "6281234567890",      # 13 digits
            "+6281234567890",     # 13 digits with +
            "081234567890",       # 12 digits
            "628123456789012",    # 15 digits (max allowed)
        ]
        for phone in valid_phones:
            request = OrderRequest(product="Netflix", customer_phone=phone)
            assert request.customer_phone == phone

    def test_order_request_phone_invalid_format(self):
        """Phone number format yang invalid"""
        invalid_phones = [
            "123",  # Too short (< 10 digits)
            "abcdefghij",  # Non-numeric
            "62-812-3456-7890",  # Contains dashes (pattern requires digits only)
        ]
        for phone in invalid_phones:
            with pytest.raises(ValidationError):
                OrderRequest(product="Netflix", customer_phone=phone)

    def test_order_request_phone_too_long(self):
        """Phone number terlalu panjang (> 15 digits)"""
        with pytest.raises(ValidationError):
            OrderRequest(product="Netflix", customer_phone="1234567890123456")  # 16 digits


# ============================================================================
# Test OrderResponse Model
# ============================================================================
class TestOrderResponse:
    """Test OrderResponse model"""

    def test_order_response_success(self):
        """OrderResponse dengan success"""
        response = OrderResponse(
            success=True,
            order_id="TAM-ABCD1234",
            product="Netflix Premium",
            variant="1 Bulan",
            quantity=2,
            unit_price=55000,
            total=110000,
            qris_url="/static/qris.jpg",
            instructions="Scan QRIS untuk bayar"
        )
        assert response.success is True
        assert response.order_id == "TAM-ABCD1234"
        assert response.total == 110000

    def test_order_response_error(self):
        """OrderResponse dengan error"""
        response = OrderResponse(
            success=False,
            error="Product not found"
        )
        assert response.success is False
        assert response.error == "Product not found"

    def test_order_response_defaults(self):
        """OrderResponse default values"""
        response = OrderResponse(success=True)
        assert response.order_id is None
        assert response.quantity == 1
        assert response.unit_price == 0
        assert response.total == 0
        assert response.qris_url == "/static/qris.jpg"
        assert response.instructions == ""
        assert response.error is None

    def test_order_response_quantity_must_be_positive(self):
        """Quantity harus >= 1"""
        with pytest.raises(ValidationError):
            OrderResponse(success=True, quantity=0)

    def test_order_response_unit_price_cannot_be_negative(self):
        """Unit price tidak boleh negatif"""
        with pytest.raises(ValidationError):
            OrderResponse(success=True, unit_price=-100)

    def test_order_response_total_cannot_be_negative(self):
        """Total tidak boleh negatif"""
        with pytest.raises(ValidationError):
            OrderResponse(success=True, total=-100)


# ============================================================================
# Test HealthResponse Model
# ============================================================================
class TestHealthResponse:
    """Test HealthResponse model"""

    def test_health_response_valid(self):
        """HealthResponse dengan data valid"""
        response = HealthResponse(
            status="healthy",
            telegram_connected=True,
            uptime_seconds=3600.5
        )
        assert response.status == "healthy"
        assert response.telegram_connected is True
        assert response.uptime_seconds == 3600.5
        assert response.version == "1.0.0"  # Default

    def test_health_response_custom_version(self):
        """HealthResponse dengan custom version"""
        response = HealthResponse(
            status="healthy",
            telegram_connected=True,
            uptime_seconds=100.0,
            version="2.0.0"
        )
        assert response.version == "2.0.0"

    def test_health_response_requires_status(self):
        """HealthResponse requires status field"""
        with pytest.raises(ValidationError):
            HealthResponse(telegram_connected=True, uptime_seconds=100.0)


# ============================================================================
# Test Order Model - Core validation
# ============================================================================
class TestOrderModel:
    """Test Order model validation"""

    def test_order_valid_data(self):
        """Order dengan data valid"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            customer_name="Budi Santoso",
            product_name="Netflix Premium",
            variant="1 Bulan",
            quantity=2,
            unit_price=55000,
            total=110000,
            status="pending"
        )
        assert order.order_id == "TAM-ABCD1234"
        assert order.customer_phone == "6281234567890"
        assert order.customer_name == "Budi Santoso"
        assert order.product_name == "Netflix Premium"
        assert order.variant == "1 Bulan"
        assert order.quantity == 2
        assert order.unit_price == 55000
        assert order.total == 110000
        assert order.status == "pending"

    def test_order_minimal_required_fields(self):
        """Order dengan minimal required fields"""
        order = Order(
            order_id="TAM-XYZ98765",
            customer_phone="6289876543210",
            product_name="Spotify",
            variant="Family",
            unit_price=50000,
            total=50000
        )
        assert order.quantity == 1  # Default
        assert order.status == "pending"  # Default
        assert order.customer_name is None
        assert order.notes is None


# ============================================================================
# Test Order ID Pattern Validation
# ============================================================================
class TestOrderIdPattern:
    """Test Order ID pattern validation (TAM-XXXXXXXX)"""

    def test_order_id_valid_pattern(self):
        """Order ID dengan pattern valid TAM-XXXXXXXX"""
        valid_ids = [
            "TAM-ABCD1234",
            "TAM-12345678",
            "TAM-AAAAAAAA",
            "TAM-99999999",
            "TAM-A1B2C3D4",
        ]
        for order_id in valid_ids:
            order = Order(
                order_id=order_id,
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )
            assert order.order_id == order_id

    def test_order_id_invalid_prefix(self):
        """Order ID dengan prefix invalid"""
        invalid_ids = [
            "ORD-ABCD1234",  # Wrong prefix
            "tam-ABCD1234",  # Lowercase prefix
            "TAM_ABCD1234",  # Underscore instead of dash
            "TAMABCD1234",   # No dash
        ]
        for order_id in invalid_ids:
            with pytest.raises(ValidationError) as exc_info:
                Order(
                    order_id=order_id,
                    customer_phone="6281234567890",
                    product_name="Netflix",
                    variant="1 Bulan",
                    unit_price=50000,
                    total=50000
                )
            errors = exc_info.value.errors()
            assert any(e['loc'] == ('order_id',) for e in errors)

    def test_order_id_wrong_length(self):
        """Order ID dengan panjang karakter salah"""
        invalid_ids = [
            "TAM-ABC1234",   # 7 chars (should be 8)
            "TAM-ABCD12345", # 9 chars (should be 8)
            "TAM-ABC",       # Too short
            "TAM-",          # Empty after prefix
        ]
        for order_id in invalid_ids:
            with pytest.raises(ValidationError):
                Order(
                    order_id=order_id,
                    customer_phone="6281234567890",
                    product_name="Netflix",
                    variant="1 Bulan",
                    unit_price=50000,
                    total=50000
                )

    def test_order_id_lowercase_characters_invalid(self):
        """Order ID dengan lowercase characters tidak valid"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-abcd1234",  # Lowercase not allowed
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )

    def test_order_id_special_characters_invalid(self):
        """Order ID dengan special characters tidak valid"""
        invalid_ids = [
            "TAM-ABC!1234",
            "TAM-ABC@1234",
            "TAM-ABC#1234",
            "TAM-ABC 1234",  # Space
        ]
        for order_id in invalid_ids:
            with pytest.raises(ValidationError):
                Order(
                    order_id=order_id,
                    customer_phone="6281234567890",
                    product_name="Netflix",
                    variant="1 Bulan",
                    unit_price=50000,
                    total=50000
                )


# ============================================================================
# Test Order Status Enum Validation
# ============================================================================
class TestOrderStatusValidation:
    """Test Order status enum validation"""

    def test_status_pending_valid(self):
        """Status 'pending' adalah valid"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            status="pending"
        )
        assert order.status == "pending"

    def test_status_paid_valid(self):
        """Status 'paid' adalah valid"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            status="paid"
        )
        assert order.status == "paid"

    def test_status_delivered_valid(self):
        """Status 'delivered' adalah valid"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            status="delivered"
        )
        assert order.status == "delivered"

    def test_status_cancelled_valid(self):
        """Status 'cancelled' adalah valid"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            status="cancelled"
        )
        assert order.status == "cancelled"

    def test_status_invalid_value(self):
        """Status dengan nilai invalid harus ditolak"""
        invalid_statuses = [
            "processing",
            "shipped",
            "completed",
            "refunded",
            "PENDING",  # Case sensitive
            "Paid",
            "",
        ]
        for status in invalid_statuses:
            with pytest.raises(ValidationError) as exc_info:
                Order(
                    order_id="TAM-ABCD1234",
                    customer_phone="6281234567890",
                    product_name="Netflix",
                    variant="1 Bulan",
                    unit_price=50000,
                    total=50000,
                    status=status
                )
            errors = exc_info.value.errors()
            assert any(e['loc'] == ('status',) for e in errors)

    def test_status_default_pending(self):
        """Status default adalah 'pending'"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.status == "pending"


# ============================================================================
# Test Order Total Calculation Validation
# ============================================================================
class TestOrderTotalCalculation:
    """Test Order total calculation validation"""

    def test_total_matches_unit_price_times_quantity(self):
        """Total harus sama dengan unit_price * quantity"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=3,
            unit_price=55000,
            total=165000  # 55000 * 3
        )
        assert order.total == 165000

    def test_total_mismatch_raises_error(self):
        """Total yang tidak sesuai harus raise error"""
        with pytest.raises(ValidationError) as exc_info:
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                quantity=3,
                unit_price=55000,
                total=100000  # Should be 165000
            )
        errors = exc_info.value.errors()
        assert any('total must equal unit_price * quantity' in str(e) for e in errors)

    def test_total_zero_for_zero_price(self):
        """Total 0 valid untuk unit_price 0"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Free Trial",
            variant="7 Days",
            quantity=1,
            unit_price=0,
            total=0
        )
        assert order.total == 0

    def test_total_zero_mismatch_for_non_zero_price(self):
        """Total 0 invalid untuk unit_price > 0"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                quantity=1,
                unit_price=55000,
                total=0  # Should be 55000
            )

    def test_total_single_quantity(self):
        """Total dengan quantity 1"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=1,
            unit_price=55000,
            total=55000
        )
        assert order.total == order.unit_price

    def test_total_large_quantity(self):
        """Total dengan quantity besar"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            quantity=100,
            unit_price=55000,
            total=5500000  # 55000 * 100
        )
        assert order.total == 5500000


# ============================================================================
# Test Order Field Validation (Other Fields)
# ============================================================================
class TestOrderFieldValidation:
    """Test other Order field validations"""

    def test_customer_phone_minimum_length(self):
        """Customer phone harus minimal 10 karakter"""
        with pytest.raises(ValidationError) as exc_info:
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="123456789",  # 9 chars
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )
        errors = exc_info.value.errors()
        assert any(e['loc'] == ('customer_phone',) for e in errors)

    def test_customer_phone_valid_length(self):
        """Customer phone dengan panjang valid"""
        valid_phones = [
            "6281234567",     # 10 chars - minimum
            "62812345678901", # 14 chars
        ]
        for phone in valid_phones:
            order = Order(
                order_id="TAM-ABCD1234",
                customer_phone=phone,
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )
            assert order.customer_phone == phone

    def test_product_name_cannot_be_empty(self):
        """Product name tidak boleh kosong"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )

    def test_variant_cannot_be_empty(self):
        """Variant tidak boleh kosong"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="",
                unit_price=50000,
                total=50000
            )

    def test_quantity_must_be_positive(self):
        """Quantity harus >= 1"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                quantity=0,
                unit_price=50000,
                total=0
            )

    def test_unit_price_cannot_be_negative(self):
        """Unit price tidak boleh negatif"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=-100,
                total=-100
            )

    def test_total_cannot_be_negative(self):
        """Total tidak boleh negatif"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=-100
            )


# ============================================================================
# Test Order Timestamp Fields
# ============================================================================
class TestOrderTimestamps:
    """Test Order timestamp fields"""

    def test_created_at_auto_set(self):
        """created_at harus otomatis diset"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.created_at is not None
        assert isinstance(order.created_at, datetime)

    def test_created_at_can_be_overridden(self):
        """created_at bisa di-override"""
        custom_time = datetime(2024, 1, 15, 10, 30, 0)
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            created_at=custom_time
        )
        assert order.created_at == custom_time

    def test_confirmed_at_default_none(self):
        """confirmed_at default adalah None"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.confirmed_at is None

    def test_confirmed_at_can_be_set(self):
        """confirmed_at bisa diset"""
        confirm_time = datetime(2024, 1, 15, 11, 0, 0)
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            confirmed_at=confirm_time
        )
        assert order.confirmed_at == confirm_time

    def test_delivered_at_default_none(self):
        """delivered_at default adalah None"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.delivered_at is None

    def test_delivered_at_can_be_set(self):
        """delivered_at bisa diset"""
        deliver_time = datetime(2024, 1, 15, 12, 0, 0)
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            delivered_at=deliver_time
        )
        assert order.delivered_at == deliver_time


# ============================================================================
# Test Order Optional Fields
# ============================================================================
class TestOrderOptionalFields:
    """Test Order optional fields"""

    def test_customer_name_optional(self):
        """Customer name adalah optional"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.customer_name is None

    def test_customer_name_can_be_set(self):
        """Customer name bisa diset"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            customer_name="Budi Santoso",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.customer_name == "Budi Santoso"

    def test_notes_optional(self):
        """Notes adalah optional"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        assert order.notes is None

    def test_notes_can_be_set(self):
        """Notes bisa diset"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            notes="Urgent delivery"
        )
        assert order.notes == "Urgent delivery"


# ============================================================================
# Test Order JSON Serialization
# ============================================================================
class TestOrderJsonSerialization:
    """Test Order JSON serialization"""

    def test_order_json_serialization(self):
        """Order harus bisa di-serialize ke JSON"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        json_data = order.model_dump_json()
        assert "TAM-ABCD1234" in json_data
        assert "Netflix" in json_data

    def test_order_datetime_serialization(self):
        """Datetime harus di-serialize ke ISO format"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            created_at=datetime(2024, 1, 15, 10, 30, 0)
        )
        data = order.model_dump()
        # created_at should be datetime object in dict
        assert isinstance(data["created_at"], datetime)


# ============================================================================
# Test Edge Cases
# ============================================================================
class TestEdgeCases:
    """Test edge cases dan boundary conditions"""

    def test_product_unicode_name(self):
        """Product dengan nama unicode"""
        product = Product(
            name="Netflix Premium",
            variant="1 Bulan",
            original_price=50000,
            price=55000,
            stock=10
        )
        assert product.name == "Netflix Premium"

    def test_order_very_long_notes(self):
        """Order dengan notes sangat panjang"""
        long_notes = "A" * 10000
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Netflix",
            variant="1 Bulan",
            unit_price=50000,
            total=50000,
            notes=long_notes
        )
        assert len(order.notes) == 10000

    def test_order_whitespace_in_product_name(self):
        """Order dengan whitespace di product name"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="  Netflix Premium  ",  # With spaces
            variant="1 Bulan",
            unit_price=50000,
            total=50000
        )
        # Pydantic doesn't strip by default
        assert order.product_name == "  Netflix Premium  "

    def test_product_large_price(self):
        """Product dengan harga sangat besar"""
        product = Product(
            name="Premium Package",
            variant="Lifetime",
            original_price=999999999,
            price=1000000000,
            stock=1
        )
        assert product.price == 1000000000

    def test_product_large_stock(self):
        """Product dengan stock sangat besar"""
        product = Product(
            name="Digital Item",
            variant="Unlimited",
            original_price=10000,
            price=15000,
            stock=999999999
        )
        assert product.stock == 999999999

    def test_order_quantity_large(self):
        """Order dengan quantity sangat besar"""
        order = Order(
            order_id="TAM-ABCD1234",
            customer_phone="6281234567890",
            product_name="Bulk Item",
            variant="Pack",
            quantity=1000,
            unit_price=1000,
            total=1000000  # 1000 * 1000
        )
        assert order.quantity == 1000
        assert order.total == 1000000


# ============================================================================
# Test Missing Required Fields
# ============================================================================
class TestMissingRequiredFields:
    """Test validation untuk required fields yang hilang"""

    def test_product_missing_name(self):
        """Product tanpa name harus error"""
        with pytest.raises(ValidationError):
            Product(
                variant="1 Bulan",
                original_price=50000,
                price=55000,
                stock=10
            )

    def test_product_missing_variant(self):
        """Product tanpa variant harus error"""
        with pytest.raises(ValidationError):
            Product(
                name="Netflix",
                original_price=50000,
                price=55000,
                stock=10
            )

    def test_product_missing_original_price(self):
        """Product tanpa original_price harus error"""
        with pytest.raises(ValidationError):
            Product(
                name="Netflix",
                variant="1 Bulan",
                price=55000,
                stock=10
            )

    def test_product_missing_price(self):
        """Product tanpa price harus error"""
        with pytest.raises(ValidationError):
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=50000,
                stock=10
            )

    def test_product_missing_stock(self):
        """Product tanpa stock harus error"""
        with pytest.raises(ValidationError):
            Product(
                name="Netflix",
                variant="1 Bulan",
                original_price=50000,
                price=55000
            )

    def test_order_missing_order_id(self):
        """Order tanpa order_id harus error"""
        with pytest.raises(ValidationError):
            Order(
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )

    def test_order_missing_customer_phone(self):
        """Order tanpa customer_phone harus error"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )

    def test_order_missing_product_name(self):
        """Order tanpa product_name harus error"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                variant="1 Bulan",
                unit_price=50000,
                total=50000
            )

    def test_order_missing_variant(self):
        """Order tanpa variant harus error"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                unit_price=50000,
                total=50000
            )

    def test_order_missing_unit_price(self):
        """Order tanpa unit_price harus error"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                total=50000
            )

    def test_order_missing_total(self):
        """Order tanpa total harus error"""
        with pytest.raises(ValidationError):
            Order(
                order_id="TAM-ABCD1234",
                customer_phone="6281234567890",
                product_name="Netflix",
                variant="1 Bulan",
                unit_price=50000
            )
