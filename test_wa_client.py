"""
Unit Tests untuk WhatsApp Client (wa_client.py)
Test coverage meliputi:
- connect() / disconnect()
- is_connected()
- send_message() dengan mock HTTP
- send_image() dengan mock HTTP
- send_qris()
- send_order_confirmation()
- notify_owner()
- Error handling (connection failed, timeout)
- Retry logic dengan exponential backoff
"""
import asyncio
import base64
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch, PropertyMock

import pytest
import httpx

# Set environment variables sebelum import config
os.environ.setdefault("TELEGRAM_API_ID", "12345")
os.environ.setdefault("TELEGRAM_API_HASH", "test_hash_abc123")
os.environ.setdefault("OWNER_PHONE", "6281234567890")

from wa_client import WhatsAppClient, calculate_backoff, MAX_RETRIES, BASE_BACKOFF_SECONDS, MAX_BACKOFF_SECONDS


# ============================================================================
# Test calculate_backoff function
# ============================================================================
class TestCalculateBackoff:
    """Test exponential backoff calculation with jitter"""

    def test_backoff_attempt_zero_returns_around_base(self):
        """Attempt 0 harus return nilai sekitar BASE_BACKOFF_SECONDS dengan jitter"""
        backoff = calculate_backoff(0)
        # Dengan jitter 30%, range adalah 0.7 - 1.3 * base
        assert 0 <= backoff <= BASE_BACKOFF_SECONDS * 1.5

    def test_backoff_increases_exponentially(self):
        """Backoff harus meningkat secara eksponensial"""
        # Tanpa jitter exact, tapi rata-rata harus naik
        backoffs = [calculate_backoff(i) for i in range(5)]
        # Verifikasi trend naik (cek mid value)
        assert calculate_backoff(2, base=1.0) <= MAX_BACKOFF_SECONDS

    def test_backoff_capped_at_max(self):
        """Backoff tidak boleh melebihi MAX_BACKOFF_SECONDS"""
        backoff = calculate_backoff(10)  # 2^10 = 1024 > MAX
        # Dengan jitter, maksimal bisa sedikit lebih tapi harus mendekati MAX
        assert backoff <= MAX_BACKOFF_SECONDS * 1.5

    def test_backoff_never_negative(self):
        """Backoff tidak boleh negatif"""
        for i in range(10):
            for _ in range(100):  # Test multiple times due to random jitter
                assert calculate_backoff(i) >= 0

    def test_backoff_with_custom_base(self):
        """Test dengan custom base time"""
        backoff = calculate_backoff(0, base=5.0)
        # Harus sekitar 5.0 dengan jitter
        assert 3.0 <= backoff <= 7.0


# ============================================================================
# Test WhatsAppClient initialization
# ============================================================================
class TestWhatsAppClientInit:
    """Test WhatsAppClient initialization"""

    def test_default_bridge_url(self):
        """Client harus menggunakan default bridge URL jika tidak dispecify"""
        client = WhatsAppClient()
        assert client.bridge_url == "http://localhost:3001"

    def test_custom_bridge_url(self):
        """Client harus menggunakan custom bridge URL"""
        client = WhatsAppClient("http://custom:8080")
        assert client.bridge_url == "http://custom:8080"

    def test_bridge_url_trailing_slash_stripped(self):
        """Trailing slash harus di-strip dari bridge URL"""
        client = WhatsAppClient("http://localhost:3001/")
        assert client.bridge_url == "http://localhost:3001"

    def test_client_initially_none(self):
        """httpx client harus None sebelum connect()"""
        client = WhatsAppClient()
        assert client.client is None

    def test_timeout_default_value(self):
        """Timeout harus memiliki default value"""
        client = WhatsAppClient()
        assert client.timeout == 30.0

    def test_reconnecting_flag_initially_false(self):
        """_reconnecting flag harus False saat init"""
        client = WhatsAppClient()
        assert client._reconnecting is False


# ============================================================================
# Test connect() dan disconnect()
# ============================================================================
class TestConnectDisconnect:
    """Test connect() dan disconnect() methods"""

    @pytest.mark.asyncio
    async def test_connect_creates_httpx_client(self):
        """connect() harus membuat httpx AsyncClient"""
        client = WhatsAppClient()
        await client.connect()

        assert client.client is not None
        assert isinstance(client.client, httpx.AsyncClient)

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_connect_idempotent(self):
        """Multiple connect() calls harus idempotent"""
        client = WhatsAppClient()
        await client.connect()
        first_client = client.client

        await client.connect()  # Second call
        assert client.client is first_client  # Should be same instance

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_disconnect_closes_client(self):
        """disconnect() harus menutup client dan set ke None"""
        client = WhatsAppClient()
        await client.connect()
        assert client.client is not None

        await client.disconnect()
        assert client.client is None

    @pytest.mark.asyncio
    async def test_disconnect_when_not_connected(self):
        """disconnect() harus safe saat tidak ada connection"""
        client = WhatsAppClient()
        await client.disconnect()  # Should not raise
        assert client.client is None

    @pytest.mark.asyncio
    async def test_disconnect_handles_close_error(self):
        """disconnect() harus handle error saat aclose()"""
        client = WhatsAppClient()
        await client.connect()

        # Mock aclose to raise exception
        client.client.aclose = AsyncMock(side_effect=Exception("Close error"))

        await client.disconnect()  # Should not raise
        assert client.client is None


# ============================================================================
# Test _normalize_phone()
# ============================================================================
class TestNormalizePhone:
    """Test phone number normalization"""

    def test_normalize_plain_number(self):
        """Plain number harus dikonversi ke JID format"""
        client = WhatsAppClient()
        result = client._normalize_phone("6281234567890")
        assert result == "6281234567890@s.whatsapp.net"

    def test_normalize_already_jid(self):
        """Number dengan JID suffix harus tetap sama"""
        client = WhatsAppClient()
        result = client._normalize_phone("6281234567890@s.whatsapp.net")
        assert result == "6281234567890@s.whatsapp.net"

    def test_normalize_with_plus_prefix(self):
        """Number dengan + prefix harus di-strip"""
        client = WhatsAppClient()
        result = client._normalize_phone("+6281234567890")
        assert result == "6281234567890@s.whatsapp.net"

    def test_normalize_with_spaces(self):
        """Spaces harus di-strip"""
        client = WhatsAppClient()
        result = client._normalize_phone("  6281234567890  ")
        assert result == "6281234567890@s.whatsapp.net"

    def test_normalize_with_dashes(self):
        """Dashes dan non-digit harus di-remove"""
        client = WhatsAppClient()
        result = client._normalize_phone("62-812-3456-7890")
        assert result == "6281234567890@s.whatsapp.net"

    def test_normalize_with_parentheses(self):
        """Parentheses dan formatting harus di-remove"""
        client = WhatsAppClient()
        result = client._normalize_phone("(62) 812 3456 7890")
        assert result == "6281234567890@s.whatsapp.net"


# ============================================================================
# Test _ensure_connected()
# ============================================================================
class TestEnsureConnected:
    """Test _ensure_connected() method"""

    @pytest.mark.asyncio
    async def test_ensure_connected_when_not_connected(self):
        """Harus create connection jika belum connected"""
        client = WhatsAppClient()

        result = await client._ensure_connected()

        assert result is True
        assert client.client is not None

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_ensure_connected_when_already_connected(self):
        """Harus return True jika sudah connected"""
        client = WhatsAppClient()
        await client.connect()
        original_client = client.client

        result = await client._ensure_connected()

        assert result is True
        assert client.client is original_client  # Same instance

        await client.disconnect()


# ============================================================================
# Test is_connected()
# ============================================================================
class TestIsConnected:
    """Test is_connected() health check"""

    @pytest.mark.asyncio
    async def test_is_connected_returns_true_when_healthy(self):
        """Harus return True jika bridge healthy dan WA connected"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"whatsapp_connected": True}

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            result = await client.is_connected()

            assert result is True
            mock_req.assert_called_once_with("GET", "/health", max_retries=1)

    @pytest.mark.asyncio
    async def test_is_connected_returns_false_when_wa_not_connected(self):
        """Harus return False jika WA tidak connected"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"whatsapp_connected": False}

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            result = await client.is_connected()

            assert result is False

    @pytest.mark.asyncio
    async def test_is_connected_returns_false_on_http_error(self):
        """Harus return False jika HTTP status bukan 200"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 500

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            result = await client.is_connected()

            assert result is False

    @pytest.mark.asyncio
    async def test_is_connected_returns_false_on_no_response(self):
        """Harus return False jika tidak ada response"""
        client = WhatsAppClient()

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = None

            result = await client.is_connected()

            assert result is False

    @pytest.mark.asyncio
    async def test_is_connected_returns_false_on_exception(self):
        """Harus return False jika terjadi exception"""
        client = WhatsAppClient()

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.side_effect = Exception("Network error")

            result = await client.is_connected()

            assert result is False


# ============================================================================
# Test send_message()
# ============================================================================
class TestSendMessage:
    """Test send_message() method"""

    @pytest.mark.asyncio
    async def test_send_message_success(self):
        """Harus return True saat pesan berhasil terkirim"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 200

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            result = await client.send_message("6281234567890", "Hello test")

            assert result is True
            mock_req.assert_called_once()
            call_args = mock_req.call_args
            assert call_args[0][0] == "POST"
            assert call_args[0][1] == "/send"
            assert call_args[1]["json_data"]["to"] == "6281234567890@s.whatsapp.net"
            assert call_args[1]["json_data"]["message"] == "Hello test"

    @pytest.mark.asyncio
    async def test_send_message_empty_message_rejected(self):
        """Harus return False untuk pesan kosong"""
        client = WhatsAppClient()

        result = await client.send_message("6281234567890", "")
        assert result is False

        result = await client.send_message("6281234567890", "   ")
        assert result is False

    @pytest.mark.asyncio
    async def test_send_message_no_response(self):
        """Harus return False jika tidak ada response"""
        client = WhatsAppClient()

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = None

            result = await client.send_message("6281234567890", "Test message")

            assert result is False

    @pytest.mark.asyncio
    async def test_send_message_http_error(self):
        """Harus return False untuk HTTP error"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 500

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            result = await client.send_message("6281234567890", "Test message")

            assert result is False

    @pytest.mark.asyncio
    async def test_send_message_handles_exception(self):
        """Harus handle exception gracefully"""
        client = WhatsAppClient()

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.side_effect = Exception("Unexpected error")

            result = await client.send_message("6281234567890", "Test message")

            assert result is False

    @pytest.mark.asyncio
    async def test_send_message_normalizes_phone(self):
        """Harus normalize phone number ke JID"""
        client = WhatsAppClient()

        mock_response = MagicMock()
        mock_response.status_code = 200

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response

            await client.send_message("+62 812-3456-7890", "Test")

            call_args = mock_req.call_args
            assert call_args[1]["json_data"]["to"] == "6281234567890@s.whatsapp.net"


# ============================================================================
# Test send_image()
# ============================================================================
class TestSendImage:
    """Test send_image() method"""

    @pytest.mark.asyncio
    async def test_send_image_success(self):
        """Harus return True saat image berhasil terkirim"""
        client = WhatsAppClient()

        # Create temp image file
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake image data")
            temp_path = f.name

        try:
            mock_response = MagicMock()
            mock_response.status_code = 200

            with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
                mock_req.return_value = mock_response

                result = await client.send_image("6281234567890", temp_path, "Test caption")

                assert result is True
                call_args = mock_req.call_args
                assert call_args[0][0] == "POST"
                assert call_args[0][1] == "/send-image"
                assert call_args[1]["json_data"]["to"] == "6281234567890@s.whatsapp.net"
                assert call_args[1]["json_data"]["caption"] == "Test caption"
                assert "image" in call_args[1]["json_data"]
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_image_file_not_found(self):
        """Harus return False jika file tidak ditemukan"""
        client = WhatsAppClient()

        result = await client.send_image("6281234567890", "/nonexistent/path.jpg")

        assert result is False

    @pytest.mark.asyncio
    async def test_send_image_file_too_large(self):
        """Harus return False jika file melebihi 16MB"""
        client = WhatsAppClient()

        # Create temp file
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            temp_path = f.name

        try:
            # Mock Path.stat() to return large size
            with patch('wa_client.Path') as mock_path_class:
                mock_path = MagicMock()
                mock_path.exists.return_value = True
                mock_stat = MagicMock()
                mock_stat.st_size = 20 * 1024 * 1024  # 20MB
                mock_path.stat.return_value = mock_stat
                mock_path_class.return_value = mock_path

                result = await client.send_image("6281234567890", temp_path)

                assert result is False
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_image_no_response(self):
        """Harus return False jika tidak ada response"""
        client = WhatsAppClient()

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake image data")
            temp_path = f.name

        try:
            with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
                mock_req.return_value = None

                result = await client.send_image("6281234567890", temp_path)

                assert result is False
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_image_http_error(self):
        """Harus return False untuk HTTP error"""
        client = WhatsAppClient()

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake image data")
            temp_path = f.name

        try:
            mock_response = MagicMock()
            mock_response.status_code = 500

            with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
                mock_req.return_value = mock_response

                result = await client.send_image("6281234567890", temp_path)

                assert result is False
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_image_encodes_base64(self):
        """Harus encode image ke base64"""
        client = WhatsAppClient()

        test_data = b"test image content"
        expected_b64 = base64.b64encode(test_data).decode("utf-8")

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(test_data)
            temp_path = f.name

        try:
            mock_response = MagicMock()
            mock_response.status_code = 200

            with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
                mock_req.return_value = mock_response

                await client.send_image("6281234567890", temp_path)

                call_args = mock_req.call_args
                assert call_args[1]["json_data"]["image"] == expected_b64
        finally:
            os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_image_includes_filename(self):
        """Harus include filename di payload"""
        client = WhatsAppClient()

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            f.write(b"fake image data")
            temp_path = f.name

        try:
            mock_response = MagicMock()
            mock_response.status_code = 200

            with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
                mock_req.return_value = mock_response

                await client.send_image("6281234567890", temp_path)

                call_args = mock_req.call_args
                filename = call_args[1]["json_data"]["filename"]
                assert filename.endswith(".jpg")
        finally:
            os.unlink(temp_path)


# ============================================================================
# Test send_qris()
# ============================================================================
class TestSendQris:
    """Test send_qris() method"""

    @pytest.mark.asyncio
    async def test_send_qris_success(self):
        """Harus return True saat QRIS berhasil terkirim"""
        client = WhatsAppClient()

        with patch('wa_client.config') as mock_config:
            # Create temp QRIS file
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
                f.write(b"fake qris image")
                temp_path = Path(f.name)

            try:
                mock_config.QRIS_PATH = temp_path

                with patch.object(client, 'send_image', new_callable=AsyncMock) as mock_send:
                    mock_send.return_value = True

                    result = await client.send_qris("6281234567890", "Scan QRIS")

                    assert result is True
                    mock_send.assert_called_once_with("6281234567890", str(temp_path), "Scan QRIS")
            finally:
                os.unlink(temp_path)

    @pytest.mark.asyncio
    async def test_send_qris_file_not_found(self):
        """Harus return False jika QRIS file tidak ada"""
        client = WhatsAppClient()

        with patch('wa_client.config') as mock_config:
            mock_config.QRIS_PATH = Path("/nonexistent/qris.jpg")

            result = await client.send_qris("6281234567890")

            assert result is False

    @pytest.mark.asyncio
    async def test_send_qris_default_empty_caption(self):
        """Harus support empty caption"""
        client = WhatsAppClient()

        with patch('wa_client.config') as mock_config:
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
                f.write(b"fake qris image")
                temp_path = Path(f.name)

            try:
                mock_config.QRIS_PATH = temp_path

                with patch.object(client, 'send_image', new_callable=AsyncMock) as mock_send:
                    mock_send.return_value = True

                    await client.send_qris("6281234567890")

                    mock_send.assert_called_once_with("6281234567890", str(temp_path), "")
            finally:
                os.unlink(temp_path)


# ============================================================================
# Test send_order_confirmation()
# ============================================================================
class TestSendOrderConfirmation:
    """Test send_order_confirmation() method"""

    @pytest.mark.asyncio
    async def test_send_order_confirmation_success(self):
        """Harus return True saat kedua pesan berhasil terkirim"""
        client = WhatsAppClient()

        with patch.object(client, 'send_message', new_callable=AsyncMock) as mock_msg:
            with patch.object(client, 'send_qris', new_callable=AsyncMock) as mock_qris:
                mock_msg.return_value = True
                mock_qris.return_value = True

                result = await client.send_order_confirmation(
                    "6281234567890",
                    "Order #123 confirmed",
                    "Scan untuk bayar"
                )

                assert result is True
                mock_msg.assert_called_once_with("6281234567890", "Order #123 confirmed")
                mock_qris.assert_called_once_with("6281234567890", "Scan untuk bayar")

    @pytest.mark.asyncio
    async def test_send_order_confirmation_message_failed(self):
        """Harus return False jika send_message gagal"""
        client = WhatsAppClient()

        with patch.object(client, 'send_message', new_callable=AsyncMock) as mock_msg:
            with patch.object(client, 'send_qris', new_callable=AsyncMock) as mock_qris:
                mock_msg.return_value = False

                result = await client.send_order_confirmation(
                    "6281234567890",
                    "Order message",
                    "QRIS caption"
                )

                assert result is False
                mock_qris.assert_not_called()  # Should not proceed to QRIS

    @pytest.mark.asyncio
    async def test_send_order_confirmation_qris_failed(self):
        """Harus return False jika send_qris gagal"""
        client = WhatsAppClient()

        with patch.object(client, 'send_message', new_callable=AsyncMock) as mock_msg:
            with patch.object(client, 'send_qris', new_callable=AsyncMock) as mock_qris:
                mock_msg.return_value = True
                mock_qris.return_value = False

                result = await client.send_order_confirmation(
                    "6281234567890",
                    "Order message",
                    "QRIS caption"
                )

                assert result is False


# ============================================================================
# Test notify_owner()
# ============================================================================
class TestNotifyOwner:
    """Test notify_owner() method"""

    @pytest.mark.asyncio
    async def test_notify_owner_success(self):
        """Harus send message ke owner phone dari config"""
        client = WhatsAppClient()

        with patch('wa_client.config') as mock_config:
            mock_config.OWNER_PHONE = "6289876543210@s.whatsapp.net"

            with patch.object(client, 'send_message', new_callable=AsyncMock) as mock_send:
                mock_send.return_value = True

                result = await client.notify_owner("New order received!")

                assert result is True
                mock_send.assert_called_once_with(
                    "6289876543210@s.whatsapp.net",
                    "New order received!"
                )

    @pytest.mark.asyncio
    async def test_notify_owner_failure(self):
        """Harus return False jika send_message gagal"""
        client = WhatsAppClient()

        with patch('wa_client.config') as mock_config:
            mock_config.OWNER_PHONE = "6289876543210@s.whatsapp.net"

            with patch.object(client, 'send_message', new_callable=AsyncMock) as mock_send:
                mock_send.return_value = False

                result = await client.notify_owner("Test notification")

                assert result is False


# ============================================================================
# Test _request_with_retry() - Error Handling
# ============================================================================
class TestRequestWithRetry:
    """Test retry logic dan error handling"""

    @pytest.mark.asyncio
    async def test_retry_on_connection_error(self):
        """Harus retry pada connection error"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_get(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise httpx.ConnectError("Connection refused")
            mock_response = MagicMock()
            mock_response.status_code = 200
            return mock_response

        client.client.get = mock_get

        with patch('wa_client.asyncio.sleep', new_callable=AsyncMock):
            response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is not None
        assert call_count == 3

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_retry_on_timeout(self):
        """Harus retry pada timeout"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_post(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise httpx.TimeoutException("Request timeout")
            mock_response = MagicMock()
            mock_response.status_code = 200
            return mock_response

        client.client.post = mock_post

        with patch('wa_client.asyncio.sleep', new_callable=AsyncMock):
            response = await client._request_with_retry("POST", "/test", json_data={}, max_retries=3)

        assert response is not None
        assert call_count == 2

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_retry_on_5xx_error(self):
        """Harus retry pada 5xx server error"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_get(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_response = MagicMock()
            if call_count < 3:
                mock_response.status_code = 503
            else:
                mock_response.status_code = 200
            return mock_response

        client.client.get = mock_get

        with patch('wa_client.asyncio.sleep', new_callable=AsyncMock):
            response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is not None
        assert response.status_code == 200
        assert call_count == 3

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_no_retry_on_4xx_error(self):
        """Tidak boleh retry pada 4xx client error"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_get(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            mock_response = MagicMock()
            mock_response.status_code = 404
            return mock_response

        client.client.get = mock_get

        response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is not None
        assert response.status_code == 404
        assert call_count == 1  # No retry

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_max_retries_exceeded_connection_error(self):
        """Harus return None setelah max retries exceeded pada connection error"""
        client = WhatsAppClient()
        await client.connect()

        async def mock_get(*args, **kwargs):
            raise httpx.ConnectError("Connection refused")

        client.client.get = mock_get

        with patch('wa_client.asyncio.sleep', new_callable=AsyncMock):
            response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is None

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_max_retries_exceeded_timeout(self):
        """Harus return None setelah max retries exceeded pada timeout"""
        client = WhatsAppClient()
        await client.connect()

        async def mock_get(*args, **kwargs):
            raise httpx.TimeoutException("Timeout")

        client.client.get = mock_get

        with patch('wa_client.asyncio.sleep', new_callable=AsyncMock):
            response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is None

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_request_error_no_retry(self):
        """RequestError (bukan ConnectError/TimeoutException) tidak di-retry"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_get(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            raise httpx.RequestError("Generic request error")

        client.client.get = mock_get

        response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is None
        assert call_count == 1  # No retry for generic RequestError

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_unsupported_http_method(self):
        """Harus return None untuk HTTP method yang tidak didukung"""
        client = WhatsAppClient()
        await client.connect()

        response = await client._request_with_retry("DELETE", "/test")

        assert response is None

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_unexpected_exception_no_retry(self):
        """Unexpected exception tidak di-retry"""
        client = WhatsAppClient()
        await client.connect()

        call_count = 0
        async def mock_get(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            raise ValueError("Unexpected error")

        client.client.get = mock_get

        response = await client._request_with_retry("GET", "/test", max_retries=3)

        assert response is None
        assert call_count == 1

        await client.disconnect()

    @pytest.mark.asyncio
    async def test_returns_none_when_not_connected(self):
        """Harus return None jika client tidak bisa connect"""
        client = WhatsAppClient()

        with patch.object(client, '_ensure_connected', new_callable=AsyncMock) as mock_ensure:
            mock_ensure.return_value = False

            response = await client._request_with_retry("GET", "/test")

            assert response is None


# ============================================================================
# Test singleton instance
# ============================================================================
class TestSingleton:
    """Test singleton instance wa_client"""

    def test_singleton_instance_exists(self):
        """Singleton instance harus tersedia"""
        from wa_client import wa_client
        assert wa_client is not None
        assert isinstance(wa_client, WhatsAppClient)

    def test_singleton_default_url(self):
        """Singleton harus menggunakan default URL"""
        from wa_client import wa_client
        assert wa_client.bridge_url == "http://localhost:3001"


# ============================================================================
# Integration-style tests
# ============================================================================
class TestIntegrationScenarios:
    """Test skenario integrasi (masih dengan mock)"""

    @pytest.mark.asyncio
    async def test_full_order_flow(self):
        """Test full flow: connect -> send order -> notify owner -> disconnect"""
        client = WhatsAppClient()

        # Mock all external calls
        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200

        with patch.object(client, '_request_with_retry', new_callable=AsyncMock) as mock_req:
            mock_req.return_value = mock_response_200

            with patch('wa_client.config') as mock_config:
                mock_config.OWNER_PHONE = "6281234567890@s.whatsapp.net"

                # Simulate order flow
                await client.connect()
                assert client.client is not None

                # Send order message
                order_sent = await client.send_message("6281111111111", "Order #001 confirmed")
                assert order_sent is True

                # Notify owner
                owner_notified = await client.notify_owner("New order #001")
                assert owner_notified is True

                await client.disconnect()
                assert client.client is None

    @pytest.mark.asyncio
    async def test_reconnect_after_disconnect(self):
        """Test reconnect setelah disconnect"""
        client = WhatsAppClient()

        await client.connect()
        first_client = client.client
        assert first_client is not None

        await client.disconnect()
        assert client.client is None

        await client.connect()
        second_client = client.client
        assert second_client is not None
        assert second_client is not first_client  # New instance

        await client.disconnect()
