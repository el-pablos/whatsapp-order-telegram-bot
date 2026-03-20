"""
Telegram Userbot Client - REAL-TIME SCRAPER v3
SIMPLE: Direct absolute numbering without navigation
Enhanced with exponential backoff and retry logic
"""
import asyncio
import logging
import random
import sys
from typing import Optional, List
from datetime import datetime, timedelta

from telethon import TelegramClient
from telethon.errors import (
    FloodWaitError,
    SessionPasswordNeededError,
    RPCError,
)

import config
from models import Product
from product_parser import ProductParser

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants for retry logic
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 2
MAX_BACKOFF_SECONDS = 60
JITTER_FACTOR = 0.5


def calculate_backoff(attempt: int, base: float = BASE_BACKOFF_SECONDS) -> float:
    """
    Calculate exponential backoff with jitter

    Args:
        attempt: Current attempt number (0-indexed)
        base: Base backoff time in seconds

    Returns:
        Backoff time in seconds with jitter
    """
    # Exponential backoff: base * 2^attempt
    backoff = min(base * (2 ** attempt), MAX_BACKOFF_SECONDS)
    # Add random jitter (±50%)
    jitter = backoff * JITTER_FACTOR * (2 * random.random() - 1)
    return max(0, backoff + jitter)


class TelegramBotClient:
    def __init__(self):
        self.client: Optional[TelegramClient] = None
        self.connected = False
        self._products_cache: List[Product] = []
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=5)
        self._scraping = False
        self._reconnecting = False

    async def start(self) -> bool:
        """
        Start Telegram client with retry logic

        Returns:
            True if connected successfully, False otherwise
        """
        for attempt in range(MAX_RETRIES):
            try:
                session_path = str(config.SESSION_DIR / config.SESSION_NAME)
                self.client = TelegramClient(session_path, config.TELEGRAM_API_ID, config.TELEGRAM_API_HASH)
                await self.client.connect()

                if not await self.client.is_user_authorized():
                    logger.warning("Not authorized - please run login first")
                    return False

                self.connected = True
                logger.info("Telegram connected successfully")
                return True

            except (TelegramConnectionError, TelegramTimeoutError, OSError) as e:
                logger.warning(f"Connection attempt {attempt + 1}/{MAX_RETRIES} failed: {e}")
                if attempt < MAX_RETRIES - 1:
                    backoff = calculate_backoff(attempt)
                    logger.info(f"Retrying in {backoff:.1f}s...")
                    await asyncio.sleep(backoff)
                else:
                    logger.error(f"Failed to connect after {MAX_RETRIES} attempts")
                    return False

            except Exception as e:
                logger.error(f"Unexpected error during start: {type(e).__name__}: {e}")
                return False

        return False
    
    async def login(self, phone: str) -> bool:
        """
        Login to Telegram with phone number

        Args:
            phone: Phone number with country code

        Returns:
            True if login successful
        """
        session_path = str(config.SESSION_DIR / config.SESSION_NAME)
        self.client = TelegramClient(session_path, config.TELEGRAM_API_ID, config.TELEGRAM_API_HASH)

        try:
            await self.client.connect()
        except (TelegramConnectionError, TelegramTimeoutError, OSError) as e:
            logger.error(f"Failed to connect: {e}")
            return False

        if await self.client.is_user_authorized():
            return True

        try:
            await self.client.send_code_request(phone)
            otp = input("OTP: ").strip()
            try:
                await self.client.sign_in(phone, otp)
            except SessionPasswordNeededError:
                pwd = input("2FA: ").strip()
                await self.client.sign_in(password=pwd)
            return True
        except FloodWaitError as e:
            logger.error(f"Rate limited! Wait {e.seconds}s before trying again")
            return False
        except RPCError as e:
            logger.error(f"Telegram API error: {e}")
            return False
        except Exception as e:
            logger.error(f"Login failed: {type(e).__name__}: {e}")
            return False

    async def _ensure_connected(self) -> bool:
        """
        Ensure client is connected, attempt reconnect if needed

        Returns:
            True if connected, False otherwise
        """
        if not self.client:
            return False

        if self._reconnecting:
            # Wait for ongoing reconnection
            for _ in range(10):
                await asyncio.sleep(1)
                if self.connected and not self._reconnecting:
                    return True
            return False

        if not self.connected:
            self._reconnecting = True
            try:
                success = await self.start()
                return success
            finally:
                self._reconnecting = False

        return True

    async def send_get(self, text: str, wait: float = 2.0, max_retries: int = MAX_RETRIES) -> Optional[str]:
        """
        Send message and get response with exponential backoff retry

        Args:
            text: Message to send
            wait: Time to wait for response
            max_retries: Maximum retry attempts

        Returns:
            Response text or None on failure
        """
        if not await self._ensure_connected():
            logger.error("Cannot send_get: not connected")
            return None

        for attempt in range(max_retries):
            try:
                await self.client.send_message(config.TARGET_BOT, text)
                await asyncio.sleep(wait)
                async for msg in self.client.iter_messages(config.TARGET_BOT, limit=1):
                    return msg.text
                return None

            except FloodWaitError as e:
                # Rate limited - use Telegram's wait time + buffer
                wait_time = e.seconds + random.randint(1, 5)
                logger.warning(f"FloodWaitError: waiting {wait_time}s (attempt {attempt + 1}/{max_retries})")
                await asyncio.sleep(wait_time)
                # Don't count this as a failed attempt - retry after wait
                continue

            except (TelegramConnectionError, TelegramTimeoutError, OSError) as e:
                logger.warning(f"Network error in send_get (attempt {attempt + 1}/{max_retries}): {e}")
                self.connected = False

                if attempt < max_retries - 1:
                    backoff = calculate_backoff(attempt)
                    logger.info(f"Reconnecting in {backoff:.1f}s...")
                    await asyncio.sleep(backoff)

                    # Try to reconnect
                    if await self._ensure_connected():
                        continue
                    else:
                        logger.error("Failed to reconnect")
                        return None
                else:
                    logger.error(f"send_get failed after {max_retries} attempts")
                    return None

            except RPCError as e:
                logger.error(f"Telegram RPC error: {e}")
                return None

            except Exception as e:
                logger.error(f"Unexpected error in send_get: {type(e).__name__}: {e}")
                return None

        return None
    
    async def scrape_all_products(self) -> List[Product]:
        """
        Scrape ALL products with REAL-TIME prices
        SIMPLE: Bot accepts direct absolute numbers (1-36) without navigation!

        Returns:
            List of Product objects
        """
        if self._scraping:
            logger.debug("Scrape already in progress, returning cache")
            return self._products_cache

        self._scraping = True
        all_products = []
        seen_keys = set()
        consecutive_fails = 0

        try:
            if not await self._ensure_connected():
                logger.error("Cannot scrape: not connected")
                return self._products_cache

            logger.info("🔄 Mengambil data dari database stok TAM STORE...")

            # Initialize bot state with retry
            init_result = await self.send_get('/start', 2)
            if init_result is None:
                logger.warning("Failed to initialize bot, using cache if available")
                return self._products_cache

            await self.send_get('Daftar Produk', 2)

            # Direct loop through all product numbers (1-40 to be safe)
            for num in range(1, 41):
                detail = await self.send_get(str(num), 1.8)

                if detail and '📦 **' in detail and '(Stok' in detail:
                    try:
                        products = ProductParser.parse_product_detail(detail, config.PRICE_MARKUP)

                        for p in products:
                            key = f"{p.name}|{p.variant}"
                            if key not in seen_keys:
                                seen_keys.add(key)
                                all_products.append(p)

                        if products:
                            logger.info(f"✅ [{num}] {products[0].name}: {len(products)} varian")
                            consecutive_fails = 0
                    except Exception as e:
                        logger.warning(f"Failed to parse product {num}: {e}")
                        consecutive_fails += 1
                else:
                    consecutive_fails += 1
                    logger.debug(f"⏭️ [{num}] no product")

                    # Stop if 3 consecutive fails (reached end of products)
                    if consecutive_fails >= 3:
                        logger.info(f"⏹️ End of products at {num}")
                        break

            logger.info(f"✅ Selesai! Total: {len(all_products)} produk")

            self._products_cache = all_products
            self._cache_time = datetime.now()
            return all_products

        except (TelegramConnectionError, TelegramTimeoutError) as e:
            logger.error(f"Network error during scrape: {e}")
            self.connected = False
            # Return cached data as fallback
            if self._products_cache:
                logger.info("Returning cached products due to network error")
                return self._products_cache
            return []

        except Exception as e:
            logger.error(f"Scrape error: {type(e).__name__}: {e}")
            # Return cached data as fallback
            if self._products_cache:
                logger.info("Returning cached products due to error")
                return self._products_cache
            return []

        finally:
            self._scraping = False
    
    async def get_products(self, force_refresh: bool = False) -> List[Product]:
        """
        Get products with cache support

        Args:
            force_refresh: Force refresh from Telegram bot

        Returns:
            List of Product objects
        """
        if not force_refresh and self._products_cache and self._cache_time:
            if datetime.now() - self._cache_time < self._cache_ttl:
                logger.info(f"📦 Cache: {len(self._products_cache)} produk")
                return self._products_cache
        return await self.scrape_all_products()

    async def get_product_detail(self, name: str) -> Optional[Product]:
        """
        Get single product by name

        Args:
            name: Product name to search

        Returns:
            Product object or None if not found
        """
        try:
            products = await self.get_products()
            return ProductParser.find_product_by_name(products, name)
        except Exception as e:
            logger.error(f"Error getting product detail: {e}")
            return None

    async def stop(self):
        """Disconnect from Telegram gracefully"""
        if self.client:
            try:
                await self.client.disconnect()
            except Exception as e:
                logger.warning(f"Error during disconnect: {e}")
            finally:
                self.connected = False
                logger.info("Telegram client disconnected")


telegram_client = TelegramBotClient()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--login":
        async def do_login():
            phone = input("Phone (+62xxx): ").strip()
            c = TelegramBotClient()
            if await c.login(phone):
                print("✅ Login OK!")
            await c.stop()
        asyncio.run(do_login())
