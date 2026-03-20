"""
Order Manager - Handles order state and business logic dengan database persistence
"""
import uuid
import logging
from typing import Optional, Dict, List

from database import db
from models import Product, Order

logger = logging.getLogger(__name__)


class OrderManager:
    """
    Manages order lifecycle dan state dengan SQLite database persistence

    Semua data order disimpan ke database, tidak ada in-memory storage.
    """

    @staticmethod
    def generate_order_id() -> str:
        """
        Generate unique order ID dengan format TAM-XXXXXXXX

        Returns:
            Unique order ID string (contoh: TAM-A1B2C3D4)
        """
        return f"TAM-{uuid.uuid4().hex[:8].upper()}"

    async def create_order(
        self,
        customer_phone: str,
        product: Product,
        quantity: int = 1,
        customer_name: Optional[str] = None
    ) -> Optional[Order]:
        """
        Create new order dengan validasi stok

        Args:
            customer_phone: Nomor WhatsApp customer
            product: Product object yang dipesan
            quantity: Jumlah order (default: 1)
            customer_name: Nama customer (optional)

        Returns:
            Order object jika berhasil, None jika gagal (stok tidak cukup)
        """
        # Validasi stok
        if product.stock < quantity:
            logger.warning(
                f"Stok tidak cukup untuk {product.name} ({product.variant}). "
                f"Diminta: {quantity}, Tersedia: {product.stock}"
            )
            return None

        # Calculate total
        total = product.price * quantity

        # Prepare order data untuk database
        order_data = {
            'customer_phone': customer_phone,
            'customer_name': customer_name,
            'product_name': product.name,
            'variant': product.variant,
            'quantity': quantity,
            'unit_price': product.price,
            'total': total
        }

        try:
            # Create order di database
            order_id = await db.create_order(order_data)

            # Get full order data untuk return
            order_dict = await db.get_order(order_id)

            if order_dict:
                order = Order(
                    order_id=order_dict['order_id'],
                    customer_phone=order_dict['customer_phone'],
                    customer_name=order_dict.get('customer_name'),
                    product_name=order_dict['product_name'],
                    variant=order_dict['variant'],
                    quantity=order_dict['quantity'],
                    unit_price=order_dict['unit_price'],
                    total=order_dict['total'],
                    status=order_dict['status'],
                    created_at=order_dict.get('created_at')
                )

                logger.info(
                    f"Order created: {order_id} - "
                    f"{quantity}x {product.name} ({product.variant}) "
                    f"untuk {customer_phone}"
                )

                return order

            return None

        except Exception as e:
            logger.error(f"Failed to create order: {e}")
            return None

    async def get_order(self, order_id: str) -> Optional[Dict]:
        """
        Get order by ID

        Args:
            order_id: Order ID (format: TAM-XXXXXXXX)

        Returns:
            Order dictionary atau None jika tidak ditemukan
        """
        try:
            return await db.get_order(order_id)
        except Exception as e:
            logger.error(f"Failed to get order {order_id}: {e}")
            return None

    async def confirm_payment(self, order_id: str) -> bool:
        """
        Confirm payment untuk order (set status = paid)

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil, False jika gagal
        """
        try:
            result = await db.confirm_payment(order_id)
            if result:
                logger.info(f"Payment confirmed for order: {order_id}")
            return result
        except Exception as e:
            logger.error(f"Failed to confirm payment for {order_id}: {e}")
            return False

    async def mark_delivered(self, order_id: str) -> bool:
        """
        Mark order as delivered

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil, False jika gagal
        """
        try:
            result = await db.mark_delivered(order_id)
            if result:
                logger.info(f"Order delivered: {order_id}")
            return result
        except Exception as e:
            logger.error(f"Failed to mark delivered for {order_id}: {e}")
            return False

    async def cancel_order(self, order_id: str) -> bool:
        """
        Cancel order

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil, False jika gagal
        """
        try:
            result = await db.cancel_order(order_id)
            if result:
                logger.info(f"Order cancelled: {order_id}")
            return result
        except Exception as e:
            logger.error(f"Failed to cancel order {order_id}: {e}")
            return False

    async def get_pending_orders(self) -> List[Dict]:
        """
        Get all pending orders

        Returns:
            List of pending order dictionaries
        """
        try:
            return await db.get_pending_orders()
        except Exception as e:
            logger.error(f"Failed to get pending orders: {e}")
            return []

    async def get_customer_orders(self, customer_phone: str) -> List[Dict]:
        """
        Get all orders dari customer tertentu

        Args:
            customer_phone: Nomor WhatsApp customer

        Returns:
            List of order dictionaries
        """
        try:
            return await db.get_orders_by_customer(customer_phone)
        except Exception as e:
            logger.error(f"Failed to get orders for {customer_phone}: {e}")
            return []

    async def get_stats(self) -> Dict[str, int]:
        """
        Get order statistics

        Returns:
            Dictionary dengan count per status:
            {
                'total': int,
                'pending': int,
                'paid': int,
                'delivered': int,
                'cancelled': int
            }
        """
        try:
            return await db.get_order_stats()
        except Exception as e:
            logger.error(f"Failed to get order stats: {e}")
            return {
                'total': 0,
                'pending': 0,
                'paid': 0,
                'delivered': 0,
                'cancelled': 0
            }


# Singleton instance
order_manager = OrderManager()
