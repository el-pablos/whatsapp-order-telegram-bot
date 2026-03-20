"""
Redis Cache Module - Untuk caching product data dan session management
Digunakan sebagai cache layer di atas primary database (SQLite/MySQL)
"""
import redis.asyncio as redis
import json
import logging
from typing import Optional, Dict, Any, List
from datetime import timedelta

import config

logger = logging.getLogger(__name__)

# Cache TTL (Time To Live)
DEFAULT_TTL_SECONDS = 3600  # 1 hour
PRODUCT_CACHE_TTL = 1800  # 30 minutes
SESSION_CACHE_TTL = 86400  # 24 hours


class RedisCache:
    """
    Async Redis cache handler

    Features:
    - Product caching untuk reduce Telegram API calls
    - Session data caching
    - Order quick lookup cache
    - Connection pooling
    - Automatic reconnection

    Attributes:
        client: Redis async client
        config: Redis configuration
    """

    def __init__(self):
        """Initialize Redis cache handler"""
        self.client: Optional[redis.Redis] = None
        self.config = {
            'host': config.REDIS_HOST if hasattr(config, 'REDIS_HOST') else 'localhost',
            'port': int(config.REDIS_PORT) if hasattr(config, 'REDIS_PORT') else 6379,
            'db': int(config.REDIS_DATABASE) if hasattr(config, 'REDIS_DATABASE') else 0,
            'username': config.REDIS_USERNAME if hasattr(config, 'REDIS_USERNAME') else None,
            'password': config.REDIS_PASSWORD if hasattr(config, 'REDIS_PASSWORD') else None,
            'decode_responses': True,
            'max_connections': 10,
            'socket_keepalive': True,
            'socket_connect_timeout': 5,
        }

        # SSL support untuk Redis Labs cloud
        if hasattr(config, 'REDIS_SSL') and config.REDIS_SSL:
            self.config['ssl'] = True
            self.config['ssl_cert_reqs'] = 'none'  # For Redis Labs

    async def connect(self) -> None:
        """
        Establish Redis connection

        Raises:
            ConnectionError: Jika gagal connect
        """
        try:
            logger.debug(f"Connecting to Redis: {self.config['host']}:{self.config['port']}")

            self.client = redis.Redis(**self.config)

            # Test connection
            await self.client.ping()

            logger.info(f"Redis connected: {self.config['host']}:{self.config['port']}")

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise ConnectionError(f"Failed to connect to Redis: {e}") from e

    async def disconnect(self) -> None:
        """Close Redis connection gracefully"""
        if self.client:
            try:
                await self.client.aclose()
                logger.info("Redis disconnected")
            except Exception as e:
                logger.warning(f"Error closing Redis connection: {e}")
            finally:
                self.client = None

    async def ping(self) -> bool:
        """
        Ping Redis untuk check connection

        Returns:
            True jika connected
        """
        if not self.client:
            return False
        try:
            await self.client.ping()
            return True
        except Exception as e:
            logger.warning(f"Redis ping failed: {e}")
            return False

    # ==========================================
    # Product Caching
    # ==========================================

    async def cache_products(self, products: List[Dict[str, Any]]) -> bool:
        """
        Cache product list

        Args:
            products: List of product dictionaries

        Returns:
            True jika berhasil
        """
        if not self.client:
            return False

        try:
            # Store products as JSON
            products_json = json.dumps(products, default=str)
            await self.client.set(
                'products:all',
                products_json,
                ex=PRODUCT_CACHE_TTL
            )

            # Store individual products for quick lookup
            for product in products:
                product_id = product.get('id') or product.get('name')
                if product_id:
                    product_json = json.dumps(product, default=str)
                    await self.client.set(
                        f'product:{product_id}',
                        product_json,
                        ex=PRODUCT_CACHE_TTL
                    )

            logger.debug(f"Cached {len(products)} products")
            return True

        except Exception as e:
            logger.error(f"Failed to cache products: {e}")
            return False

    async def get_products(self) -> Optional[List[Dict[str, Any]]]:
        """
        Get cached product list

        Returns:
            List of products atau None jika tidak ada/expired
        """
        if not self.client:
            return None

        try:
            products_json = await self.client.get('products:all')
            if products_json:
                return json.loads(products_json)
            return None
        except Exception as e:
            logger.error(f"Failed to get cached products: {e}")
            return None

    async def get_product(self, product_id: str) -> Optional[Dict[str, Any]]:
        """
        Get single cached product

        Args:
            product_id: Product ID or name

        Returns:
            Product dictionary atau None
        """
        if not self.client:
            return None

        try:
            product_json = await self.client.get(f'product:{product_id}')
            if product_json:
                return json.loads(product_json)
            return None
        except Exception as e:
            logger.error(f"Failed to get cached product: {e}")
            return None

    async def invalidate_products(self) -> bool:
        """
        Invalidate product cache (force refresh)

        Returns:
            True jika berhasil
        """
        if not self.client:
            return False

        try:
            # Delete all product keys
            async for key in self.client.scan_iter(match='product:*'):
                await self.client.delete(key)

            await self.client.delete('products:all')

            logger.debug("Product cache invalidated")
            return True

        except Exception as e:
            logger.error(f"Failed to invalidate product cache: {e}")
            return False

    # ==========================================
    # Session Caching
    # ==========================================

    async def set_session(self, session_key: str, session_data: Dict[str, Any], ttl: int = SESSION_CACHE_TTL) -> bool:
        """
        Store session data

        Args:
            session_key: Unique session key (e.g., customer_phone)
            session_data: Session data dictionary
            ttl: Time to live in seconds

        Returns:
            True jika berhasil
        """
        if not self.client:
            return False

        try:
            session_json = json.dumps(session_data, default=str)
            await self.client.set(
                f'session:{session_key}',
                session_json,
                ex=ttl
            )
            return True
        except Exception as e:
            logger.error(f"Failed to set session: {e}")
            return False

    async def get_session(self, session_key: str) -> Optional[Dict[str, Any]]:
        """
        Get session data

        Args:
            session_key: Session key

        Returns:
            Session data atau None
        """
        if not self.client:
            return None

        try:
            session_json = await self.client.get(f'session:{session_key}')
            if session_json:
                return json.loads(session_json)
            return None
        except Exception as e:
            logger.error(f"Failed to get session: {e}")
            return None

    async def delete_session(self, session_key: str) -> bool:
        """Delete session data"""
        if not self.client:
            return False

        try:
            await self.client.delete(f'session:{session_key}')
            return True
        except Exception as e:
            logger.error(f"Failed to delete session: {e}")
            return False

    # ==========================================
    # Generic Cache Operations
    # ==========================================

    async def set(self, key: str, value: Any, ttl: int = DEFAULT_TTL_SECONDS) -> bool:
        """
        Generic set operation

        Args:
            key: Cache key
            value: Value to cache (will be JSON encoded)
            ttl: Time to live in seconds

        Returns:
            True jika berhasil
        """
        if not self.client:
            return False

        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value, default=str)
            await self.client.set(key, value, ex=ttl)
            return True
        except Exception as e:
            logger.error(f"Failed to set cache key {key}: {e}")
            return False

    async def get(self, key: str) -> Optional[Any]:
        """
        Generic get operation

        Args:
            key: Cache key

        Returns:
            Cached value atau None
        """
        if not self.client:
            return None

        try:
            value = await self.client.get(key)
            if value:
                # Try to parse as JSON
                try:
                    return json.loads(value)
                except json.JSONDecodeError:
                    return value
            return None
        except Exception as e:
            logger.error(f"Failed to get cache key {key}: {e}")
            return None

    async def delete(self, key: str) -> bool:
        """Delete cache key"""
        if not self.client:
            return False

        try:
            await self.client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Failed to delete cache key {key}: {e}")
            return False

    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        if not self.client:
            return False

        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            logger.error(f"Failed to check key existence: {e}")
            return False

    async def increment(self, key: str, amount: int = 1) -> Optional[int]:
        """
        Increment counter

        Args:
            key: Counter key
            amount: Amount to increment

        Returns:
            New counter value atau None
        """
        if not self.client:
            return None

        try:
            return await self.client.incrby(key, amount)
        except Exception as e:
            logger.error(f"Failed to increment key {key}: {e}")
            return None

    async def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get Redis cache statistics

        Returns:
            Dictionary dengan cache stats
        """
        if not self.client:
            return {'connected': False}

        try:
            info = await self.client.info()
            return {
                'connected': True,
                'used_memory': info.get('used_memory_human', 'N/A'),
                'connected_clients': info.get('connected_clients', 0),
                'total_commands_processed': info.get('total_commands_processed', 0),
                'keyspace_hits': info.get('keyspace_hits', 0),
                'keyspace_misses': info.get('keyspace_misses', 0),
                'uptime_in_seconds': info.get('uptime_in_seconds', 0),
            }
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {'connected': False, 'error': str(e)}


# Singleton instance
redis_cache = RedisCache()
