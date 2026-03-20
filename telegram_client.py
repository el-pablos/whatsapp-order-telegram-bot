"""
Telegram Userbot Client - REAL-TIME SCRAPER v3
SIMPLE: Direct absolute numbering without navigation
"""
import asyncio
import logging
import sys
from typing import Optional, List
from datetime import datetime, timedelta

from telethon import TelegramClient
from telethon.errors import FloodWaitError, SessionPasswordNeededError

import config
from models import Product
from product_parser import ProductParser

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TelegramBotClient:
    def __init__(self):
        self.client: Optional[TelegramClient] = None
        self.connected = False
        self._products_cache: List[Product] = []
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=5)
        self._scraping = False
        
    async def start(self) -> bool:
        try:
            session_path = str(config.SESSION_DIR / config.SESSION_NAME)
            self.client = TelegramClient(session_path, config.TELEGRAM_API_ID, config.TELEGRAM_API_HASH)
            await self.client.connect()
            
            if not await self.client.is_user_authorized():
                logger.warning("Not authorized")
                return False
            
            self.connected = True
            logger.info("Telegram connected")
            return True
        except Exception as e:
            logger.error(f"Start failed: {e}")
            return False
    
    async def login(self, phone: str) -> bool:
        session_path = str(config.SESSION_DIR / config.SESSION_NAME)
        self.client = TelegramClient(session_path, config.TELEGRAM_API_ID, config.TELEGRAM_API_HASH)
        await self.client.connect()
        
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
        except Exception as e:
            logger.error(f"Login failed: {e}")
            return False
    
    async def send_get(self, text: str, wait: float = 2.0) -> Optional[str]:
        if not self.client:
            return None
        try:
            await self.client.send_message(config.TARGET_BOT, text)
            await asyncio.sleep(wait)
            async for msg in self.client.iter_messages(config.TARGET_BOT, limit=1):
                return msg.text
            return None
        except FloodWaitError as e:
            logger.warning(f"Flood wait {e.seconds}s")
            await asyncio.sleep(e.seconds + 1)
            return await self.send_get(text, wait)
        except Exception as e:
            logger.error(f"send_get error: {e}")
            return None
    
    async def scrape_all_products(self) -> List[Product]:
        """
        Scrape ALL products with REAL-TIME prices
        SIMPLE: Bot accepts direct absolute numbers (1-36) without navigation!
        """
        if self._scraping:
            return self._products_cache
        
        self._scraping = True
        all_products = []
        seen_keys = set()
        consecutive_fails = 0
        
        try:
            logger.info("🔄 Mengambil data dari database stok TAM STORE...")
            
            # Initialize bot state
            await self.send_get('/start', 2)
            await self.send_get('Daftar Produk', 2)
            
            # Direct loop through all product numbers (1-40 to be safe)
            for num in range(1, 41):
                detail = await self.send_get(str(num), 1.8)
                
                if detail and '📦 **' in detail and '(Stok' in detail:
                    products = ProductParser.parse_product_detail(detail, config.PRICE_MARKUP)
                    
                    for p in products:
                        key = f"{p.name}|{p.variant}"
                        if key not in seen_keys:
                            seen_keys.add(key)
                            all_products.append(p)
                    
                    if products:
                        logger.info(f"✅ [{num}] {products[0].name}: {len(products)} varian")
                        consecutive_fails = 0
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
            
        except Exception as e:
            logger.error(f"Scrape error: {e}")
            import traceback
            traceback.print_exc()
            return self._products_cache
        finally:
            self._scraping = False
    
    async def get_products(self, force_refresh: bool = False) -> List[Product]:
        if not force_refresh and self._products_cache and self._cache_time:
            if datetime.now() - self._cache_time < self._cache_ttl:
                logger.info(f"📦 Cache: {len(self._products_cache)} produk")
                return self._products_cache
        return await self.scrape_all_products()
    
    async def get_product_detail(self, name: str) -> Optional[Product]:
        products = await self.get_products()
        return ProductParser.find_product_by_name(products, name)
    
    async def stop(self):
        if self.client:
            await self.client.disconnect()
            self.connected = False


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
