#!/usr/bin/env python3
"""
Simple test for webhook integration
Tests that wa_client.js payload can be parsed and processed
"""
import json
import time
import threading
import http.client
from webhook_server import WebhookServer, message_queue, WebhookMessage


def test_parsing():
    """Test webhook message parsing"""
    print("=== Test: Webhook Message Parsing ===")

    # Payload from wa_client.js line 284-296
    payload = {
        "id": "test_123",
        "sender": "628123456789@s.whatsapp.net",
        "message": "hello",
        "message_type": "text",
        "is_group": False,
        "from": "628123456789@s.whatsapp.net",
        "timestamp": 1234567890
    }

    msg = WebhookMessage.from_dict(payload)

    # Verify
    assert msg.id == "test_123"
    assert msg.sender == "628123456789@s.whatsapp.net"
    assert msg.message == "hello"
    assert msg.message_type == "text"
    assert msg.is_group == False
    assert msg.from_jid == "628123456789@s.whatsapp.net"
    assert msg.timestamp == 1234567890

    print("  ✅ Parsing OK")
    return True


def test_server():
    """Test webhook server POST"""
    print("\n=== Test: Webhook Server POST ===")

    server = WebhookServer(host="127.0.0.1", port=28766)
    server.start()
    time.sleep(0.3)

    message_queue.clear()

    try:
        payload = {
            "id": "post_test_001",
            "sender": "628111222333@s.whatsapp.net",
            "message": "test webhook",
            "message_type": "text",
            "is_group": False,
            "from": "628111222333@s.whatsapp.net",
            "timestamp": int(time.time())
        }

        conn = http.client.HTTPConnection("127.0.0.1", 28766, timeout=3)
        headers = {"Content-Type": "application/json"}
        conn.request("POST", "/webhook/message", json.dumps(payload), headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode())
        conn.close()

        assert response.status == 200, f"Got {response.status}"
        assert data.get("success") == True

        # Check queue
        time.sleep(0.1)
        msg = message_queue.pop()
        assert msg is not None, "No message in queue"
        assert msg.sender == "628111222333@s.whatsapp.net"
        assert msg.message == "test webhook"

        print("  ✅ POST OK")
        print(f"  - Received: {msg.sender} -> {msg.message}")
        return True

    finally:
        server._running = False
        # Trigger one more request to unblock handle_request
        try:
            c = http.client.HTTPConnection("127.0.0.1", 28766, timeout=1)
            c.request("GET", "/health")
            c.getresponse()
            c.close()
        except:
            pass


def main():
    print("=" * 50)
    print("WEBHOOK INTEGRATION QUICK TEST")
    print("=" * 50)

    passed = 0
    failed = 0

    for test in [test_parsing, test_server]:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"  ❌ FAILED: {e}")
            failed += 1

    print("\n" + "=" * 50)
    print(f"RESULT: {passed} passed, {failed} failed")
    print("=" * 50)

    return failed == 0


if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
