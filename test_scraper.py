#!/usr/bin/env python3
"""
Test scraper untuk verify scrape_all_products() fix
"""
import asyncio
import logging
from telegram_client import telegram_client

logging.basicConfig(level=logging.DEBUG)

async def main():
    print("=" * 60)
    print("TEST SCRAPER - TAM STORE DATABASE")
    print("=" * 60)
    
    # Connect
    print("\n📡 Connecting to Telegram...")
    if not await telegram_client.start():
        print("❌ Failed to connect")
        return
    
    print("✅ Connected!\n")
    
    # Scrape
    print("🔄 Starting scrape (expect ~2-3 minutes for 4 pages)...\n")
    products = await telegram_client.scrape_all_products()
    
    # Results
    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Total products scraped: {len(products)}")
    
    # Group by name
    by_name = {}
    for p in products:
        if p.name not in by_name:
            by_name[p.name] = []
        by_name[p.name].append(p)
    
    print(f"Unique product names: {len(by_name)}")
    print(f"\nProducts breakdown:")
    for name, variants in sorted(by_name.items()):
        print(f"  • {name}: {len(variants)} varian")
    
    # Check expected count
    print(f"\n{'✅' if len(products) >= 30 else '⚠️'} Expected: ~30+ unique products with ~60+ total variants")
    print(f"{'✅' if len(products) >= 30 else '❌'} Got: {len(by_name)} unique products, {len(products)} total variants")
    
    await telegram_client.stop()

if __name__ == "__main__":
    asyncio.run(main())
