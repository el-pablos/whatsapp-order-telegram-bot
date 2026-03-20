#!/bin/bash
# =============================================================
# TAM STORE BOT - Installation Script
# =============================================================
# Script untuk install semua dependencies (Python & Node.js)
# Usage: ./scripts/install.sh
# =============================================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Print banner
print_banner() {
    echo ""
    echo -e "${BLUE}╔═══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}           ${GREEN}TAM STORE BOT - Installation Script${NC}            ${BLUE}║${NC}"
    echo -e "${BLUE}║${NC}              Premium Account Reseller Bot                ${BLUE}║${NC}"
    echo -e "${BLUE}╚═══════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Check if running as root
check_root() {
    if [[ $EUID -ne 0 ]]; then
        log_warning "Script not running as root. Some operations may fail."
    fi
}

# Check system requirements
check_system() {
    log_info "Checking system requirements..."

    # Check OS
    if [[ -f /etc/os-release ]]; then
        source /etc/os-release
        log_info "OS: $NAME $VERSION_ID"
    fi

    # Check available memory
    local mem_available=$(free -m | awk '/^Mem:/{print $7}')
    if [[ $mem_available -lt 512 ]]; then
        log_warning "Low memory available: ${mem_available}MB (recommended: 512MB+)"
    fi

    # Check disk space
    local disk_available=$(df -m "$PROJECT_ROOT" | awk 'NR==2{print $4}')
    if [[ $disk_available -lt 1024 ]]; then
        log_warning "Low disk space: ${disk_available}MB (recommended: 1GB+)"
    fi
}

# Check and install Python
check_python() {
    log_info "Checking Python installation..."

    local python_cmd=""
    local python_version=""

    # Check for python3.10, python3.11, python3.12, or python3
    for cmd in python3.12 python3.11 python3.10 python3; do
        if command -v $cmd &> /dev/null; then
            python_version=$($cmd --version 2>&1 | awk '{print $2}')
            local major=$(echo $python_version | cut -d. -f1)
            local minor=$(echo $python_version | cut -d. -f2)

            if [[ $major -eq 3 && $minor -ge 10 ]]; then
                python_cmd=$cmd
                break
            fi
        fi
    done

    if [[ -z "$python_cmd" ]]; then
        log_error "Python 3.10+ is required but not found!"
        log_info "Install Python with: sudo apt install python3.10 python3.10-venv python3-pip"
        exit 1
    fi

    log_success "Python found: $python_cmd ($python_version)"
    echo "$python_cmd" > "$PROJECT_ROOT/.python_cmd"
}

# Check and install Node.js
check_nodejs() {
    log_info "Checking Node.js installation..."

    if ! command -v node &> /dev/null; then
        log_error "Node.js is required but not found!"
        log_info "Install Node.js 18+ with:"
        log_info "  curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -"
        log_info "  sudo apt install -y nodejs"
        exit 1
    fi

    local node_version=$(node --version | sed 's/v//')
    local node_major=$(echo $node_version | cut -d. -f1)

    if [[ $node_major -lt 18 ]]; then
        log_error "Node.js 18+ is required. Current version: $node_version"
        exit 1
    fi

    log_success "Node.js found: v$node_version"

    # Check npm
    if ! command -v npm &> /dev/null; then
        log_error "npm is required but not found!"
        exit 1
    fi

    local npm_version=$(npm --version)
    log_success "npm found: v$npm_version"
}

# Create virtual environment and install Python dependencies
setup_python_env() {
    log_info "Setting up Python virtual environment..."

    local python_cmd=$(cat "$PROJECT_ROOT/.python_cmd" 2>/dev/null || echo "python3")

    cd "$PROJECT_ROOT"

    # Create venv if not exists
    if [[ ! -d "venv" ]]; then
        log_info "Creating virtual environment..."
        $python_cmd -m venv venv
        log_success "Virtual environment created"
    else
        log_info "Virtual environment already exists"
    fi

    # Activate venv
    source venv/bin/activate

    # Upgrade pip
    log_info "Upgrading pip..."
    pip install --upgrade pip --quiet

    # Install requirements
    log_info "Installing Python dependencies..."
    if [[ -f "requirements.txt" ]]; then
        pip install -r requirements.txt --quiet
        log_success "Python dependencies installed"
    else
        log_warning "requirements.txt not found"
    fi

    # Deactivate venv
    deactivate
}

# Install Node.js dependencies
setup_nodejs_env() {
    log_info "Setting up Node.js environment..."

    cd "$PROJECT_ROOT"

    if [[ -f "package.json" ]]; then
        log_info "Installing Node.js dependencies..."
        npm install --silent 2>/dev/null || npm install
        log_success "Node.js dependencies installed"
    else
        log_warning "package.json not found"
    fi
}

# Create necessary directories
create_directories() {
    log_info "Creating necessary directories..."

    cd "$PROJECT_ROOT"

    # Directories to create
    local dirs=(
        "sessions"
        "sessions/wa"
        "data"
        "logs"
        "backups"
    )

    for dir in "${dirs[@]}"; do
        if [[ ! -d "$dir" ]]; then
            mkdir -p "$dir"
            log_info "Created: $dir/"
        fi
    done

    log_success "Directories created"
}

# Setup environment file
setup_env_file() {
    log_info "Checking environment configuration..."

    cd "$PROJECT_ROOT"

    if [[ ! -f ".env" ]]; then
        if [[ -f ".env.example" ]]; then
            log_warning ".env file not found!"
            log_info "Creating .env from .env.example..."
            cp .env.example .env
            log_warning "Please edit .env file with your actual values!"
        else
            log_error ".env.example not found. Please create .env manually."
        fi
    else
        log_success ".env file exists"
    fi
}

# Set proper permissions
set_permissions() {
    log_info "Setting proper permissions..."

    cd "$PROJECT_ROOT"

    # Make scripts executable
    if [[ -d "scripts" ]]; then
        chmod +x scripts/*.sh 2>/dev/null || true
    fi

    # Make root scripts executable
    chmod +x *.sh 2>/dev/null || true

    # Protect sensitive files
    chmod 600 .env 2>/dev/null || true
    chmod 700 sessions 2>/dev/null || true
    chmod 700 sessions/wa 2>/dev/null || true

    log_success "Permissions set"
}

# Verify installation
verify_installation() {
    log_info "Verifying installation..."

    local errors=0

    cd "$PROJECT_ROOT"

    # Check Python venv
    if [[ ! -f "venv/bin/activate" ]]; then
        log_error "Python venv not properly created"
        ((errors++))
    fi

    # Check node_modules
    if [[ ! -d "node_modules" ]]; then
        log_error "Node.js modules not installed"
        ((errors++))
    fi

    # Check .env
    if [[ ! -f ".env" ]]; then
        log_warning ".env file missing - bot will not start without it"
    fi

    # Check key Python packages
    source venv/bin/activate
    for pkg in telethon fastapi uvicorn; do
        if ! pip show $pkg &>/dev/null; then
            log_error "Python package '$pkg' not installed"
            ((errors++))
        fi
    done
    deactivate

    # Check key Node packages
    for pkg in @whiskeysockets/baileys express; do
        if [[ ! -d "node_modules/$pkg" ]]; then
            log_error "Node.js package '$pkg' not installed"
            ((errors++))
        fi
    done

    if [[ $errors -eq 0 ]]; then
        log_success "Installation verified successfully!"
        return 0
    else
        log_error "Installation verification failed with $errors error(s)"
        return 1
    fi
}

# Print completion message
print_completion() {
    echo ""
    echo -e "${GREEN}╔═══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║${NC}           ${GREEN}Installation Complete!${NC}                          ${GREEN}║${NC}"
    echo -e "${GREEN}╚═══════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${YELLOW}Next steps:${NC}"
    echo "  1. Edit .env file with your configuration"
    echo "  2. Login to Telegram: python telegram_client.py --login"
    echo "  3. Pair WhatsApp: python main.py --pair-qr"
    echo "  4. Start bot: ./scripts/deploy.sh"
    echo ""
}

# Main function
main() {
    print_banner
    check_root
    check_system
    check_python
    check_nodejs
    setup_python_env
    setup_nodejs_env
    create_directories
    setup_env_file
    set_permissions
    verify_installation
    print_completion
}

# Run main
main "$@"
