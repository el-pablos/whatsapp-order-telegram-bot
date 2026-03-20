# Architecture Review: TAM STORE BOT

**Review Date:** 2026-03-21
**Version:** 1.0.0
**Reviewer:** Software Architect Agent

---

## Executive Summary

TAM STORE BOT adalah WhatsApp Order Bot yang terintegrasi dengan Telegram untuk scraping produk dari `@premiumisme_bot`. Arsitektur keseluruhan **BAIK** dengan layer separation yang jelas, namun ada beberapa area yang perlu improvement untuk maintainability dan scalability.

### Overall Rating: 7.5/10

| Aspect | Score | Status |
|--------|-------|--------|
| Layer Separation | 8/10 | Good |
| Loose Coupling | 7/10 | Acceptable |
| Single Responsibility | 8/10 | Good |
| Code Quality | 7/10 | Acceptable |
| Testability | 7/10 | Acceptable |
| Scalability | 6/10 | Needs Improvement |

---

## 1. Architecture Overview

### 1.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                      PRESENTATION LAYER                          │
├─────────────────────────────────────────────────────────────────┤
│  message_handler.py     │  message_formatter.py                  │
│  (Routes & Commands)    │  (Output Formatting)                   │
└────────────┬────────────┴─────────────────────────────────────┬─┘
             │                                                   │
┌────────────▼──────────────────────────────────────────────────▼─┐
│                      BUSINESS LOGIC LAYER                        │
├─────────────────────────────────────────────────────────────────┤
│  order_manager.py       │  product_parser.py                     │
│  (Order Lifecycle)      │  (Product Parsing)                     │
│                         │                                        │
│  models.py (Pydantic)   │  config.py                            │
│  (Data Validation)      │  (Configuration)                       │
└────────────┬────────────┴──────────────────────────────────────┬┘
             │                                                    │
┌────────────▼────────────────────────────────────────────────────▼┐
│                      DATA ACCESS LAYER                           │
├──────────────────────────────────────────────────────────────────┤
│  database.py (SQLite)   │  telegram_client.py                    │
│  (Order Persistence)    │  (Product Data Source)                 │
└─────────────────────────┴────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│                      INTEGRATION LAYER                            │
├──────────────────────────────────────────────────────────────────┤
│  wa_client.py (Python)  │  webhook_server.py                     │
│  (HTTP Client)          │  (HTTP Server)                         │
│                         │                                        │
│  wa_client.js (Node.js) │  REST API Bridge                       │
│  (Baileys WhatsApp)     │  (Python-Node Bridge)                  │
└──────────────────────────────────────────────────────────────────┘
```

### 1.2 Component Diagram

```
                    ┌─────────────┐
                    │   main.py   │
                    │(Orchestrator)│
                    └──────┬──────┘
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
    │ message_    │ │  telegram_  │ │  database   │
    │ handler.py  │ │  client.py  │ │     .py     │
    └──────┬──────┘ └─────────────┘ └─────────────┘
           │
    ┌──────▼──────┐
    │ order_      │
    │ manager.py  │
    └─────────────┘
```

---

## 2. Layer Separation Analysis

### 2.1 Presentation Layer

**Files:** `message_handler.py`, `message_formatter.py`

**Responsibilities:**
- `message_handler.py`: Routes incoming messages, command parsing, user interaction
- `message_formatter.py`: Output formatting for WhatsApp messages

**Assessment:** GOOD

**Strengths:**
- Clear separation of routing logic from formatting
- WhatsAppFormatter is stateless (all static methods)
- Message handler delegates business logic to order_manager

**Improvements Needed:**
- `message_handler.py` line 258: Direct call to `order_manager.create_order()` is synchronous but method signature is `async`
- Some command handlers have mixed concerns (validation + business logic)

### 2.2 Business Logic Layer

**Files:** `order_manager.py`, `product_parser.py`, `models.py`

**Responsibilities:**
- `order_manager.py`: Order lifecycle management
- `product_parser.py`: Parse Telegram bot responses
- `models.py`: Data validation with Pydantic

**Assessment:** GOOD

**Strengths:**
- OrderManager properly delegates to Database layer
- Product parsing is isolated in ProductParser
- Strong data validation with Pydantic models

**Improvements Needed:**
- `order_manager.py` has a `get_order_summary()` method referenced in `main.py:277` but not implemented
- Stock validation in `create_order()` doesn't decrement stock (no inventory tracking)

### 2.3 Data Access Layer

**Files:** `database.py`, `telegram_client.py`

**Responsibilities:**
- `database.py`: SQLite async operations for orders
- `telegram_client.py`: Fetch products from Telegram bot

**Assessment:** GOOD

**Strengths:**
- Async database operations with aiosqlite
- Proper connection lifecycle (connect/disconnect)
- Database indexes for common queries
- Telegram client has caching mechanism

**Improvements Needed:**
- No database migrations system
- No connection pooling (acceptable for SQLite)
- Telegram client hardcodes scraping logic

---

## 3. Design Patterns Analysis

### 3.1 Patterns Detected

| Pattern | Location | Implementation |
|---------|----------|----------------|
| **Singleton** | `db`, `order_manager`, `wa_client`, `telegram_client`, `message_handler` | Module-level instances |
| **Repository** | `database.py` | Database class encapsulates SQL operations |
| **Factory Method** | `models.py` | `Product.from_raw()` creates Product with markup |
| **Observer** | `webhook_server.py` | Message handlers registered via `add_handler()` |
| **Bridge** | `wa_client.py` + `wa_client.js` | Python bridges to Node.js via REST |

### 3.2 Singleton Pattern Assessment

**Current Implementation:**
```python
# database.py
db = Database()

# order_manager.py
order_manager = OrderManager()

# wa_client.py
wa_client = WhatsAppClient()
```

**Assessment:** ACCEPTABLE (with caveats)

**Pros:**
- Simple, works for single-instance deployment
- Easy to use across modules

**Cons:**
- Hard to test (global state)
- No dependency injection
- Cannot run multiple instances

**Recommendation:** For production scalability, consider dependency injection:
```python
# Alternative: Dependency Injection Container
class Container:
    _instances = {}

    @classmethod
    def get_database(cls) -> Database:
        if 'db' not in cls._instances:
            cls._instances['db'] = Database()
        return cls._instances['db']
```

### 3.3 Repository Pattern Assessment

**Current Implementation:** `Database` class in `database.py`

**Assessment:** GOOD

**Strengths:**
- All SQL queries encapsulated
- Clear method names (`create_order`, `get_order`, etc.)
- Returns dictionaries (decoupled from ORM)

**Improvements:**
```python
# Current: Returns dict
async def get_order(self, order_id: str) -> Optional[Dict]:
    ...

# Suggested: Return domain model for type safety
async def get_order(self, order_id: str) -> Optional[Order]:
    row = await self._fetch_one(...)
    return Order(**row) if row else None
```

---

## 4. Code Quality Analysis

### 4.1 Type Hints Usage

| File | Coverage | Assessment |
|------|----------|------------|
| `main.py` | 70% | Good |
| `database.py` | 90% | Excellent |
| `order_manager.py` | 80% | Good |
| `message_handler.py` | 60% | Acceptable |
| `telegram_client.py` | 50% | Needs Work |
| `message_formatter.py` | 80% | Good |
| `models.py` | 100% | Excellent |

**Overall:** ACCEPTABLE (70%)

### 4.2 Docstrings Completeness

| File | Docstrings | Quality |
|------|------------|---------|
| `main.py` | Present | Good |
| `database.py` | Complete | Excellent |
| `order_manager.py` | Complete | Good |
| `message_handler.py` | Partial | Acceptable |
| `telegram_client.py` | Minimal | Needs Work |
| `message_formatter.py` | Complete | Good |

**Overall:** ACCEPTABLE

### 4.3 Code Duplication

**Detected Duplications:**

1. **Phone Normalization** (3 locations):
   - `message_handler.py:normalize_phone()`
   - `wa_client.py:_normalize_phone()`
   - `wa_client.js:formatJid()`

   **Recommendation:** Create shared utility module

2. **Price Formatting** (multiple locations in `message_formatter.py`):
   ```python
   # Repeated pattern
   price_str = f"Rp {price:,}".replace(",", ".")
   ```

   **Recommendation:** Create `format_currency()` utility

3. **Status Emoji Mapping** (2 locations in `message_formatter.py`):
   - `format_order_status()`
   - `format_order_list()`

   **Recommendation:** Create class constant

---

## 5. SOLID Principles Assessment

### 5.1 Single Responsibility Principle (SRP)

| Component | Responsibility | Violations |
|-----------|----------------|------------|
| `TamStoreBot` | Orchestration | None |
| `MessageHandler` | Message routing | Minor - includes some business logic |
| `OrderManager` | Order lifecycle | None |
| `Database` | Data persistence | None |
| `WhatsAppFormatter` | Message formatting | None |

**Assessment:** GOOD

### 5.2 Open/Closed Principle (OCP)

**Assessment:** NEEDS IMPROVEMENT

**Issue:** `message_handler.py` uses if-elif chain for command routing:
```python
if text.startswith("/done "):
    await self._handle_done(...)
elif text.startswith("/status "):
    await self._handle_status(...)
# ... more elif
```

**Recommendation:** Command Pattern
```python
class CommandRegistry:
    commands = {}

    @classmethod
    def register(cls, pattern: str, handler: Callable):
        cls.commands[pattern] = handler

    @classmethod
    def dispatch(cls, text: str, *args):
        for pattern, handler in cls.commands.items():
            if text.startswith(pattern):
                return handler(*args)
```

### 5.3 Liskov Substitution Principle (LSP)

**Assessment:** NOT APPLICABLE (no inheritance hierarchies)

### 5.4 Interface Segregation Principle (ISP)

**Assessment:** GOOD

- Classes have focused interfaces
- No "fat" interfaces detected

### 5.5 Dependency Inversion Principle (DIP)

**Assessment:** NEEDS IMPROVEMENT

**Issue:** High-level modules depend on concrete implementations:
```python
# message_handler.py
from database import db  # Concrete dependency
from telegram_client import telegram_client  # Concrete dependency
```

**Recommendation:** Use abstract base classes or protocols:
```python
from typing import Protocol

class IDatabase(Protocol):
    async def get_order(self, order_id: str) -> Optional[Dict]: ...
    async def create_order(self, data: Dict) -> str: ...

class MessageHandler:
    def __init__(self, db: IDatabase):
        self.db = db
```

---

## 6. Scalability Assessment

### 6.1 Current Limitations

| Area | Limitation | Impact |
|------|------------|--------|
| Database | SQLite single-file | Cannot scale horizontally |
| Sessions | File-based | Single instance only |
| Telegram Scraping | Sequential | Slow product updates |
| WhatsApp | Single connection | One phone number only |

### 6.2 Scalability Recommendations

**Short-term (Easy):**
1. Add database connection pooling
2. Implement proper caching with TTL
3. Add rate limiting for API endpoints

**Medium-term:**
1. Migrate to PostgreSQL for multi-instance
2. Use Redis for session storage
3. Implement message queuing (RabbitMQ/Redis)

**Long-term:**
1. Microservices architecture
2. Kubernetes deployment
3. Multiple WhatsApp instances (WhatsApp Business API)

---

## 7. Security Review

### 7.1 Findings

| Issue | Severity | Location | Recommendation |
|-------|----------|----------|----------------|
| No input sanitization for SQL | MEDIUM | `database.py` | Already using parameterized queries |
| No rate limiting | MEDIUM | `webhook_server.py` | Add request throttling |
| Credentials in environment | LOW | `config.py` | Consider secrets manager |
| No authentication for webhook | HIGH | `webhook_server.py` | Add webhook secret validation |

### 7.2 Critical: Webhook Authentication

**Current:** No authentication on webhook endpoint
```python
# webhook_server.py
def do_POST(self):
    if self.path == "/webhook/message":
        # Anyone can POST here!
```

**Recommendation:**
```python
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")

def do_POST(self):
    # Validate webhook signature
    signature = self.headers.get("X-Webhook-Signature")
    if not self._verify_signature(signature, body):
        return self._send_json_response(401, {"error": "Unauthorized"})
```

---

## 8. Recommendations Summary

### 8.1 High Priority (Do Now)

1. **Fix async bug** in `message_handler.py:258`:
   ```python
   # Current (BUG - missing await)
   order = order_manager.create_order(sender_jid, product, quantity)

   # Fixed
   order = await order_manager.create_order(sender_jid, product, quantity)
   ```

2. **Add webhook authentication** to prevent unauthorized messages

3. **Implement missing method** `order_manager.get_order_summary()`

### 8.2 Medium Priority (Next Sprint)

1. **Extract phone normalization** to shared utility
2. **Implement Command Pattern** for message routing
3. **Add database migrations** (alembic)
4. **Improve type hints** coverage to 90%

### 8.3 Low Priority (Backlog)

1. **Dependency Injection** for better testability
2. **Abstract interfaces** for external services
3. **Connection pooling** for database
4. **Horizontal scaling** preparation

---

## 9. Module Dependency Graph

```
main.py
├── config.py
├── database.py ─────────────── models.py
│   └── aiosqlite
├── wa_client.py ────────────── config.py
│   └── httpx
├── telegram_client.py ──────── config.py, models.py, product_parser.py
│   └── telethon
├── message_handler.py ──────── config.py, database.py, telegram_client.py
│   │                           order_manager.py, message_formatter.py
│   │                           product_parser.py, models.py
│   └── (implicit: wa_client via set_wa_client)
├── order_manager.py ─────────── database.py, models.py
└── webhook_server.py
    └── (stdlib only)
```

---

## 10. Conclusion

TAM STORE BOT memiliki arsitektur yang **solid untuk MVP/v1.0**. Layer separation sudah baik, code quality acceptable, dan design patterns digunakan dengan tepat.

**Key Strengths:**
- Clean layer separation
- Async-first architecture
- Strong data validation with Pydantic
- Good documentation

**Key Weaknesses:**
- Some code duplication
- Tight coupling via singletons
- Missing webhook security
- Limited scalability

**Recommended Next Steps:**
1. Fix the async bug in message_handler.py
2. Add webhook authentication
3. Extract shared utilities
4. Plan for database migration system

---

*Generated by Architecture Review Agent*
*TAM STORE BOT v1.0.0*
