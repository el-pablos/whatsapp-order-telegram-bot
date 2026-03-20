#!/usr/bin/env python3
"""
Debug script - check bot responses
"""
import asyncio
import logging
from telegram_client import telegram_client

logging.basicConfig(level=logging.DEBUG)

async def main():
    print("🔍 DEBUG BOT RESPONSES\n")
    
    if not await telegram_client.start():
        print("❌ Failed to connect")
        return
    
    print("✅ Connected!\n")
    
    # Step 1: /start
    print("1️⃣ Sending /start...")
    r1 = await telegram_client.send_get('/start', 2)
    print(f"Response:\n{r1}\n")
    print("-" * 60)
    
    # Step 2: Daftar Produk
    print("2️⃣ Sending 'Daftar Produk'...")
    r2 = await telegram_client.send_get('Daftar Produk', 2)
    print(f"Response:\n{r2}\n")
    print("-" * 60)
    
    # Check if we got the list
    if r2 and 'Halaman' in r2:
        print("✅ Got product list!")
    else:
        print("❌ Did NOT get product list")
        print("⚠️ Bot might be in weird state")
        
        # Try clicking "Daftar Produk" button again
        print("\n3️⃣ Retry 'Daftar Produk'...")
        r3 = await telegram_client.send_get('Daftar Produk', 2)
        print(f"Response:\n{r3}\n")
    
    await telegram_client.stop()

if __name__ == "__main__":
    asyncio.run(main())
