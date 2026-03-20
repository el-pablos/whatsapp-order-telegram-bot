"""
WhatsApp Client - Bridge to Node.js WhatsApp REST API
Uses httpx async client to communicate with whatsapp-bridge service
"""
import asyncio
import base64
import logging
from pathlib import Path
from typing import Optional

import httpx

import config

logger = logging.getLogger(__name__)


class WhatsAppClient:
    """WhatsApp client that communicates with Node.js bridge via REST API"""

    def __init__(self, bridge_url: str = "http://localhost:3001"):
        self.bridge_url = bridge_url.rstrip("/")
        self.client: Optional[httpx.AsyncClient] = None
        self.timeout = 30.0

    async def connect(self) -> None:
        """Initialize httpx AsyncClient"""
        if self.client is None:
            self.client = httpx.AsyncClient(
                base_url=self.bridge_url,
                timeout=self.timeout,
                headers={"Content-Type": "application/json"},
            )
            logger.info(f"WhatsApp client connected to bridge at {self.bridge_url}")

    async def disconnect(self) -> None:
        """Close httpx AsyncClient"""
        if self.client:
            await self.client.aclose()
            self.client = None
            logger.info("WhatsApp client disconnected")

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

    async def is_connected(self) -> bool:
        """
        Check if WhatsApp bridge is healthy and connected

        Returns:
            True if bridge is running and WhatsApp is connected
        """
        if not self.client:
            return False

        try:
            response = await self.client.get("/health")
            if response.status_code == 200:
                data = response.json()
                return data.get("whatsapp_connected", False)
            return False
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False

    async def send_message(self, to: str, message: str) -> bool:
        """
        Send text message via WhatsApp bridge

        Args:
            to: Recipient phone number or JID
            message: Text message to send

        Returns:
            True if message sent successfully
        """
        if not self.client:
            logger.error("Client not connected. Call connect() first.")
            return False

        try:
            jid = self._normalize_phone(to)
            response = await self.client.post(
                "/send",
                json={"to": jid, "message": message},
            )

            if response.status_code == 200:
                logger.info(f"Message sent to {jid}: {message[:50]}...")
                return True
            else:
                logger.error(f"Failed to send message: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            logger.error(f"Error sending message: {e}")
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
        if not self.client:
            logger.error("Client not connected. Call connect() first.")
            return False

        try:
            path = Path(image_path)
            if not path.exists():
                logger.error(f"Image file not found: {image_path}")
                return False

            # Read and encode image to base64
            with open(path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode("utf-8")

            jid = self._normalize_phone(to)
            response = await self.client.post(
                "/send-image",
                json={
                    "to": jid,
                    "image": image_data,
                    "caption": caption,
                    "filename": path.name,
                },
            )

            if response.status_code == 200:
                logger.info(f"Image sent to {jid}: {path.name}")
                return True
            else:
                logger.error(f"Failed to send image: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            logger.error(f"Error sending image: {e}")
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
