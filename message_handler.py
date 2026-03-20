"""
Message Handler - Routes and handles incoming WhatsApp messages
Enhanced with comprehensive error handling, input validation, and graceful degradation
"""
import logging
import re
import time
from typing import Optional, Tuple, List

import config
from telegram_client import telegram_client
from order_manager import order_manager
from message_formatter import WhatsAppFormatter
from product_parser import ProductParser
from models import Product
from database import db, DatabaseError, DatabaseOperationError

logger = logging.getLogger(__name__)

# Constants for input validation
MAX_MESSAGE_LENGTH = 1000
MAX_QUANTITY = 100
MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 100

# User-friendly error messages (don't expose internal details)
ERROR_MESSAGES = {
    'generic': "Maaf, terjadi error. Coba lagi ya! 🙏",
    'invalid_input': "Maaf, input tidak valid. Coba ketik *bantuan* untuk panduan.",
    'database_error': "Maaf, ada gangguan sistem. Coba lagi dalam beberapa saat.",
    'network_error': "Maaf, ada gangguan koneksi. Coba lagi ya!",
    'product_unavailable': "Maaf, produk tidak tersedia saat ini.",
    'rate_limited': "Mohon tunggu sebentar sebelum mengirim pesan lagi.",
}


def mask_phone(phone: str) -> str:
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


def normalize_phone(phone: str) -> str:
    """
    Normalize phone number to standard format (digits only)

    Args:
        phone: Phone number in any format

    Returns:
        Normalized phone string (digits only, without @s.whatsapp.net)
    """
    # Remove @s.whatsapp.net suffix if present
    phone = phone.replace("@s.whatsapp.net", "")
    # Keep only digits
    return re.sub(r'\D', '', phone)


class MessageHandler:
    """Handles incoming WhatsApp messages and routes to appropriate actions"""

    def __init__(self):
        self.wa_client = None  # Set by main.py

    def set_wa_client(self, client):
        """Set WhatsApp client reference"""
        self.wa_client = client

    def is_owner(self, sender_phone: str) -> bool:
        """
        Check if sender is the store owner

        Args:
            sender_phone: Sender phone/JID

        Returns:
            True if sender is owner
        """
        sender_normalized = normalize_phone(sender_phone)
        owner_normalized = normalize_phone(config.OWNER_PHONE)
        return sender_normalized == owner_normalized

    async def handle_message(self, sender_jid: str, message_text: str):
        """
        Main message handler - routes messages to appropriate functions
        With input validation and graceful error handling

        Args:
            sender_jid: Sender WhatsApp JID (e.g., 628221081993@s.whatsapp.net)
            message_text: Message text content
        """
        start_time = time.time()
        masked_sender = mask_phone(sender_jid)

        try:
            # Input validation
            if not message_text or not isinstance(message_text, str):
                logger.warning(f"Invalid message from {masked_sender}: empty or not string")
                await self._send_message(sender_jid, ERROR_MESSAGES['invalid_input'])
                return

            # Truncate overly long messages
            if len(message_text) > MAX_MESSAGE_LENGTH:
                logger.warning(f"Message truncated from {masked_sender}: {len(message_text)} chars")
                message_text = message_text[:MAX_MESSAGE_LENGTH]

            # Log incoming message (mask phone for privacy, truncate long messages)
            msg_preview = message_text[:50] + "..." if len(message_text) > 50 else message_text
            logger.info(f"RECV | From: {masked_sender} | Message: {msg_preview}")

            # Normalize message
            text = message_text.strip().lower()

            # Detect and log command type
            command_type = self._detect_command_type(text)
            logger.debug(f"Processing command: {command_type} from {masked_sender}")

            # Handle /done command (owner only)
            if text.startswith("/done ") or text.startswith("done "):
                await self._handle_done(sender_jid, message_text)

            # Handle /status command
            elif text.startswith("/status ") or text.startswith("status "):
                await self._handle_status(sender_jid, message_text)

            # Handle /myorders or /orders command
            elif text in ["/myorders", "/orders", "myorders", "orders"]:
                await self._handle_my_orders(sender_jid)

            # Handle /pending command (owner only)
            elif text in ["/pending", "pending"]:
                await self._handle_pending_orders(sender_jid)

            # Handle /help command
            elif text in ["/help", "help", "bantuan", "?"]:
                await self._handle_help(sender_jid)

            # Handle start/greeting
            elif text in ["start", "/start", "hi", "halo", "hello"]:
                await self._handle_start(sender_jid)

            # Handle catalog request
            elif text in ["katalog", "catalog", "produk", "list", "menu"]:
                await self._handle_catalog(sender_jid)

            # Handle order command
            elif text.startswith("order ") or text.startswith("pesan "):
                await self._handle_order_command(sender_jid, message_text)

            else:
                # Try to parse as product search or order
                await self._handle_product_query(sender_jid, message_text)

            # Log processing time
            elapsed = (time.time() - start_time) * 1000
            logger.info(f"DONE | {command_type} | From: {masked_sender} | Time: {elapsed:.2f}ms")

        except (DatabaseError, DatabaseOperationError) as e:
            # Database-specific errors - use user-friendly message
            elapsed = (time.time() - start_time) * 1000
            logger.error(
                f"DATABASE ERROR | From: {masked_sender} | Time: {elapsed:.2f}ms | "
                f"Error: {type(e).__name__}",
                exc_info=True
            )
            await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])

        except Exception as e:
            # Generic error handling - don't expose internal details
            elapsed = (time.time() - start_time) * 1000
            logger.error(
                f"ERROR | From: {masked_sender} | Time: {elapsed:.2f}ms | "
                f"Error: {type(e).__name__}: {e}",
                exc_info=True
            )
            await self._send_error(sender_jid, ERROR_MESSAGES['generic'])

    def _detect_command_type(self, text: str) -> str:
        """
        Detect command type for logging purposes

        Args:
            text: Normalized message text

        Returns:
            Command type string for logging
        """
        if text.startswith("/done ") or text.startswith("done "):
            return "CMD_DONE"
        elif text.startswith("/status ") or text.startswith("status "):
            return "CMD_STATUS"
        elif text in ["/myorders", "/orders", "myorders", "orders"]:
            return "CMD_MYORDERS"
        elif text in ["/pending", "pending"]:
            return "CMD_PENDING"
        elif text in ["/help", "help", "bantuan", "?"]:
            return "CMD_HELP"
        elif text in ["start", "/start", "hi", "halo", "hello"]:
            return "CMD_START"
        elif text in ["katalog", "catalog", "produk", "list", "menu"]:
            return "CMD_CATALOG"
        elif text.startswith("order ") or text.startswith("pesan "):
            return "CMD_ORDER"
        else:
            return "QUERY"
    
    async def _handle_start(self, sender_jid: str):
        """Handle start/greeting message"""
        message = (
            "👋 *Halo! Selamat datang di TAM STORE*\n\n"
            "🛒 *Premium Account Reseller*\n"
            "Jual akun premium berbagai platform\n\n"
            "📋 *Menu Utama:*\n"
            "• Ketik *katalog* - Lihat semua produk\n"
            "• Ketik nama produk - Info detail\n"
            "• Ketik *bantuan* - Panduan lengkap\n\n"
            "💳 *Pembayaran:* QRIS\n"
            "🚀 *Proses:* Cepat & Aman\n\n"
            "Mau order apa hari ini? 😊"
        )
        await self._send_message(sender_jid, message)
    
    async def _handle_catalog(self, sender_jid: str):
        """Handle catalog request with graceful degradation"""
        logger.debug(f"Fetching catalog for {mask_phone(sender_jid)}")

        # Send loading message
        await self._send_message(sender_jid, WhatsAppFormatter.format_loading())

        try:
            # Fetch products with graceful degradation
            products = await telegram_client.get_products(force_refresh=False)
            logger.debug(f"Catalog fetched: {len(products)} products")

            if not products:
                # Graceful degradation - products unavailable
                await self._send_message(
                    sender_jid,
                    "📦 *Katalog sedang di-update*\n\nCoba lagi dalam beberapa menit ya! 🙏"
                )
                return

            # Format and send catalog
            catalog_text = WhatsAppFormatter.format_catalog(products)
            await self._send_message(sender_jid, catalog_text)

        except Exception as e:
            logger.error(f"Error fetching catalog: {type(e).__name__}: {e}")
            await self._send_message(
                sender_jid,
                ERROR_MESSAGES['product_unavailable']
            )
    
    async def _handle_help(self, sender_jid: str):
        """Handle help request"""
        message = (
            "❓ *PANDUAN TAM STORE BOT*\n"
            "=" * 35 + "\n\n"
            "📋 *CARA LIHAT KATALOG*\n"
            "Ketik: *katalog* atau *produk*\n\n"
            "🔍 *CARA CEK PRODUK*\n"
            "Ketik nama produk yang dicari\n"
            "Contoh: *netflix* atau *spotify*\n\n"
            "🛒 *CARA ORDER*\n"
            "1. Ketik nama produk\n"
            "2. Pilih variant (jika ada)\n"
            "3. Konfirmasi jumlah\n"
            "4. Scan QRIS untuk bayar\n"
            "5. Kirim bukti pembayaran\n\n"
            "💳 *PEMBAYARAN*\n"
            "• Via QRIS TAM STORE\n"
            "• Transfer sesuai nominal\n"
            "• Kirim screenshot bukti\n\n"
            "⏰ *JAM OPERASIONAL*\n"
            "Senin - Minggu: 08:00 - 22:00 WIB\n\n"
            "📞 *BUTUH BANTUAN?*\n"
            "Hubungi admin untuk pertanyaan\n\n"
            "_Terima kasih sudah order di TAM STORE!_ 🚀"
        )
        await self._send_message(sender_jid, message)
    
    async def _handle_product_query(self, sender_jid: str, query: str):
        """
        Handle product search/query with input validation
        Tries to find matching product and show details
        """
        # Input validation
        query = query.strip()
        if len(query) < MIN_QUERY_LENGTH:
            await self._send_message(
                sender_jid,
                "❓ Ketik minimal 2 karakter untuk mencari produk\n\nAtau ketik *katalog* untuk lihat semua produk 📋"
            )
            return

        if len(query) > MAX_QUERY_LENGTH:
            query = query[:MAX_QUERY_LENGTH]

        try:
            # Get products with graceful degradation
            products = await telegram_client.get_products()

            if not products:
                await self._send_message(sender_jid, ERROR_MESSAGES['product_unavailable'])
                return

            # Search for matching product
            query_lower = query.lower()
            matches = [p for p in products if query_lower in p.name.lower()]

            if not matches:
                # No match - suggest catalog
                message = (
                    f"❓ *Produk '{query}' tidak ditemukan*\n\n"
                    "Ketik *katalog* untuk lihat semua produk yang tersedia 📋"
                )
                await self._send_message(sender_jid, message)
                return

            if len(matches) == 1:
                # Single match - show detail
                product = matches[0]
                detail = WhatsAppFormatter.format_product_detail(product)
                await self._send_message(sender_jid, detail)

                # Offer to order
                if product.available:
                    await self._offer_order(sender_jid, product)
            else:
                # Multiple matches - list them (limit to 10)
                message = f"🔍 *Ditemukan {len(matches)} produk:*\n\n"
                for i, p in enumerate(matches[:10], 1):
                    status = "✅" if p.available else "❌"
                    message += f"{i}. {status} {p.name} - {p.variant}\n"
                if len(matches) > 10:
                    message += f"\n_...dan {len(matches) - 10} produk lainnya_\n"
                message += "\n💡 Ketik nama produk untuk detail lengkap"
                await self._send_message(sender_jid, message)

        except Exception as e:
            logger.error(f"Error in product query: {type(e).__name__}: {e}")
            await self._send_message(sender_jid, ERROR_MESSAGES['product_unavailable'])
    
    async def _offer_order(self, sender_jid: str, product: Product):
        """Offer to create order for product"""
        message = (
            f"\n📦 *Mau order {product.name}?*\n"
            f"Konfirmasi dengan ketik:\n"
            f"*order {product.name}*\n\n"
            f"Atau ketik jumlah yang mau dibeli:\n"
            f"*order {product.name} 2* (untuk 2 unit)"
        )
        await self._send_message(sender_jid, message)
    
    async def _handle_order_command(self, sender_jid: str, command: str):
        """
        Handle order command with input validation
        Format: order <product_name> [quantity]
        """
        # Parse command
        parts = command.strip().split()
        if len(parts) < 2:
            await self._send_message(sender_jid, "Format: *order <nama produk> [jumlah]*")
            return

        # Extract product name and quantity
        product_name = " ".join(parts[1:-1]) if len(parts) > 2 and parts[-1].isdigit() else " ".join(parts[1:])

        # Validate quantity
        try:
            if len(parts) > 2 and parts[-1].isdigit():
                quantity = int(parts[-1])
                if quantity < 1:
                    quantity = 1
                elif quantity > MAX_QUANTITY:
                    await self._send_message(
                        sender_jid,
                        f"❌ Maksimum order adalah {MAX_QUANTITY} unit per transaksi"
                    )
                    return
            else:
                quantity = 1
        except ValueError:
            quantity = 1

        try:
            # Find product with graceful degradation
            product = await telegram_client.get_product_detail(product_name)

            if not product:
                message = f"❌ Produk '{product_name}' tidak ditemukan\n\nKetik *katalog* untuk lihat produk"
                await self._send_message(sender_jid, message)
                return

            if not product.available:
                message = f"❌ Maaf, *{product.name}* stok habis\n\nCoba produk lain ya! 🙏"
                await self._send_message(sender_jid, message)
                return

            if quantity > product.stock:
                message = (
                    f"❌ *Stok tidak cukup*\n\n"
                    f"Tersedia: {product.stock}\n"
                    f"Diminta: {quantity}\n\n"
                    f"Silakan kurangi jumlah order 🙏"
                )
                await self._send_message(sender_jid, message)
                return

            # Create order
            order = order_manager.create_order(sender_jid, product, quantity)

            # Format order confirmation
            confirmation = WhatsAppFormatter.format_order_confirmation(
                order_id=order.order_id,
                product_name=product.name,
                variant=product.variant,
                quantity=quantity,
                unit_price=product.price,
                total=order.total,
                qris_url="/qris.jpg"
            )

            # Send confirmation
            await self._send_message(sender_jid, confirmation)

            # Send QRIS image
            if config.QRIS_PATH.exists():
                await self._send_image(sender_jid, config.QRIS_PATH, "QRIS TAM STORE")
            else:
                logger.warning("QRIS image not found at configured path")

            # Notify owner (non-blocking - don't fail order if notification fails)
            try:
                await self._notify_owner_new_order(order)
            except Exception as e:
                logger.error(f"Failed to notify owner for order {order.order_id}: {e}")
                # Don't raise - order was successful

        except Exception as e:
            logger.error(f"Error creating order: {type(e).__name__}: {e}")
            await self._send_error(sender_jid, "Maaf, gagal membuat order. Coba lagi ya!")
    
    async def _notify_owner_new_order(self, order):
        """Send order notification to owner"""
        # Extract phone number from JID (remove @s.whatsapp.net)
        customer_phone = order.customer_jid.split("@")[0]

        message = WhatsAppFormatter.format_new_order_notification(
            order_id=order.order_id,
            customer_phone=customer_phone,
            product_name=order.product.name,
            variant=order.product.variant,
            quantity=order.quantity,
            total=order.total
        )

        await self._send_message(config.OWNER_PHONE, message)
    
    async def _send_message(self, to_jid: str, text: str):
        """Send message via WhatsApp client"""
        if self.wa_client:
            masked_to = mask_phone(to_jid)
            text_preview = text[:30] + "..." if len(text) > 30 else text
            logger.debug(f"SEND | To: {masked_to} | Preview: {text_preview}")
            await self.wa_client.send_message(to_jid, text)
        else:
            logger.error("WA client not set - cannot send message")

    async def _send_image(self, to_jid: str, image_path, caption: str = ""):
        """Send image via WhatsApp client"""
        if self.wa_client:
            masked_to = mask_phone(to_jid)
            logger.debug(f"SEND_IMG | To: {masked_to} | Path: {image_path}")
            await self.wa_client.send_image(to_jid, image_path, caption)
        else:
            logger.error("WA client not set - cannot send image")
    
    async def _send_error(self, to_jid: str, error_msg: str):
        """Send formatted error message"""
        formatted = WhatsAppFormatter.format_error(error_msg)
        await self._send_message(to_jid, formatted)

    async def _handle_done(self, sender_jid: str, command: str):
        """
        Handle /done command - Owner confirms payment for order
        Format: /done <order_id>

        Args:
            sender_jid: Sender WhatsApp JID
            command: Full command text
        """
        # Check if sender is owner
        if not self.is_owner(sender_jid):
            logger.warning(f"Non-owner attempted /done command: {mask_phone(sender_jid)}")
            await self._send_message(sender_jid, "❌ Command ini hanya untuk admin/owner")
            return

        # Parse order_id from command
        parts = command.strip().split()
        if len(parts) < 2:
            await self._send_message(sender_jid, "Format: */done <order_id>*\nContoh: /done TAM-ABC12345")
            return

        order_id = parts[1].upper()

        # Validate order_id format
        if not order_id.startswith("TAM-") or len(order_id) != 12:
            await self._send_message(sender_jid, "❌ Format Order ID tidak valid\n\nContoh: TAM-ABC12345")
            return

        try:
            # Get order from database
            order = await db.get_order(order_id)

            if not order:
                await self._send_message(sender_jid, f"❌ Order ID `{order_id}` tidak ditemukan")
                return

            if order['status'] != 'pending':
                await self._send_message(
                    sender_jid,
                    f"⚠️ Order `{order_id}` sudah berstatus *{order['status']}*\n\nTidak perlu dikonfirmasi lagi."
                )
                return

            # Confirm payment in database
            success = await db.confirm_payment(order_id)

            if not success:
                await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])
                return

            # Send confirmation to owner
            owner_msg = (
                f"✅ *KONFIRMASI BERHASIL*\n\n"
                f"Order ID: `{order_id}`\n"
                f"Status: *PAID* 💰\n\n"
                f"Customer akan menerima notifikasi pembayaran dikonfirmasi."
            )
            await self._send_message(sender_jid, owner_msg)

            # Send notification to customer (non-blocking)
            try:
                customer_jid = order['customer_phone']
                if not customer_jid.endswith("@s.whatsapp.net"):
                    customer_jid = f"{customer_jid}@s.whatsapp.net"

                customer_msg = WhatsAppFormatter.format_payment_confirmed(
                    order_id=order['order_id'],
                    product_name=order['product_name'],
                    variant=order['variant'],
                    quantity=order['quantity'],
                    total=order['total']
                )

                await self._send_message(customer_jid, customer_msg)
            except Exception as e:
                logger.error(f"Failed to notify customer for {order_id}: {e}")
                # Don't fail - owner confirmation was successful

            logger.info(f"Payment confirmed for order {order_id} by owner")

        except (DatabaseError, DatabaseOperationError) as e:
            logger.error(f"Database error in _handle_done: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])
        except Exception as e:
            logger.error(f"Error in _handle_done: {type(e).__name__}: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['generic'])

    async def _handle_status(self, sender_jid: str, command: str):
        """
        Handle /status command - Check order status with validation
        Format: /status <order_id>

        Args:
            sender_jid: Sender WhatsApp JID
            command: Full command text
        """
        # Parse order_id from command
        parts = command.strip().split()
        if len(parts) < 2:
            await self._send_message(sender_jid, "Format: */status <order_id>*\nContoh: /status TAM-ABC12345")
            return

        order_id = parts[1].upper()

        # Validate order_id format
        if not order_id.startswith("TAM-") or len(order_id) != 12:
            await self._send_message(sender_jid, "❌ Format Order ID tidak valid\n\nContoh: TAM-ABC12345")
            return

        try:
            # Get order from database
            order = await db.get_order(order_id)

            if not order:
                await self._send_message(sender_jid, f"❌ Order ID `{order_id}` tidak ditemukan")
                return

            # Normalize customer phone for comparison
            customer_phone = order['customer_phone'].replace("@s.whatsapp.net", "")
            sender_phone = sender_jid.replace("@s.whatsapp.net", "")

            # Check if sender is the customer or owner
            is_customer = normalize_phone(customer_phone) == normalize_phone(sender_phone)
            is_owner_check = self.is_owner(sender_jid)

            if not is_customer and not is_owner_check:
                logger.warning(f"Unauthorized status check: {mask_phone(sender_jid)} for {order_id}")
                await self._send_message(sender_jid, "❌ Kamu tidak bisa melihat order ini")
                return

            # Format and send order status
            status_msg = WhatsAppFormatter.format_order_status(
                order_id=order['order_id'],
                status=order['status'],
                product_name=order['product_name'],
                variant=order['variant'],
                total=order['total'],
                created_at=order['created_at']
            )

            await self._send_message(sender_jid, status_msg)

            logger.info(f"Order status checked: {order_id} by {mask_phone(sender_jid)}")

        except (DatabaseError, DatabaseOperationError) as e:
            logger.error(f"Database error in _handle_status: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])
        except Exception as e:
            logger.error(f"Error in _handle_status: {type(e).__name__}: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['generic'])

    async def _handle_my_orders(self, sender_jid: str):
        """
        Handle /myorders or /orders command - Show customer's orders

        Args:
            sender_jid: Sender WhatsApp JID
        """
        try:
            # Get customer phone (without suffix)
            customer_phone = sender_jid.replace("@s.whatsapp.net", "")

            # Get orders from database
            orders = await db.get_orders_by_customer(customer_phone)

            # Format and send order list
            orders_msg = WhatsAppFormatter.format_order_list(orders)
            await self._send_message(sender_jid, orders_msg)

            logger.info(f"Orders list requested by {mask_phone(sender_jid)}, found {len(orders)} orders")

        except (DatabaseError, DatabaseOperationError) as e:
            logger.error(f"Database error in _handle_my_orders: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])
        except Exception as e:
            logger.error(f"Error in _handle_my_orders: {type(e).__name__}: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['generic'])

    async def _handle_pending_orders(self, sender_jid: str):
        """
        Handle /pending command - Show all pending orders (owner only)

        Args:
            sender_jid: Sender WhatsApp JID
        """
        # Check if sender is owner
        if not self.is_owner(sender_jid):
            logger.warning(f"Non-owner attempted /pending command: {mask_phone(sender_jid)}")
            await self._send_message(sender_jid, "❌ Command ini hanya untuk admin/owner")
            return

        try:
            # Get pending orders from database
            pending_orders = await db.get_pending_orders()

            # Format and send pending orders list
            pending_msg = WhatsAppFormatter.format_pending_orders(pending_orders)
            await self._send_message(sender_jid, pending_msg)

            logger.info(f"Pending orders requested by owner, found {len(pending_orders)} orders")

        except (DatabaseError, DatabaseOperationError) as e:
            logger.error(f"Database error in _handle_pending_orders: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['database_error'])
        except Exception as e:
            logger.error(f"Error in _handle_pending_orders: {type(e).__name__}: {e}")
            await self._send_error(sender_jid, ERROR_MESSAGES['generic'])


# Singleton instance
message_handler = MessageHandler()
