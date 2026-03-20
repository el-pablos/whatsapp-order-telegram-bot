#!/bin/bash
# Quick start script untuk TAM STORE BOT

echo "╔═══════════════════════════════════════╗"
echo "║         TAM STORE BOT v1.0            ║"
echo "║   Premium Account Reseller Bot        ║"
echo "╚═══════════════════════════════════════╝"
echo ""

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -q -r requirements.txt

# Check if Telegram is logged in
if [ ! -f "sessions/tam_store_session.session" ]; then
    echo ""
    echo "⚠️  Telegram not logged in yet!"
    echo "Run: python telegram_client.py --login"
    echo ""
fi

# Check if WhatsApp is paired
if [ ! -f "sessions/wa/tam_store_wa.json" ]; then
    echo ""
    echo "⚠️  WhatsApp not paired yet!"
    echo "Choose one:"
    echo "  python main.py --pair-qr    (QR code)"
    echo "  python main.py --pair-code  (Phone code)"
    echo ""
    exit 1
fi

# Run bot
echo ""
echo "🚀 Starting TAM STORE BOT..."
echo ""
python main.py
