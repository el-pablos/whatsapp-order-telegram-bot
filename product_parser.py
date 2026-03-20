"""
Product Parser for @premiumisme_bot responses
Handles various response formats from the Telegram bot
REAL-TIME VERSION - No hardcoded prices
"""
import re
from typing import List, Dict, Optional, Tuple
from models import Product
import config
import logging

logger = logging.getLogger(__name__)


class ProductParser:
    """Parse responses from @premiumisme_bot"""
    
    @staticmethod
    def parse_price(price_str: str) -> int:
        """Convert price string to integer"""
        cleaned = re.sub(r'[^\d]', '', price_str)
        try:
            return int(cleaned)
        except ValueError:
            logger.warning(f"Failed to parse price: {price_str}")
            return 0
    
    @staticmethod
    def parse_stock(stock_str: str) -> int:
        """Convert stock string to integer"""
        try:
            return int(re.sub(r'[^\d]', '', stock_str))
        except ValueError:
            logger.warning(f"Failed to parse stock: {stock_str}")
            return 0
    
    @classmethod
    def parse_product_list(cls, text: str) -> List[str]:
        """
        Parse product list page to get product names
        Format:
        1. Alight Motion
        2. Apple Music
        ...
        """
        products = []
        pattern = re.compile(r'^\d+\.\s*(.+)$', re.MULTILINE)
        matches = pattern.findall(text)
        for name in matches:
            products.append(name.strip())
        return products
    
    @classmethod
    def parse_product_detail(cls, text: str, markup: int = 5000) -> List[Product]:
        """
        Parse product detail response to get variants with prices
        Format:
        📦 **Alight Motion**
        
        199.459 Terjual
        Syarat & Ketentuan: premiumisme.co
        
        **1 Tahun – 1 Akun** - 2.500 (Stok 7)
        **1 Tahun – 25 Akun** - 45.000 (Stok 2)
        """
        products = []
        
        # Extract product name from header
        name_match = re.search(r'📦\s*\*\*(.+?)\*\*', text)
        if not name_match:
            logger.warning(f"Could not find product name in: {text[:100]}")
            return products
        
        product_name = name_match.group(1).strip()
        
        # Extract variants with prices and stock
        # Pattern: **Variant Name** - Price (Stok N)
        variant_pattern = re.compile(
            r'\*\*(.+?)\*\*\s*-\s*([\d.,]+)\s*\(Stok\s*(\d+)\)',
            re.IGNORECASE
        )
        
        matches = variant_pattern.findall(text)
        for variant, price_str, stock_str in matches:
            price = cls.parse_price(price_str)
            stock = cls.parse_stock(stock_str)
            
            products.append(Product.from_raw(
                name=product_name,
                variant=variant.strip(),
                price=price,
                stock=stock,
                markup=markup
            ))
        
        if products:
            logger.debug(f"Parsed {len(products)} variants for {product_name}")
        else:
            logger.warning(f"No variants found for {product_name}")
        
        return products
    
    @classmethod
    def parse_page_info(cls, text: str) -> Tuple[int, int]:
        """
        Extract current page and total pages
        Format: 📄 Halaman **1/4**
        Returns: (current_page, total_pages)
        """
        match = re.search(r'Halaman\s*\*\*(\d+)/(\d+)\*\*', text)
        if match:
            return int(match.group(1)), int(match.group(2))
        return 1, 1
    
    @classmethod
    def count_products_on_page(cls, text: str) -> int:
        """Count how many products are listed on current page"""
        pattern = re.compile(r'^\d+\.\s*.+$', re.MULTILINE)
        matches = pattern.findall(text)
        return len(matches)
    
    @classmethod
    def is_product_detail_page(cls, text: str) -> bool:
        """Check if response is a product detail page"""
        return '📦 **' in text and '(Stok' in text
    
    @classmethod
    def is_product_list_page(cls, text: str) -> bool:
        """Check if response is a product list page"""
        return 'Daftar Produk' in text or 'Halaman **' in text
    
    @classmethod
    def find_product_by_name(cls, products: List[Product], query: str) -> Optional[Product]:
        """Find product by name (case insensitive, partial match)"""
        query_lower = query.lower().strip()
        
        # Exact match first
        for p in products:
            if p.name.lower() == query_lower:
                return p
        
        # Partial match on name
        for p in products:
            if query_lower in p.name.lower():
                return p
        
        # Partial match on name + variant
        for p in products:
            if query_lower in f"{p.name} {p.variant}".lower():
                return p
        
        return None
    
    @classmethod
    def search_products(cls, products: List[Product], query: str) -> List[Product]:
        """Search products by name/variant (case insensitive)"""
        query_lower = query.lower().strip()
        return [p for p in products if query_lower in f"{p.name} {p.variant}".lower()]


# For testing
if __name__ == "__main__":
    test_detail = """
📦 **Alight Motion**

199.459 Terjual
Syarat & Ketentuan: premiumisme.co

**1 Tahun – 1 Akun** - 2.500 (Stok 7)
**1 Tahun – 25 Akun** - 45.000 (Stok 2)
**1 Tahun – 50 Akun** - 80.000 (Stok 1)
**1 Tahun – 100 Akun** - 150.000 (Stok 1)

⟲ Diperbarui pada 23:17:31 WIB
    """
    
    products = ProductParser.parse_product_detail(test_detail)
    for p in products:
        print(f"{p.name} | {p.variant} | Original: Rp {p.original_price:,} | +Markup: Rp {p.price:,} | Stok: {p.stock}")
