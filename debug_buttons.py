#!/usr/bin/env python3
"""
Debug script - check message details (buttons, keyboard, etc)
"""
import asyncio
import logging
from telegram_client import telegram_client

logging.basicConfig(level=logging.DEBUG)

async def main():
    print("🔍 DETAILED MESSAGE DEBUG\n")
    
    if not await telegram_client.start():
        print("❌ Failed to connect")
        return
    
    print("✅ Connected!\n")
    
    # Send /start and get full message object
    print("1️⃣ Sending /start and inspecting message object...")
    bot_entity = await telegram_client.client.get_input_entity('@premiumisme_bot')
    await telegram_client.client.send_message(bot_entity, '/start')
    await asyncio.sleep(2)
    
    async for msg in telegram_client.client.iter_messages('@premiumisme_bot', limit=1):
        print(f"Text:\n{msg.text}\n")
        print("-" * 60)
        print(f"Message attributes:")
        print(f"  - Has reply markup: {msg.reply_markup is not None}")
        
        if msg.reply_markup:
            print(f"  - Markup type: {type(msg.reply_markup).__name__}")
            
            if hasattr(msg.reply_markup, 'rows'):
                print(f"  - Number of rows: {len(msg.reply_markup.rows)}")
                for i, row in enumerate(msg.reply_markup.rows):
                    print(f"\n  Row {i+1}:")
                    for btn in row.buttons:
                        if hasattr(btn, 'text'):
                            print(f"    • Button text: '{btn.text}'")
                        if hasattr(btn, 'data'):
                            print(f"      Callback data: {btn.data}")
        print("-" * 60)
    
    await telegram_client.stop()

if __name__ == "__main__":
    asyncio.run(main())
