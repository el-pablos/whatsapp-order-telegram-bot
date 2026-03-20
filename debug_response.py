#!/usr/bin/env python3
"""
Debug: Inspect full response object after clicking "Daftar Produk"
"""
import asyncio
import logging
from telegram_client import telegram_client

logging.basicConfig(level=logging.DEBUG)

async def main():
    print("🔍 INSPECT 'Daftar Produk' RESPONSE\n")
    
    if not await telegram_client.start():
        print("❌ Failed to connect")
        return
    
    print("✅ Connected!\n")
    
    # Step 1: /start
    print("1️⃣ /start...")
    await telegram_client.client.send_message('@premiumisme_bot', '/start')
    await asyncio.sleep(2)
    
    # Step 2: Send "Daftar Produk" and inspect FULL response
    print("2️⃣ Clicking 'Daftar Produk' button...")
    await telegram_client.client.send_message('@premiumisme_bot', 'Daftar Produk')
    await asyncio.sleep(2)
    
    # Get last 3 messages to see full context
    print("\n📨 Last 3 messages from bot:\n")
    async for msg in telegram_client.client.iter_messages('@premiumisme_bot', limit=3):
        print(f"Message {msg.id}:")
        print(f"Text: {msg.text[:200] if msg.text else 'None'}...")
        print(f"Has buttons: {msg.reply_markup is not None}")
        if msg.reply_markup and hasattr(msg.reply_markup, 'rows'):
            print(f"Buttons:")
            for row in msg.reply_markup.rows:
                for btn in row.buttons:
                    if hasattr(btn, 'text'):
                        print(f"  • {btn.text}")
        print("-" * 60)
    
    await telegram_client.stop()

if __name__ == "__main__":
    asyncio.run(main())
