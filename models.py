"""
Pydantic models for WhatsApp Order Bot
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class Product(BaseModel):
    """Product model with markup price"""
    name: str
    variant: str
    original_price: int  # Harga asli dari @premiumisme_bot
    price: int  # Harga setelah markup +5000
    stock: int
    available: bool = True
    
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
    product: str
    quantity: int = 1
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None


class OrderResponse(BaseModel):
    """Response for order creation"""
    success: bool
    order_id: Optional[str] = None
    product: Optional[str] = None
    variant: Optional[str] = None
    quantity: int = 1
    unit_price: int = 0
    total: int = 0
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
    order_id: str
    customer_phone: str
    customer_name: Optional[str] = None
    product_name: str
    variant: str
    quantity: int = 1
    unit_price: int
    total: int
    status: str = "pending"  # pending, paid, delivered, cancelled
    created_at: Optional[datetime] = None
    confirmed_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    notes: Optional[str] = None
