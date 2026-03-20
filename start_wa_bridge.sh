#!/bin/bash
#
# start_wa_bridge.sh - Start WhatsApp Bridge (Node.js)
# TAM STORE BOT - WhatsApp Order Bot
#
# This script starts the Node.js WhatsApp client (wa_client.js)
# which handles WhatsApp connection via Baileys library.
#
# Usage:
#   ./start_wa_bridge.sh                 # Start with QR code
#   ./start_wa_bridge.sh --pairing-code  # Start with pairing code
#

set -e

# Change to script directory
cd "$(dirname "$0")"

echo "================================================="
echo "     TAM STORE BOT - WhatsApp Bridge"
echo "================================================="
echo ""

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed!"
    echo "Install Node.js first: https://nodejs.org/"
    exit 1
fi

# Check if npm is installed
if ! command -v npm &> /dev/null; then
    echo "ERROR: npm is not installed!"
    exit 1
fi

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "Installing Node.js dependencies..."
    npm install
    echo ""
fi

# Check if wa_client.js exists
if [ ! -f "wa_client.js" ]; then
    echo "ERROR: wa_client.js not found!"
    echo "Make sure you're in the correct directory."
    exit 1
fi

# Check for pairing mode argument
PAIRING_MODE=""
if [ "$1" == "--pairing-code" ] || [ "$1" == "-p" ]; then
    PAIRING_MODE="pairing"
    echo "Mode: Pairing Code"
    echo "You will need to enter your phone number."
else
    echo "Mode: QR Code"
    echo "Scan QR code with WhatsApp when it appears."
fi
echo ""

# Set environment variables
export WA_API_PORT=${WA_API_PORT:-3001}
export PYTHON_WEBHOOK_URL=${PYTHON_WEBHOOK_URL:-"http://127.0.0.1:8766/webhook/message"}
export WEBHOOK_TIMEOUT=${WEBHOOK_TIMEOUT:-5000}

echo "Configuration:"
echo "  API Port:     $WA_API_PORT"
echo "  Webhook URL:  $PYTHON_WEBHOOK_URL"
echo ""

echo "Starting WhatsApp Bridge..."
echo "================================================="
echo ""

# Run the bridge
# Note: wa_client.js needs to be run as main script
# Create a simple runner if needed
node -e "
const { WhatsAppClient, promptPairingMode, promptPhoneNumber, startApiServer } = require('./wa_client.js');

async function main() {
    const client = new WhatsAppClient({
        sessionDir: './wa_sessions',
        messageCallback: async (msg) => {
            console.log('Message received:', msg.text);
        },
        connectedCallback: () => {
            console.log('WhatsApp connected callback triggered');
        },
        disconnectedCallback: (reason) => {
            console.log('Disconnected:', reason);
        }
    });

    const usePairingCode = process.argv.includes('--pairing') || process.argv.includes('-p');
    let phoneNumber = null;

    if (usePairingCode) {
        phoneNumber = await promptPhoneNumber();
    }

    // Start API server
    startApiServer(client);

    // Connect to WhatsApp
    await client.connect(usePairingCode, phoneNumber);
}

main().catch(console.error);
" ${PAIRING_MODE:+--pairing}
