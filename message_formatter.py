"""
WhatsApp Message Formatters for TAM STORE
Provides formatted text responses for WhatsApp customers
"""
from typing import List
from collections import defaultdict
from models import Product


class WhatsAppFormatter:
    """Format messages for WhatsApp with emojis and proper styling"""
    
    @staticmethod
    def format_catalog(products: List[Product]) -> str:
        """
        Format full catalog grouped by category (name)
        
        Args:
            products: List of Product objects
            
        Returns:
            Formatted catalog string ready for WhatsApp
        """
        if not products:
            return "❌ *Maaf, stok lagi kosong semua*\n\nCoba cek lagi nanti ya! 🙏"
        
        # Group products by name (category)
        grouped = defaultdict(list)
        for product in products:
            if product.available:
                grouped[product.name].append(product)
        
        if not grouped:
            return "❌ *Maaf, stok lagi kosong semua*\n\nCoba cek lagi nanti ya! 🙏"
        
        # Build catalog message
        lines = [
            "🛒 *KATALOG PRODUK TAM STORE*",
            "=" * 35,
            ""
        ]
        
        for idx, (name, variants) in enumerate(sorted(grouped.items()), 1):
            lines.append(f"📦 *{idx}. {name}*")
            
            for variant in variants:
                price_str = f"Rp {variant.price:,}".replace(",", ".")
                stock_emoji = "✅" if variant.stock > 5 else "⚠️"
                stock_text = f"{variant.stock} stok" if variant.stock > 0 else "Habis"
                
                lines.append(f"   • {variant.variant}")
                lines.append(f"     💰 {price_str}")
                lines.append(f"     {stock_emoji} {stock_text}")
            
            lines.append("")  # Spacing between categories
        
        lines.extend([
            "=" * 35,
            "📲 *Cara Order:*",
            "Ketik nama produk yang mau dibeli",
            "",
            "💳 *Pembayaran via QRIS*",
            "🚀 *Proses cepat & aman*",
            "",
            "_Data stok dari database TAM STORE_"
        ])
        
        return "\n".join(lines)
    
    @staticmethod
    def format_product_detail(product: Product) -> str:
        """
        Format single product detail
        
        Args:
            product: Product object
            
        Returns:
            Formatted product detail string
        """
        price_str = f"Rp {product.price:,}".replace(",", ".")
        original_str = f"Rp {product.original_price:,}".replace(",", ".")
        stock_emoji = "✅" if product.available else "❌"
        stock_text = f"{product.stock} tersedia" if product.available else "Stok habis"
        
        lines = [
            f"📦 *{product.name}*",
            f"🏷️ Variant: *{product.variant}*",
            "",
            f"💰 *Harga: {price_str}*",
            f"   _(Harga modal: {original_str})_",
            "",
            f"{stock_emoji} *Stok: {stock_text}*",
            "",
        ]
        
        if product.available:
            lines.extend([
                "✅ *Siap order sekarang!*",
                "",
                "💡 *Cara Order:*",
                "Konfirmasi jumlah yang mau dibeli,",
                "nanti dikasih QRIS untuk pembayaran",
                "",
                "_Data dari database TAM STORE_"
            ])
        else:
            lines.extend([
                "❌ *Maaf, stok habis*",
                "Cek produk lain atau tunggu restock ya! 🙏"
            ])
        
        return "\n".join(lines)
    
    @staticmethod
    def format_order_confirmation(
        order_id: str,
        product_name: str,
        variant: str,
        quantity: int,
        unit_price: int,
        total: int,
        qris_url: str = "/static/qris.jpg"
    ) -> str:
        """
        Format order confirmation with QRIS payment instructions
        
        Args:
            order_id: Unique order ID
            product_name: Product name
            variant: Product variant
            quantity: Order quantity
            unit_price: Price per unit
            total: Total payment amount
            qris_url: URL to QRIS image
            
        Returns:
            Formatted order confirmation string
        """
        unit_str = f"Rp {unit_price:,}".replace(",", ".")
        total_str = f"Rp {total:,}".replace(",", ".")
        
        lines = [
            "✅ *ORDER BERHASIL DIBUAT*",
            "=" * 35,
            "",
            f"🆔 *Order ID:* `{order_id}`",
            f"📦 *Produk:* {product_name}",
            f"🏷️ *Variant:* {variant}",
            f"📊 *Jumlah:* {quantity}x",
            f"💵 *Harga Satuan:* {unit_str}",
            "",
            f"💰 *TOTAL BAYAR: {total_str}*",
            "",
            "=" * 35,
            "💳 *CARA PEMBAYARAN*",
            "",
            "1️⃣ Scan QRIS di bawah ini",
            "2️⃣ Transfer sesuai total di atas",
            "3️⃣ Kirim bukti bayar ke sini",
            "",
            f"🖼️ *QRIS TAM STORE:*",
            f"_(Lihat gambar QRIS)_",
            "",
            "⏰ *Konfirmasi dalam 1 jam*",
            "📲 Setelah bayar, langsung kirim screenshot",
            "",
            "=" * 35,
            "✨ *Terima kasih sudah order!*",
            "",
            "_Proses cepat & aman di TAM STORE_ 🚀"
        ]
        
        return "\n".join(lines)
    
    @staticmethod
    def format_loading() -> str:
        """Format loading message while fetching data"""
        return "⏳ *Tunggu sebentar ya...*\n\nLagi ambil data stok terbaru dari database TAM STORE 🔄"
    
    @staticmethod
    def format_error(error_message: str) -> str:
        """Format error message"""
        return f"❌ *Oops, ada masalah!*\n\n{error_message}\n\nCoba lagi nanti ya 🙏"

    @staticmethod
    def format_payment_confirmed(
        order_id: str,
        product_name: str,
        variant: str,
        quantity: int,
        total: int
    ) -> str:
        """
        Format payment confirmation message for customer

        Args:
            order_id: Unique order ID
            product_name: Product name
            variant: Product variant
            quantity: Order quantity
            total: Total payment amount

        Returns:
            Formatted payment confirmation string
        """
        total_str = f"Rp {total:,}".replace(",", ".")

        lines = [
            "✅ *PEMBAYARAN BERHASIL DIKONFIRMASI*",
            "=" * 35,
            "",
            f"🆔 *Order ID:* `{order_id}`",
            f"📦 *Produk:* {product_name}",
            f"🏷️ *Variant:* {variant}",
            f"📊 *Jumlah:* {quantity}x",
            f"💰 *Total:* {total_str}",
            "",
            "=" * 35,
            "",
            "🎉 *Terima kasih atas pembayarannya!*",
            "",
            "📦 Produk kamu sedang diproses",
            "⏳ Mohon tunggu konfirmasi pengiriman",
            "",
            "💬 Jika ada pertanyaan, langsung chat aja ya!",
            "",
            "_TAM STORE - Proses cepat & aman_ 🚀"
        ]

        return "\n".join(lines)

    @staticmethod
    def format_new_order_notification(
        order_id: str,
        customer_phone: str,
        product_name: str,
        variant: str,
        quantity: int,
        total: int
    ) -> str:
        """
        Format new order notification for owner

        Args:
            order_id: Unique order ID
            customer_phone: Customer phone number
            product_name: Product name
            variant: Product variant
            quantity: Order quantity
            total: Total payment amount

        Returns:
            Formatted order notification string for owner
        """
        total_str = f"Rp {total:,}".replace(",", ".")

        lines = [
            "🔔 *ORDER BARU MASUK!*",
            "=" * 35,
            "",
            f"🆔 *Order ID:* `{order_id}`",
            f"📱 *Customer:* {customer_phone}",
            "",
            f"📦 *Produk:* {product_name}",
            f"🏷️ *Variant:* {variant}",
            f"📊 *Jumlah:* {quantity}x",
            f"💰 *Total:* {total_str}",
            "",
            "=" * 35,
            "",
            "📋 *Setelah pembayaran dikonfirmasi:*",
            f"Ketik: `/done {order_id}`",
            "",
            "_Notifikasi otomatis TAM STORE_ 🤖"
        ]

        return "\n".join(lines)

    @staticmethod
    def format_order_status(
        order_id: str,
        status: str,
        product_name: str,
        variant: str,
        total: int,
        created_at: str
    ) -> str:
        """
        Format order status for customer inquiry

        Args:
            order_id: Unique order ID
            status: Order status (pending, paid, delivered, cancelled)
            product_name: Product name
            variant: Product variant
            total: Total payment amount
            created_at: Order creation timestamp

        Returns:
            Formatted order status string
        """
        total_str = f"Rp {total:,}".replace(",", ".")

        # Status emoji mapping
        status_emoji = {
            "pending": "⏳",
            "paid": "✅",
            "delivered": "📦",
            "cancelled": "❌"
        }

        status_text = {
            "pending": "Menunggu Pembayaran",
            "paid": "Pembayaran Dikonfirmasi",
            "delivered": "Sudah Dikirim",
            "cancelled": "Dibatalkan"
        }

        emoji = status_emoji.get(status, "❓")
        text = status_text.get(status, status.capitalize())

        lines = [
            "📋 *STATUS ORDER*",
            "=" * 35,
            "",
            f"🆔 *Order ID:* `{order_id}`",
            f"{emoji} *Status:* {text}",
            "",
            f"📦 *Produk:* {product_name}",
            f"🏷️ *Variant:* {variant}",
            f"💰 *Total:* {total_str}",
            "",
            f"📅 *Tanggal Order:* {created_at}",
            "",
            "=" * 35,
            "_TAM STORE_ 🛒"
        ]

        return "\n".join(lines)

    @staticmethod
    def format_order_list(orders: list) -> str:
        """
        Format list of recent orders for customer

        Args:
            orders: List of order dicts with keys:
                   order_id, product_name, variant, total, status, created_at

        Returns:
            Formatted order list string (max 10 orders)
        """
        if not orders:
            return "📭 *Belum ada order*\n\nKamu belum pernah order di TAM STORE.\nKetik *katalog* untuk lihat produk! 🛒"

        status_emoji = {
            "pending": "⏳",
            "paid": "✅",
            "delivered": "📦",
            "cancelled": "❌"
        }

        lines = [
            "📋 *DAFTAR ORDER KAMU*",
            "=" * 35,
            ""
        ]

        # Limit to 10 most recent orders
        for order in orders[:10]:
            emoji = status_emoji.get(order.get("status", ""), "❓")
            total_str = f"Rp {order.get('total', 0):,}".replace(",", ".")

            lines.append(f"{emoji} `{order.get('order_id', '-')}`")
            lines.append(f"   {order.get('product_name', '-')} - {order.get('variant', '-')}")
            lines.append(f"   💰 {total_str}")
            lines.append("")

        if len(orders) > 10:
            lines.append(f"_...dan {len(orders) - 10} order lainnya_")
            lines.append("")

        lines.extend([
            "=" * 35,
            "💡 Ketik `/status [order_id]` untuk detail",
            "_TAM STORE_ 🛒"
        ])

        return "\n".join(lines)

    @staticmethod
    def format_pending_orders(orders: list) -> str:
        """
        Format list of pending orders for owner

        Args:
            orders: List of order dicts with keys:
                   order_id, customer_phone, product_name, variant, total, created_at

        Returns:
            Formatted pending orders string for owner
        """
        if not orders:
            return "✅ *Tidak ada order pending*\n\nSemua order sudah diproses! 🎉"

        lines = [
            "⏳ *ORDER PENDING*",
            f"Total: {len(orders)} order menunggu",
            "=" * 35,
            ""
        ]

        for order in orders:
            total_str = f"Rp {order.get('total', 0):,}".replace(",", ".")

            lines.append(f"🆔 `{order.get('order_id', '-')}`")
            lines.append(f"   📱 {order.get('customer_phone', '-')}")
            lines.append(f"   📦 {order.get('product_name', '-')} - {order.get('variant', '-')}")
            lines.append(f"   💰 {total_str}")
            lines.append(f"   📅 {order.get('created_at', '-')}")
            lines.append("")

        lines.extend([
            "=" * 35,
            "📋 *Setelah pembayaran dikonfirmasi:*",
            "Ketik: `/done [order_id]`",
            "",
            "_TAM STORE Admin Panel_ 🤖"
        ])

        return "\n".join(lines)

    @staticmethod
    def format_help(is_owner: bool = False) -> str:
        """
        Format help message with available commands

        Args:
            is_owner: Whether the user is the store owner

        Returns:
            Formatted help message string
        """
        lines = [
            "📚 *BANTUAN TAM STORE*",
            "=" * 35,
            "",
            "🛒 *Command Pelanggan:*",
            "",
            "• *katalog* - Lihat semua produk",
            "• *[nama produk]* - Cari produk tertentu",
            "• */status [order_id]* - Cek status order",
            "• */orders* - Lihat daftar order kamu",
            "• */help* - Tampilkan bantuan ini",
            ""
        ]

        if is_owner:
            lines.extend([
                "=" * 35,
                "",
                "👑 *Command Admin:*",
                "",
                "• */pending* - Lihat order pending",
                "• */done [order_id]* - Konfirmasi order selesai",
                "• */cancel [order_id]* - Batalkan order",
                "• */stats* - Statistik penjualan",
                ""
            ])

        lines.extend([
            "=" * 35,
            "",
            "💬 Butuh bantuan? Langsung chat aja!",
            "",
            "_TAM STORE - Proses cepat & aman_ 🚀"
        ])

        return "\n".join(lines)
