"""
Pydantic models for WhatsApp Order Bot
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Literal
from datetime import datetime


# Valid order statuses
OrderStatus = Literal['pending', 'paid', 'delivered', 'cancelled']


class Product(BaseModel):
    """Product model with markup price"""
    name: str = Field(..., min_length=1, description="Product name")
    variant: str = Field(..., min_length=1, description="Product variant")
    original_price: int = Field(..., ge=0, description="Harga asli dari @premiumisme_bot")
    price: int = Field(..., ge=0, description="Harga setelah markup +5000")
    stock: int = Field(..., ge=0, description="Available stock")
    available: bool = Field(default=True, description="Whether product is available")

    @field_validator('price')
    @classmethod
    def price_must_be_greater_than_original(cls, v, info):
        """Ensure price >= original_price (markup applied)"""
        if 'original_price' in info.data and v < info.data['original_price']:
            raise ValueError('price must be >= original_price')
        return v

    @classmethod
    def from_raw(cls, name: str, variant: str, price: int, stock: int, markup: int = 5000):
        """Create Product with automatic markup"""
        return cls(
            name=name,
            variant=variant,
            original_price=price,
            price=price + markup,
            stock=stock,
            available=stock > 0
        )


class ProductListResponse(BaseModel):
    """Response for product list endpoint"""
    success: bool
    products: List[Product]
    total_products: int
    updated_at: datetime
    

class ProductDetailResponse(BaseModel):
    """Response for single product detail"""
    success: bool
    product: Optional[Product] = None
    error: Optional[str] = None


class OrderRequest(BaseModel):
    """Request body for creating order"""
    product: str = Field(..., min_length=1, description="Product name with variant")
    quantity: int = Field(default=1, ge=1, description="Order quantity")
    customer_name: Optional[str] = Field(default=None, description="Customer name")
    customer_phone: Optional[str] = Field(default=None, pattern=r'^\+?[0-9]{10,15}$', description="Customer phone number")


class OrderResponse(BaseModel):
    """Response for order creation"""
    success: bool
    order_id: Optional[str] = Field(default=None, description="Order ID format: TAM-XXXXXXXX")
    product: Optional[str] = None
    variant: Optional[str] = None
    quantity: int = Field(default=1, ge=1)
    unit_price: int = Field(default=0, ge=0)
    total: int = Field(default=0, ge=0)
    qris_url: str = "/static/qris.jpg"
    instructions: str = ""
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    telegram_connected: bool
    uptime_seconds: float
    version: str = "1.0.0"


class Order(BaseModel):
    """Order model untuk tracking pesanan"""
    order_id: str = Field(..., pattern=r'^TAM-[A-Z0-9]{8}$', description="Order ID format: TAM-XXXXXXXX")
    customer_phone: str = Field(..., min_length=10, description="Customer WhatsApp number")
    customer_name: Optional[str] = Field(default=None, description="Customer name")
    product_name: str = Field(..., min_length=1, description="Product name")
    variant: str = Field(..., min_length=1, description="Product variant")
    quantity: int = Field(default=1, ge=1, description="Order quantity")
    unit_price: int = Field(..., ge=0, description="Price per unit")
    total: int = Field(..., ge=0, description="Total price (unit_price * quantity)")
    status: OrderStatus = Field(default='pending', description="Order status: pending, paid, delivered, cancelled")
    created_at: Optional[datetime] = Field(default_factory=datetime.now, description="Order creation timestamp")
    confirmed_at: Optional[datetime] = Field(default=None, description="Payment confirmation timestamp")
    delivered_at: Optional[datetime] = Field(default=None, description="Delivery timestamp")
    notes: Optional[str] = Field(default=None, description="Additional notes")

    @field_validator('total')
    @classmethod
    def validate_total(cls, v, info):
        """Validate total matches unit_price * quantity"""
        if 'unit_price' in info.data and 'quantity' in info.data:
            expected = info.data['unit_price'] * info.data['quantity']
            if v != expected:
                raise ValueError(f'total must equal unit_price * quantity ({expected})')
        return v

    class Config:
        """Pydantic config"""
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }
