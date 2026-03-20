#!/usr/bin/env python3
"""
Test script for webhook integration
Tests the webhook flow: Node.js wa_client -> webhook_server -> message_handler
"""
import json
import time
import threading
import http.client
from webhook_server import WebhookServer, message_queue, WebhookMessage


def test_webhook_message_parsing():
    """Test that webhook payload from wa_client.js is parsed correctly"""
    print("\n=== Test 1: Webhook Message Parsing ===")

    # Payload from wa_client.js line 284-296
    payload = {
        "id": "test_message_id_12345",
        "sender": "628123456789@s.whatsapp.net",
        "message": "hello world",
        "message_type": "text",
        "is_group": False,
        "from": "628123456789@s.whatsapp.net",
        "timestamp": 1234567890
    }

    msg = WebhookMessage.from_dict(payload)

    # Verify all fields
    assert msg.id == "test_message_id_12345", f"ID mismatch: {msg.id}"
    assert msg.sender == "628123456789@s.whatsapp.net", f"Sender mismatch: {msg.sender}"
    assert msg.message == "hello world", f"Message mismatch: {msg.message}"
    assert msg.message_type == "text", f"Type mismatch: {msg.message_type}"
    assert msg.is_group == False, f"Is group mismatch: {msg.is_group}"
    assert msg.from_jid == "628123456789@s.whatsapp.net", f"From JID mismatch: {msg.from_jid}"
    assert msg.timestamp == 1234567890, f"Timestamp mismatch: {msg.timestamp}"

    print("  ✅ All fields parsed correctly")
    print(f"  - ID: {msg.id}")
    print(f"  - Sender: {msg.sender}")
    print(f"  - Message: {msg.message}")
    print(f"  - Type: {msg.message_type}")
    print(f"  - Is Group: {msg.is_group}")
    print(f"  - Timestamp: {msg.timestamp}")

    return True


def test_webhook_server_health():
    """Test webhook server health endpoint"""
    print("\n=== Test 2: Webhook Server Health Check ===")

    server = WebhookServer(host="127.0.0.1", port=18766)
    server.start()
    time.sleep(0.5)  # Wait for server to start

    try:
        conn = http.client.HTTPConnection("127.0.0.1", 18766, timeout=5)
        conn.request("GET", "/health")
        response = conn.getresponse()
        data = json.loads(response.read().decode())

        assert response.status == 200, f"Status not 200: {response.status}"
        assert data.get("success") == True, f"Success not True: {data}"

        print(f"  ✅ Health check passed")
        print(f"  - Status: {response.status}")
        print(f"  - Response: {data}")

        conn.close()
        return True
    finally:
        server.stop()


def test_webhook_post_message():
    """Test POST /webhook/message endpoint"""
    print("\n=== Test 3: Webhook POST Message ===")

    server = WebhookServer(host="127.0.0.1", port=18767)
    server.start()
    time.sleep(0.5)

    # Clear queue before test
    message_queue.clear()

    try:
        # Prepare payload (matching wa_client.js format)
        payload = {
            "id": "webhook_test_001",
            "sender": "628111222333@s.whatsapp.net",
            "message": "test message from webhook",
            "message_type": "text",
            "is_group": False,
            "from": "628111222333@s.whatsapp.net",
            "timestamp": int(time.time())
        }

        conn = http.client.HTTPConnection("127.0.0.1", 18767, timeout=5)
        headers = {
            "Content-Type": "application/json",
            "X-Webhook-Source": "wa-client-nodejs"
        }
        conn.request("POST", "/webhook/message", json.dumps(payload), headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode())

        assert response.status == 200, f"Status not 200: {response.status}"
        assert data.get("success") == True, f"Success not True: {data}"
        assert data.get("data", {}).get("id") == "webhook_test_001", f"ID mismatch"

        print(f"  ✅ POST webhook passed")
        print(f"  - Status: {response.status}")
        print(f"  - Response: {data}")

        # Verify message was queued
        time.sleep(0.2)
        queued_msg = message_queue.pop()
        assert queued_msg is not None, "Message not queued"
        assert queued_msg.sender == "628111222333@s.whatsapp.net"
        assert queued_msg.message == "test message from webhook"

        print(f"  ✅ Message queued correctly")
        print(f"  - Sender: {queued_msg.sender}")
        print(f"  - Message: {queued_msg.message}")

        conn.close()
        return True
    finally:
        server.stop()


def test_webhook_validation():
    """Test webhook validation (missing fields)"""
    print("\n=== Test 4: Webhook Validation ===")

    server = WebhookServer(host="127.0.0.1", port=18768)
    server.start()
    time.sleep(0.5)

    try:
        # Test missing sender
        payload = {"message": "test"}
        conn = http.client.HTTPConnection("127.0.0.1", 18768, timeout=5)
        headers = {"Content-Type": "application/json"}
        conn.request("POST", "/webhook/message", json.dumps(payload), headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode())

        assert response.status == 400, f"Expected 400, got: {response.status}"
        assert data.get("code") == "VALIDATION_ERROR", f"Wrong code: {data}"

        print(f"  ✅ Validation error for missing sender")

        # Test missing message
        payload = {"sender": "628xxx@s.whatsapp.net"}
        conn = http.client.HTTPConnection("127.0.0.1", 18768, timeout=5)
        conn.request("POST", "/webhook/message", json.dumps(payload), headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode())

        assert response.status == 400, f"Expected 400, got: {response.status}"

        print(f"  ✅ Validation error for missing message")

        # Test invalid JSON
        conn = http.client.HTTPConnection("127.0.0.1", 18768, timeout=5)
        conn.request("POST", "/webhook/message", "not json", headers)
        response = conn.getresponse()
        data = json.loads(response.read().decode())

        assert response.status == 400, f"Expected 400, got: {response.status}"
        assert data.get("code") == "INVALID_JSON", f"Wrong code: {data}"

        print(f"  ✅ Validation error for invalid JSON")

        conn.close()
        return True
    finally:
        server.stop()


def test_webhook_handler_callback():
    """Test that registered handlers are called"""
    print("\n=== Test 5: Webhook Handler Callback ===")

    server = WebhookServer(host="127.0.0.1", port=18769)

    # Track handler calls
    handler_calls = []

    async def test_handler(msg: WebhookMessage):
        handler_calls.append({
            "sender": msg.sender,
            "message": msg.message
        })

    server.add_message_handler(test_handler)
    server.start()
    time.sleep(0.5)

    try:
        payload = {
            "id": "handler_test_001",
            "sender": "628999888777@s.whatsapp.net",
            "message": "handler test message",
            "message_type": "text",
            "is_group": False,
            "from": "628999888777@s.whatsapp.net",
            "timestamp": int(time.time())
        }

        conn = http.client.HTTPConnection("127.0.0.1", 18769, timeout=5)
        headers = {"Content-Type": "application/json"}
        conn.request("POST", "/webhook/message", json.dumps(payload), headers)
        response = conn.getresponse()
        response.read()

        # Wait for handler to be called (it runs in a thread)
        time.sleep(0.5)

        assert len(handler_calls) > 0, "Handler was not called"
        assert handler_calls[0]["sender"] == "628999888777@s.whatsapp.net"
        assert handler_calls[0]["message"] == "handler test message"

        print(f"  ✅ Handler callback received")
        print(f"  - Calls: {len(handler_calls)}")
        print(f"  - Data: {handler_calls[0]}")

        conn.close()
        return True
    finally:
        server.stop()


def run_all_tests():
    """Run all webhook tests"""
    print("=" * 50)
    print("WEBHOOK INTEGRATION TESTS")
    print("=" * 50)

    tests = [
        test_webhook_message_parsing,
        test_webhook_server_health,
        test_webhook_post_message,
        test_webhook_validation,
        test_webhook_handler_callback,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"  ❌ FAILED: {e}")
            failed += 1

    print("\n" + "=" * 50)
    print(f"RESULTS: {passed} passed, {failed} failed")
    print("=" * 50)

    return failed == 0


if __name__ == "__main__":
    import sys
    success = run_all_tests()
    sys.exit(0 if success else 1)
