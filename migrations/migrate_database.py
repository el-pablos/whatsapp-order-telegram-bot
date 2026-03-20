#!/usr/bin/env python3
"""
Database Migration Script
Migrate data between SQLite and MySQL
"""
import asyncio
import logging
import argparse
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from database import Database as SQLiteDatabase
from database_mysql import MySQLDatabase
from database_redis import RedisCache

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def migrate_sqlite_to_mysql():
    """
    Migrate data from SQLite to MySQL

    Steps:
    1. Connect to both databases
    2. Fetch all orders from SQLite
    3. Insert into MySQL
    4. Verify migration
    """
    logger.info("=" * 60)
    logger.info("MIGRATION: SQLite -> MySQL")
    logger.info("=" * 60)

    # Connect to SQLite
    logger.info("Connecting to SQLite...")
    sqlite_db = SQLiteDatabase()
    await sqlite_db.connect()

    # Connect to MySQL
    logger.info("Connecting to MySQL...")
    mysql_db = MySQLDatabase()
    await mysql_db.connect()

    try:
        # Get all orders from SQLite
        logger.info("Fetching orders from SQLite...")
        sqlite_orders = await sqlite_db.get_recent_orders(limit=10000)
        logger.info(f"Found {len(sqlite_orders)} orders in SQLite")

        if not sqlite_orders:
            logger.info("No orders to migrate")
            return

        # Migrate each order
        logger.info("Migrating orders to MySQL...")
        migrated = 0
        failed = 0

        for order in sqlite_orders:
            try:
                # Check if order already exists
                existing = await mysql_db.get_order(order['order_id'])
                if existing:
                    logger.debug(f"Order {order['order_id']} already exists, skipping")
                    continue

                # Create order in MySQL
                order_data = {
                    'customer_phone': order['customer_phone'],
                    'customer_name': order.get('customer_name'),
                    'product_name': order['product_name'],
                    'variant': order['variant'],
                    'quantity': order['quantity'],
                    'unit_price': order['unit_price'],
                    'total': order['total'],
                    'notes': order.get('notes')
                }

                # Use existing order_id instead of generating new one
                await mysql_db._execute_query("""
                    INSERT INTO orders (
                        order_id, customer_phone, customer_name,
                        product_name, variant, quantity,
                        unit_price, total, status, notes,
                        created_at, confirmed_at, delivered_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    order['order_id'],
                    order['customer_phone'],
                    order.get('customer_name'),
                    order['product_name'],
                    order['variant'],
                    order['quantity'],
                    order['unit_price'],
                    order['total'],
                    order['status'],
                    order.get('notes'),
                    order['created_at'],
                    order.get('confirmed_at'),
                    order.get('delivered_at')
                ))

                migrated += 1
                if migrated % 100 == 0:
                    logger.info(f"Migrated {migrated} orders...")

            except Exception as e:
                logger.error(f"Failed to migrate order {order['order_id']}: {e}")
                failed += 1

        # Summary
        logger.info("=" * 60)
        logger.info(f"Migration completed!")
        logger.info(f"  Migrated: {migrated}")
        logger.info(f"  Failed: {failed}")
        logger.info(f"  Total: {len(sqlite_orders)}")
        logger.info("=" * 60)

        # Verify
        mysql_stats = await mysql_db.get_order_stats()
        logger.info(f"MySQL order count: {mysql_stats['total']}")

    finally:
        await sqlite_db.disconnect()
        await mysql_db.disconnect()


async def test_mysql_connection():
    """Test MySQL connection"""
    logger.info("Testing MySQL connection...")
    mysql_db = MySQLDatabase()
    try:
        await mysql_db.connect()
        logger.info("✅ MySQL connection successful")

        # Get stats
        stats = await mysql_db.get_order_stats()
        logger.info(f"MySQL Stats: {stats}")

        await mysql_db.disconnect()
        return True
    except Exception as e:
        logger.error(f"❌ MySQL connection failed: {e}")
        return False


async def test_redis_connection():
    """Test Redis connection"""
    logger.info("Testing Redis connection...")
    redis_cache = RedisCache()
    try:
        await redis_cache.connect()
        logger.info("✅ Redis connection successful")

        # Get stats
        stats = await redis_cache.get_cache_stats()
        logger.info(f"Redis Stats: {stats}")

        await redis_cache.disconnect()
        return True
    except Exception as e:
        logger.error(f"❌ Redis connection failed: {e}")
        return False


async def backup_sqlite():
    """Backup SQLite database"""
    import shutil
    from datetime import datetime

    logger.info("Backing up SQLite database...")

    sqlite_db = SQLiteDatabase()
    if not sqlite_db.db_path.exists():
        logger.warning("SQLite database does not exist")
        return

    backup_dir = Path("backups")
    backup_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = backup_dir / f"orders_backup_{timestamp}.db"

    shutil.copy2(sqlite_db.db_path, backup_file)
    logger.info(f"✅ Backup created: {backup_file}")

    # Show backup file size
    size_mb = backup_file.stat().st_size / (1024 * 1024)
    logger.info(f"   Size: {size_mb:.2f} MB")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Database Migration Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python migrate_database.py --test-mysql       Test MySQL connection
  python migrate_database.py --test-redis       Test Redis connection
  python migrate_database.py --backup           Backup SQLite database
  python migrate_database.py --migrate          Migrate SQLite to MySQL
        """
    )

    parser.add_argument(
        '--test-mysql',
        action='store_true',
        help='Test MySQL connection'
    )

    parser.add_argument(
        '--test-redis',
        action='store_true',
        help='Test Redis connection'
    )

    parser.add_argument(
        '--backup',
        action='store_true',
        help='Backup SQLite database'
    )

    parser.add_argument(
        '--migrate',
        action='store_true',
        help='Migrate SQLite to MySQL'
    )

    args = parser.parse_args()

    if args.test_mysql:
        success = asyncio.run(test_mysql_connection())
        sys.exit(0 if success else 1)

    elif args.test_redis:
        success = asyncio.run(test_redis_connection())
        sys.exit(0 if success else 1)

    elif args.backup:
        asyncio.run(backup_sqlite())

    elif args.migrate:
        asyncio.run(migrate_sqlite_to_mysql())

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
