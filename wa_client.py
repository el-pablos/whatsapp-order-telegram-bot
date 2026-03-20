"""
WhatsApp Client - Bridge to Node.js WhatsApp REST API
Uses httpx async client to communicate with whatsapp-bridge service
Enhanced with retry logic and graceful error handling
"""
import asyncio
import base64
import logging
import random
from pathlib import Path
from typing import Optional

import httpx

import config

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 1.0
MAX_BACKOFF_SECONDS = 30.0
JITTER_FACTOR = 0.3


def calculate_backoff(attempt: int, base: float = BASE_BACKOFF_SECONDS) -> float:
    """
    Calculate exponential backoff with jitter

    Args:
        attempt: Current attempt number (0-indexed)
        base: Base backoff time in seconds

    Returns:
        Backoff time in seconds with jitter
    """
    backoff = min(base * (2 ** attempt), MAX_BACKOFF_SECONDS)
    jitter = backoff * JITTER_FACTOR * (2 * random.random() - 1)
    return max(0, backoff + jitter)


class WhatsAppClient:
    """WhatsApp client that communicates with Node.js bridge via REST API"""

    def __init__(self, bridge_url: str = "http://localhost:3001"):
        self.bridge_url = bridge_url.rstrip("/")
        self.client: Optional[httpx.AsyncClient] = None
        self.timeout = 30.0
        self._reconnecting = False

    async def connect(self) -> None:
        """Initialize httpx AsyncClient with retry configuration"""
        if self.client is None:
            self.client = httpx.AsyncClient(
                base_url=self.bridge_url,
                timeout=httpx.Timeout(self.timeout, connect=10.0),
                headers={"Content-Type": "application/json"},
                limits=httpx.Limits(max_keepalive_connections=5, max_connections=10),
            )
            logger.info(f"WhatsApp client connected to bridge at {self.bridge_url}")

    async def disconnect(self) -> None:
        """Close httpx AsyncClient gracefully"""
        if self.client:
            try:
                await self.client.aclose()
            except Exception as e:
                logger.warning(f"Error during disconnect: {e}")
            finally:
                self.client = None
                logger.info("WhatsApp client disconnected")

    async def _ensure_connected(self) -> bool:
        """
        Ensure client is connected

        Returns:
            True if connected, False otherwise
        """
        if self.client is None:
            try:
                await self.connect()
                return True
            except Exception as e:
                logger.error(f"Failed to create client: {e}")
                return False
        return True

    def _normalize_phone(self, phone: str) -> str:
        """
        Normalize phone number to WhatsApp JID format

        Args:
            phone: Phone number (with or without @s.whatsapp.net suffix)

        Returns:
            Phone number with @s.whatsapp.net suffix
        """
        phone = phone.strip()
        if not phone.endswith("@s.whatsapp.net"):
            # Remove any + prefix and non-numeric chars except @
            clean = "".join(c for c in phone if c.isdigit())
            return f"{clean}@s.whatsapp.net"
        return phone

    async def _request_with_retry(
        self,
        method: str,
        endpoint: str,
        json_data: Optional[dict] = None,
        max_retries: int = MAX_RETRIES
    ) -> Optional[httpx.Response]:
        """
        Make HTTP request with retry logic and exponential backoff

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint
            json_data: Optional JSON payload
            max_retries: Maximum retry attempts

        Returns:
            Response object or None on failure
        """
        if not await self._ensure_connected():
            return None

        for attempt in range(max_retries):
            try:
                if method.upper() == "GET":
                    response = await self.client.get(endpoint)
                elif method.upper() == "POST":
                    response = await self.client.post(endpoint, json=json_data)
                else:
                    logger.error(f"Unsupported HTTP method: {method}")
                    return None

                # Check for server errors (5xx) - retry
                if 500 <= response.status_code < 600:
                    logger.warning(f"Server error {response.status_code} (attempt {attempt + 1}/{max_retries})")
                    if attempt < max_retries - 1:
                        backoff = calculate_backoff(attempt)
                        await asyncio.sleep(backoff)
                        continue
                    return response

                return response

            except httpx.ConnectError as e:
                logger.warning(f"Connection error (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    backoff = calculate_backoff(attempt)
                    logger.info(f"Retrying in {backoff:.1f}s...")
                    await asyncio.sleep(backoff)
                else:
                    logger.error("WhatsApp bridge unreachable after retries")
                    return None

            except httpx.TimeoutException as e:
                logger.warning(f"Timeout (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    backoff = calculate_backoff(attempt)
                    await asyncio.sleep(backoff)
                else:
                    logger.error("Request timed out after retries")
                    return None

            except httpx.RequestError as e:
                logger.error(f"Request error: {type(e).__name__}: {e}")
                return None

            except Exception as e:
                logger.error(f"Unexpected error in request: {type(e).__name__}: {e}")
                return None

        return None

    async def is_connected(self) -> bool:
        """
        Check if WhatsApp bridge is healthy and connected

        Returns:
            True if bridge is running and WhatsApp is connected
        """
        try:
            response = await self._request_with_retry("GET", "/health", max_retries=1)
            if response and response.status_code == 200:
                data = response.json()
                return data.get("whatsapp_connected", False)
            return False
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    async def send_message(self, to: str, message: str) -> bool:
        """
        Send text message via WhatsApp bridge with retry

        Args:
            to: Recipient phone number or JID
            message: Text message to send

        Returns:
            True if message sent successfully
        """
        if not message or not message.strip():
            logger.warning("Attempted to send empty message")
            return False

        try:
            jid = self._normalize_phone(to)
            response = await self._request_with_retry(
                "POST",
                "/send",
                json_data={"to": jid, "message": message},
            )

            if response is None:
                logger.error("Failed to send message: no response from bridge")
                return False

            if response.status_code == 200:
                logger.info(f"Message sent to {jid}: {message[:50]}...")
                return True
            else:
                # Don't expose internal error details in logs that might leak
                logger.error(f"Failed to send message: HTTP {response.status_code}")
                return False

        except Exception as e:
            logger.error(f"Error sending message: {type(e).__name__}")
            return False

    async def send_image(self, to: str, image_path: str, caption: str = "") -> bool:
        """
        Send image with optional caption via WhatsApp bridge

        Args:
            to: Recipient phone number or JID
            image_path: Path to image file
            caption: Optional caption text

        Returns:
            True if image sent successfully
        """
        try:
            path = Path(image_path)
            if not path.exists():
                logger.error(f"Image file not found: {image_path}")
                return False

            # Check file size (limit to 16MB for WhatsApp)
            file_size = path.stat().st_size
            if file_size > 16 * 1024 * 1024:
                logger.error(f"Image too large: {file_size} bytes (max 16MB)")
                return False

            # Read and encode image to base64
            with open(path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            jid = self._normalize_phone(to)
            response = await self._request_with_retry(
                "POST",
                "/send-image",
                json_data={
                    "to": jid,
                    "image": image_data,
                    "caption": caption,
                    "filename": path.name,
                },
            )

            if response is None:
                logger.error("Failed to send image: no response from bridge")
                return False

            if response.status_code == 200:
                logger.info(f"Image sent to {jid}: {path.name}")
                return True
            else:
                logger.error(f"Failed to send image: HTTP {response.status_code}")
                return False

        except OSError as e:
            logger.error(f"File read error: {e}")
            return False
        except Exception as e:
            logger.error(f"Error sending image: {type(e).__name__}")
            return False

    async def send_qris(self, to: str, caption: str = "") -> bool:
        """
        Send QRIS image from configured path

        Args:
            to: Recipient phone number or JID
            caption: Optional caption text

        Returns:
            True if QRIS sent successfully
        """
        qris_path = config.QRIS_PATH
        if not qris_path.exists():
            logger.error(f"QRIS image not found at {qris_path}")
            return False

        return await self.send_image(to, str(qris_path), caption)

    async def send_order_confirmation(
        self, to: str, order_message: str, qris_caption: str
    ) -> bool:
        """
        Send order confirmation message followed by QRIS image

        Args:
            to: Recipient phone number or JID
            order_message: Order confirmation text
            qris_caption: Caption for QRIS image

        Returns:
            True if both messages sent successfully
        """
        # Send order confirmation text
        msg_sent = await self.send_message(to, order_message)
        if not msg_sent:
            return False

        # Small delay between messages
        await asyncio.sleep(0.5)

        # Send QRIS image
        qris_sent = await self.send_qris(to, qris_caption)
        return qris_sent

    async def notify_owner(self, message: str) -> bool:
        """
        Send notification message to shop owner

        Args:
            message: Notification text

        Returns:
            True if message sent successfully
        """
        owner_phone = config.OWNER_PHONE
        return await self.send_message(owner_phone, message)


# Singleton instance
wa_client = WhatsAppClient()
