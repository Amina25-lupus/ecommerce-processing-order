import Ecommerce
from Ecommerce import (
    calculate_discount,
    cancel_order,
    check_product,
    confirm_order,
    create_order_state,
    expire_reservations,
    generate_sales_report,
    get_available_stock,
    get_starter_orders,
    get_starter_products,
    process_order,
    validate_order,
)


def make_order(items, customer="Ali", status="paid", order_id="T1"):
    """items is a list of (product_id, quantity) pairs."""
    return {
        "order_id": order_id,
        "customer": customer,
        "payment_status": status,
        "items": [{"product_id": p, "quantity": q} for p, q in items],
    }


def rejected_safely(order):
    """True if the order is rejected AND no stock changed."""
    products = get_starter_products()
    result = process_order(order, products)
    return result["status"] == "rejected" and products == get_starter_products()


def stock_of(products):
    """Return {product_id: stock} so we can compare stock before and after."""
    return {pid: product["stock"] for pid, product in products.items()}


def oversized_rejected_safely(order, products, **options):
    """True if the order is rejected WITHOUT crashing and stock is unchanged."""
    before = stock_of(products)
    try:
        result = process_order(order, products, **options)
    except Exception:
        return False
    return result["status"] == "rejected" and stock_of(products) == before


def products_with(product_id, field, value):
    """Fresh starter products with one field changed."""
    products = get_starter_products()
    products[product_id][field] = value
    return products


def reserve_mice(order_id):
    """Pending order for 20 mice at $25: subtotal 500, discount 50, shipping 0, total 450."""
    products, state = get_starter_products(), create_order_state()
    pending = process_order(
        make_order([("P002", 20)], status="pending", order_id=order_id), products, state
    )
    return products, state, pending


def report_for(orders, limit=5):
    products = get_starter_products()
    processed = [process_order(order, products) for order in orders]
    return generate_sales_report(processed, products, limit)


def rejected_safely_with_price(price):
    """True if an order for a product with this price is rejected."""
    products = products_with("P002", "price", price)
    result = process_order(make_order([("P002", 1)]), products)
    return result["status"] == "rejected"


def check(results, name, passed):
    results.append((name, passed))


def run_tests():
    results = []
    # ---- normal case: the starter data
    products = get_starter_products()
    processed = [process_order(o, products) for o in get_starter_orders()]
    report = generate_sales_report(processed, products)
    check(
        results,
        "starter order totals",
        [r["total"] for r in processed] == [1062.5, 447.5, 145.0],
    )
    check(
        results,
        "pending order keeps stock",
        [products[k]["stock"] for k in sorted(products)] == [9, 48, 18, 14],
    )
    check(results, "revenue counts only paid orders", report["revenue"] == 1510.0)
    # ---- edge cases 1-6: each bad order must be rejected with stock unchanged
    check(results, "unknown product ID", rejected_safely(make_order([("P999", 1)])))
    check(
        results,
        "valid item + unknown item",
        rejected_safely(make_order([("P002", 1), ("P999", 1)])),
    )
    check(results, "zero quantity", rejected_safely(make_order([("P002", 0)])))
    for qty in (-1, -5):
        check(
            results,
            "negative quantity " + str(qty),
            rejected_safely(make_order([("P002", qty)])),
        )
    check(
        results,
        "quantity greater than stock",
        rejected_safely(make_order([("P001", 11)])),
    )
    check(
        results,
        "same product on 2 lines (6+6 > 10)",
        rejected_safely(make_order([("P001", 6), ("P001", 6)])),
    )
    check(results, "order with no items", rejected_safely(make_order([])))
    for status in ("refunded", "", None, ["paid"]):
        check(
            results,
            "invalid payment status " + str(status),
            rejected_safely(make_order([("P002", 1)], status=status)),
        )
    for bad in (None, "junk", 5, {}):
        check(results, "garbage order " + str(bad), rejected_safely(bad))
    # ---- boundary: ordering exactly the remaining stock is allowed
    products = get_starter_products()
    result = process_order(make_order([("P001", 10)]), products)
    check(
        results,
        "exact remaining stock accepted",
        result["status"] == "paid" and products["P001"]["stock"] == 0,
    )

    # ---- oversized numbers: must be rejected, never crash, stock unchanged
    one_mouse = make_order([("P002", 1)])
    for label, bad_price in [
        ("10**400", 10**400),
        ("1e308", 1e308),
        ("inf", float("inf")),
        ("nan", float("nan")),
        ("just over limit", 1_000_000_001),
    ]:
        check(
            results,
            "oversized product price " + label,
            oversized_rejected_safely(
                one_mouse, products_with("P002", "price", bad_price)
            ),
        )
    check(
        results,
        "huge quantity 10**400",
        oversized_rejected_safely(
            make_order([("P002", 10**400)]), get_starter_products()
        ),
    )
    check(
        results,
        "subtotal over the limit",
        oversized_rejected_safely(
            make_order([("P002", 2)]), products_with("P002", "price", 1_000_000_000)
        ),
    )
    for label, bad_fee in [
        ("10**400", 10**400),
        ("inf", float("inf")),
        ("just over limit", 1_000_000_001),
    ]:
        check(
            results,
            "oversized shipping fee " + label,
            oversized_rejected_safely(
                one_mouse, get_starter_products(), shipping_fee=bad_fee
            ),
        )
        check(
            results,
            "oversized free shipping threshold " + label,
            oversized_rejected_safely(
                one_mouse, get_starter_products(), free_shipping_threshold=bad_fee
            ),
        )
    # a pending order with an oversized price must not create a reservation
    state = create_order_state()
    pending_big = make_order([("P002", 1)], status="pending", order_id="BIG1")
    process_order(pending_big, products_with("P002", "price", 10**400), state)
    check(
        results, "oversized pending order reserves nothing", state["reservations"] == {}
    )
    # boundary: a price exactly at the limit is still allowed
    products = products_with("P002", "price", 1_000_000_000)
    result = process_order(one_mouse, products)
    check(
        results,
        "price exactly at the limit is accepted",
        result["status"] == "paid" and products["P002"]["stock"] == 49,
    )
    # ---- edge cases 7-8: empty products dictionary, empty orders list
    processed = [process_order(o, {}) for o in get_starter_orders()]
    report = generate_sales_report(processed, {})
    check(
        results,
        "empty products: all rejected",
        report["rejected_orders"] == 3 and report["revenue"] == 0,
    )
    report = report_for([])
    check(
        results,
        "empty orders list",
        report["total_orders"] == 0
        and report["top_customers"] == []
        and report["best_products"] == []
        and report["revenue"] == 0,
    )
    # ---- edge case 9: multiple orders from the same customer
    report = report_for(
        [
            make_order([("P002", 2)], "Ali", order_id="A1"),
            make_order([("P003", 1)], "Ali", order_id="A2"),
            make_order([("P002", 1)], "Sara", order_id="S1"),
        ]
    )
    check(
        results,
        "same customer spending added up",
        dict(report["customer_spending"]) == {"Ali": 165.0, "Sara": 45.0},
    )
    check(
        results,
        "same customer counted once",
        report["unique_customers"] == ["Ali", "Sara"]
        and report["top_customers"] == ["Ali"],
    )
    # ---- edge case 10: ties
    report = report_for([make_order([("P002", 2), ("P003", 2)])])
    check(
        results,
        "tie in top-selling products",
        sorted(report["best_products"]) == ["Keyboard", "Mouse"],
    )
    report = report_for(
        [
            make_order([("P002", 2)], "Zed", order_id="Z1"),
            make_order([("P002", 2)], "Amy", order_id="A1"),
        ]
    )
    check(
        results,
        "tie between top customers",
        sorted(report["top_customers"]) == ["Amy", "Zed"],
    )
    # ---- edge case 11: low stock
    check(results, "no low-stock products", report_for([])["low_stock"] == [])
    check(
        results,
        "low stock after a big sale",
        report_for([make_order([("P001", 6)])])["low_stock"] == [("Laptop", 4)],
    )
    check(
        results,
        "stock equal to the limit counts as low",
        report_for([], 10)["low_stock"] == [("Laptop", 10)],
    )
    # ---- business rules: (quantity of Mouse, expected discount, expected shipping)
    for qty, discount, shipping in [
        (7, 0, 20),
        (8, 10, 20),
        (19, 23.75, 20),
        (20, 50, 0),
        (39, 97.5, 0),
        (40, 150, 0),
    ]:
        result = process_order(make_order([("P002", qty)]), get_starter_products())
        check(
            results,
            "discount/shipping at " + str(qty * 25),
            result["discount"] == discount and result["shipping"] == shipping,
        )
    # ---- options (**kwargs) and duplicate orders
    first = get_starter_orders()[0]
    result = process_order(
        first, get_starter_products(), apply_discount=False, include_shipping=False
    )
    check(results, "options switch off discount and shipping", result["total"] == 1250)
    result = process_order(first, get_starter_products(), apply_discont=False)
    check(results, "misspelled option is rejected", result["status"] == "rejected")
    products, seen = get_starter_products(), set()
    order = make_order([("P002", 2)], order_id="D1")
    process_order(order, products, processed_order_ids=seen)
    second = process_order(order, products, processed_order_ids=seen)
    check(
        results,
        "duplicate order reduces stock once",
        second["status"] == "rejected" and products["P002"]["stock"] == 48,
    )

    # ---- reservation lifecycle: pending orders reserve stock
    products, state = get_starter_products(), create_order_state()
    result = process_order(
        make_order([("P001", 4)], status="pending", order_id="R1"), products, state
    )
    check(
        results,
        "pending order creates a reservation",
        result["status"] == "pending"
        and "R1" in state["reservations"]
        and products["P001"]["stock"] == 10
        and get_available_stock("P001", products, state) == 6,
    )
    expiry = state["reservations"]["R1"]["expires_at"]
    process_order(
        make_order([("P001", 4)], status="pending", order_id="R1"), products, state
    )
    check(
        results,
        "same pending order twice: no double reservation, expiry not extended",
        get_available_stock("P001", products, state) == 6
        and state["reservations"]["R1"]["expires_at"] == expiry,
    )
    result = process_order(
        make_order([("P001", 7)], status="pending", order_id="R1"), products, state
    )
    check(
        results,
        "pending resubmitted with different items is rejected",
        result["status"] == "rejected"
        and state["reservations"]["R1"]["items"] == {"P001": 4},
    )
    result = process_order(make_order([("P001", 7)], order_id="R1"), products, state)
    check(
        results,
        "paying with different items is rejected",
        result["status"] == "rejected"
        and products["P001"]["stock"] == 10
        and "R1" in state["reservations"],
    )
    result = process_order(make_order([("P001", 7)], order_id="R2"), products, state)
    check(
        results,
        "reserved stock is not available to another order",
        result["status"] == "rejected",
    )
    result = process_order(make_order([("P001", 4)], order_id="R1"), products, state)
    check(
        results,
        "paying the pending order confirms it and deducts stock once",
        result["status"] == "paid"
        and products["P001"]["stock"] == 6
        and state["reservations"] == {},
    )
    result = process_order(make_order([("P001", 4)], order_id="R1"), products, state)
    check(
        results,
        "confirmed order cannot be paid twice",
        result["status"] == "rejected" and products["P001"]["stock"] == 6,
    )
    products, state = get_starter_products(), create_order_state()
    process_order(
        make_order([("P001", 3)], status="pending", order_id="C1"), products, state
    )
    check(
        results,
        "confirm_order works once",
        confirm_order("C1", products, state) is True and products["P001"]["stock"] == 7,
    )
    check(
        results,
        "confirm_order a second time fails",
        confirm_order("C1", products, state) is False
        and products["P001"]["stock"] == 7,
    )
    # cancellation
    products, state = get_starter_products(), create_order_state()
    process_order(
        make_order([("P001", 10)], status="pending", order_id="X1"), products, state
    )
    result = process_order(make_order([("P001", 1)], order_id="X2"), products, state)
    check(
        results,
        "a pending order can hold all the stock",
        result["status"] == "rejected",
    )
    check(
        results,
        "cancel_order releases the reservation",
        cancel_order("X1", state) is True
        and get_available_stock("P001", products, state) == 10,
    )
    check(results, "cancelling twice fails", cancel_order("X1", state) is False)
    result = process_order(make_order([("P001", 10)], order_id="X1"), products, state)
    check(
        results,
        "cancelled order cannot be paid",
        result["status"] == "rejected"
        and products["P001"]["stock"] == 10
        and confirm_order("X1", products, state) is False,
    )
    result = process_order(make_order([("P001", 1)], order_id="X2"), products, state)
    check(
        results,
        "released stock can be bought by another order",
        result["status"] == "paid",
    )
    # expiry (a negative reservation time makes the reservation expire at once)
    products, state = get_starter_products(), create_order_state()
    state["reservation_minutes"] = -1
    process_order(
        make_order([("P001", 10)], status="pending", order_id="E1"), products, state
    )
    check(
        results,
        "expire_reservations returns the expired order",
        expire_reservations(state) == ["E1"] and state["reservations"] == {},
    )
    check(
        results,
        "expired reservation releases the stock",
        get_available_stock("P001", products, state) == 10,
    )
    result = process_order(make_order([("P001", 10)], order_id="E1"), products, state)
    check(
        results,
        "expired order cannot be paid",
        result["status"] == "rejected" and products["P001"]["stock"] == 10,
    )
    result = process_order(
        make_order([("P001", 10)], status="pending", order_id="E1"), products, state
    )
    check(
        results,
        "expired order cannot be reserved again",
        result["status"] == "rejected" and state["reservations"] == {},
    )
    state["reservation_minutes"] = 15
    result = process_order(make_order([("P001", 10)], order_id="E2"), products, state)
    check(
        results, "a new order ID can use the released stock", result["status"] == "paid"
    )

    # ---- reservation pricing is locked until confirmation
    products, state = get_starter_products(), create_order_state()
    pending = process_order(
        make_order([("P002", 20)], status="pending", order_id="L1"), products, state
    )
    products["P002"]["price"] = 40
    paid = process_order(make_order([("P002", 20)], order_id="L1"), products, state)
    check(
        results,
        "paid total uses the price locked at the pending step",
        paid["status"] == "paid"
        and paid["subtotal"] == 500.0
        and paid["total"] == pending["total"] == 450.0,
    )
    check(
        results,
        "stock is deducted once after a price change",
        products["P002"]["stock"] == 30,
    )
    products, state = get_starter_products(), create_order_state()
    pending = process_order(
        make_order([("P002", 20)], status="pending", order_id="L2"), products, state
    )
    paid = process_order(
        make_order([("P002", 20)], order_id="L2"), products, state, apply_discount=False
    )
    check(
        results,
        "options given at payment do not change the locked total",
        paid["total"] == pending["total"],
    )
    products["P002"]["price"] = 40
    other = process_order(make_order([("P002", 1)], order_id="L3"), products, state)
    check(
        results,
        "a new order uses the new price",
        other["status"] == "paid" and other["total"] == 60.0,
    )

    # ---- reservation also locks the product name and category
    products, state = get_starter_products(), create_order_state()
    process_order(
        make_order([("P002", 2)], status="pending", order_id="N1"), products, state
    )
    products["P002"]["name"] = "Gaming Mouse"
    products["P002"]["category"] = "Gaming"
    paid = process_order(make_order([("P002", 2)], order_id="N1"), products, state)
    check(
        results,
        "confirmed order keeps the name and category from the pending step",
        paid["status"] == "paid"
        and paid["product_details"]["P002"]
        == {"name": "Mouse", "category": "Accessories"},
    )
    report = generate_sales_report([paid], products)
    check(
        results,
        "report uses the locked name and category",
        report["best_products"] == ["Mouse"]
        and report["categories"] == ["Accessories"],
    )
    other = process_order(make_order([("P002", 1)], order_id="N2"), products, state)
    check(
        results,
        "a new order uses the current name",
        other["product_details"]["P002"]["name"] == "Gaming Mouse",
    )
    # ================= EXACT CENTS EVERYWHERE (NO FLOAT ERRORS) =================
    for price, qty, subtotal in [
        (0.10, 3, 0.3),
        (1.10, 3, 3.3),
        (0.07, 100, 7.0),
        (19.99, 3, 59.97),
    ]:
        products = get_starter_products()
        products["P002"]["price"] = price
        products["P002"]["stock"] = 1000
        result = process_order(make_order([("P002", qty)]), products)
        check(
            results,
            "exact subtotal " + str(price) + " x " + str(qty),
            result["status"] == "paid" and result["subtotal"] == subtotal,
        )
    products = get_starter_products()
    products["P002"]["price"] = 0.10
    products["P003"]["price"] = 0.20
    result = process_order(make_order([("P002", 1), ("P003", 1)]), products)
    check(
        results,
        "0.10 + 0.20 gives exactly 0.30 (total 20.30 with shipping)",
        result["status"] == "paid"
        and result["subtotal"] == 0.3
        and result["total"] == 20.3,
    )
    products = get_starter_products()
    products["P002"]["price"] = 1.10
    orders = [
        make_order([("P002", 3)], "Ali", order_id="M" + str(n)) for n in range(1, 8)
    ]
    processed = [process_order(order, products) for order in orders]
    report = generate_sales_report(processed, products)
    check(
        results,
        "report adds cents exactly (7 orders of 23.30)",
        report["revenue"] == 163.1
        and report["shipping"] == 140.0
        and dict(report["customer_spending"]) == {"Ali": 163.1},
    )
    # ================= PROBLEM 1: CONFIRMATION USES THE SAVED PRICE =================
    products, state, pending = reserve_mice("S1")
    check(
        results,
        "pending order saves subtotal 500, discount 50, shipping 0, total 450",
        pending["status"] == "pending"
        and pending["subtotal"] == 500.0
        and pending["discount"] == 50.0
        and pending["shipping"] == 0.0
        and pending["total"] == 450.0,
    )
    # the catalog price changes AFTER the reservation, in many ways
    for label, new_price in [
        ("price doubles", 50),
        ("price drops to 1", 1),
        ("price becomes huge (60,000,000)", 60_000_000),
        ("price becomes 10**400", 10**400),
        ("price becomes infinity", float("inf")),
        ("price becomes NaN", float("nan")),
        ("price becomes negative", -5),
    ]:
        products, state, pending = reserve_mice("S2")
        products["P002"]["price"] = new_price
        paid = process_order(make_order([("P002", 20)], order_id="S2"), products, state)
        check(
            results,
            "confirm after catalog change: " + label,
            paid["status"] == "paid"
            and paid["subtotal"] == 500.0
            and paid["discount"] == 50.0
            and paid["shipping"] == 0.0
            and paid["total"] == 450.0
            and products["P002"]["stock"] == 30,
        )
    # options given at payment time do not change the saved price
    products, state, pending = reserve_mice("S3")
    paid = process_order(
        make_order([("P002", 20)], order_id="S3"),
        products,
        state,
        apply_discount=False,
        include_shipping=False,
        shipping_fee=999,
    )
    check(
        results,
        "options at payment time do not change the saved price",
        paid["status"] == "paid"
        and paid["discount"] == 50.0
        and paid["total"] == 450.0,
    )
    # submitting the same pending order again keeps the saved price
    products, state, pending = reserve_mice("S4")
    products["P002"]["price"] = 60_000_000
    again = process_order(
        make_order([("P002", 20)], status="pending", order_id="S4"), products, state
    )
    check(
        results,
        "pending resubmission after a price change keeps the saved total",
        again["status"] == "pending"
        and again["total"] == 450.0
        and "S4" in state["reservations"],
    )
    # the reserved stock must STILL be fulfillable
    products, state, pending = reserve_mice("S5")
    products["P002"]["price"] = 60_000_000
    products["P002"]["stock"] = 5
    paid = process_order(make_order([("P002", 20)], order_id="S5"), products, state)
    check(
        results,
        "confirmation still checks stock (stock fell below the reserved 20)",
        paid["status"] == "rejected"
        and products["P002"]["stock"] == 5
        and "S5" in state["reservations"],
    )
    products["P002"]["stock"] = 50
    paid = process_order(make_order([("P002", 20)], order_id="S5"), products, state)
    check(
        results,
        "after restocking, the same reservation can be confirmed",
        paid["status"] == "paid"
        and paid["total"] == 450.0
        and products["P002"]["stock"] == 30,
    )
    products, state, pending = reserve_mice("S6")
    del products["P002"]
    stock_before = stock_of(products)
    paid = process_order(make_order([("P002", 20)], order_id="S6"), products, state)
    check(
        results,
        "confirmation is rejected if the product was removed from the catalog",
        paid["status"] == "rejected" and stock_of(products) == stock_before,
    )
    # the saved price does NOT bypass the other rules
    products, state = get_starter_products(), create_order_state()
    state["reservation_minutes"] = -1
    process_order(
        make_order([("P002", 20)], status="pending", order_id="S7"), products, state
    )
    products["P002"]["price"] = 60_000_000
    paid = process_order(make_order([("P002", 20)], order_id="S7"), products, state)
    check(
        results,
        "saved price does not revive an expired reservation",
        paid["status"] == "rejected" and products["P002"]["stock"] == 50,
    )
    products, state, pending = reserve_mice("S8")
    products["P002"]["price"] = 10**400
    paid = process_order(make_order([("P002", 19)], order_id="S8"), products, state)
    check(
        results,
        "saved price does not allow different items",
        paid["status"] == "rejected"
        and products["P002"]["stock"] == 50
        and "S8" in state["reservations"],
    )
    products, state, pending = reserve_mice("S9")
    products["P002"]["price"] = 10**400
    other = process_order(make_order([("P002", 1)], order_id="S10"), products, state)
    paid = process_order(make_order([("P002", 20)], order_id="S9"), products, state)
    check(
        results,
        "a NEW order is still rejected for a bad catalog price",
        other["status"] == "rejected",
    )
    check(
        results,
        "...while the reserved order is confirmed at its saved price",
        paid["status"] == "paid" and paid["total"] == 450.0,
    )

    # ================= PROBLEM 2: DISCOUNTS ROUND HALF A CENT UP =================
    # (subtotal, expected discount). Each of the first group is an exact half cent.
    for subtotal, expected in [
        (200.10, 10.01),
        (200.50, 10.03),
        (201.10, 10.06),
        (205.30, 10.27),
        (500.05, 50.01),
        (1000.10, 150.02),
        (1000.30, 150.05),
        (1000.50, 150.08),
        (999.99, 100.0),
        (499.99, 25.0),
        (200.00, 10.0),
        (500.50, 50.05),
        (199.99, 0.0),
        (0.0, 0.0),
    ]:
        check(
            results,
            "discount on " + str(subtotal) + " is " + str(expected),
            calculate_discount(subtotal) == expected,
        )
    # end to end: 201.10 -> discount 10.06, shipping 20, total 211.04
    products = get_starter_products()
    products["P002"]["price"] = 201.10
    result = process_order(make_order([("P002", 1)]), products)
    check(
        results,
        "order with a half-cent discount (201.10): discount 10.06, total 211.04",
        result["status"] == "paid"
        and result["discount"] == 10.06
        and result["shipping"] == 20.0
        and result["total"] == 211.04,
    )
    products = get_starter_products()
    products["P002"]["price"] = 1000.10
    result = process_order(make_order([("P002", 1)]), products)
    check(
        results,
        "order with a half-cent discount (1000.10): discount 150.02, total 850.08",
        result["status"] == "paid"
        and result["discount"] == 150.02
        and result["shipping"] == 0.0
        and result["total"] == 850.08,
    )
    # every cent from 0.00 to 1500.00, compared with a separate whole-number calculation
    all_correct = True
    for cents in range(150001):
        if cents >= 100000:
            percentage = 15
        elif cents >= 50000:
            percentage = 10
        elif cents >= 20000:
            percentage = 5
        else:
            percentage = 0
        if calculate_discount(cents / 100) != ((cents * percentage + 50) // 100) / 100:
            all_correct = False
            break
    check(
        results,
        "every subtotal from 0.00 to 1500.00 rounds half up to the cent",
        all_correct,
    )
    # ================= SENIOR REVIEW 1: NO HIDDEN STATE, DATA STORED IN THE RESULT =================
    check(
        results,
        "no hidden global state in the module",
        not hasattr(Ecommerce, "_RESULT_DETAILS")
        and not hasattr(Ecommerce, "_ORDER_STATES"),
    )
    products = get_starter_products()
    result = process_order(make_order([("P002", 1)]), products)
    copied = dict(result)  # an identical copy of the result
    del products["P002"]  # the product leaves the catalog
    check(
        results,
        "result keeps its own product details",
        result["product_details"]["P002"]["name"] == "Mouse",
    )
    check(
        results,
        "original and copy report the same name after the product is removed",
        generate_sales_report([result], products)["best_products"] == ["Mouse"]
        and generate_sales_report([copied], products)["best_products"] == ["Mouse"],
    )
    products = get_starter_products()
    state_a, state_b = create_order_state(), create_order_state()
    process_order(
        make_order([("P001", 10)], status="pending", order_id="IND1"), products, state_a
    )
    check(
        results,
        "order states are independent",
        get_available_stock("P001", products, state_a) == 0
        and get_available_stock("P001", products, state_b) == 10,
    )
    # ================= SENIOR REVIEW: validate_order HONORS check_price =================
    order = make_order([("P002", 1)])
    bad_price = products_with("P002", "price", 10**400)
    ok, message = validate_order(order, bad_price)
    check(
        results,
        "validate_order rejects an invalid price by default",
        ok is False and "Invalid product price" in message,
    )
    ok, message = validate_order(order, bad_price, check_price=True)
    check(
        results,
        "check_price=True rejects an invalid price",
        ok is False and "Invalid product price" in message,
    )
    ok, message = validate_order(order, bad_price, check_price=False)
    check(
        results,
        "check_price=False skips only the price check",
        ok is True and message == "",
    )
    ok, message = validate_order(
        order, products_with("P002", "name", ""), check_price=False
    )
    check(
        results,
        "check_price=False still rejects a bad product name",
        ok is False and "name" in message,
    )
    ok, message = validate_order(
        order, products_with("P002", "stock", 0), check_price=False
    )
    check(
        results,
        "check_price=False still checks stock",
        ok is False and "stock" in message,
    )
    ok, message = validate_order(
        make_order([("P999", 1)]), bad_price, check_price=False
    )
    check(
        results,
        "check_price=False still rejects an unknown product",
        ok is False and "Unknown product" in message,
    )
    check(
        results,
        "check_product: invalid price found by default",
        check_product(bad_price["P002"]) == "Invalid product price",
    )
    check(
        results,
        "check_product: price check can be switched off",
        check_product(bad_price["P002"], check_price=False) == "",
    )
    # ---- report: one entry per order (pending -> paid is counted once)
    products, state = get_starter_products(), create_order_state()
    log = [
        process_order(
            make_order([("P002", 4)], status="pending", order_id="C1"), products, state
        )
    ]
    log.append(
        process_order(
            make_order([("P002", 4)], status="paid", order_id="C1"), products, state
        )
    )
    report = generate_sales_report(log, products, order_state=state)
    check(
        results,
        "pending then paid: the order is counted once, as paid",
        report["total_orders"] == 1
        and report["paid_orders"] == 1
        and report["pending_orders"] == 0,
    )
    check(
        results,
        "pending then paid: revenue and spending are counted once",
        report["revenue"] == log[1]["total"]
        and dict(report["customer_spending"]) == {"Ali": log[1]["total"]},
    )
    check(
        results,
        "pending then paid: units sold are counted once",
        dict(report["product_ranking"]) == {"P002": 4},
    )
    products, state = get_starter_products(), create_order_state()
    log = [
        process_order(
            make_order([("P002", 4)], status="pending", order_id="C2"), products, state
        )
        for _ in range(2)
    ]
    report = generate_sales_report(log, products, order_state=state)
    check(
        results,
        "the same pending order sent twice is counted once",
        report["total_orders"] == 1 and report["pending_orders"] == 1,
    )
    log.append(
        process_order(
            make_order([("P002", 4)], status="pending", order_id="C2"), products, state
        )
    )
    cancel_order("C2", state)
    report = generate_sales_report(log, products, order_state=state)
    check(
        results,
        "a cancelled pending order is not shown as pending",
        report["pending_orders"] == 0
        and report["cancelled_orders"] == 1
        and report["total_orders"] == 1,
    )
    products, state = get_starter_products(), create_order_state()
    state["reservation_minutes"] = -1
    log = [
        process_order(
            make_order([("P002", 4)], status="pending", order_id="C3"), products, state
        )
    ]
    expire_reservations(state)
    report = generate_sales_report(log, products, order_state=state)
    check(
        results,
        "an expired pending order is not shown as pending",
        report["pending_orders"] == 0 and report["expired_orders"] == 1,
    )
    products, state = get_starter_products(), create_order_state()
    log = [
        process_order(make_order([("P002", 1)], order_id="C4"), products, state),
        process_order(make_order([("P002", 1)], order_id="C4"), products, state),
    ]
    report = generate_sales_report(log, products, order_state=state)
    check(
        results,
        "a rejected duplicate is counted as a rejected attempt, not as a second order",
        report["paid_orders"] == 1
        and report["rejected_orders"] == 1
        and report["total_orders"] == 2,
    )

    # ---- the reservation belongs to its customer
    products, state, pending = reserve_mice("K1")
    stock_before = stock_of(products)
    paid = process_order(
        make_order([("P002", 20)], customer="Sara", order_id="K1"), products, state
    )
    check(
        results,
        "another customer cannot pay for someone else's reservation",
        paid["status"] == "rejected"
        and "customer" in paid["reason"]
        and stock_of(products) == stock_before
        and "K1" in state["reservations"],
    )
    again = process_order(
        make_order([("P002", 20)], customer="Sara", status="pending", order_id="K1"),
        products,
        state,
    )
    check(
        results,
        "another customer cannot resubmit someone else's pending order",
        again["status"] == "rejected",
    )
    paid = process_order(
        make_order([("P002", 20)], customer="Ali", order_id="K1"), products, state
    )
    check(
        results,
        "the real owner can still pay after the other customer was refused",
        paid["status"] == "paid" and products["P002"]["stock"] == 30,
    )
    products, state, pending = reserve_mice("K2")
    paid = process_order(
        make_order([("P002", 20)], customer="  ALI ", order_id="K2"), products, state
    )
    check(
        results,
        "customer names match ignoring capital letters and spaces",
        paid["status"] == "paid",
    )
    report = report_for(
        [
            make_order([("P002", 2)], customer="Ali", order_id="K3"),
            make_order([("P002", 2)], customer="ali", order_id="K4"),
        ]
    )
    check(
        results,
        "Ali and ali are one customer in the report",
        report["unique_customers"] == ["Ali"]
        and len(report["customer_spending"]) == 1
        and report["customer_spending"][0][0] == "Ali",
    )

    # ---- four tests the senior asked for
    check(
        results,
        "quantity True is rejected",
        rejected_safely(make_order([("P002", True)])),
    )
    check(
        results,
        "quantity False is rejected",
        rejected_safely(make_order([("P002", False)])),
    )
    products, state = get_starter_products(), create_order_state()
    first = process_order(make_order([("P002", 2)], order_id="D1"), products, state)
    second = process_order(make_order([("P002", 2)], order_id="D1"), products, state)
    check(
        results,
        "duplicate paid order is rejected using order_state only (no processed_order_ids)",
        first["status"] == "paid"
        and second["status"] == "rejected"
        and "already" in second["reason"]
        and products["P002"]["stock"] == 48,
    )
    report = report_for([make_order([("P002", 2)], status="pending", order_id="D2")])
    check(
        results,
        "a pending order does not count as customer spending",
        report["customer_spending"] == []
        and report["top_customers"] == []
        and report["unique_customers"] == ["Ali"],
    )
    products, state = get_starter_products(), create_order_state()
    process_order(
        make_order([("P001", 10)], status="pending", order_id="D3"), products, state
    )
    other = process_order(
        make_order([("P001", 1)], customer="Sara", order_id="D4"), products, state
    )
    paid = process_order(make_order([("P001", 10)], order_id="D3"), products, state)
    check(
        results,
        "a reservation is not counted against itself (all 10 laptops reserved, then paid)",
        other["status"] == "rejected"
        and paid["status"] == "paid"
        and products["P001"]["stock"] == 0,
    )

    # ---- a product removed from the catalog releases its reservation
    products, state, pending = reserve_mice("X1")
    del products["P002"]
    process_order(make_order([("P003", 1)], order_id="X2"), products, state)
    check(
        results,
        "a reservation for a removed product is released",
        "X1" not in state["reservations"],
    )
    products["P002"] = get_starter_products()["P002"]
    big = process_order(
        make_order([("P002", 50)], customer="Sara", order_id="X3"), products, state
    )
    check(
        results,
        "the released stock is not blocked if the product comes back",
        big["status"] == "paid",
    )

    # ---- documented rule: computed float prices with extra decimals are rejected
    check(
        results,
        "price 0.1 + 0.2 (0.30000000000000004) is rejected by the 2-decimal rule",
        rejected_safely_with_price(0.1 + 0.2),
    )
    check(
        results,
        "price 0.30 typed directly is accepted",
        not rejected_safely_with_price(0.30),
    )

    # ---- show the results
    for name, passed in results:
        print("PASS" if passed else "FAIL", "-", name)
    failed = [name for name, passed in results if not passed]
    print(
        "\n"
        + str(len(results) - len(failed))
        + " of "
        + str(len(results))
        + " tests passed"
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()
