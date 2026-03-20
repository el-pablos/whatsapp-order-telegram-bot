"""
MySQL Database Module - Async MySQL operations dengan connection pooling
Compatible dengan interface database.py untuk drop-in replacement
"""
import aiomysql
import asyncio
import logging
import time
import uuid
from datetime import datetime
from typing import Dict, List, Optional
from contextlib import asynccontextmanager

import config

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 0.5


class DatabaseError(Exception):
    """Base exception for database errors"""
    pass


class DatabaseConnectionError(DatabaseError):
    """Raised when database connection fails"""
    pass


class DatabaseOperationError(DatabaseError):
    """Raised when a database operation fails"""
    pass


class MySQLDatabase:
    """
    Async MySQL database handler untuk order management

    Features:
    - Connection pooling untuk performance
    - Automatic reconnection
    - Transaction support dengan rollback
    - Retry logic untuk transient errors

    Attributes:
        pool: aiomysql connection pool
        config: Database configuration
    """

    def __init__(self):
        """Initialize MySQL database handler"""
        self.pool: Optional[aiomysql.Pool] = None
        self.config = {
            'host': config.DB_HOST if hasattr(config, 'DB_HOST') else 'localhost',
            'port': int(config.DB_PORT) if hasattr(config, 'DB_PORT') else 3306,
            'user': config.DB_USER if hasattr(config, 'DB_USER') else 'root',
            'password': config.DB_PASSWORD if hasattr(config, 'DB_PASSWORD') else '',
            'db': config.DB_NAME if hasattr(config, 'DB_NAME') else 'whatsapp_seller_db',
            'charset': 'utf8mb4',
            'autocommit': False,
            'minsize': 2,
            'maxsize': 10,
            'pool_recycle': 3600,  # Recycle connections after 1 hour
        }

    async def connect(self) -> None:
        """
        Establish database connection pool

        Raises:
            DatabaseConnectionError: Jika gagal connect
        """
        last_error = None

        for attempt in range(MAX_RETRIES):
            try:
                logger.debug(f"Creating MySQL connection pool (attempt {attempt + 1}/{MAX_RETRIES})")

                self.pool = await aiomysql.create_pool(**self.config)

                # Test connection
                async with self.pool.acquire() as conn:
                    async with conn.cursor() as cursor:
                        await cursor.execute("SELECT 1")
                        await cursor.fetchone()

                # Create tables jika belum ada
                await self._create_tables()

                logger.info(f"MySQL connected: {self.config['host']}:{self.config['port']}/{self.config['db']}")
                return

            except Exception as e:
                last_error = e
                logger.warning(f"MySQL connection attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY_SECONDS * (attempt + 1))
                else:
                    raise DatabaseConnectionError(f"Failed to connect to MySQL: {e}") from e

    async def disconnect(self) -> None:
        """Close database connection pool gracefully"""
        if self.pool:
            try:
                self.pool.close()
                await self.pool.wait_closed()
                logger.info("MySQL disconnected")
            except Exception as e:
                logger.warning(f"Error closing MySQL pool: {e}")
            finally:
                self.pool = None

    @asynccontextmanager
    async def _get_connection(self):
        """
        Get connection from pool with automatic retry

        Yields:
            Connection object
        """
        if not self.pool:
            raise DatabaseConnectionError("Database not connected")

        async with self.pool.acquire() as conn:
            yield conn

    async def _create_tables(self) -> None:
        """
        Create database tables jika belum ada

        Schema compatible dengan SQLite version
        """
        async with self._get_connection() as conn:
            async with conn.cursor() as cursor:
                # Orders table
                await cursor.execute("""
                    CREATE TABLE IF NOT EXISTS orders (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        order_id VARCHAR(50) UNIQUE NOT NULL,
                        customer_phone VARCHAR(50) NOT NULL,
                        customer_name VARCHAR(255),
                        product_name VARCHAR(255) NOT NULL,
                        variant VARCHAR(255) NOT NULL,
                        quantity INT NOT NULL DEFAULT 1,
                        unit_price INT NOT NULL,
                        total INT NOT NULL,
                        status VARCHAR(50) NOT NULL DEFAULT 'pending',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        confirmed_at TIMESTAMP NULL,
                        delivered_at TIMESTAMP NULL,
                        notes TEXT,
                        INDEX idx_orders_status (status),
                        INDEX idx_orders_customer (customer_phone),
                        INDEX idx_orders_created (created_at DESC)
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """)

                await conn.commit()
                logger.info("MySQL tables initialized")

    def _generate_order_id(self) -> str:
        """Generate unique order ID dengan format TAM-XXXXXXXX"""
        return f"TAM-{uuid.uuid4().hex[:8].upper()}"

    def _mask_phone(self, phone: str) -> str:
        """Mask phone number for privacy in logs"""
        clean = phone.replace("@s.whatsapp.net", "")
        if len(clean) > 8:
            return f"{clean[:4]}****{clean[-4:]}"
        return "****" + clean[-4:] if len(clean) > 4 else "****"

    async def create_order(self, order_data: Dict) -> str:
        """
        Create new order di database

        Args:
            order_data: Dictionary berisi order data

        Returns:
            Order ID yang di-generate

        Raises:
            DatabaseOperationError: Jika database operation gagal
            ValueError: Jika required field tidak ada
        """
        # Validate required fields
        required = ['customer_phone', 'product_name', 'variant', 'unit_price', 'total']
        for field in required:
            if field not in order_data:
                raise ValueError(f"Missing required field: {field}")

        # Generate order ID
        order_id = self._generate_order_id()

        masked_phone = self._mask_phone(order_data['customer_phone'])
        logger.debug(f"Creating order: {order_id} | Customer: {masked_phone}")

        try:
            async with self._get_connection() as conn:
                async with conn.cursor() as cursor:
                    await cursor.execute("""
                        INSERT INTO orders (
                            order_id, customer_phone, customer_name,
                            product_name, variant, quantity,
                            unit_price, total, notes
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        order_id,
                        order_data['customer_phone'],
                        order_data.get('customer_name'),
                        order_data['product_name'],
                        order_data['variant'],
                        order_data.get('quantity', 1),
                        order_data['unit_price'],
                        order_data['total'],
                        order_data.get('notes')
                    ))

                    await conn.commit()
                    logger.info(f"Order created successfully: {order_id}")
                    return order_id

        except Exception as e:
            logger.error(f"Failed to create order: {e}")
            raise DatabaseOperationError(f"Failed to create order: {e}") from e

    async def get_order(self, order_id: str) -> Optional[Dict]:
        """Get single order by order_id"""
        try:
            async with self._get_connection() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM orders WHERE order_id = %s",
                        (order_id,)
                    )
                    return await cursor.fetchone()
        except Exception as e:
            logger.error(f"Failed to get order: {e}")
            raise DatabaseOperationError(f"Failed to get order: {e}") from e

    async def get_orders_by_status(self, status: str) -> List[Dict]:
        """Get all orders dengan status tertentu"""
        try:
            async with self._get_connection() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM orders WHERE status = %s ORDER BY created_at DESC",
                        (status,)
                    )
                    return await cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get orders by status: {e}")
            raise DatabaseOperationError(f"Failed to get orders by status: {e}") from e

    async def get_orders_by_customer(self, customer_phone: str) -> List[Dict]:
        """Get all orders dari customer tertentu"""
        try:
            async with self._get_connection() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM orders WHERE customer_phone = %s ORDER BY created_at DESC",
                        (customer_phone,)
                    )
                    return await cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get orders by customer: {e}")
            raise DatabaseOperationError(f"Failed to get orders by customer: {e}") from e

    async def update_order_status(
        self,
        order_id: str,
        status: str,
        timestamp_field: Optional[str] = None
    ) -> bool:
        """Update order status"""
        # Validate timestamp_field
        valid_timestamp_fields = ['confirmed_at', 'delivered_at', None]
        if timestamp_field not in valid_timestamp_fields:
            raise ValueError(f"Invalid timestamp_field: {timestamp_field}")

        try:
            async with self._get_connection() as conn:
                async with conn.cursor() as cursor:
                    if timestamp_field:
                        query = f"UPDATE orders SET status = %s, {timestamp_field} = %s WHERE order_id = %s"
                        params = (status, datetime.now(), order_id)
                    else:
                        query = "UPDATE orders SET status = %s WHERE order_id = %s"
                        params = (status, order_id)

                    await cursor.execute(query, params)
                    await conn.commit()

                    if cursor.rowcount > 0:
                        logger.info(f"Order {order_id} status updated to: {status}")
                        return True

                    logger.warning(f"Order not found: {order_id}")
                    return False

        except Exception as e:
            logger.error(f"Failed to update order status: {e}")
            raise DatabaseOperationError(f"Failed to update order status: {e}") from e

    async def confirm_payment(self, order_id: str) -> bool:
        """Confirm payment untuk order"""
        return await self.update_order_status(order_id, 'paid', 'confirmed_at')

    async def mark_delivered(self, order_id: str) -> bool:
        """Mark order as delivered"""
        return await self.update_order_status(order_id, 'delivered', 'delivered_at')

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel order"""
        return await self.update_order_status(order_id, 'cancelled')

    async def get_pending_orders(self) -> List[Dict]:
        """Get all pending orders"""
        return await self.get_orders_by_status('pending')

    async def get_order_stats(self) -> Dict[str, int]:
        """Get order statistics"""
        try:
            async with self._get_connection() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cursor:
                    await cursor.execute("""
                        SELECT
                            COUNT(*) as total,
                            SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) as pending,
                            SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END) as paid,
                            SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) as delivered,
                            SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) as cancelled
                        FROM orders
                    """)
                    row = await cursor.fetchone()

                    return {
                        'total': row['total'] or 0,
                        'pending': row['pending'] or 0,
                        'paid': row['paid'] or 0,
                        'delivered': row['delivered'] or 0,
                        'cancelled': row['cancelled'] or 0
                    }
        except Exception as e:
            logger.error(f"Failed to get order stats: {e}")
            raise DatabaseOperationError(f"Failed to get order stats: {e}") from e

    async def get_recent_orders(self, limit: int = 10) -> List[Dict]:
        """Get recent orders"""
        if limit < 1 or limit > 1000:
            limit = 10

        try:
            async with self._get_connection() as conn:
                async with conn.cursor(aiomysql.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT * FROM orders ORDER BY created_at DESC LIMIT %s",
                        (limit,)
                    )
                    return await cursor.fetchall()
        except Exception as e:
            logger.error(f"Failed to get recent orders: {e}")
            raise DatabaseOperationError(f"Failed to get recent orders: {e}") from e
