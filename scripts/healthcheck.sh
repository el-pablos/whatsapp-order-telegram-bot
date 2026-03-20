#!/bin/bash
# =============================================================
# TAM STORE BOT - Health Check Script
# =============================================================
# Script untuk check status semua service
# Usage: ./scripts/healthcheck.sh
# Exit codes:
#   0 = All services healthy
#   1 = Some services unhealthy
#   2 = All services down
# =============================================================

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
PID_DIR="$PROJECT_ROOT/.pids"
LOG_DIR="$PROJECT_ROOT/logs"

# Health status
TOTAL_CHECKS=0
PASSED_CHECKS=0
FAILED_CHECKS=0

# Verbose output
VERBOSE="${VERBOSE:-false}"
if [[ "$1" == "-v" || "$1" == "--verbose" ]]; then
    VERBOSE=true
fi

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((PASSED_CHECKS++))
}

log_error() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((FAILED_CHECKS++))
}

log_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_verbose() {
    if [[ "$VERBOSE" == "true" ]]; then
        echo -e "${BLUE}[DEBUG]${NC} $1"
    fi
}

# Print header
print_header() {
    echo ""
    echo -e "${BLUE}╔═══════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}           ${GREEN}TAM STORE BOT - Health Check${NC}                    ${BLUE}║${NC}"
    echo -e "${BLUE}╚═══════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Check if process is running by PID file
check_pid_running() {
    local pid_file=$1
    local service_name=$2

    ((TOTAL_CHECKS++))

    if [[ ! -f "$pid_file" ]]; then
        log_error "$service_name: PID file not found"
        return 1
    fi

    local pid=$(cat "$pid_file")

    if [[ -z "$pid" ]]; then
        log_error "$service_name: Empty PID file"
        return 1
    fi

    if kill -0 "$pid" 2>/dev/null; then
        # Get memory and CPU usage
        local mem=$(ps -p $pid -o %mem= 2>/dev/null | tr -d ' ')
        local cpu=$(ps -p $pid -o %cpu= 2>/dev/null | tr -d ' ')
        local uptime=$(ps -p $pid -o etime= 2>/dev/null | tr -d ' ')

        log_success "$service_name: Running (PID: $pid, MEM: ${mem}%, CPU: ${cpu}%, Uptime: $uptime)"
        return 0
    else
        log_error "$service_name: Process not running (stale PID: $pid)"
        return 1
    fi
}

# Check process by name pattern
check_process_by_name() {
    local pattern=$1
    local service_name=$2

    ((TOTAL_CHECKS++))

    local pids=$(pgrep -f "$pattern" 2>/dev/null)

    if [[ -n "$pids" ]]; then
        local pid=$(echo "$pids" | head -1)
        local mem=$(ps -p $pid -o %mem= 2>/dev/null | tr -d ' ')
        local cpu=$(ps -p $pid -o %cpu= 2>/dev/null | tr -d ' ')

        log_success "$service_name: Running (PID: $pid, MEM: ${mem}%, CPU: ${cpu}%)"
        return 0
    else
        log_error "$service_name: Not running"
        return 1
    fi
}

# Check Python bot
check_python_bot() {
    log_info "Checking Python Bot..."

    # First try PID file
    if [[ -f "$PID_DIR/python-bot.pid" ]]; then
        check_pid_running "$PID_DIR/python-bot.pid" "Python Bot"
    else
        # Fallback to process name
        check_process_by_name "python.*main.py" "Python Bot"
    fi
}

# Check WhatsApp bridge
check_wa_bridge() {
    log_info "Checking WhatsApp Bridge..."

    # First try PID file
    if [[ -f "$PID_DIR/wa-bridge.pid" ]]; then
        check_pid_running "$PID_DIR/wa-bridge.pid" "WhatsApp Bridge"
    else
        # Fallback to process name
        check_process_by_name "node.*wa_client.js" "WhatsApp Bridge"
    fi
}

# Check webhook server (FastAPI/uvicorn)
check_webhook_server() {
    log_info "Checking Webhook Server..."

    ((TOTAL_CHECKS++))

    # Check if webhook port is listening (default 8000)
    local webhook_port="${WEBHOOK_PORT:-8000}"

    if command -v nc &>/dev/null; then
        if nc -z localhost $webhook_port 2>/dev/null; then
            log_success "Webhook Server: Listening on port $webhook_port"
            return 0
        fi
    elif command -v curl &>/dev/null; then
        if curl -s -o /dev/null -w "%{http_code}" "http://localhost:$webhook_port/health" 2>/dev/null | grep -q "200\|404"; then
            log_success "Webhook Server: Responding on port $webhook_port"
            return 0
        fi
    fi

    # Check process as fallback
    if pgrep -f "uvicorn.*webhook" &>/dev/null; then
        log_success "Webhook Server: Running (port check skipped)"
        return 0
    fi

    log_warning "Webhook Server: Not detected (may be embedded in main bot)"
    return 0  # Not critical, might be embedded
}

# Check database connectivity
check_database() {
    log_info "Checking Database..."

    ((TOTAL_CHECKS++))

    local db_file="$PROJECT_ROOT/data/tam_store.db"

    if [[ -f "$db_file" ]]; then
        # Check if file is readable
        if [[ -r "$db_file" ]]; then
            local db_size=$(du -h "$db_file" 2>/dev/null | cut -f1)
            log_success "Database: SQLite file exists ($db_size)"

            # Try to query the database
            if command -v sqlite3 &>/dev/null; then
                if sqlite3 "$db_file" "SELECT 1;" &>/dev/null; then
                    log_verbose "Database: Query test passed"
                else
                    log_warning "Database: Query test failed (may be locked)"
                fi
            fi
            return 0
        else
            log_error "Database: File not readable"
            return 1
        fi
    else
        log_warning "Database: File not found (will be created on first run)"
        return 0  # Not critical for fresh install
    fi
}

# Check Telegram session
check_telegram_session() {
    log_info "Checking Telegram Session..."

    ((TOTAL_CHECKS++))

    local session_dir="$PROJECT_ROOT/sessions"

    if [[ -f "$session_dir/tam_store_session.session" ]]; then
        log_success "Telegram Session: Found"
        return 0
    else
        log_warning "Telegram Session: Not found (login required)"
        return 0  # Warning only
    fi
}

# Check WhatsApp session
check_wa_session() {
    log_info "Checking WhatsApp Session..."

    ((TOTAL_CHECKS++))

    local wa_session_dir="$PROJECT_ROOT/sessions/wa"

    if [[ -d "$wa_session_dir" && -n "$(ls -A $wa_session_dir 2>/dev/null)" ]]; then
        log_success "WhatsApp Session: Found"
        return 0
    else
        log_warning "WhatsApp Session: Not found (pairing required)"
        return 0  # Warning only
    fi
}

# Check disk space
check_disk_space() {
    log_info "Checking Disk Space..."

    ((TOTAL_CHECKS++))

    local disk_available=$(df -m "$PROJECT_ROOT" 2>/dev/null | awk 'NR==2{print $4}')
    local disk_percent=$(df "$PROJECT_ROOT" 2>/dev/null | awk 'NR==2{print $5}' | tr -d '%')

    if [[ $disk_available -lt 100 ]]; then
        log_error "Disk Space: Critical (${disk_available}MB available, ${disk_percent}% used)"
        return 1
    elif [[ $disk_available -lt 500 ]]; then
        log_warning "Disk Space: Low (${disk_available}MB available, ${disk_percent}% used)"
        return 0
    else
        log_success "Disk Space: OK (${disk_available}MB available, ${disk_percent}% used)"
        return 0
    fi
}

# Check memory
check_memory() {
    log_info "Checking Memory..."

    ((TOTAL_CHECKS++))

    local mem_available=$(free -m 2>/dev/null | awk '/^Mem:/{print $7}')
    local mem_total=$(free -m 2>/dev/null | awk '/^Mem:/{print $2}')
    local mem_percent=$((100 - (mem_available * 100 / mem_total)))

    if [[ $mem_available -lt 100 ]]; then
        log_error "Memory: Critical (${mem_available}MB available of ${mem_total}MB, ${mem_percent}% used)"
        return 1
    elif [[ $mem_available -lt 256 ]]; then
        log_warning "Memory: Low (${mem_available}MB available of ${mem_total}MB, ${mem_percent}% used)"
        return 0
    else
        log_success "Memory: OK (${mem_available}MB available of ${mem_total}MB, ${mem_percent}% used)"
        return 0
    fi
}

# Check log file sizes
check_log_sizes() {
    log_info "Checking Log Files..."

    ((TOTAL_CHECKS++))

    if [[ ! -d "$LOG_DIR" ]]; then
        log_success "Log Directory: Not yet created"
        return 0
    fi

    local large_logs=()

    for log_file in "$LOG_DIR"/*.log; do
        if [[ -f "$log_file" ]]; then
            local size_mb=$(du -m "$log_file" 2>/dev/null | cut -f1)
            if [[ $size_mb -gt 100 ]]; then
                large_logs+=("$(basename $log_file):${size_mb}MB")
            fi
        fi
    done

    if [[ ${#large_logs[@]} -gt 0 ]]; then
        log_warning "Log Files: Large logs detected (${large_logs[*]})"
        return 0
    else
        log_success "Log Files: OK"
        return 0
    fi
}

# Print summary
print_summary() {
    echo ""
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo ""

    local status_color=""
    local status_text=""

    if [[ $FAILED_CHECKS -eq 0 ]]; then
        status_color=$GREEN
        status_text="HEALTHY"
    elif [[ $PASSED_CHECKS -eq 0 ]]; then
        status_color=$RED
        status_text="CRITICAL"
    else
        status_color=$YELLOW
        status_text="DEGRADED"
    fi

    echo -e "Status: ${status_color}${status_text}${NC}"
    echo -e "Checks: ${GREEN}${PASSED_CHECKS} passed${NC}, ${RED}${FAILED_CHECKS} failed${NC} (${TOTAL_CHECKS} total)"
    echo ""

    # Return appropriate exit code
    if [[ $FAILED_CHECKS -eq 0 ]]; then
        return 0  # All healthy
    elif [[ $PASSED_CHECKS -eq 0 ]]; then
        return 2  # All down
    else
        return 1  # Partially healthy
    fi
}

# JSON output for monitoring
json_output() {
    local status="healthy"
    if [[ $FAILED_CHECKS -gt 0 ]]; then
        status="unhealthy"
    fi

    echo "{"
    echo "  \"status\": \"$status\","
    echo "  \"timestamp\": \"$(date -Iseconds)\","
    echo "  \"checks\": {"
    echo "    \"total\": $TOTAL_CHECKS,"
    echo "    \"passed\": $PASSED_CHECKS,"
    echo "    \"failed\": $FAILED_CHECKS"
    echo "  }"
    echo "}"
}

# Main function
main() {
    # Check for JSON output flag
    if [[ "$1" == "--json" ]]; then
        # Run checks silently
        exec 3>&1 1>/dev/null 2>&1

        check_python_bot
        check_wa_bridge
        check_database
        check_disk_space
        check_memory

        # Restore output and print JSON
        exec 1>&3 3>&-
        json_output
        exit 0
    fi

    print_header

    # Core service checks
    check_python_bot
    check_wa_bridge
    check_webhook_server

    # Resource checks
    check_database
    check_disk_space
    check_memory

    # Session checks
    check_telegram_session
    check_wa_session

    # Maintenance checks
    check_log_sizes

    print_summary
}

# Run
main "$@"
