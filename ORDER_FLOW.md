# Order Flow Manager Documentation

## Overview

`order_manager.py` provides a complete order flow management system with SQLite storage and state tracking.

## Architecture

### Core Classes

1. **OrderState** (Enum)
   - IDLE: No active order
   - SELECTING_VARIANT: User chose product, waiting for variant selection
   - CONFIRMING: User chose variant, waiting for confirmation
   - WAITING_PAYMENT: Order confirmed, QRIS sent, waiting for payment proof
   - COMPLETED: Order finished (paid or cancelled)

2. **Order** (Dataclass)
   - Fields: id, user_id, user_name, product, variant, price, state, created_at, updated_at, qris_sent_at, payment_proof
   - Property: `product_name` (alias for `product` field)

3. **OrderManager**
   - Database operations: CRUD for orders
   - State management: Track and update order states
   - Storage: SQLite with indexes on user_id and state

4. **OrderFlow**
   - High-level flow helpers
   - User-friendly methods for each step
   - Message generation for bot responses

## Database Schema

```sql
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    user_name TEXT NOT NULL,
    product TEXT NOT NULL,
    variant TEXT,
    price INTEGER,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    qris_sent_at TEXT,
    payment_proof TEXT
);

CREATE INDEX idx_user_id ON orders(user_id);
CREATE INDEX idx_state ON orders(state);
```

## Usage Examples

### Basic Initialization

```python
from order_manager import OrderManager, OrderFlow

# Initialize
manager = OrderManager(db_path="orders.db", qris_path="./qris.jpg")
flow = OrderFlow(manager)
```

### Complete Order Flow

```python
# 1. User selects product
variants = [
    {"name": "Private 1 Month", "price": 55000},
    {"name": "Private 3 Months", "price": 150000},
    {"name": "Shared 1 Month", "price": 25000}
]

order, msg = flow.start_order(
    user_id="123456789",
    user_name="John Doe",
    product_name="Premium Netflix",
    variants=variants
)
# Send msg to user
# State: SELECTING_VARIANT

# 2. User selects variant (e.g., user types "1" or clicks button)
order, msg = flow.select_variant(
    user_id="123456789",
    variant_name="Private 1 Month",
    price=55000
)
# Send msg to user with confirmation prompt
# State: CONFIRMING

# 3. User confirms (types "YA")
order, msg, qris_path = flow.confirm_order(user_id="123456789")
# Send msg to user
# Send QRIS image from qris_path
# State: WAITING_PAYMENT

# 4. User sends payment proof screenshot
def notify_owner(order):
    # Send notification to owner (Tama)
    owner_msg = f"""
🔔 NEW ORDER PAYMENT RECEIVED

User: {order.user_name} (@{order.user_id})
Product: {order.product_name}
Variant: {order.variant}
Price: Rp {order.price:,}

Order ID: #{order.id}
Payment proof: {order.payment_proof}

Please fulfill this order manually.
"""
    # send_telegram_message(OWNER_CHAT_ID, owner_msg)
    # send_telegram_photo(OWNER_CHAT_ID, order.payment_proof)

order, msg = flow.submit_payment(
    user_id="123456789",
    payment_proof_path="/path/to/screenshot.jpg",
    owner_notify_callback=notify_owner
)
# Send msg to user
# State: COMPLETED
```

### Low-Level Manager Usage

```python
# Check active order
active = manager.get_active_order(user_id="123456789")
if active:
    print(f"Active order: {active.state}")

# Cancel order
cancelled = manager.cancel_order(order_id=1)

# Get order history
history = manager.get_user_order_history(user_id="123456789", limit=5)

# Get pending orders (for owner dashboard)
pending = manager.get_pending_orders()

# Get order summary
summary = manager.get_order_summary(order)
```

## Integration with Bot

### Message Handlers

```python
# When user clicks product button
@bot.on_message(filters.callback_data("product:*"))
async def handle_product_selection(client, callback):
    product_name = callback.data.split(":")[1]
    user_id = str(callback.from_user.id)
    user_name = callback.from_user.first_name
    
    # Get variants from product catalog
    variants = get_product_variants(product_name)
    
    order, msg = flow.start_order(user_id, user_name, product_name, variants)
    await callback.message.reply(msg)

# When user clicks variant button
@bot.on_message(filters.callback_data("variant:*"))
async def handle_variant_selection(client, callback):
    variant_data = callback.data.split(":")
    variant_name = variant_data[1]
    price = int(variant_data[2])
    user_id = str(callback.from_user.id)
    
    order, msg = flow.select_variant(user_id, variant_name, price)
    await callback.message.reply(msg)

# When user confirms with "YA"
@bot.on_message(filters.text & filters.regex(r"^(YA|ya|Ya)$"))
async def handle_confirm(client, message):
    user_id = str(message.from_user.id)
    
    order, msg, qris_path = flow.confirm_order(user_id)
    if order:
        await message.reply(msg)
        await message.reply_photo(qris_path)

# When user sends photo (payment proof)
@bot.on_message(filters.photo)
async def handle_payment_proof(client, message):
    user_id = str(message.from_user.id)
    
    # Check if user has order in WAITING_PAYMENT state
    active = manager.get_active_order(user_id)
    if not active or active.state != OrderState.WAITING_PAYMENT.value:
        return
    
    # Download photo
    photo_path = await message.download()
    
    # Submit payment
    order, msg = flow.submit_payment(
        user_id,
        photo_path,
        owner_notify_callback=notify_owner_telegram
    )
    await message.reply(msg)

# Cancel command
@bot.on_message(filters.command("cancel"))
async def handle_cancel(client, message):
    user_id = str(message.from_user.id)
    order, msg = flow.cancel_order(user_id)
    await message.reply(msg)
```

## State Transitions

```
IDLE
  ↓ (start_order)
SELECTING_VARIANT
  ↓ (select_variant)
CONFIRMING
  ↓ (confirm_order)
WAITING_PAYMENT
  ↓ (submit_payment_proof)
COMPLETED
```

Cancel flow: Any state → COMPLETED (via cancel_order)

## Error Handling

All flow methods return tuple:
- `(Order, message)` or `(Order, message, qris_path)`
- If error: Order is None or has wrong state
- Always check order state before proceeding

```python
order, msg = flow.select_variant(user_id, variant, price)
if not order:
    # No active order
    await send_error(msg)
elif order.state != expected_state:
    # State mismatch
    await send_error(f"Invalid state: {order.state}")
else:
    # Success
    await send_message(msg)
```

## Testing

Run the module directly to test:

```bash
python3 order_manager.py
```

This will:
1. Initialize database
2. Create test order
3. Update variant
4. Show order summary

## Notes

- One active order per user (enforced by `get_active_order`)
- QRIS path must exist (default: `./qris.jpg`)
- Payment proof paths should be absolute or relative to bot working directory
- Owner notification callback is customizable per integration
- SQLite database is thread-safe but consider connection pooling for high traffic
