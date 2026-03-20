"""
Database Module - SQLite async operations untuk TAM STORE BOT
Menggunakan aiosqlite untuk non-blocking database operations
Enhanced with connection retry, transaction rollback, error recovery, and metrics
"""
import aiosqlite
import asyncio
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from config import BASE_DIR

logger = logging.getLogger(__name__)

# Import metrics - use lazy import to avoid circular dependency
_metrics = None

def _get_metrics():
    """Lazy import metrics to avoid circular dependency"""
    global _metrics
    if _metrics is None:
        try:
            from metrics import metrics as m, MetricNames
            _metrics = (m, MetricNames)
        except ImportError:
            _metrics = (None, None)
    return _metrics

# Database path
DATABASE_PATH = BASE_DIR / "data" / "orders.db"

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
        Dengan retry logic untuk handle temporary connection issues

        Raises:
            DatabaseConnectionError: Jika gagal connect setelah retries
        """
        last_error = None

        for attempt in range(MAX_RETRIES):
            try:
                # Ensure directory exists
                self.db_path.parent.mkdir(parents=True, exist_ok=True)

                logger.debug(f"Attempting to connect to database: {self.db_path} (attempt {attempt + 1}/{MAX_RETRIES})")

                # Connect dengan row_factory untuk dict-like access
                self.connection = await aiosqlite.connect(
                    self.db_path,
                    timeout=10.0,  # Add connection timeout
                )
                self.connection.row_factory = aiosqlite.Row

                # Enable WAL mode for better concurrency
                await self.connection.execute("PRAGMA journal_mode=WAL")
                # Enable foreign keys
                await self.connection.execute("PRAGMA foreign_keys = ON")
                # Set reasonable busy timeout (5 seconds)
                await self.connection.execute("PRAGMA busy_timeout = 5000")

                # Create tables
                await self._create_tables()

                # Log database file size
                db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
                logger.info(f"Database connected: {self.db_path} (size: {db_size / 1024:.2f} KB)")
                return

            except aiosqlite.OperationalError as e:
                last_error = e
                logger.warning(f"Database connection attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY_SECONDS * (attempt + 1))
                    # Close connection if it was partially opened
                    if self.connection:
                        try:
                            await self.connection.close()
                        except:
                            pass
                        self.connection = None
                else:
                    logger.error(f"Failed to connect to database after {MAX_RETRIES} attempts")
                    raise DatabaseConnectionError(f"Failed to connect to database: {e}") from e

            except Exception as e:
                logger.error(f"Unexpected error connecting to database: {type(e).__name__}: {e}", exc_info=True)
                raise DatabaseConnectionError(f"Database connection failed: {e}") from e

    async def disconnect(self) -> None:
        """Close database connection gracefully"""
        if self.connection:
            try:
                # Commit any pending transactions
                await self.connection.commit()
            except Exception as e:
                logger.warning(f"Error committing during disconnect: {e}")
            finally:
                try:
                    await self.connection.close()
                except Exception as e:
                    logger.warning(f"Error closing database connection: {e}")
                self.connection = None
                logger.info("Database disconnected")

    async def _ensure_connected(self) -> bool:
        """
        Ensure database is connected, reconnect if needed

        Returns:
            True if connected, False otherwise
        """
        if self.connection is None:
            try:
                await self.connect()
                return True
            except DatabaseConnectionError:
                return False
        return True

    async def _execute_with_retry(
        self,
        query: str,
        params: tuple = (),
        commit: bool = False,
        metric_name: Optional[str] = None
    ) -> aiosqlite.Cursor:
        """
        Execute query with retry logic, automatic rollback on failure, and metrics

        Args:
            query: SQL query to execute
            params: Query parameters
            commit: Whether to commit after execution
            metric_name: Optional metric name for timing (default: auto-detect)

        Returns:
            Cursor object

        Raises:
            DatabaseOperationError: If operation fails after retries
        """
        if not await self._ensure_connected():
            raise DatabaseOperationError("Database not connected")

        last_error = None
        start_time = time.perf_counter()

        # Auto-detect metric name from query if not provided
        if metric_name is None:
            query_upper = query.strip().upper()
            if query_upper.startswith("INSERT"):
                metric_name = "db_insert"
            elif query_upper.startswith("UPDATE"):
                metric_name = "db_update"
            elif query_upper.startswith("DELETE"):
                metric_name = "db_delete"
            else:
                metric_name = "db_query"

        for attempt in range(MAX_RETRIES):
            try:
                cursor = await self.connection.execute(query, params)
                if commit:
                    await self.connection.commit()

                # Record successful timing
                duration_ms = (time.perf_counter() - start_time) * 1000
                metrics_tuple = _get_metrics()
                if metrics_tuple[0]:
                    metrics_tuple[0].record_timing(metric_name, duration_ms, {
                        "attempt": attempt + 1,
                        "commit": commit
                    })

                return cursor

            except aiosqlite.OperationalError as e:
                last_error = e
                error_msg = str(e).lower()

                # Database locked - retry with backoff
                if "locked" in error_msg or "busy" in error_msg:
                    logger.warning(f"Database locked (attempt {attempt + 1}/{MAX_RETRIES}): {e}")
                    if attempt < MAX_RETRIES - 1:
                        await asyncio.sleep(RETRY_DELAY_SECONDS * (attempt + 1))
                        continue

                # Rollback on error
                try:
                    await self.connection.rollback()
                except:
                    pass

                if attempt == MAX_RETRIES - 1:
                    logger.error(f"Database operation failed after {MAX_RETRIES} attempts: {e}")
                    # Record error metric
                    metrics_tuple = _get_metrics()
                    if metrics_tuple[0]:
                        metrics_tuple[0].record_error(f"{metric_name}_error")
                    raise DatabaseOperationError(f"Database operation failed: {e}") from e

            except aiosqlite.IntegrityError as e:
                # Constraint violation - don't retry
                logger.error(f"Database integrity error: {e}")
                metrics_tuple = _get_metrics()
                if metrics_tuple[0]:
                    metrics_tuple[0].record_error("db_integrity_error")
                try:
                    await self.connection.rollback()
                except:
                    pass
                raise DatabaseOperationError(f"Integrity constraint violation: {e}") from e

            except Exception as e:
                logger.error(f"Unexpected database error: {type(e).__name__}: {e}")
                metrics_tuple = _get_metrics()
                if metrics_tuple[0]:
                    metrics_tuple[0].record_error(f"{metric_name}_error")
                try:
                    await self.connection.rollback()
                except:
                    pass
                raise DatabaseOperationError(f"Database operation failed: {e}") from e

        # Record final error metric
        metrics_tuple = _get_metrics()
        if metrics_tuple[0]:
            metrics_tuple[0].record_error(f"{metric_name}_error")
        raise DatabaseOperationError(f"Database operation failed after {MAX_RETRIES} attempts: {last_error}")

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
        Create new order di database dengan transaction rollback support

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
            DatabaseOperationError: Jika database operation gagal
            ValueError: Jika required field tidak ada
        """
        # Validate required fields
        required = ['customer_phone', 'product_name', 'variant', 'unit_price', 'total']
        for field in required:
            if field not in order_data:
                logger.error(f"Missing required field in order_data: {field}")
                raise ValueError(f"Missing required field: {field}")

        # Generate order ID
        order_id = self._generate_order_id()

        # Log order creation attempt (mask phone for privacy)
        masked_phone = self._mask_phone(order_data['customer_phone'])
        logger.debug(
            f"Creating order: {order_id} | "
            f"Customer: {masked_phone} | "
            f"Product: {order_data['product_name']} ({order_data['variant']}) | "
            f"Qty: {order_data.get('quantity', 1)} | "
            f"Total: Rp {order_data['total']:,}"
        )

        try:
            # Insert order with retry
            await self._execute_with_retry(
                """
                INSERT INTO orders (
                    order_id, customer_phone, customer_name,
                    product_name, variant, quantity,
                    unit_price, total, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    order_data['customer_phone'],
                    order_data.get('customer_name'),
                    order_data['product_name'],
                    order_data['variant'],
                    order_data.get('quantity', 1),
                    order_data['unit_price'],
                    order_data['total'],
                    order_data.get('notes')
                ),
                commit=True
            )

            logger.info(f"Order created successfully: {order_id}")
            return order_id

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to create order: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to create order: {e}") from e

    def _mask_phone(self, phone: str) -> str:
        """
        Mask phone number for privacy in logs

        Args:
            phone: Phone number string

        Returns:
            Masked phone (e.g., 6282****1234)
        """
        # Remove @s.whatsapp.net suffix if present
        clean = phone.replace("@s.whatsapp.net", "")
        if len(clean) > 8:
            return f"{clean[:4]}****{clean[-4:]}"
        return "****" + clean[-4:] if len(clean) > 4 else "****"

    async def get_order(self, order_id: str) -> Optional[Dict]:
        """
        Get single order by order_id

        Args:
            order_id: Order ID (format: TAM-XXXXXXXX)

        Returns:
            Order dictionary atau None jika tidak ditemukan

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        try:
            cursor = await self._execute_with_retry(
                "SELECT * FROM orders WHERE order_id = ?",
                (order_id,)
            )

            row = await cursor.fetchone()

            if row:
                return self._row_to_dict(row)
            return None

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get order: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to get order: {e}") from e

    async def get_orders_by_status(self, status: str) -> List[Dict]:
        """
        Get all orders dengan status tertentu

        Args:
            status: Order status (pending, paid, delivered, cancelled)

        Returns:
            List of order dictionaries

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        # Validate status
        valid_statuses = ['pending', 'paid', 'delivered', 'cancelled']
        if status not in valid_statuses:
            logger.warning(f"Invalid status: {status}. Valid: {valid_statuses}")

        try:
            cursor = await self._execute_with_retry(
                "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
                (status,)
            )

            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get orders by status: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to get orders by status: {e}") from e

    async def get_orders_by_customer(self, customer_phone: str) -> List[Dict]:
        """
        Get all orders dari customer tertentu

        Args:
            customer_phone: Nomor WhatsApp customer

        Returns:
            List of order dictionaries

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        try:
            cursor = await self._execute_with_retry(
                "SELECT * FROM orders WHERE customer_phone = ? ORDER BY created_at DESC",
                (customer_phone,)
            )

            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get orders by customer: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to get orders by customer: {e}") from e

    async def update_order_status(
        self,
        order_id: str,
        status: str,
        timestamp_field: Optional[str] = None
    ) -> bool:
        """
        Update order status with transaction rollback support

        Args:
            order_id: Order ID
            status: New status (pending, paid, delivered, cancelled)
            timestamp_field: Optional timestamp field to update (confirmed_at, delivered_at)

        Returns:
            True jika berhasil, False jika order tidak ditemukan

        Raises:
            DatabaseOperationError: Jika update gagal
        """
        # Validate timestamp_field to prevent SQL injection
        valid_timestamp_fields = ['confirmed_at', 'delivered_at', None]
        if timestamp_field not in valid_timestamp_fields:
            logger.error(f"Invalid timestamp_field: {timestamp_field}")
            raise ValueError(f"Invalid timestamp_field: {timestamp_field}")

        try:
            # Build query
            if timestamp_field:
                query = f"UPDATE orders SET status = ?, {timestamp_field} = ? WHERE order_id = ?"
                params = (status, datetime.now().isoformat(), order_id)
            else:
                query = "UPDATE orders SET status = ? WHERE order_id = ?"
                params = (status, order_id)

            cursor = await self._execute_with_retry(query, params, commit=True)

            if cursor.rowcount > 0:
                logger.info(f"Order {order_id} status updated to: {status}")
                return True

            logger.warning(f"Order not found: {order_id}")
            return False

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to update order status: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to update order status: {e}") from e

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

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        try:
            cursor = await self._execute_with_retry("""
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

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get order stats: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to get order stats: {e}") from e

    async def get_recent_orders(self, limit: int = 10) -> List[Dict]:
        """
        Get recent orders (sorted by created_at DESC)

        Args:
            limit: Maximum number of orders to return

        Returns:
            List of order dictionaries

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        # Validate limit to prevent abuse
        if limit < 1 or limit > 1000:
            limit = 10

        try:
            cursor = await self._execute_with_retry(
                "SELECT * FROM orders ORDER BY created_at DESC LIMIT ?",
                (limit,)
            )

            rows = await cursor.fetchall()
            return [self._row_to_dict(row) for row in rows]

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to get recent orders: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to get recent orders: {e}") from e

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

        Raises:
            DatabaseOperationError: Jika query gagal
        """
        # Validate limit
        if limit < 1 or limit > 1000:
            limit = 50

        try:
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

            cursor = await self._execute_with_retry(query, tuple(params))
            rows = await cursor.fetchall()

            return [self._row_to_dict(row) for row in rows]

        except DatabaseOperationError:
            raise
        except Exception as e:
            logger.error(f"Failed to search orders: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Failed to search orders: {e}") from e

    async def bulk_update_status(
        self,
        order_ids: List[str],
        status: str,
        timestamp_field: Optional[str] = None
    ) -> int:
        """
        Bulk update status untuk multiple orders dalam satu transaction

        Args:
            order_ids: List of order IDs
            status: New status (pending, paid, delivered, cancelled)
            timestamp_field: Optional timestamp field to update

        Returns:
            Number of successfully updated orders

        Raises:
            DatabaseOperationError: Jika bulk update gagal
        """
        if not order_ids:
            return 0

        # Validate timestamp_field
        valid_timestamp_fields = ['confirmed_at', 'delivered_at', None]
        if timestamp_field not in valid_timestamp_fields:
            raise ValueError(f"Invalid timestamp_field: {timestamp_field}")

        if not await self._ensure_connected():
            raise DatabaseOperationError("Database not connected")

        start_time = time.perf_counter()
        updated_count = 0

        try:
            # Use executemany for batch performance
            timestamp_value = datetime.now().isoformat() if timestamp_field else None

            for order_id in order_ids:
                try:
                    if timestamp_field:
                        cursor = await self.connection.execute(
                            f"UPDATE orders SET status = ?, {timestamp_field} = ? WHERE order_id = ?",
                            (status, timestamp_value, order_id)
                        )
                    else:
                        cursor = await self.connection.execute(
                            "UPDATE orders SET status = ? WHERE order_id = ?",
                            (status, order_id)
                        )
                    if cursor.rowcount > 0:
                        updated_count += 1
                except Exception as e:
                    logger.warning(f"Failed to update order {order_id}: {e}")

            await self.connection.commit()

            # Record metrics
            duration_ms = (time.perf_counter() - start_time) * 1000
            metrics_tuple = _get_metrics()
            if metrics_tuple[0]:
                metrics_tuple[0].record_timing("db_bulk_update", duration_ms, {
                    "count": len(order_ids),
                    "updated": updated_count
                })

            logger.info(f"Bulk update completed: {updated_count}/{len(order_ids)} orders updated to '{status}'")
            return updated_count

        except Exception as e:
            try:
                await self.connection.rollback()
            except:
                pass
            logger.error(f"Bulk update failed: {type(e).__name__}: {e}")
            raise DatabaseOperationError(f"Bulk update failed: {e}") from e

    async def get_database_stats(self) -> Dict[str, any]:
        """
        Get database performance statistics

        Returns:
            Dictionary with database stats:
            {
                'file_size_kb': float,
                'order_count': int,
                'index_count': int,
                'wal_size_kb': float,
            }
        """
        stats = {
            'file_size_kb': 0.0,
            'order_count': 0,
            'index_count': 0,
            'wal_size_kb': 0.0
        }

        try:
            # File sizes
            if self.db_path.exists():
                stats['file_size_kb'] = self.db_path.stat().st_size / 1024

            wal_path = Path(str(self.db_path) + "-wal")
            if wal_path.exists():
                stats['wal_size_kb'] = wal_path.stat().st_size / 1024

            if await self._ensure_connected():
                # Order count
                cursor = await self.connection.execute("SELECT COUNT(*) FROM orders")
                row = await cursor.fetchone()
                stats['order_count'] = row[0] if row else 0

                # Index count
                cursor = await self.connection.execute(
                    "SELECT COUNT(*) FROM sqlite_master WHERE type='index'"
                )
                row = await cursor.fetchone()
                stats['index_count'] = row[0] if row else 0

        except Exception as e:
            logger.warning(f"Failed to get database stats: {e}")

        return stats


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
