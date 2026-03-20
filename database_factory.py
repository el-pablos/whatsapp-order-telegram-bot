"""
Database Factory - Multi-database support (SQLite, MySQL, Redis)
Provides unified interface untuk switch antara database backends
"""
import os
import logging
from typing import Optional, Dict, Any
from enum import Enum

logger = logging.getLogger(__name__)


class DatabaseType(Enum):
    """Supported database types"""
    SQLITE = "sqlite"
    MYSQL = "mysql"
    REDIS = "redis"


class DatabaseFactory:
    """
    Factory class untuk create database instance berdasarkan konfigurasi

    Usage:
        db = DatabaseFactory.create()  # Auto-detect from env
        db = DatabaseFactory.create(DatabaseType.MYSQL)  # Force MySQL
    """

    @staticmethod
    def create(db_type: Optional[DatabaseType] = None) -> 'BaseDatabase':
        """
        Create database instance berdasarkan type atau environment

        Args:
            db_type: Database type (default: auto-detect dari env)

        Returns:
            Database instance

        Raises:
            ValueError: Jika database type tidak supported
        """
        # Auto-detect dari environment jika tidak specified
        if db_type is None:
            db_type = DatabaseFactory._detect_database_type()

        logger.info(f"Creating database instance: {db_type.value}")

        if db_type == DatabaseType.SQLITE:
            from database import Database
            return Database()

        elif db_type == DatabaseType.MYSQL:
            from database_mysql import MySQLDatabase
            return MySQLDatabase()

        elif db_type == DatabaseType.REDIS:
            from database_redis import RedisDatabase
            return RedisDatabase()

        else:
            raise ValueError(f"Unsupported database type: {db_type}")

    @staticmethod
    def _detect_database_type() -> DatabaseType:
        """
        Auto-detect database type dari environment variables

        Priority:
        1. DB_TYPE env variable (sqlite, mysql, redis)
        2. Jika MySQL credentials ada -> MySQL
        3. Jika Redis credentials ada -> Redis
        4. Default: SQLite

        Returns:
            Detected database type
        """
        # Check DB_TYPE env
        db_type_env = os.getenv("DB_TYPE", "").lower()
        if db_type_env == "mysql":
            return DatabaseType.MYSQL
        elif db_type_env == "redis":
            return DatabaseType.REDIS
        elif db_type_env == "sqlite":
            return DatabaseType.SQLITE

        # Check MySQL credentials
        if os.getenv("DB_HOST") and os.getenv("DB_NAME"):
            logger.info("MySQL credentials detected, using MySQL")
            return DatabaseType.MYSQL

        # Check Redis credentials
        if os.getenv("REDIS_HOST"):
            logger.info("Redis credentials detected, using Redis for caching")
            # Note: Redis adalah cache layer, bukan primary database
            # Jadi kita return SQLite untuk primary + Redis untuk cache
            return DatabaseType.SQLITE

        # Default: SQLite
        logger.info("No database credentials detected, using SQLite")
        return DatabaseType.SQLITE

    @staticmethod
    def get_config() -> Dict[str, Any]:
        """
        Get database configuration dari environment

        Returns:
            Database config dictionary
        """
        return {
            'type': DatabaseFactory._detect_database_type().value,
            'sqlite': {
                'path': os.getenv("SQLITE_PATH", "data/orders.db")
            },
            'mysql': {
                'host': os.getenv("DB_HOST", "localhost"),
                'port': int(os.getenv("DB_PORT", "3306")),
                'user': os.getenv("DB_USER", "root"),
                'password': os.getenv("DB_PASSWORD", ""),
                'database': os.getenv("DB_NAME", "whatsapp_seller_db"),
                'pool_size': int(os.getenv("DB_POOL_SIZE", "10")),
                'max_overflow': int(os.getenv("DB_MAX_OVERFLOW", "20")),
            },
            'redis': {
                'host': os.getenv("REDIS_HOST", "localhost"),
                'port': int(os.getenv("REDIS_PORT", "6379")),
                'database': int(os.getenv("REDIS_DATABASE", "0")),
                'username': os.getenv("REDIS_USERNAME", "default"),
                'password': os.getenv("REDIS_PASSWORD", ""),
                'ssl': os.getenv("REDIS_SSL", "false").lower() == "true",
                'pool_size': int(os.getenv("REDIS_POOL_SIZE", "10")),
            }
        }


# Convenience function
def create_database(db_type: Optional[DatabaseType] = None):
    """
    Convenience function untuk create database

    Args:
        db_type: Optional database type

    Returns:
        Database instance
    """
    return DatabaseFactory.create(db_type)
