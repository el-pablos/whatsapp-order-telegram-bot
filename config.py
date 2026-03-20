"""
Configuration for WhatsApp Order Telegram Bot
Semua credentials dibaca dari environment variables untuk keamanan
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Base directory
BASE_DIR = Path(__file__).parent.absolute()

# Telegram API Credentials (dari environment)
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH", "")

# Validasi credentials
if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
    raise ValueError("TELEGRAM_API_ID dan TELEGRAM_API_HASH harus diset di file .env")

# Target bot
TARGET_BOT = "@premiumisme_bot"

# Session files
SESSION_DIR = BASE_DIR / "sessions"
SESSION_NAME = "tam_store_session"
WA_SESSION_DIR = SESSION_DIR / "wa"
WA_SESSION_NAME = "tam_store_wa"

# Owner phone (dari environment)
OWNER_PHONE = os.getenv("OWNER_PHONE", "")
if not OWNER_PHONE:
    raise ValueError("OWNER_PHONE harus diset di file .env")

# Normalize phone format
if not OWNER_PHONE.endswith("@s.whatsapp.net"):
    OWNER_PHONE = f"{OWNER_PHONE}@s.whatsapp.net"

# API Server
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8765"))

# WhatsApp Bridge
WA_BRIDGE_PORT = int(os.getenv("WA_BRIDGE_PORT", "3001"))
WA_BRIDGE_URL = f"http://localhost:{WA_BRIDGE_PORT}"

# Webhook Server (receives messages from Node.js WA client)
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "127.0.0.1")
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8766"))

# Price markup
PRICE_MARKUP = int(os.getenv("PRICE_MARKUP", "5000"))

# QRIS
QRIS_PATH = BASE_DIR / "qris.jpg"

# Timeout
BOT_RESPONSE_TIMEOUT = int(os.getenv("BOT_RESPONSE_TIMEOUT", "30"))

# Logging Configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "bot.log"
LOG_MAX_SIZE = int(os.getenv("LOG_MAX_SIZE", "10485760"))  # 10MB default
LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", "5"))  # Keep 5 backup files
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Ensure log directory exists
LOG_DIR.mkdir(exist_ok=True)

# Database
DATABASE_PATH = BASE_DIR / "data" / "orders.db"
DATABASE_TYPE = os.getenv("DB_TYPE", "sqlite")  # sqlite, mysql, or redis

# MySQL Configuration
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "whatsapp_seller_db")
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))

# Redis Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DATABASE = int(os.getenv("REDIS_DATABASE", "0"))
REDIS_USERNAME = os.getenv("REDIS_USERNAME", "default")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
REDIS_SSL = os.getenv("REDIS_SSL", "false").lower() == "true"
REDIS_POOL_SIZE = int(os.getenv("REDIS_POOL_SIZE", "10"))

# Ensure database directory exists
(BASE_DIR / "data").mkdir(exist_ok=True)
SESSION_DIR.mkdir(exist_ok=True)
WA_SESSION_DIR.mkdir(exist_ok=True)
