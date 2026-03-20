#!/bin/bash
# Run script for TAM STORE Order Bot

cd "$(dirname "$0")"

# Check if session exists
if [ ! -f "sessions/tam_store_session.session" ]; then
    echo "⚠️  No Telegram session found!"
    echo "Run first: python telegram_client.py --login"
    exit 1
fi

echo "🚀 Starting TAM STORE Order Bot API..."
echo "   API: http://localhost:8765"
echo "   Docs: http://localhost:8765/docs"
echo ""

python main.py
