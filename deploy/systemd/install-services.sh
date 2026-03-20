#!/bin/bash
# TAM STORE BOT - Systemd Installation Script
# Run with sudo: sudo ./install-services.sh

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}TAM STORE BOT - Systemd Installation${NC}"
echo -e "${GREEN}========================================${NC}"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: Please run as root (sudo)${NC}"
    exit 1
fi

# Variables
INSTALL_DIR="/opt/tam-store-bot"
SERVICE_USER="botuser"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"

# Create user if not exists
if ! id "$SERVICE_USER" &>/dev/null; then
    echo -e "${YELLOW}Creating service user: $SERVICE_USER${NC}"
    useradd -r -s /bin/false -d $INSTALL_DIR $SERVICE_USER
fi

# Create install directory
echo -e "${YELLOW}Creating install directory: $INSTALL_DIR${NC}"
mkdir -p $INSTALL_DIR
mkdir -p $INSTALL_DIR/{data,logs,sessions}

# Copy application files
echo -e "${YELLOW}Copying application files...${NC}"
cp -r $PROJECT_ROOT/*.py $INSTALL_DIR/ 2>/dev/null || true
cp -r $PROJECT_ROOT/*.js $INSTALL_DIR/ 2>/dev/null || true
cp -r $PROJECT_ROOT/*.json $INSTALL_DIR/ 2>/dev/null || true
cp -r $PROJECT_ROOT/*.txt $INSTALL_DIR/ 2>/dev/null || true
cp -r $PROJECT_ROOT/*.sh $INSTALL_DIR/ 2>/dev/null || true
cp -r $PROJECT_ROOT/.env.example $INSTALL_DIR/ 2>/dev/null || true

# Copy .env if exists, otherwise create from example
if [ -f "$PROJECT_ROOT/.env" ]; then
    cp $PROJECT_ROOT/.env $INSTALL_DIR/.env
elif [ -f "$INSTALL_DIR/.env.example" ]; then
    cp $INSTALL_DIR/.env.example $INSTALL_DIR/.env
    echo -e "${YELLOW}Warning: .env created from example. Please edit it with your credentials.${NC}"
fi

# Install Node.js dependencies
echo -e "${YELLOW}Installing Node.js dependencies...${NC}"
cd $INSTALL_DIR
npm install --production

# Set ownership
echo -e "${YELLOW}Setting permissions...${NC}"
chown -R $SERVICE_USER:$SERVICE_USER $INSTALL_DIR
chmod 750 $INSTALL_DIR
chmod 640 $INSTALL_DIR/.env

# Install systemd services
echo -e "${YELLOW}Installing systemd services...${NC}"
cp $SCRIPT_DIR/tam-store-wa-bridge.service /etc/systemd/system/
cp $SCRIPT_DIR/tam-store-bot.service /etc/systemd/system/

# Reload systemd
systemctl daemon-reload

# Enable services
echo -e "${YELLOW}Enabling services...${NC}"
systemctl enable tam-store-wa-bridge
systemctl enable tam-store-bot

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Installation completed!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "Next steps:"
echo -e "1. Edit configuration: ${YELLOW}sudo nano $INSTALL_DIR/.env${NC}"
echo -e "2. Start services:"
echo -e "   ${YELLOW}sudo systemctl start tam-store-wa-bridge${NC}"
echo -e "   ${YELLOW}sudo systemctl start tam-store-bot${NC}"
echo -e "3. Check status:"
echo -e "   ${YELLOW}sudo systemctl status tam-store-wa-bridge${NC}"
echo -e "   ${YELLOW}sudo systemctl status tam-store-bot${NC}"
echo -e "4. View logs:"
echo -e "   ${YELLOW}journalctl -u tam-store-bot -f${NC}"
echo ""
