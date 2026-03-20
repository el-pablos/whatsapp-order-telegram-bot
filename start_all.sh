#!/bin/bash
#
# start_all.sh - Start All TAM STORE BOT Components
# TAM STORE BOT - WhatsApp Order Bot
#
# This script starts both WhatsApp bridge and Python bot
# in separate terminal windows (if available) or background processes.
#
# Components:
# 1. WhatsApp Bridge (Node.js) - wa_client.js
# 2. TAM STORE Bot (Python) - main.py
#
# Usage:
#   ./start_all.sh                    # Start both components
#   ./start_all.sh --background       # Run in background with logs
#   ./start_all.sh --stop             # Stop all components
#

set -e

# Change to script directory
cd "$(dirname "$0")"

# Create logs directory
mkdir -p logs

echo "================================================="
echo "     TAM STORE BOT - Full Stack Launcher"
echo "================================================="
echo ""

# Function to stop all components
stop_all() {
    echo "Stopping all TAM STORE BOT components..."

    # Kill WhatsApp bridge
    if [ -f "logs/wa_bridge.pid" ]; then
        PID=$(cat logs/wa_bridge.pid)
        if ps -p $PID > /dev/null 2>&1; then
            kill $PID 2>/dev/null || true
            echo "Stopped WhatsApp bridge (PID: $PID)"
        fi
        rm -f logs/wa_bridge.pid
    fi

    # Kill Python bot
    if [ -f "logs/bot.pid" ]; then
        PID=$(cat logs/bot.pid)
        if ps -p $PID > /dev/null 2>&1; then
            kill $PID 2>/dev/null || true
            echo "Stopped Python bot (PID: $PID)"
        fi
        rm -f logs/bot.pid
    fi

    # Also kill any orphan processes
    pkill -f "wa_client.js" 2>/dev/null || true
    pkill -f "main.py" 2>/dev/null || true

    echo "All components stopped."
    exit 0
}

# Handle --stop flag
if [ "$1" == "--stop" ]; then
    stop_all
fi

# Check prerequisites
echo "Checking prerequisites..."

# Check Node.js
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed!"
    exit 1
fi
echo "  Node.js: OK"

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed!"
    exit 1
fi
echo "  Python3: OK"

# Check .env
if [ ! -f ".env" ]; then
    echo "  .env: WARNING (not found)"
else
    echo "  .env: OK"
fi

echo ""

# Background mode
if [ "$1" == "--background" ] || [ "$1" == "-b" ]; then
    echo "Starting in background mode..."
    echo ""

    # Start WhatsApp bridge in background
    echo "Starting WhatsApp bridge..."
    nohup ./start_wa_bridge.sh > logs/wa_bridge.log 2>&1 &
    echo $! > logs/wa_bridge.pid
    sleep 3

    # Check if bridge started
    WA_BRIDGE_PORT=${WA_BRIDGE_PORT:-3001}
    if curl -s "http://localhost:${WA_BRIDGE_PORT}/health" > /dev/null 2>&1; then
        echo "  WhatsApp bridge: STARTED (PID: $(cat logs/wa_bridge.pid))"
    else
        echo "  WhatsApp bridge: STARTING (check logs/wa_bridge.log)"
    fi

    # Wait for bridge to initialize
    sleep 5

    # Start Python bot in background
    echo "Starting Python bot..."
    source venv/bin/activate 2>/dev/null || python3 -m venv venv && source venv/bin/activate
    nohup python main.py > logs/bot.log 2>&1 &
    echo $! > logs/bot.pid

    echo "  Python bot: STARTED (PID: $(cat logs/bot.pid))"
    echo ""
    echo "================================================="
    echo "Both components running in background!"
    echo ""
    echo "View logs:"
    echo "  tail -f logs/wa_bridge.log"
    echo "  tail -f logs/bot.log"
    echo ""
    echo "Stop all:"
    echo "  ./start_all.sh --stop"
    echo "================================================="
    exit 0
fi

# Foreground mode - show instructions
echo "================================================="
echo "STARTUP INSTRUCTIONS"
echo "================================================="
echo ""
echo "Run these commands in SEPARATE terminals:"
echo ""
echo "Terminal 1 (WhatsApp Bridge):"
echo "  cd $(pwd)"
echo "  ./start_wa_bridge.sh"
echo ""
echo "Terminal 2 (Python Bot) - AFTER WhatsApp is connected:"
echo "  cd $(pwd)"
echo "  ./start_bot.sh"
echo ""
echo "================================================="
echo ""
echo "Or run in background mode:"
echo "  ./start_all.sh --background"
echo ""
echo "To stop all:"
echo "  ./start_all.sh --stop"
echo "================================================="
