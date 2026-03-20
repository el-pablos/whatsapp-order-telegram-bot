#!/bin/bash
# =============================================================
# TAM STORE BOT - Deployment Script
# =============================================================
# Script untuk deploy ke production
# Usage: ./scripts/deploy.sh [options]
#   --skip-install    Skip dependency installation
#   --skip-backup     Skip database backup
#   --force           Force deployment even if health check fails
# =============================================================

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Configuration
BACKUP_DIR="$PROJECT_ROOT/backups"
LOG_DIR="$PROJECT_ROOT/logs"
DEPLOY_LOG="$LOG_DIR/deploy-$(date +%Y%m%d-%H%M%S).log"
PID_DIR="$PROJECT_ROOT/.pids"

# Options
SKIP_INSTALL=false
SKIP_BACKUP=false
FORCE_DEPLOY=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-install)
            SKIP_INSTALL=true
            shift
            ;;
        --skip-backup)
            SKIP_BACKUP=true
            shift
            ;;
        --force)
            FORCE_DEPLOY=true
            shift
            ;;
        *)
            shift
            ;;
    esac
done

# Logging functions
log() {
    local level=$1
    local message=$2
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "[$timestamp] [$level] $message" >> "$DEPLOY_LOG"

    case $level in
        INFO)
            echo -e "${BLUE}[INFO]${NC} $message"
            ;;
        SUCCESS)
            echo -e "${GREEN}[SUCCESS]${NC} $message"
            ;;
        WARNING)
            echo -e "${YELLOW}[WARNING]${NC} $message"
            ;;
        ERROR)
            echo -e "${RED}[ERROR]${NC} $message"
            ;;
    esac
}

log_info() { log "INFO" "$1"; }
log_success() { log "SUCCESS" "$1"; }
log_warning() { log "WARNING" "$1"; }
log_error() { log "ERROR" "$1"; }

# Print banner
print_banner() {
    echo ""
    echo -e "${CYAN}╔═══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${CYAN}║${NC}           ${GREEN}TAM STORE BOT - Deployment Script${NC}              ${CYAN}║${NC}"
    echo -e "${CYAN}║${NC}              Production Deployment v1.0                   ${CYAN}║${NC}"
    echo -e "${CYAN}╚═══════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Initialize
init() {
    # Create directories
    mkdir -p "$LOG_DIR"
    mkdir -p "$BACKUP_DIR"
    mkdir -p "$PID_DIR"

    log_info "Deployment started"
    log_info "Log file: $DEPLOY_LOG"
}

# Pre-deployment checks
pre_deploy_checks() {
    log_info "Running pre-deployment checks..."

    cd "$PROJECT_ROOT"

    # Check .env file exists and has required variables
    if [[ ! -f ".env" ]]; then
        log_error ".env file not found!"
        exit 1
    fi

    # Source .env and check required variables
    set -a
    source .env
    set +a

    local required_vars=(
        "TELEGRAM_API_ID"
        "TELEGRAM_API_HASH"
        "OWNER_PHONE"
    )

    local missing_vars=()
    for var in "${required_vars[@]}"; do
        if [[ -z "${!var}" || "${!var}" == "your_"* ]]; then
            missing_vars+=("$var")
        fi
    done

    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing or unconfigured environment variables:"
        for var in "${missing_vars[@]}"; do
            log_error "  - $var"
        done
        if [[ "$FORCE_DEPLOY" != "true" ]]; then
            exit 1
        fi
        log_warning "Continuing due to --force flag"
    fi

    # Check if we have write permissions
    if [[ ! -w "$PROJECT_ROOT" ]]; then
        log_error "No write permission in project directory"
        exit 1
    fi

    log_success "Pre-deployment checks passed"
}

# Pull latest code from git (if git repo)
pull_latest_code() {
    log_info "Checking for code updates..."

    cd "$PROJECT_ROOT"

    if [[ -d ".git" ]]; then
        # Check if there are uncommitted changes
        if [[ -n $(git status --porcelain) ]]; then
            log_warning "Uncommitted changes detected. Stashing..."
            git stash push -m "Auto-stash before deploy $(date +%Y%m%d-%H%M%S)"
        fi

        # Pull latest
        local current_commit=$(git rev-parse HEAD)
        git fetch origin

        local remote_branch=$(git rev-parse --abbrev-ref --symbolic-full-name @{u} 2>/dev/null || echo "")
        if [[ -n "$remote_branch" ]]; then
            git pull --rebase origin "$(git branch --show-current)" || {
                log_warning "Git pull failed, continuing with current code"
            }

            local new_commit=$(git rev-parse HEAD)
            if [[ "$current_commit" != "$new_commit" ]]; then
                log_success "Code updated: $current_commit -> $new_commit"
            else
                log_info "Code is already up to date"
            fi
        else
            log_info "No upstream branch configured, skipping pull"
        fi
    else
        log_info "Not a git repository, skipping code pull"
    fi
}

# Backup database
backup_database() {
    if [[ "$SKIP_BACKUP" == "true" ]]; then
        log_info "Skipping database backup (--skip-backup)"
        return
    fi

    log_info "Backing up database..."

    cd "$PROJECT_ROOT"

    local backup_file="$BACKUP_DIR/db-backup-$(date +%Y%m%d-%H%M%S).sqlite"

    # Backup SQLite database if exists
    if [[ -f "data/tam_store.db" ]]; then
        cp "data/tam_store.db" "$backup_file"
        log_success "Database backed up to: $backup_file"

        # Keep only last 7 backups
        ls -t "$BACKUP_DIR"/db-backup-*.sqlite 2>/dev/null | tail -n +8 | xargs -r rm
        log_info "Old backups cleaned up (keeping last 7)"
    else
        log_info "No database file found to backup"
    fi

    # Backup sessions
    local session_backup="$BACKUP_DIR/sessions-backup-$(date +%Y%m%d-%H%M%S).tar.gz"
    if [[ -d "sessions" && -n "$(ls -A sessions 2>/dev/null)" ]]; then
        tar -czf "$session_backup" sessions/
        log_success "Sessions backed up to: $session_backup"

        # Keep only last 3 session backups
        ls -t "$BACKUP_DIR"/sessions-backup-*.tar.gz 2>/dev/null | tail -n +4 | xargs -r rm
    fi
}

# Install dependencies
install_dependencies() {
    if [[ "$SKIP_INSTALL" == "true" ]]; then
        log_info "Skipping dependency installation (--skip-install)"
        return
    fi

    log_info "Installing dependencies..."

    if [[ -f "$SCRIPT_DIR/install.sh" ]]; then
        bash "$SCRIPT_DIR/install.sh"
    else
        log_warning "install.sh not found, installing manually..."

        cd "$PROJECT_ROOT"

        # Python
        if [[ ! -d "venv" ]]; then
            python3 -m venv venv
        fi
        source venv/bin/activate
        pip install -q -r requirements.txt
        deactivate

        # Node.js
        npm install --silent 2>/dev/null || npm install
    fi

    log_success "Dependencies installed"
}

# Stop existing services
stop_services() {
    log_info "Stopping existing services..."

    # Stop by PID files
    for pid_file in "$PID_DIR"/*.pid; do
        if [[ -f "$pid_file" ]]; then
            local pid=$(cat "$pid_file")
            local service_name=$(basename "$pid_file" .pid)

            if kill -0 "$pid" 2>/dev/null; then
                log_info "Stopping $service_name (PID: $pid)..."
                kill -TERM "$pid" 2>/dev/null || true

                # Wait for graceful shutdown
                local count=0
                while kill -0 "$pid" 2>/dev/null && [[ $count -lt 10 ]]; do
                    sleep 1
                    ((count++))
                done

                # Force kill if still running
                if kill -0 "$pid" 2>/dev/null; then
                    log_warning "Force killing $service_name..."
                    kill -9 "$pid" 2>/dev/null || true
                fi
            fi
            rm -f "$pid_file"
        fi
    done

    # Also check for orphan processes
    pkill -f "python.*main.py" 2>/dev/null || true
    pkill -f "node.*wa_client.js" 2>/dev/null || true

    sleep 2
    log_success "Services stopped"
}

# Start services
start_services() {
    log_info "Starting services..."

    cd "$PROJECT_ROOT"

    # Activate Python venv
    source venv/bin/activate

    # Start Python bot (main.py)
    log_info "Starting Python bot..."
    nohup python main.py >> "$LOG_DIR/bot.log" 2>&1 &
    local python_pid=$!
    echo $python_pid > "$PID_DIR/python-bot.pid"
    log_info "Python bot started (PID: $python_pid)"

    # Wait a bit for Python to start
    sleep 3

    # Check if Python bot is running
    if ! kill -0 $python_pid 2>/dev/null; then
        log_error "Python bot failed to start! Check $LOG_DIR/bot.log"
        if [[ "$FORCE_DEPLOY" != "true" ]]; then
            exit 1
        fi
    fi

    # Start Node.js WhatsApp bridge
    log_info "Starting WhatsApp bridge..."
    nohup node wa_client.js >> "$LOG_DIR/wa-bridge.log" 2>&1 &
    local node_pid=$!
    echo $node_pid > "$PID_DIR/wa-bridge.pid"
    log_info "WhatsApp bridge started (PID: $node_pid)"

    sleep 2

    # Check if Node.js bridge is running
    if ! kill -0 $node_pid 2>/dev/null; then
        log_error "WhatsApp bridge failed to start! Check $LOG_DIR/wa-bridge.log"
        if [[ "$FORCE_DEPLOY" != "true" ]]; then
            exit 1
        fi
    fi

    deactivate

    log_success "Services started"
}

# Run health check
run_healthcheck() {
    log_info "Running health check..."

    sleep 5  # Wait for services to stabilize

    if [[ -f "$SCRIPT_DIR/healthcheck.sh" ]]; then
        if bash "$SCRIPT_DIR/healthcheck.sh"; then
            log_success "Health check passed"
            return 0
        else
            log_error "Health check failed"
            if [[ "$FORCE_DEPLOY" != "true" ]]; then
                return 1
            fi
            log_warning "Continuing due to --force flag"
        fi
    else
        log_warning "healthcheck.sh not found, performing basic check..."

        # Basic health check
        local errors=0

        # Check Python bot
        if [[ -f "$PID_DIR/python-bot.pid" ]]; then
            local pid=$(cat "$PID_DIR/python-bot.pid")
            if ! kill -0 "$pid" 2>/dev/null; then
                log_error "Python bot is not running"
                ((errors++))
            fi
        fi

        # Check Node.js bridge
        if [[ -f "$PID_DIR/wa-bridge.pid" ]]; then
            local pid=$(cat "$PID_DIR/wa-bridge.pid")
            if ! kill -0 "$pid" 2>/dev/null; then
                log_error "WhatsApp bridge is not running"
                ((errors++))
            fi
        fi

        if [[ $errors -gt 0 ]]; then
            return 1
        fi
    fi

    return 0
}

# Print deployment summary
print_summary() {
    echo ""
    echo -e "${GREEN}╔═══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║${NC}           ${GREEN}Deployment Complete!${NC}                             ${GREEN}║${NC}"
    echo -e "${GREEN}╚═══════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${CYAN}Services:${NC}"

    # Show running services
    if [[ -f "$PID_DIR/python-bot.pid" ]]; then
        local pid=$(cat "$PID_DIR/python-bot.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "  ${GREEN}●${NC} Python Bot (PID: $pid)"
        else
            echo -e "  ${RED}●${NC} Python Bot (not running)"
        fi
    fi

    if [[ -f "$PID_DIR/wa-bridge.pid" ]]; then
        local pid=$(cat "$PID_DIR/wa-bridge.pid")
        if kill -0 "$pid" 2>/dev/null; then
            echo -e "  ${GREEN}●${NC} WhatsApp Bridge (PID: $pid)"
        else
            echo -e "  ${RED}●${NC} WhatsApp Bridge (not running)"
        fi
    fi

    echo ""
    echo -e "${CYAN}Logs:${NC}"
    echo "  Bot log:       $LOG_DIR/bot.log"
    echo "  WA Bridge log: $LOG_DIR/wa-bridge.log"
    echo "  Deploy log:    $DEPLOY_LOG"
    echo ""
    echo -e "${CYAN}Commands:${NC}"
    echo "  Health check:  ./scripts/healthcheck.sh"
    echo "  View bot logs: tail -f $LOG_DIR/bot.log"
    echo "  Stop services: ./scripts/deploy.sh stop"
    echo ""
}

# Stop command
stop_command() {
    print_banner
    init
    stop_services
    log_success "All services stopped"
}

# Restart command
restart_command() {
    print_banner
    init
    stop_services
    start_services
    run_healthcheck
    print_summary
}

# Main deployment function
main() {
    print_banner
    init
    pre_deploy_checks
    pull_latest_code
    backup_database
    install_dependencies
    stop_services
    start_services
    run_healthcheck
    print_summary
}

# Handle commands
case "${1:-}" in
    stop)
        stop_command
        ;;
    restart)
        restart_command
        ;;
    *)
        main
        ;;
esac
