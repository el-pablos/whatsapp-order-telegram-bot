#!/usr/bin/env python3
"""
TAM STORE BOT - Monitoring Dashboard Script

Provides real-time statistics and monitoring for the bot:
- Order statistics (total, pending, paid, delivered, cancelled)
- System health checks (database, logs, disk space)
- Recent activity summary
- Log analysis

Usage:
    python monitor.py             # Show dashboard
    python monitor.py --stats     # Show order stats only
    python monitor.py --health    # Show health checks only
    python monitor.py --logs      # Show recent logs
    python monitor.py --watch     # Continuous monitoring (refresh every 5s)
"""
import asyncio
import argparse
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from config import BASE_DIR, LOG_DIR, LOG_FILE, DATABASE_PATH
from database import db


class BotMonitor:
    """
    Monitoring dashboard for TAM STORE BOT

    Features:
    - Real-time order statistics
    - System health checks
    - Log analysis
    - Disk space monitoring
    """

    def __init__(self):
        self.start_time = datetime.now()

    def clear_screen(self):
        """Clear terminal screen"""
        os.system('cls' if os.name == 'nt' else 'clear')

    def format_header(self, title: str) -> str:
        """Format section header"""
        border = "=" * 50
        return f"\n{border}\n{title.center(50)}\n{border}"

    def format_row(self, label: str, value: str, width: int = 30) -> str:
        """Format a key-value row"""
        return f"  {label:<{width}} : {value}"

    async def get_order_stats(self) -> Dict[str, int]:
        """
        Get order statistics from database

        Returns:
            Dictionary with order counts per status
        """
        try:
            await db.connect()
            stats = await db.get_order_stats()
            await db.disconnect()
            return stats
        except Exception as e:
            print(f"Error getting stats: {e}")
            return {
                'total': 0,
                'pending': 0,
                'paid': 0,
                'delivered': 0,
                'cancelled': 0
            }

    async def get_recent_orders(self, limit: int = 5) -> List[Dict]:
        """
        Get recent orders from database

        Args:
            limit: Maximum number of orders to return

        Returns:
            List of recent order dictionaries
        """
        try:
            await db.connect()
            orders = await db.get_recent_orders(limit)
            await db.disconnect()
            return orders
        except Exception as e:
            print(f"Error getting recent orders: {e}")
            return []

    def get_log_stats(self) -> Dict[str, int]:
        """
        Analyze log file for statistics

        Returns:
            Dictionary with log analysis results
        """
        stats = {
            'total_lines': 0,
            'errors': 0,
            'warnings': 0,
            'info': 0,
            'messages_received': 0,
            'messages_sent': 0,
        }

        if not LOG_FILE.exists():
            return stats

        try:
            with open(LOG_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    stats['total_lines'] += 1
                    if 'ERROR' in line:
                        stats['errors'] += 1
                    elif 'WARNING' in line:
                        stats['warnings'] += 1
                    elif 'INFO' in line:
                        stats['info'] += 1
                    if 'RECV |' in line:
                        stats['messages_received'] += 1
                    if 'SEND |' in line:
                        stats['messages_sent'] += 1
        except Exception as e:
            print(f"Error reading log file: {e}")

        return stats

    def get_recent_logs(self, lines: int = 20) -> List[str]:
        """
        Get recent log lines

        Args:
            lines: Number of lines to return

        Returns:
            List of recent log lines
        """
        if not LOG_FILE.exists():
            return ["Log file not found"]

        try:
            with open(LOG_FILE, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                return all_lines[-lines:] if len(all_lines) >= lines else all_lines
        except Exception as e:
            return [f"Error reading logs: {e}"]

    def get_error_logs(self, lines: int = 10) -> List[str]:
        """
        Get recent error logs

        Args:
            lines: Number of error lines to return

        Returns:
            List of recent error log lines
        """
        error_log = LOG_DIR / "error.log"
        if not error_log.exists():
            return ["No errors logged"]

        try:
            with open(error_log, 'r', encoding='utf-8') as f:
                all_lines = f.readlines()
                return all_lines[-lines:] if len(all_lines) >= lines else all_lines
        except Exception as e:
            return [f"Error reading error log: {e}"]

    def get_disk_usage(self) -> Dict[str, str]:
        """
        Get disk usage statistics

        Returns:
            Dictionary with disk usage info
        """
        result = {}

        # Database size
        db_path = BASE_DIR / "data" / "orders.db"
        if db_path.exists():
            size_mb = db_path.stat().st_size / (1024 * 1024)
            result['database'] = f"{size_mb:.2f} MB"
        else:
            result['database'] = "Not found"

        # Log file size
        if LOG_FILE.exists():
            size_mb = LOG_FILE.stat().st_size / (1024 * 1024)
            result['log_file'] = f"{size_mb:.2f} MB"
        else:
            result['log_file'] = "Not found"

        # Total logs directory
        if LOG_DIR.exists():
            total_size = sum(f.stat().st_size for f in LOG_DIR.glob('*') if f.is_file())
            size_mb = total_size / (1024 * 1024)
            result['logs_total'] = f"{size_mb:.2f} MB"
        else:
            result['logs_total'] = "Not found"

        return result

    def check_health(self) -> Dict[str, bool]:
        """
        Perform health checks

        Returns:
            Dictionary with health check results
        """
        health = {}

        # Database file exists
        db_path = BASE_DIR / "data" / "orders.db"
        health['database_exists'] = db_path.exists()

        # Log directory exists
        health['log_dir_exists'] = LOG_DIR.exists()

        # Config file exists
        health['config_exists'] = (BASE_DIR / "config.py").exists()

        # QRIS image exists
        health['qris_exists'] = (BASE_DIR / "qris.jpg").exists()

        # Sessions directory exists
        health['sessions_dir_exists'] = (BASE_DIR / "sessions").exists()

        # .env file exists
        health['env_exists'] = (BASE_DIR / ".env").exists()

        return health

    async def print_dashboard(self):
        """Print full monitoring dashboard"""
        print(self.format_header("TAM STORE BOT - MONITORING DASHBOARD"))
        print(f"  Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        # Order Statistics
        print(self.format_header("ORDER STATISTICS"))
        stats = await self.get_order_stats()
        print(self.format_row("Total Orders", str(stats['total'])))
        print(self.format_row("Pending", f"{stats['pending']} (awaiting payment)"))
        print(self.format_row("Paid", f"{stats['paid']} (confirmed)"))
        print(self.format_row("Delivered", f"{stats['delivered']} (completed)"))
        print(self.format_row("Cancelled", str(stats['cancelled'])))

        # Calculate revenue
        if stats['paid'] + stats['delivered'] > 0:
            print(f"\n  {'Active Orders':<30} : {stats['pending'] + stats['paid']}")

        # Log Statistics
        print(self.format_header("LOG STATISTICS"))
        log_stats = self.get_log_stats()
        print(self.format_row("Total Log Lines", str(log_stats['total_lines'])))
        print(self.format_row("Errors", str(log_stats['errors'])))
        print(self.format_row("Warnings", str(log_stats['warnings'])))
        print(self.format_row("Messages Received", str(log_stats['messages_received'])))
        print(self.format_row("Messages Sent", str(log_stats['messages_sent'])))

        # Health Checks
        print(self.format_header("HEALTH CHECKS"))
        health = self.check_health()
        for check, status in health.items():
            status_str = "OK" if status else "FAIL"
            status_icon = "[+]" if status else "[-]"
            check_name = check.replace('_', ' ').title()
            print(f"  {status_icon} {check_name:<28} : {status_str}")

        # Disk Usage
        print(self.format_header("DISK USAGE"))
        disk = self.get_disk_usage()
        for item, size in disk.items():
            item_name = item.replace('_', ' ').title()
            print(self.format_row(item_name, size))

        # Recent Orders
        print(self.format_header("RECENT ORDERS (Last 5)"))
        orders = await self.get_recent_orders(5)
        if orders:
            for order in orders:
                created = order.get('created_at', 'N/A')
                if created and created != 'N/A':
                    created = created[:16]  # Truncate to date+time
                print(f"  {order['order_id']} | {order['status']:<10} | {order['product_name'][:20]} | {created}")
        else:
            print("  No orders found")

        print("\n" + "=" * 50)

    async def print_stats_only(self):
        """Print order statistics only"""
        print(self.format_header("ORDER STATISTICS"))
        stats = await self.get_order_stats()

        print(f"""
  Total Orders    : {stats['total']}
  ├── Pending     : {stats['pending']}
  ├── Paid        : {stats['paid']}
  ├── Delivered   : {stats['delivered']}
  └── Cancelled   : {stats['cancelled']}

  Conversion Rate : {(stats['delivered'] / stats['total'] * 100) if stats['total'] > 0 else 0:.1f}%
""")

    def print_health_only(self):
        """Print health checks only"""
        print(self.format_header("SYSTEM HEALTH CHECK"))
        health = self.check_health()
        all_ok = all(health.values())

        for check, status in health.items():
            status_str = "OK" if status else "FAIL"
            status_icon = "[+]" if status else "[-]"
            check_name = check.replace('_', ' ').title()
            print(f"  {status_icon} {check_name:<30} : {status_str}")

        print(f"\n  Overall Status: {'ALL SYSTEMS OK' if all_ok else 'ISSUES DETECTED'}")

    def print_logs_only(self, lines: int = 30):
        """Print recent logs"""
        print(self.format_header("RECENT LOGS"))
        recent = self.get_recent_logs(lines)
        for line in recent:
            print(line.rstrip())

        print(self.format_header("RECENT ERRORS"))
        errors = self.get_error_logs(10)
        for line in errors:
            print(line.rstrip())

    async def watch_mode(self, interval: int = 5):
        """
        Continuous monitoring mode

        Args:
            interval: Refresh interval in seconds
        """
        try:
            while True:
                self.clear_screen()
                await self.print_dashboard()
                print(f"\n  Refreshing in {interval} seconds... (Ctrl+C to exit)")
                await asyncio.sleep(interval)
        except KeyboardInterrupt:
            print("\n\nMonitoring stopped.")


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="TAM STORE BOT Monitoring Dashboard",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        '--stats',
        action='store_true',
        help='Show order statistics only'
    )

    parser.add_argument(
        '--health',
        action='store_true',
        help='Show health checks only'
    )

    parser.add_argument(
        '--logs',
        action='store_true',
        help='Show recent logs'
    )

    parser.add_argument(
        '--watch',
        action='store_true',
        help='Continuous monitoring mode (refresh every 5s)'
    )

    parser.add_argument(
        '--interval',
        type=int,
        default=5,
        help='Refresh interval for watch mode (default: 5 seconds)'
    )

    args = parser.parse_args()
    monitor = BotMonitor()

    if args.stats:
        await monitor.print_stats_only()
    elif args.health:
        monitor.print_health_only()
    elif args.logs:
        monitor.print_logs_only()
    elif args.watch:
        await monitor.watch_mode(args.interval)
    else:
        await monitor.print_dashboard()


if __name__ == "__main__":
    asyncio.run(main())
