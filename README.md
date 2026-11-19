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

Each test prints `PASS` or `FAIL`, followed by a total such as `38 of 38 tests passed`.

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
5. **Handles payment.** Only `paid` orders count as revenue. `pending` orders are recorded but not counted.
6. **Updates inventory.** Stock is reduced only for paid orders that pass validation. Rejected and pending orders never change stock.
7. **Generates a report.** Order counts (total, paid, pending, rejected), revenue, discount and shipping collected, top customer(s), best-selling product(s), unique customers, categories sold, low-stock products, and the reason for every rejected order.

## Main functions

| Function | What it does |
|---|---|
| `validate_order(order, products)` | Returns `(True, "")` or `(False, reason)` |
| `calculate_subtotal(order, products)` | Sum of price × quantity |
| `calculate_discount(subtotal)` | Discount amount |
| `calculate_shipping(subtotal, ...)` | Shipping cost |
| `process_order(order, products, **options)` | Validates, calculates, and updates stock |
| `generate_customer_report(processed_orders)` | Spending per customer, top customers |
| `generate_product_report(processed_orders, products)` | Units sold, best sellers, categories, low stock |
| `generate_sales_report(processed_orders, products)` | The complete report |

### Options for `process_order`

```python
process_order(order, products, apply_discount=False, include_shipping=False)
```

| Option | Default | Meaning |
|---|---|---|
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
- Price overflow or NaN prices (the order is rejected)
- Duplicate order IDs, when `processed_order_ids` is used

## Decisions and assumptions

- **Payment status:** only `paid` and `pending` are accepted. Anything else is rejected.
- **Discount and shipping** are based on the subtotal before the discount.
- **Pending orders** keep their amount due in the result, but are never counted as revenue and do not touch stock.
- **Ties:** the report lists every tied product or customer instead of picking one.
- **Low stock:** a product is low when its stock is **at or below** the limit (default `5`). Pass `low_stock_limit` to the report to change it.
- **Money** is stored as numbers rounded to 2 decimal places.

## Python features used

- `*args`: `add_amounts(*amounts)` and `calculate_total(subtotal, *adjustments)`
- `**kwargs`: `process_order(order, products, **options)`
- `lambda`: sorting customers, products and low-stock lists
- List, dictionary and set comprehensions
- Sets: unique customers, unique categories, and finding missing order fields
- LEGB scopes: a read-only global constant, a closure (`make_money_formatter`), and data passed as arguments instead of global variables

## Sample output (excerpt)

```
========== ORDER PROCESSING ==========
ORD001 | paid | $1062.50 | Order processed successfully
ORD002 | paid | $447.50 | Order processed successfully
ORD003 | pending | $145.00 | Payment is pending

========== SALES REPORT ==========
Total orders: 3
Paid orders: 2
Pending orders: 1
Rejected orders: 0

Revenue: $1510.00
Discount: $210.00
Shipping: $20.00

Customer spending:
Ali : $1062.50
Ahmed : $447.50
Top customer(s): Ali

Best-selling products: Mouse, Keyboard
Product ranking: [('P002', 2), ('P003', 2), ('P001', 1), ('P004', 1)]
Unique customers: Ahmed, Ali
Categories: Accessories, Electronics
Low-stock products: none
```