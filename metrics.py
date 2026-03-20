"""
Performance Metrics Module untuk TAM STORE BOT
Tracking response time, database query time, dan operational metrics
"""
import time
import logging
import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Any, Callable
from functools import wraps
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

# Default settings
MAX_HISTORY_SIZE = 1000  # Max entries per metric
DEFAULT_PERCENTILES = [50, 90, 95, 99]


@dataclass
class MetricEntry:
    """Single metric entry with timestamp and value"""
    timestamp: datetime
    value: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MetricStats:
    """Calculated statistics for a metric"""
    count: int
    min_value: float
    max_value: float
    avg_value: float
    percentiles: Dict[int, float]
    last_value: float
    last_timestamp: datetime


class MetricsCollector:
    """
    Lightweight performance metrics collector

    Features:
    - Response time tracking
    - Database query time tracking
    - Operation counters
    - In-memory storage with configurable history size
    - Statistical calculations (min, max, avg, percentiles)
    """

    def __init__(self, max_history: int = MAX_HISTORY_SIZE):
        self.max_history = max_history
        self._timings: Dict[str, deque] = {}
        self._counters: Dict[str, int] = {}
        self._gauges: Dict[str, float] = {}
        self._errors: Dict[str, int] = {}
        self._start_time = datetime.now()

    def _ensure_timing_metric(self, name: str) -> None:
        """Ensure timing metric deque exists"""
        if name not in self._timings:
            self._timings[name] = deque(maxlen=self.max_history)

    def record_timing(
        self,
        name: str,
        duration_ms: float,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Record a timing measurement

        Args:
            name: Metric name (e.g., "db_query", "wa_send_message")
            duration_ms: Duration in milliseconds
            metadata: Optional metadata dict
        """
        self._ensure_timing_metric(name)
        entry = MetricEntry(
            timestamp=datetime.now(),
            value=duration_ms,
            metadata=metadata or {}
        )
        self._timings[name].append(entry)

    def increment_counter(self, name: str, value: int = 1) -> None:
        """Increment a counter metric"""
        self._counters[name] = self._counters.get(name, 0) + value

    def set_gauge(self, name: str, value: float) -> None:
        """Set a gauge metric (current value)"""
        self._gauges[name] = value

    def record_error(self, name: str) -> None:
        """Record an error occurrence"""
        self._errors[name] = self._errors.get(name, 0) + 1

    def get_timing_stats(
        self,
        name: str,
        window_minutes: Optional[int] = None,
        percentiles: List[int] = DEFAULT_PERCENTILES
    ) -> Optional[MetricStats]:
        """
        Calculate statistics for a timing metric

        Args:
            name: Metric name
            window_minutes: Optional time window (None = all history)
            percentiles: List of percentile values to calculate

        Returns:
            MetricStats object or None if no data
        """
        if name not in self._timings or not self._timings[name]:
            return None

        entries = list(self._timings[name])

        # Apply time window filter if specified
        if window_minutes:
            cutoff = datetime.now() - timedelta(minutes=window_minutes)
            entries = [e for e in entries if e.timestamp >= cutoff]

        if not entries:
            return None

        values = [e.value for e in entries]
        sorted_values = sorted(values)

        # Calculate percentiles
        percentile_results = {}
        for p in percentiles:
            idx = int(len(sorted_values) * p / 100)
            idx = min(idx, len(sorted_values) - 1)
            percentile_results[p] = sorted_values[idx]

        return MetricStats(
            count=len(values),
            min_value=min(values),
            max_value=max(values),
            avg_value=sum(values) / len(values),
            percentiles=percentile_results,
            last_value=entries[-1].value,
            last_timestamp=entries[-1].timestamp
        )

    def get_counter(self, name: str) -> int:
        """Get counter value"""
        return self._counters.get(name, 0)

    def get_gauge(self, name: str) -> Optional[float]:
        """Get gauge value"""
        return self._gauges.get(name)

    def get_error_count(self, name: str) -> int:
        """Get error count for a metric"""
        return self._errors.get(name, 0)

    def get_uptime_seconds(self) -> float:
        """Get collector uptime in seconds"""
        return (datetime.now() - self._start_time).total_seconds()

    def get_all_metrics(self) -> Dict[str, Any]:
        """
        Get summary of all metrics

        Returns:
            Dictionary with all metric summaries
        """
        result = {
            "uptime_seconds": self.get_uptime_seconds(),
            "collected_at": datetime.now().isoformat(),
            "timings": {},
            "counters": dict(self._counters),
            "gauges": dict(self._gauges),
            "errors": dict(self._errors)
        }

        for name in self._timings:
            stats = self.get_timing_stats(name)
            if stats:
                result["timings"][name] = {
                    "count": stats.count,
                    "min_ms": round(stats.min_value, 2),
                    "max_ms": round(stats.max_value, 2),
                    "avg_ms": round(stats.avg_value, 2),
                    "p50_ms": round(stats.percentiles.get(50, 0), 2),
                    "p95_ms": round(stats.percentiles.get(95, 0), 2),
                    "p99_ms": round(stats.percentiles.get(99, 0), 2),
                    "last_value_ms": round(stats.last_value, 2)
                }

        return result

    def reset(self) -> None:
        """Reset all metrics"""
        self._timings.clear()
        self._counters.clear()
        self._gauges.clear()
        self._errors.clear()
        self._start_time = datetime.now()
        logger.info("Metrics reset")


# Global metrics instance
metrics = MetricsCollector()


# Decorators for automatic timing

def track_timing(metric_name: str):
    """
    Decorator to track async function execution time

    Usage:
        @track_timing("db_query")
        async def get_order(order_id: str):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                return result
            finally:
                duration_ms = (time.perf_counter() - start) * 1000
                metrics.record_timing(metric_name, duration_ms)
        return wrapper
    return decorator


def track_timing_sync(metric_name: str):
    """
    Decorator to track sync function execution time

    Usage:
        @track_timing_sync("product_parse")
        def parse_product(text: str):
            ...
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                return result
            finally:
                duration_ms = (time.perf_counter() - start) * 1000
                metrics.record_timing(metric_name, duration_ms)
        return wrapper
    return decorator


@asynccontextmanager
async def measure_time(metric_name: str, metadata: Optional[Dict[str, Any]] = None):
    """
    Context manager for measuring async operation time

    Usage:
        async with measure_time("wa_send_message", {"to": jid}):
            await client.send_message(jid, text)
    """
    start = time.perf_counter()
    try:
        yield
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        metrics.record_timing(metric_name, duration_ms, metadata)


class Timer:
    """
    Simple timer for manual timing control

    Usage:
        timer = Timer()
        timer.start()
        # ... do work ...
        timer.stop()
        metrics.record_timing("operation", timer.elapsed_ms)
    """

    def __init__(self):
        self._start_time: Optional[float] = None
        self._end_time: Optional[float] = None

    def start(self) -> 'Timer':
        """Start the timer"""
        self._start_time = time.perf_counter()
        self._end_time = None
        return self

    def stop(self) -> 'Timer':
        """Stop the timer"""
        if self._start_time is None:
            raise RuntimeError("Timer not started")
        self._end_time = time.perf_counter()
        return self

    @property
    def elapsed_ms(self) -> float:
        """Get elapsed time in milliseconds"""
        if self._start_time is None:
            return 0.0
        end = self._end_time or time.perf_counter()
        return (end - self._start_time) * 1000

    @property
    def elapsed_seconds(self) -> float:
        """Get elapsed time in seconds"""
        return self.elapsed_ms / 1000


# Pre-defined metric names for consistency
class MetricNames:
    """Standard metric names for the application"""

    # Database operations
    DB_CONNECT = "db_connect"
    DB_QUERY = "db_query"
    DB_INSERT = "db_insert"
    DB_UPDATE = "db_update"

    # WhatsApp operations
    WA_SEND_MESSAGE = "wa_send_message"
    WA_SEND_IMAGE = "wa_send_image"
    WA_HEALTH_CHECK = "wa_health_check"

    # Telegram operations
    TG_SCRAPE = "tg_scrape"
    TG_GET_PRODUCTS = "tg_get_products"

    # Message handling
    MSG_PROCESS = "msg_process"
    MSG_PARSE = "msg_parse"

    # Order operations
    ORDER_CREATE = "order_create"
    ORDER_UPDATE = "order_update"

    # Counters
    MESSAGES_RECEIVED = "messages_received"
    MESSAGES_SENT = "messages_sent"
    ORDERS_CREATED = "orders_created"
    ERRORS_TOTAL = "errors_total"

    # Gauges
    ACTIVE_CONNECTIONS = "active_connections"
    CACHE_SIZE = "cache_size"
    QUEUE_SIZE = "queue_size"


def log_metrics_summary():
    """Log a summary of current metrics"""
    summary = metrics.get_all_metrics()

    logger.info("=" * 50)
    logger.info("PERFORMANCE METRICS SUMMARY")
    logger.info(f"Uptime: {summary['uptime_seconds']:.0f}s")
    logger.info("-" * 50)

    # Timings
    if summary["timings"]:
        logger.info("Timings (ms):")
        for name, stats in summary["timings"].items():
            logger.info(
                f"  {name}: avg={stats['avg_ms']:.1f} "
                f"p95={stats['p95_ms']:.1f} "
                f"count={stats['count']}"
            )

    # Counters
    if summary["counters"]:
        logger.info("Counters:")
        for name, value in summary["counters"].items():
            logger.info(f"  {name}: {value}")

    # Errors
    if summary["errors"]:
        logger.info("Errors:")
        for name, count in summary["errors"].items():
            logger.info(f"  {name}: {count}")

    logger.info("=" * 50)
