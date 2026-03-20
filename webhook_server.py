"""
Webhook Server for receiving WhatsApp messages from Node.js client.
Uses FastAPI for async HTTP handling.
"""
import asyncio
import logging
from datetime import datetime
from typing import Optional, Callable, Awaitable
from dataclasses import dataclass, field
from collections import deque
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import threading

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class WebhookMessage:
    """Data class for incoming WhatsApp messages."""
    id: str
    sender: str
    message: str
    message_type: str
    is_group: bool
    from_jid: str
    timestamp: int
    received_at: datetime = field(default_factory=datetime.now)

    @classmethod
    def from_dict(cls, data: dict) -> "WebhookMessage":
        """Create WebhookMessage from dictionary."""
        return cls(
            id=data.get("id", ""),
            sender=data.get("sender", ""),
            message=data.get("message", ""),
            message_type=data.get("message_type", "text"),
            is_group=data.get("is_group", False),
            from_jid=data.get("from", ""),
            timestamp=data.get("timestamp", 0),
        )

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "sender": self.sender,
            "message": self.message,
            "message_type": self.message_type,
            "is_group": self.is_group,
            "from": self.from_jid,
            "timestamp": self.timestamp,
            "received_at": self.received_at.isoformat(),
        }


# Type alias for message handler callback
MessageHandler = Callable[[WebhookMessage], Awaitable[None]]


class WebhookMessageQueue:
    """Thread-safe message queue for webhook messages."""

    def __init__(self, maxlen: int = 1000):
        self._queue: deque[WebhookMessage] = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._handlers: list[MessageHandler] = []

    def add_handler(self, handler: MessageHandler) -> None:
        """Register a message handler callback."""
        self._handlers.append(handler)

    def remove_handler(self, handler: MessageHandler) -> None:
        """Remove a message handler callback."""
        if handler in self._handlers:
            self._handlers.remove(handler)

    def push(self, message: WebhookMessage) -> None:
        """Add message to queue."""
        with self._lock:
            self._queue.append(message)
        logger.info(f"Message queued from {message.sender}: {message.message[:50]}...")

    def pop(self) -> Optional[WebhookMessage]:
        """Get and remove oldest message from queue."""
        with self._lock:
            if self._queue:
                return self._queue.popleft()
        return None

    def peek(self) -> Optional[WebhookMessage]:
        """Get oldest message without removing."""
        with self._lock:
            if self._queue:
                return self._queue[0]
        return None

    def size(self) -> int:
        """Get current queue size."""
        with self._lock:
            return len(self._queue)

    def clear(self) -> None:
        """Clear all messages from queue."""
        with self._lock:
            self._queue.clear()

    def get_all(self) -> list[WebhookMessage]:
        """Get all messages without removing."""
        with self._lock:
            return list(self._queue)

    async def notify_handlers(self, message: WebhookMessage) -> None:
        """Notify all registered handlers about new message."""
        for handler in self._handlers:
            try:
                await handler(message)
            except Exception as e:
                logger.error(f"Handler error: {e}")


# Global message queue instance
message_queue = WebhookMessageQueue()


class WebhookHandler(BaseHTTPRequestHandler):
    """HTTP handler for webhook endpoints."""

    def log_message(self, format, *args):
        """Override to use logger instead of stderr."""
        logger.debug(f"HTTP: {format % args}")

    def _send_json_response(self, status: int, data: dict) -> None:
        """Send JSON response."""
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def do_OPTIONS(self):
        """Handle CORS preflight."""
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Webhook-Source")
        self.end_headers()

    def do_GET(self):
        """Handle GET requests."""
        if self.path == "/health":
            self._send_json_response(200, {
                "success": True,
                "message": "Webhook server is running",
                "queue_size": message_queue.size(),
                "timestamp": datetime.now().isoformat(),
            })
        elif self.path == "/metrics":
            # Metrics endpoint untuk performance monitoring
            try:
                from metrics import metrics
                metrics_data = metrics.get_all_metrics()
                self._send_json_response(200, {
                    "success": True,
                    "message": "Performance metrics",
                    "data": metrics_data
                })
            except ImportError:
                self._send_json_response(503, {
                    "success": False,
                    "message": "Metrics module not available",
                    "code": "METRICS_UNAVAILABLE"
                })
            except Exception as e:
                logger.error(f"Error fetching metrics: {e}")
                self._send_json_response(500, {
                    "success": False,
                    "message": "Error fetching metrics",
                    "code": "INTERNAL_ERROR"
                })
        elif self.path == "/messages":
            messages = message_queue.get_all()
            self._send_json_response(200, {
                "success": True,
                "message": f"Found {len(messages)} messages",
                "data": [m.to_dict() for m in messages],
            })
        elif self.path == "/messages/pop":
            msg = message_queue.pop()
            if msg:
                self._send_json_response(200, {
                    "success": True,
                    "message": "Message retrieved",
                    "data": msg.to_dict(),
                })
            else:
                self._send_json_response(200, {
                    "success": True,
                    "message": "No messages in queue",
                    "data": None,
                })
        else:
            self._send_json_response(404, {
                "success": False,
                "message": "Endpoint not found",
                "code": "NOT_FOUND",
            })

    def do_POST(self):
        """Handle POST requests."""
        if self.path == "/webhook/message":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length)
                data = json.loads(body.decode("utf-8"))

                # Validate required fields
                if not data.get("sender") or not data.get("message"):
                    self._send_json_response(400, {
                        "success": False,
                        "message": "Missing required fields: sender, message",
                        "code": "VALIDATION_ERROR",
                    })
                    return

                # Create message object
                webhook_msg = WebhookMessage.from_dict(data)
                message_queue.push(webhook_msg)

                logger.info(f"Webhook received from {webhook_msg.sender}")

                # Notify handlers asynchronously in a new event loop
                def run_handlers():
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        loop.run_until_complete(message_queue.notify_handlers(webhook_msg))
                    finally:
                        loop.close()

                threading.Thread(target=run_handlers, daemon=True).start()

                self._send_json_response(200, {
                    "success": True,
                    "message": "Webhook received",
                    "data": {"id": webhook_msg.id},
                })

            except json.JSONDecodeError:
                self._send_json_response(400, {
                    "success": False,
                    "message": "Invalid JSON payload",
                    "code": "INVALID_JSON",
                })
            except Exception as e:
                logger.error(f"Webhook error: {e}")
                self._send_json_response(500, {
                    "success": False,
                    "message": "Internal server error",
                    "code": "INTERNAL_ERROR",
                })
        else:
            self._send_json_response(404, {
                "success": False,
                "message": "Endpoint not found",
                "code": "NOT_FOUND",
            })


class WebhookServer:
    """Webhook server for receiving WhatsApp messages."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8766):
        self.host = host
        self.port = port
        self.server: Optional[HTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False

    def start(self) -> None:
        """Start webhook server in background thread."""
        if self._running:
            logger.warning("Server already running")
            return

        self.server = HTTPServer((self.host, self.port), WebhookHandler)
        self._running = True

        def serve():
            logger.info(f"Webhook server started on http://{self.host}:{self.port}")
            while self._running:
                self.server.handle_request()

        self._thread = threading.Thread(target=serve, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop webhook server."""
        self._running = False
        if self.server:
            self.server.shutdown()
            self.server = None
        logger.info("Webhook server stopped")

    def is_running(self) -> bool:
        """Check if server is running."""
        return self._running

    def add_message_handler(self, handler: MessageHandler) -> None:
        """Register handler for incoming messages."""
        message_queue.add_handler(handler)

    def remove_message_handler(self, handler: MessageHandler) -> None:
        """Unregister message handler."""
        message_queue.remove_handler(handler)


# Convenience function to create and start server
def create_webhook_server(
    host: str = "127.0.0.1",
    port: int = 8766,
    auto_start: bool = True
) -> WebhookServer:
    """Create webhook server instance.

    Args:
        host: Server bind address
        port: Server port
        auto_start: Start server immediately

    Returns:
        WebhookServer instance
    """
    server = WebhookServer(host=host, port=port)
    if auto_start:
        server.start()
    return server


# Example usage and testing
if __name__ == "__main__":
    import time

    async def example_handler(msg: WebhookMessage) -> None:
        """Example message handler."""
        print(f"[Handler] New message from {msg.sender}: {msg.message}")

    # Create and start server
    server = create_webhook_server(host="0.0.0.0", port=8766)
    server.add_message_handler(example_handler)

    print("Webhook server running on http://0.0.0.0:8766")
    print("Endpoints:")
    print("  GET  /health           - Health check")
    print("  GET  /messages         - List all queued messages")
    print("  GET  /messages/pop     - Get and remove oldest message")
    print("  POST /webhook/message  - Receive webhook from WA client")
    print("\nPress Ctrl+C to stop...")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.stop()
