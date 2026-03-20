#!/usr/bin/env python3
"""
TAM STORE BOT - WhatsApp Order Bot with Telegram Integration
Main entry point with CLI interface

Entry point utama untuk menjalankan bot.
Mengintegrasikan:
- Database (SQLite async)
- WhatsApp Client (REST API bridge)
- Telegram Client (product scraper)
- Message Handler
- Order Manager
"""
import asyncio
import logging
from logging.handlers import RotatingFileHandler
import signal
import sys
import argparse
from pathlib import Path
from typing import Optional
from datetime import datetime

import config
from database import db
from wa_client import wa_client
from message_handler import message_handler
from telegram_client import telegram_client
from order_manager import order_manager
from webhook_server import create_webhook_server


def setup_logging():
    """
    Configure comprehensive logging with rotation support

    Features:
    - Console output for real-time monitoring
    - File output with rotation (max 10MB, keep 5 backups)
    - Structured format with timestamps
    - Different log levels per handler
    """
    # Create root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # Capture all levels

    # Clear any existing handlers
    root_logger.handlers.clear()

    # Create formatters
    detailed_formatter = logging.Formatter(
        fmt=config.LOG_FORMAT,
        datefmt=config.LOG_DATE_FORMAT
    )

    # Console handler - INFO and above
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))
    console_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(console_handler)

    # File handler with rotation - DEBUG and above
    file_handler = RotatingFileHandler(
        filename=config.LOG_FILE,
        maxBytes=config.LOG_MAX_SIZE,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(file_handler)

    # Error log file - only ERROR and above
    error_log_path = config.LOG_DIR / "error.log"
    error_handler = RotatingFileHandler(
        filename=error_log_path,
        maxBytes=config.LOG_MAX_SIZE,
        backupCount=config.LOG_BACKUP_COUNT,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(error_handler)

    # Suppress noisy third-party loggers
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('httpcore').setLevel(logging.WARNING)
    logging.getLogger('telethon').setLevel(logging.WARNING)
    logging.getLogger('aiosqlite').setLevel(logging.WARNING)

    return logging.getLogger(__name__)


# Setup logging first
logger = setup_logging()


class TamStoreBot:
    """
    Main bot class yang mengintegrasikan semua komponen

    Attributes:
        running: Flag untuk menandakan bot sedang berjalan
        shutdown_event: Event untuk graceful shutdown
    """

    def __init__(self):
        """Initialize TamStoreBot"""
        self.running = False
        self.shutdown_event = asyncio.Event()
        self._listen_task: Optional[asyncio.Task] = None
        self.webhook_server = None

    def print_banner(self):
        """Print startup banner"""
        banner = """
===============================================
         TAM STORE BOT v1.0.0
   Premium Account Reseller Bot
===============================================
 Status: Starting...
 Products: Loading...
 Ready to serve customers!
===============================================
        """
        print(banner)

    def handle_signal(self, sig):
        """
        Handle SIGINT and SIGTERM for graceful shutdown

        Args:
            sig: Signal number
        """
        logger.info(f"Received signal {sig}, initiating shutdown...")
        self.shutdown_event.set()

    async def _connect_database(self) -> bool:
        """
        Connect to SQLite database

        Returns:
            True if connected successfully
        """
        try:
            logger.info("Connecting to database...")
            await db.connect()
            logger.info("Database connected")
            return True
        except Exception as e:
            logger.error(f"Failed to connect database: {e}")
            return False

    async def _connect_telegram(self) -> bool:
        """
        Connect Telegram client for product scraping

        Returns:
            True if connected successfully
        """
        try:
            logger.info("Connecting Telegram client...")
            if not await telegram_client.start():
                logger.warning("Telegram client not authorized")
                logger.warning("Run: python telegram_client.py --login")
                return False

            # Fetch initial products
            logger.info("Fetching product catalog...")
            products = await telegram_client.get_products(force_refresh=False)
            logger.info(f"Loaded {len(products)} products from catalog")
            return True
        except Exception as e:
            logger.error(f"Failed to connect Telegram: {e}")
            return False

    async def _connect_wa_bridge(self) -> bool:
        """
        Connect to WhatsApp REST API bridge

        Returns:
            True if connected successfully
        """
        try:
            logger.info("Connecting to WhatsApp bridge...")
            await wa_client.connect()

            # Check if bridge is healthy
            if await wa_client.is_connected():
                logger.info("WhatsApp bridge connected and healthy")
                return True
            else:
                logger.warning("WhatsApp bridge connected but not authenticated")
                logger.warning("Make sure wa_client.js is running and WhatsApp is paired")
                return True  # Continue anyway, bridge might connect later
        except Exception as e:
            logger.error(f"Failed to connect WhatsApp bridge: {e}")
            return False

    async def _setup_handlers(self):
        """Setup message handlers and webhook server"""
        logger.info("Setting up message handlers...")
        message_handler.set_wa_client(wa_client)

        # Start webhook server to receive messages from wa_client.js
        logger.info("Starting webhook server...")
        self.webhook_server = create_webhook_server(
            host=config.WEBHOOK_HOST,
            port=config.WEBHOOK_PORT,
            auto_start=True
        )

        # Register message handler with webhook server
        async def webhook_message_handler(webhook_msg):
            """Handle incoming webhook messages from Node.js wa_client"""
            try:
                await message_handler.handle_message(
                    sender_jid=webhook_msg.sender,
                    message_text=webhook_msg.message
                )
            except Exception as e:
                logger.error(f"Error handling webhook message: {e}")

        self.webhook_server.add_message_handler(webhook_message_handler)
        logger.info(f"Webhook server started on http://{config.WEBHOOK_HOST}:{config.WEBHOOK_PORT}")
        logger.info("Message handlers configured")

    async def start(self) -> None:
        """
        Start the bot

        Sequence:
        1. Connect database
        2. Connect Telegram (product scraper)
        3. Connect WhatsApp bridge
        4. Setup message handlers
        5. Run main loop
        """
        self.print_banner()

        # Step 1: Connect database
        if not await self._connect_database():
            logger.error("Failed to start: Database connection failed")
            return

        # Step 2: Connect Telegram
        telegram_ok = await self._connect_telegram()
        if not telegram_ok:
            logger.warning("Continuing without Telegram - products may not be available")

        # Step 3: Connect WhatsApp bridge
        if not await self._connect_wa_bridge():
            logger.error("Failed to start: WhatsApp bridge connection failed")
            await db.disconnect()
            return

        # Step 4: Setup handlers
        await self._setup_handlers()

        # Mark as running
        self.running = True

        # Print status
        logger.info("="*50)
        logger.info("TAM STORE BOT is running!")
        logger.info("Press Ctrl+C to stop")
        logger.info("="*50)

        # Step 5: Main loop - wait for shutdown
        try:
            await self.shutdown_event.wait()
        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()

    async def stop(self) -> None:
        """
        Stop the bot gracefully

        Cleanup sequence:
        1. Stop WhatsApp client
        2. Stop Telegram client
        3. Disconnect database
        4. Log final stats
        """
        if not self.running:
            return

        logger.info("Shutting down TAM STORE BOT...")
        self.running = False

        # Cancel listen task if running
        if self._listen_task and not self._listen_task.done():
            self._listen_task.cancel()
            try:
                await self._listen_task
            except asyncio.CancelledError:
                pass

        # Step 0: Stop webhook server
        try:
            if self.webhook_server:
                logger.info("Stopping webhook server...")
                self.webhook_server.stop()
        except Exception as e:
            logger.error(f"Error stopping webhook server: {e}")

        # Step 1: Stop WhatsApp
        try:
            logger.info("Disconnecting WhatsApp...")
            await wa_client.disconnect()
        except Exception as e:
            logger.error(f"Error disconnecting WhatsApp: {e}")

        # Step 2: Stop Telegram
        try:
            logger.info("Disconnecting Telegram...")
            await telegram_client.stop()
        except Exception as e:
            logger.error(f"Error disconnecting Telegram: {e}")

        # Step 3: Disconnect database
        try:
            logger.info("Disconnecting database...")
            await db.disconnect()
        except Exception as e:
            logger.error(f"Error disconnecting database: {e}")

        # Step 4: Log final stats
        try:
            summary = order_manager.get_order_summary()
            logger.info(summary)
        except Exception as e:
            logger.error(f"Error getting order summary: {e}")

        logger.info("TAM STORE BOT stopped")


# Global bot instance
bot = TamStoreBot()


def signal_handler(sig, frame):
    """Handle SIGINT and SIGTERM"""
    bot.handle_signal(sig)


async def pair_qr():
    """Pair WhatsApp using QR code (legacy - for wa-web.js)"""
    print("\n" + "="*50)
    print("WHATSAPP PAIRING - QR CODE METHOD")
    print("="*50)
    print("\nNOTE: This bot uses REST API bridge (wa_client.js)")
    print("Please start the bridge first: node wa_client.js")
    print("\nThe bridge will show QR code for pairing.")
    print("="*50)


async def pair_code():
    """Pair WhatsApp using phone number (legacy - for wa-web.js)"""
    print("\n" + "="*50)
    print("WHATSAPP PAIRING - PHONE CODE METHOD")
    print("="*50)
    print("\nNOTE: This bot uses REST API bridge (wa_client.js)")
    print("Please start the bridge first: node wa_client.js")
    print("\nThe bridge will handle pairing.")
    print("="*50)


async def run_bot():
    """Run the bot"""
    await bot.start()


async def test_connection():
    """Test all connections"""
    print("\n" + "="*50)
    print("TAM STORE BOT - CONNECTION TEST")
    print("="*50)

    # Test database
    print("\n[1/3] Testing Database...")
    try:
        await db.connect()
        stats = await db.get_order_stats()
        print(f"  Database: OK (Total orders: {stats['total']})")
        await db.disconnect()
    except Exception as e:
        print(f"  Database: FAILED - {e}")

    # Test Telegram
    print("\n[2/3] Testing Telegram...")
    try:
        if await telegram_client.start():
            products = await telegram_client.get_products()
            print(f"  Telegram: OK ({len(products)} products)")
            await telegram_client.stop()
        else:
            print("  Telegram: NOT AUTHORIZED")
            print("  Run: python telegram_client.py --login")
    except Exception as e:
        print(f"  Telegram: FAILED - {e}")

    # Test WhatsApp bridge
    print("\n[3/3] Testing WhatsApp Bridge...")
    try:
        await wa_client.connect()
        if await wa_client.is_connected():
            print("  WhatsApp: OK (Connected)")
        else:
            print("  WhatsApp: Bridge running but not authenticated")
        await wa_client.disconnect()
    except Exception as e:
        print(f"  WhatsApp: FAILED - {e}")
        print("  Make sure wa_client.js is running: node wa_client.js")

    print("\n" + "="*50)
    print("Test completed!")
    print("="*50)


def main():
    """
    CLI entry point
    Handles command line arguments and runs appropriate action
    """
    parser = argparse.ArgumentParser(
        description="TAM STORE BOT - WhatsApp Order Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py               Run bot
  python main.py --test        Test all connections
  python main.py --pair-qr     Show pairing instructions
  python main.py --pair-code   Show pairing instructions
        """
    )

    parser.add_argument(
        '--pair-qr',
        action='store_true',
        help='Show WhatsApp pairing instructions (QR method)'
    )

    parser.add_argument(
        '--pair-code',
        action='store_true',
        help='Show WhatsApp pairing instructions (code method)'
    )

    parser.add_argument(
        '--test',
        action='store_true',
        help='Test all connections (database, telegram, whatsapp)'
    )

    parser.add_argument(
        '--version',
        action='version',
        version='TAM STORE BOT v1.0.0'
    )

    args = parser.parse_args()

    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    # Run appropriate action
    if args.pair_qr:
        asyncio.run(pair_qr())
    elif args.pair_code:
        asyncio.run(pair_code())
    elif args.test:
        asyncio.run(test_connection())
    else:
        asyncio.run(run_bot())


if __name__ == "__main__":
    main()
