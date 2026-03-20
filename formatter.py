"""
WhatsApp Message Formatter
Format messages untuk order bot dengan style WhatsApp-friendly
"""

def format_price(price):
    """Format harga ke Rp X.XXX"""
    if isinstance(price, (int, float)):
        return f"Rp {price:,.0f}".replace(',', '.')
    return str(price)


def format_catalog(products):
    """
    Format katalog produk WhatsApp-friendly
    
    Args:
        products: List of dict dengan keys: name, variants (list of {variant_name, price, stock})
    
    Returns:
        List of strings (split kalau > 4000 chars)
    """
    messages = []
    current_msg = "🛍️ *KATALOG PRODUK*\n\n"
    
    for idx, product in enumerate(products, 1):
        product_text = f"*{idx}. {product['name']}*\n"
        
        # Group variants
        for variant in product.get('variants', []):
            variant_name = variant.get('variant_name', 'Default')
            price = format_price(variant.get('price', 0))
            stock = variant.get('stock', 0)
            product_text += f"   • {variant_name} — {price} (Stok: {stock})\n"
        
        product_text += "\n"
        
        # Check kalau > 4000 chars, split
        if len(current_msg + product_text) > 4000:
            messages.append(current_msg.strip())
            current_msg = "🛍️ *KATALOG PRODUK (lanjutan)*\n\n" + product_text
        else:
            current_msg += product_text
    
    if current_msg:
        messages.append(current_msg.strip())
    
    # Tambah footer di message terakhir
    if messages:
        messages[-1] += "\n\n💬 Ketik nama produk untuk lihat detail"
    
    return messages


def format_product_detail(product_name, variants):
    """
    Format detail 1 produk dengan variants
    
    Args:
        product_name: Nama produk
        variants: List of dict dengan keys: variant_name, price, stock, (optional) id
    
    Returns:
        String formatted message
    """
    msg = f"📦 *{product_name}*\n\n"
    
    for idx, variant in enumerate(variants, 1):
        variant_name = variant.get('variant_name', 'Default')
        price = format_price(variant.get('price', 0))
        stock = variant.get('stock', 0)
        
        # Emoji numbering
        emoji_num = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        num_emoji = emoji_num[idx - 1] if idx <= 10 else f"{idx}."
        
        msg += f"{num_emoji} {variant_name} — {price} (Stok: {stock})\n"
    
    msg += "\n💬 Reply nomor untuk order"
    
    return msg


def format_order_confirmation(product, variant, price):
    """
    Format konfirmasi order
    
    Args:
        product: Nama produk
        variant: Nama variant
        price: Harga (int/float/string)
    
    Returns:
        String formatted message
    """
    formatted_price = format_price(price)
    
    msg = f"""🛒 *Konfirmasi Order*

Produk: {product}
Varian: {variant}
Harga: *{formatted_price}*

Ketik *YA* untuk lanjut bayar
Ketik *BATAL* untuk cancel"""
    
    return msg


def format_payment_instruction(order):
    """
    Format instruksi pembayaran
    
    Args:
        order: Dict dengan keys: product, variant, price, (optional) order_id, qris_url
    
    Returns:
        String formatted message
    """
    product = order.get('product', 'Produk')
    variant = order.get('variant', 'Variant')
    price = format_price(order.get('price', 0))
    order_id = order.get('order_id', '')
    
    msg = f"""💳 *Pembayaran*

Total: *{price}*"""
    
    if order_id:
        msg += f"\nOrder ID: {order_id}"
    
    msg += """

Scan QRIS di bawah untuk bayar.
Setelah transfer, kirim bukti bayar ke chat ini.

⏰ Pesanan akan diproses dalam 1x24 jam"""
    
    return msg


def format_search_results(products, query):
    """
    Format hasil search produk
    
    Args:
        products: List of dict dengan keys: name, variants (list)
        query: Search query string
    
    Returns:
        String formatted message
    """
    if not products:
        return f"🔍 Hasil pencarian: *{query}*\n\nGatau nih cuy, produk ga ketemu 🤔"
    
    msg = f"🔍 Hasil pencarian: *{query}*\n\n"
    
    for idx, product in enumerate(products, 1):
        msg += f"*{idx}. {product['name']}*\n"
        
        # Show 2-3 variants aja biar ga terlalu panjang
        variants = product.get('variants', [])[:3]
        for variant in variants:
            variant_name = variant.get('variant_name', 'Default')
            price = format_price(variant.get('price', 0))
            msg += f"   • {variant_name} — {price}\n"
        
        if len(product.get('variants', [])) > 3:
            msg += f"   ... +{len(product.get('variants', [])) - 3} varian lainnya\n"
        
        msg += "\n"
    
    msg += "💬 Ketik nama produk untuk lihat detail lengkap"
    
    return msg


# Helper function untuk format stock status
def format_stock_status(stock):
    """Format stock dengan emoji status"""
    if stock <= 0:
        return "❌ Habis"
    elif stock < 10:
        return f"⚠️ Sisa {stock}"
    else:
        return f"✅ {stock}"


# Helper untuk truncate text kalau terlalu panjang
def truncate_text(text, max_length=100):
    """Truncate text dengan ellipsis"""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."
