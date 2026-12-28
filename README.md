# E-Commerce Order Processing System

A small order-processing system written in plain Python. It validates customer orders, applies discounts and shipping rules, updates inventory, and prints a sales report.

It uses only functions, dictionaries, lists and sets. No classes, external libraries, databases, APIs or frameworks.

## Files

| File | Purpose |
|---|---|
| `Ecommerce.py` | The whole system: validation, calculations, order processing, reports |
| `test.py` | Plain-Python tests (no libraries) covering normal and edge cases |

## How to run

```
python Ecommerce.py
```

This processes the three starter orders and prints the order results and the sales report.

## How to test

```
python test.py
```

Each test prints `PASS` or `FAIL`, followed by a total such as `152 of 152 tests passed`.
If any test fails, the script exits with code `1`, so automated checks treat the run as failed. If all pass, the exit code is `0`.

## What it does

1. **Validates orders.** Checks the product IDs, that quantities are positive whole numbers, the payment status, and that there is enough stock. Invalid orders are rejected with a reason and never crash the program.
2. **Calculates the subtotal.** Price × quantity for each item, added together.
3. **Applies discounts.** Based on the subtotal:

   | Subtotal | Discount |
   |---|---|
   | $1,000 or more | 15% |
   | $500 or more | 10% |
   | $200 or more | 5% |
   | Under $200 | none |

4. **Calculates shipping.** Free for a subtotal of $500 or more, otherwise $20.
5. **Handles payment.** Only `paid` orders count as revenue. `pending` orders are recorded but never counted as revenue.
6. **Updates inventory.** A `paid` order reduces stock immediately. A `pending` order does not reduce stock; it **reserves** it for 15 minutes (see "Pending orders and reservations"). Rejected orders never change stock.
7. **Generates a report.** Order counts (total, paid, pending, rejected), revenue, discount and shipping collected, top customer(s), best-selling product(s), unique customers, categories sold, low-stock products, and the reason for every rejected order.

## Main functions

| Function | What it does |
|---|---|
| `create_order_state()` | Creates the order state: processed IDs, active reservations, expired IDs, cancelled IDs and the reservation time (15 minutes) |
| `validate_order(order, products)` | Returns `(True, "")` or `(False, reason)` |
| `check_product(product)` | Checks one product record. Returns `""` if fine, otherwise the problem |
| `is_valid_amount(value)` | True if a money value is a number from 0 to 1,000,000,000 with at most 2 decimals |
| `is_valid_stock_limit(value)` | True if the low-stock limit is a non-negative whole number |
| `merge_items(order)` | Adds up duplicate product IDs in one order |
| `calculate_subtotal(order, products)` | Sum of price × quantity; rejects oversized amounts |
| `calculate_discount(subtotal)` | Discount amount |
| `calculate_shipping(subtotal, ...)` | Shipping cost |
| `add_amounts(*amounts)` / `calculate_total(subtotal, *adjustments)` | Add or subtract any number of amounts |
| `expire_reservations(order_state)` | Removes expired reservations, remembers their IDs, returns the expired IDs |
| `cancel_order(order_id, order_state)` | Releases a pending order's reservation and remembers it as cancelled |
| `confirm_order(order_id, products, order_state, ...)` | Turns an active reservation into a real stock deduction (all-or-nothing) |
| `get_reserved_stock(order_state, ...)` | Total reserved quantity per product |
| `get_available_stock(product_id, products, order_state)` | Real stock minus reserved stock |
| `process_order(order, products, order_state=None, **options)` | Validates, calculates, reserves or deducts stock, returns the result |
| `filter_by_status(processed_orders, status)` | Keeps only paid, pending or rejected results |
| `generate_customer_report(processed_orders)` | Spending per customer, top customers |
| `generate_product_report(processed_orders, products)` | Units sold, best sellers, categories, low stock |
| `generate_sales_report(processed_orders, products)` | The complete report |
| `make_money_formatter(symbol)` | Returns a function that formats money (a closure) |
| `print_report(report, money)` | Prints the sales report |

### Options for `process_order`

```python
order_state = create_order_state()
process_order(
    order, products, order_state, apply_discount=False, include_shipping=False
)
```

| Option | Default | Meaning |
|---|---|---|
| `order_state` | new state | Pass the **same** state to every call so reservations, expiry and cancellation are tracked. If left out, each call uses a fresh state and nothing is remembered between calls. |
| `apply_discount` | `True` | Set to `False` for no discount |
| `include_shipping` | `True` | Set to `False` for no shipping charge |
| `free_shipping_threshold` | `500` | Subtotal at which shipping becomes free |
| `shipping_fee` | `20` | Shipping cost below the threshold |
| `processed_order_ids` | not set | A set of order IDs already processed. When given, the same order cannot reduce stock twice. |

A misspelled option is rejected with an "Unknown options" reason instead of being silently ignored.

## Edge cases handled

- Unknown product ID
- Zero, negative, non-integer, or `True`/`False` quantity
- Quantity greater than available stock, and ordering exactly the remaining stock
- The same product on two lines (quantities are added up before the stock check)
- Order with no items
- Invalid payment status
- Empty products dictionary and empty orders list
- Multiple orders from the same customer (spending is added together)
- Ties in top-selling products and top customers (all tied names are listed)
- No low-stock products
- Missing fields, wrong data types, and broken product records
- Oversized or invalid money values (prices, quantities, shipping fee, free-shipping threshold, subtotal): rejected, stock unchanged
- Pending order expiry and cancellation (stock is released)
- Expired or cancelled order IDs cannot be paid or resubmitted
- Same pending order submitted twice (no double reservation, expiry not extended)
- Duplicate order IDs (using `order_state` or `processed_order_ids`).
- Tested on Python 3.11 to 3.14

## Pending orders and reservations

- A pending order **reserves** its stock for **15 minutes** (`reservation_minutes` in the order state). The product's `stock` value does not change; the reserved quantity is simply not available to other orders.
- The reservation is released when it **expires** or when `cancel_order(order_id, order_state)` is called, so a pending order can never block inventory forever.
- Submitting the same pending order again does **not** reserve twice and does **not** extend the expiry time.
- Submitting the same pending order again with **different items** is **rejected**; the reservation stays as it was.
- Submitting the same order ID as `paid` while its reservation is active **confirms** it: stock is deducted once. The items must match the reserved items.
- An **expired or cancelled order ID is remembered** and cannot be paid or resubmitted. The customer must place a new order with a new ID.
- Reservations live in an `order_state` created by `create_order_state()` and passed to every `process_order` call. There is no hidden global state. If no state is passed, `process_order` uses a fresh one, so reservations are only tracked when the same state is passed each time.
- A reservation **locks the price**. The subtotal, discount, shipping and total are saved when the order is first reserved, and the same amounts are used when it is paid, even if product prices or options change in between. A new order ID always uses the current prices.

## Decisions and assumptions

- **Payment status:** only `paid` and `pending` are accepted. Anything else is rejected.
- **Discount and shipping** are based on the subtotal before the discount.
- **Money limits:** every money value (prices, shipping fee, free-shipping threshold, subtotal, total) must be between 0 and **1,000,000,000** with at most 2 decimals. Anything larger, negative, `NaN` or infinite is **rejected with a reason**, never a crash, and stock is left unchanged.
- **Product details in reports:** each processed order stores the product name and category inside its own result (`result["product_details"]`), so reports stay correct even if the product is later removed from the catalog.
- **Ties:** the report lists every tied product or customer instead of picking one.
- **Low stock:** a product is low when its stock is **at or below** the limit (default `5`). Pass `low_stock_limit` to the report to change it.
- **Money** is stored as numbers rounded to 2 decimal places.
- **In-memory only:** inventory, reservations, processed IDs and expiry records live in memory and are lost when the program exits. A real system would store them in a database.

## Python features used

- `*args`: `add_amounts(*amounts)` and `calculate_total(subtotal, *adjustments)`
- `**kwargs`: `process_order(order, products,order_state=None, **options)`
- `lambda`: sorting customers, products and low-stock lists
- List, dictionary and set comprehensions
- Sets: unique customers, unique categories, and finding missing order fields
- LEGB scopes: a read-only global constant, a closure (`make_money_formatter`), and data passed as arguments instead of global variables; the order state is passed explicitly

## Sample output (excerpt)

```
 ORDER PROCESSING
ORD001 | paid | $1,062.50 | Order processed successfully
ORD002 | paid | $447.50 | Order processed successfully
ORD003 | pending | $145.00 | Payment is pending

 SALES REPORT 
Total orders: 3
Paid orders: 2
Pending orders: 1
Rejected orders: 0

Revenue: $1,510.00
Discount: $210.00
Shipping: $20.00

Customer spending:
Ali : $1,062.50
Ahmed : $447.50
Top customer(s): Ali

Best-selling products: Mouse, Keyboard
Product ranking:
  Mouse (P002): 2 units
  Keyboard (P003): 2 units
  Laptop (P001): 1 unit
  Monitor (P004): 1 unit
Unique customers: Ahmed, Ali
Categories: Accessories, Electronics
Low-stock products: none

CUSTOM CONFIGURATION 
Custom order total: $1,250.00
```
