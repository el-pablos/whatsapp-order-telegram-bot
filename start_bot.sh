#!/bin/bash
#
# start_bot.sh - Start TAM STORE BOT (Python)
# TAM STORE BOT - WhatsApp Order Bot
#
# This script starts the main Python bot which:
# - Connects to SQLite database
# - Connects to Telegram for product scraping
# - Starts webhook server to receive messages from WhatsApp bridge
# - Handles customer orders
#
# IMPORTANT: Start the WhatsApp bridge first with ./start_wa_bridge.sh
#
# Usage:
#   ./start_bot.sh           # Run bot normally
#   ./start_bot.sh --test    # Test all connections
#

set -e

# Change to script directory
cd "$(dirname "$0")"

echo "================================================="
echo "        TAM STORE BOT v1.0.0"
echo "   Premium Account Reseller Bot"
echo "================================================="
echo ""

# Check if Python 3 is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed!"
    exit 1
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "WARNING: .env file not found!"
    echo "Copy .env.example to .env and configure it:"
    echo "  cp .env.example .env"
    echo ""
fi

# Create virtual environment if not exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo ""
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies if needed
if [ ! -f "venv/.deps_installed" ]; then
    echo "Installing Python dependencies..."
    pip install -q -r requirements.txt
    touch venv/.deps_installed
    echo ""
fi

# Check if Telegram is logged in
if [ ! -f "sessions/tam_store_session.session" ]; then
    echo "WARNING: Telegram not logged in!"
    echo "Run first: python telegram_client.py --login"
    echo ""
fi

# Check if WhatsApp bridge is running
echo "Checking WhatsApp bridge..."
WA_BRIDGE_PORT=${WA_BRIDGE_PORT:-3001}
if curl -s "http://localhost:${WA_BRIDGE_PORT}/health" > /dev/null 2>&1; then
    echo "WhatsApp bridge: RUNNING"
else
    echo "WARNING: WhatsApp bridge not detected!"
    echo "Start it first: ./start_wa_bridge.sh"
    echo ""
    echo "Continue anyway? (y/n)"
    read -r response
    if [[ ! "$response" =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi
echo ""

# Create necessary directories
mkdir -p sessions data logs

# Show configuration
echo "Configuration:"
echo "  Database:   ./data/orders.db"
echo "  Log file:   ./bot.log"
echo "  WA Bridge:  http://localhost:${WA_BRIDGE_PORT}"
echo "  Webhook:    http://127.0.0.1:${WEBHOOK_PORT:-8766}"
echo ""

# Run the bot
echo "Starting TAM STORE BOT..."
echo "================================================="
echo ""

if [ "$1" == "--test" ]; then
    python main.py --test
else
    python main.py "$@"
fi
