"""
Database Module - SQLite async operations untuk TAM STORE BOT
Menggunakan aiosqlite untuk non-blocking database operations
"""
import aiosqlite
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from config import BASE_DIR

logger = logging.getLogger(__name__)

# Database path
DATABASE_PATH = BASE_DIR / "data" / "orders.db"


class Database:
    """
    Async SQLite database handler untuk order management

    Attributes:
        db_path: Path ke file database SQLite
        connection: Active database connection
    """

    def __init__(self, db_path: Path = DATABASE_PATH):
        """
        Initialize database handler

        Args:
            db_path: Path ke file database (default: data/orders.db)
        """
        self.db_path = db_path
        self.connection: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        """
        Establish database connection dan create tables jika belum ada

        Raises:
            Exception: Jika gagal connect ke database
        """
        try:
            # Ensure directory exists
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

            # Connect dengan row_factory untuk dict-like access
            self.connection = await aiosqlite.connect(self.db_path)
            self.connection.row_factory = aiosqlite.Row

            # Enable foreign keys
            await self.connection.execute("PRAGMA foreign_keys = ON")

            # Create tables
            await self._create_tables()

            logger.info(f"Database connected: {self.db_path}")

        except Exception as e:
            logger.error(f"Failed to connect database: {e}")
            raise

    async def disconnect(self) -> None:
        """Close database connection gracefully"""
        if self.connection:
            await self.connection.close()
            self.connection = None
            logger.info("Database disconnected")

    async def _create_tables(self) -> None:
        """
        Create database tables jika belum ada

        Schema:
        - orders: Tabel utama untuk menyimpan data order
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        # Orders table
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT UNIQUE NOT NULL,
                customer_phone TEXT NOT NULL,
                customer_name TEXT,
                product_name TEXT NOT NULL,
                variant TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                unit_price INTEGER NOT NULL,
                total INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                confirmed_at TIMESTAMP,
                delivered_at TIMESTAMP,
                notes TEXT
            )
        """)

        # Indexes untuk query yang sering digunakan
        await self.connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_orders_status
            ON orders(status)
        """)

        await self.connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_orders_customer
            ON orders(customer_phone)
        """)

        await self.connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_orders_created
            ON orders(created_at DESC)
        """)

        await self.connection.commit()
        logger.info("Database tables initialized")

    def _generate_order_id(self) -> str:
        """
        Generate unique order ID dengan format TAM-XXXXXXXX

        Returns:
            Unique order ID string
        """
        return f"TAM-{uuid.uuid4().hex[:8].upper()}"

    def _row_to_dict(self, row: aiosqlite.Row) -> Dict:
        """
        Convert database row ke dictionary

        Args:
            row: Database row object

        Returns:
            Dictionary representation of row
        """
        return dict(row)

    async def create_order(self, order_data: Dict) -> str:
        """
        Create new order di database

        Args:
            order_data: Dictionary berisi:
                - customer_phone: Nomor WA customer (required)
                - customer_name: Nama customer (optional)
                - product_name: Nama produk (required)
                - variant: Varian produk (required)
                - quantity: Jumlah order (default: 1)
                - unit_price: Harga per unit (required)
                - total: Total harga (required)
                - notes: Catatan tambahan (optional)

        Returns:
            Order ID yang di-generate

        Raises:
            RuntimeError: Jika database tidak connected
            ValueError: Jika required field tidak ada
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        # Validate required fields
        required = ['customer_phone', 'product_name', 'variant', 'unit_price', 'total']
        for field in required:
            if field not in order_data:
                raise ValueError(f"Missing required field: {field}")

        # Generate order ID
        order_id = self._generate_order_id()

        # Insert order
        await self.connection.execute("""
            INSERT INTO orders (
                order_id, customer_phone, customer_name,
                product_name, variant, quantity,
                unit_price, total, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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

        await self.connection.commit()

        logger.info(f"Order created: {order_id}")
        return order_id

    async def get_order(self, order_id: str) -> Optional[Dict]:
        """
        Get single order by order_id

        Args:
            order_id: Order ID (format: TAM-XXXXXXXX)

        Returns:
            Order dictionary atau None jika tidak ditemukan
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        cursor = await self.connection.execute(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id,)
        )

        row = await cursor.fetchone()

        if row:
            return self._row_to_dict(row)
        return None

    async def get_orders_by_status(self, status: str) -> List[Dict]:
        """
        Get all orders dengan status tertentu

        Args:
            status: Order status (pending, paid, delivered, cancelled)

        Returns:
            List of order dictionaries
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        cursor = await self.connection.execute(
            "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
            (status,)
        )

        rows = await cursor.fetchall()
        return [self._row_to_dict(row) for row in rows]

    async def get_orders_by_customer(self, customer_phone: str) -> List[Dict]:
        """
        Get all orders dari customer tertentu

        Args:
            customer_phone: Nomor WhatsApp customer

        Returns:
            List of order dictionaries
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        cursor = await self.connection.execute(
            "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC",
            (customer_phone,)
        )

        rows = await cursor.fetchall()
        return [self._row_to_dict(row) for row in rows]

    async def update_order_status(
        self,
        order_id: str,
        status: str,
        timestamp_field: Optional[str] = None
    ) -> bool:
        """
        Update order status

        Args:
            order_id: Order ID
            status: New status (pending, paid, delivered, cancelled)
            timestamp_field: Optional timestamp field to update (confirmed_at, delivered_at)

        Returns:
            True jika berhasil, False jika order tidak ditemukan
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        # Build query
        if timestamp_field:
            query = f"UPDATE orders SET status = ?, {timestamp_field} = ? WHERE order_id = ?"
            params = (status, datetime.now().isoformat(), order_id)
        else:
            query = "UPDATE orders SET status = ? WHERE order_id = ?"
            params = (status, order_id)

        cursor = await self.connection.execute(query, params)
        await self.connection.commit()

        if cursor.rowcount > 0:
            logger.info(f"Order {order_id} status updated to: {status}")
            return True

        logger.warning(f"Order not found: {order_id}")
        return False

    async def confirm_payment(self, order_id: str) -> bool:
        """
        Confirm payment untuk order (set status = paid)

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil
        """
        return await self.update_order_status(
            order_id,
            'paid',
            timestamp_field='confirmed_at'
        )

    async def mark_delivered(self, order_id: str) -> bool:
        """
        Mark order as delivered

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil
        """
        return await self.update_order_status(
            order_id,
            'delivered',
            timestamp_field='delivered_at'
        )

    async def cancel_order(self, order_id: str) -> bool:
        """
        Cancel order

        Args:
            order_id: Order ID

        Returns:
            True jika berhasil
        """
        return await self.update_order_status(order_id, 'cancelled')

    async def get_pending_orders(self) -> List[Dict]:
        """
        Get all pending orders

        Returns:
            List of pending order dictionaries
        """
        return await self.get_orders_by_status('pending')

    async def get_order_stats(self) -> Dict[str, int]:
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
        if not self.connection:
            raise RuntimeError("Database not connected")

        cursor = await self.connection.execute("""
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

    async def get_recent_orders(self, limit: int = 10) -> List[Dict]:
        """
        Get recent orders (sorted by created_at DESC)

        Args:
            limit: Maximum number of orders to return

        Returns:
            List of order dictionaries
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        cursor = await self.connection.execute(
            "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?",
            (limit,)
        )

        rows = await cursor.fetchall()
        return [self._row_to_dict(row) for row in rows]

    async def search_orders(
        self,
        keyword: Optional[str] = None,
        status: Optional[str] = None,
        customer_phone: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict]:
        """
        Search orders dengan multiple filters

        Args:
            keyword: Search di product_name, customer_name, atau order_id
            status: Filter by status
            customer_phone: Filter by customer phone
            limit: Maximum results

        Returns:
            List of matching orders
        """
        if not self.connection:
            raise RuntimeError("Database not connected")

        conditions = []
        params = []

        if keyword:
            conditions.append("""
                (product_name LIKE ? OR customer_name LIKE ? OR order_id LIKE ?)
            """)
            search_term = f"%{keyword}%"
            params.extend([search_term, search_term, search_term])

        if status:
            conditions.append("status = ?")
            params.append(status)

        if customer_phone:
            conditions.append("customer_phone = ?")
            params.append(customer_phone)

        query = "SELECT * FROM orders"
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        cursor = await self.connection.execute(query, params)
        rows = await cursor.fetchall()

        return [self._row_to_dict(row) for row in rows]


# Singleton instance
db = Database()


# Context manager untuk auto connect/disconnect
class DatabaseConnection:
    """
    Async context manager untuk database connection

    Usage:
        async with DatabaseConnection() as database:
            order = await database.get_order("TAM-ABCD1234")
    """

    def __init__(self, db_path: Path = DATABASE_PATH):
        self.database = Database(db_path)

    async def __aenter__(self) -> Database:
        await self.database.connect()
        return self.database

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.database.disconnect()
