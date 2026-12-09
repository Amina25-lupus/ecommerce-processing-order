from Ecommerce import (get_starter_orders, get_starter_products,create_order_state,
                          generate_sales_report, process_order, cancel_order, confirm_order,
                          expire_reservations, get_available_stock)

def make_order(items, customer="Ali", status="paid", order_id="T1"):
    """items is a list of (product_id, quantity) pairs."""
    return {"order_id": order_id, "customer": customer, "payment_status": status,
            "items": [{"product_id": p, "quantity": q} for p, q in items]}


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

def report_for(orders, limit=5):
    products = get_starter_products()
    processed = [process_order(order, products) for order in orders]
    return generate_sales_report(processed, products, limit)

def check(results, name, passed):
    results.append((name, passed))

def run_tests():
    results = []
    # ---- normal case: the starter data
    products = get_starter_products()
    processed = [process_order(o, products) for o in get_starter_orders()]
    report = generate_sales_report(processed, products)
    check(results, "starter order totals", [r["total"] for r in processed] == [1062.5, 447.5, 145.0])
    check(results, "pending order keeps stock", [products[k]["stock"] for k in sorted(products)] == [9, 48, 18, 14])
    check(results, "revenue counts only paid orders", report["revenue"] == 1510.0)
    # ---- edge cases 1-6: each bad order must be rejected with stock unchanged
    check(results, "unknown product ID", rejected_safely(make_order([("P999", 1)])))
    check(results, "valid item + unknown item", rejected_safely(make_order([("P002", 1), ("P999", 1)])))
    check(results, "zero quantity", rejected_safely(make_order([("P002", 0)])))
    for qty in (-1, -5):
        check(results, "negative quantity " + str(qty), rejected_safely(make_order([("P002", qty)])))
    check(results, "quantity greater than stock", rejected_safely(make_order([("P001", 11)])))
    check(results, "same product on 2 lines (6+6 > 10)", rejected_safely(make_order([("P001", 6), ("P001", 6)])))
    check(results, "order with no items", rejected_safely(make_order([])))
    for status in ("refunded", "", None, ["paid"]):
        check(results, "invalid payment status " + str(status), rejected_safely(make_order([("P002", 1)], status=status)))
    for bad in (None, "junk", 5, {}):
        check(results, "garbage order " + str(bad), rejected_safely(bad))
    # ---- boundary: ordering exactly the remaining stock is allowed
    products = get_starter_products()
    result = process_order(make_order([("P001", 10)]), products)
    check(results, "exact remaining stock accepted", result["status"] == "paid" and products["P001"]["stock"] == 0)

        # ---- oversized numbers: must be rejected, never crash, stock unchanged
    one_mouse = make_order([("P002", 1)])
    for label, bad_price in [("10**400", 10**400), ("1e308", 1e308), ("inf", float("inf")),
                             ("nan", float("nan")), ("just over limit", 1_000_000_001)]:
        check(results, "oversized product price " + label,
              oversized_rejected_safely(one_mouse, products_with("P002", "price", bad_price)))
    check(results, "huge quantity 10**400",
          oversized_rejected_safely(make_order([("P002", 10**400)]), get_starter_products()))
    check(results, "subtotal over the limit",
          oversized_rejected_safely(make_order([("P002", 2)]),
                                    products_with("P002", "price", 1_000_000_000)))
    for label, bad_fee in [("10**400", 10**400), ("inf", float("inf")), ("just over limit", 1_000_000_001)]:
        check(results, "oversized shipping fee " + label,
              oversized_rejected_safely(one_mouse, get_starter_products(), shipping_fee=bad_fee))
        check(results, "oversized free shipping threshold " + label,
              oversized_rejected_safely(one_mouse, get_starter_products(), free_shipping_threshold=bad_fee))
    # a pending order with an oversized price must not create a reservation
    state = create_order_state()
    pending_big = make_order([("P002", 1)], status="pending", order_id="BIG1")
    process_order(pending_big, products_with("P002", "price", 10**400), state)
    check(results, "oversized pending order reserves nothing", state["reservations"] == {})
    # boundary: a price exactly at the limit is still allowed
    products = products_with("P002", "price", 1_000_000_000)
    result = process_order(one_mouse, products)
    check(results, "price exactly at the limit is accepted",
          result["status"] == "paid" and products["P002"]["stock"] == 49)
    # ---- edge cases 7-8: empty products dictionary, empty orders list
    processed = [process_order(o, {}) for o in get_starter_orders()]
    report = generate_sales_report(processed, {})
    check(results, "empty products: all rejected", report["rejected_orders"] == 3 and report["revenue"] == 0)
    report = report_for([])
    check(results, "empty orders list", report["total_orders"] == 0 and report["top_customers"] == []
          and report["best_products"] == [] and report["revenue"] == 0)
    # ---- edge case 9: multiple orders from the same customer
    report = report_for([make_order([("P002", 2)], "Ali", order_id="A1"),
                         make_order([("P003", 1)], "Ali", order_id="A2"),
                         make_order([("P002", 1)], "Sara", order_id="S1")])
    check(results, "same customer spending added up", dict(report["customer_spending"]) == {"Ali": 165.0, "Sara": 45.0})
    check(results, "same customer counted once", report["unique_customers"] == ["Ali", "Sara"] and report["top_customers"] == ["Ali"])
    # ---- edge case 10: ties
    report = report_for([make_order([("P002", 2), ("P003", 2)])])
    check(results, "tie in top-selling products", sorted(report["best_products"]) == ["Keyboard", "Mouse"])
    report = report_for([make_order([("P002", 2)], "Zed", order_id="Z1"), make_order([("P002", 2)], "Amy", order_id="A1")])
    check(results, "tie between top customers", sorted(report["top_customers"]) == ["Amy", "Zed"])
    # ---- edge case 11: low stock
    check(results, "no low-stock products", report_for([])["low_stock"] == [])
    check(results, "low stock after a big sale", report_for([make_order([("P001", 6)])])["low_stock"] == [("Laptop", 4)])
    check(results, "stock equal to the limit counts as low", report_for([], 10)["low_stock"] == [("Laptop", 10)])
    # ---- business rules: (quantity of Mouse, expected discount, expected shipping)
    for qty, discount, shipping in [(7, 0, 20), (8, 10, 20), (19, 23.75, 20), (20, 50, 0), (39, 97.5, 0), (40, 150, 0)]:
        result = process_order(make_order([("P002", qty)]), get_starter_products())
        check(results, "discount/shipping at " + str(qty * 25), result["discount"] == discount and result["shipping"] == shipping)
    # ---- options (**kwargs) and duplicate orders
    first = get_starter_orders()[0]
    result = process_order(first, get_starter_products(), apply_discount=False, include_shipping=False)
    check(results, "options switch off discount and shipping", result["total"] == 1250)
    result = process_order(first, get_starter_products(), apply_discont=False)
    check(results, "misspelled option is rejected", result["status"] == "rejected")
    products, seen = get_starter_products(), set()
    order = make_order([("P002", 2)], order_id="D1")
    process_order(order, products, processed_order_ids=seen)
    second = process_order(order, products, processed_order_ids=seen)
    check(results, "duplicate order reduces stock once", second["status"] == "rejected" and products["P002"]["stock"] == 48)

        # ---- reservation lifecycle: pending orders reserve stock
    products, state = get_starter_products(), create_order_state()
    result = process_order(make_order([("P001", 4)], status="pending", order_id="R1"), products, state)
    check(results, "pending order creates a reservation",
          result["status"] == "pending" and "R1" in state["reservations"]
          and products["P001"]["stock"] == 10 and get_available_stock("P001", products, state) == 6)
    expiry = state["reservations"]["R1"]["expires_at"]
    process_order(make_order([("P001", 4)], status="pending", order_id="R1"), products, state)
    check(results, "same pending order twice: no double reservation, expiry not extended",
          get_available_stock("P001", products, state) == 6
          and state["reservations"]["R1"]["expires_at"] == expiry)
    result = process_order(make_order([("P001", 7)], status="pending", order_id="R1"), products, state)
    check(results, "pending resubmitted with different items is rejected",
          result["status"] == "rejected" and state["reservations"]["R1"]["items"] == {"P001": 4})
    result = process_order(make_order([("P001", 7)], order_id="R1"), products, state)
    check(results, "paying with different items is rejected",
          result["status"] == "rejected" and products["P001"]["stock"] == 10 and "R1" in state["reservations"])
    result = process_order(make_order([("P001", 7)], order_id="R2"), products, state)
    check(results, "reserved stock is not available to another order", result["status"] == "rejected")
    result = process_order(make_order([("P001", 4)], order_id="R1"), products, state)
    check(results, "paying the pending order confirms it and deducts stock once",
          result["status"] == "paid" and products["P001"]["stock"] == 6 and state["reservations"] == {})
    result = process_order(make_order([("P001", 4)], order_id="R1"), products, state)
    check(results, "confirmed order cannot be paid twice",
          result["status"] == "rejected" and products["P001"]["stock"] == 6)
    products, state = get_starter_products(), create_order_state()
    process_order(make_order([("P001", 3)], status="pending", order_id="C1"), products, state)
    check(results, "confirm_order works once", confirm_order("C1", products, state) is True
          and products["P001"]["stock"] == 7)
    check(results, "confirm_order a second time fails", confirm_order("C1", products, state) is False
          and products["P001"]["stock"] == 7)
    # cancellation
    products, state = get_starter_products(), create_order_state()
    process_order(make_order([("P001", 10)], status="pending", order_id="X1"), products, state)
    result = process_order(make_order([("P001", 1)], order_id="X2"), products, state)
    check(results, "a pending order can hold all the stock", result["status"] == "rejected")
    check(results, "cancel_order releases the reservation",
          cancel_order("X1", state) is True and get_available_stock("P001", products, state) == 10)
    check(results, "cancelling twice fails", cancel_order("X1", state) is False)
    result = process_order(make_order([("P001", 10)], order_id="X1"), products, state)
    check(results, "cancelled order cannot be paid", result["status"] == "rejected"
          and products["P001"]["stock"] == 10 and confirm_order("X1", products, state) is False)
    result = process_order(make_order([("P001", 1)], order_id="X2"), products, state)
    check(results, "released stock can be bought by another order", result["status"] == "paid")
    # expiry (a negative reservation time makes the reservation expire at once)
    products, state = get_starter_products(), create_order_state()
    state["reservation_minutes"] = -1
    process_order(make_order([("P001", 10)], status="pending", order_id="E1"), products, state)
    check(results, "expire_reservations returns the expired order",
          expire_reservations(state) == ["E1"] and state["reservations"] == {})
    check(results, "expired reservation releases the stock", get_available_stock("P001", products, state) == 10)
    result = process_order(make_order([("P001", 10)], order_id="E1"), products, state)
    check(results, "expired order cannot be paid", result["status"] == "rejected" and products["P001"]["stock"] == 10)
    result = process_order(make_order([("P001", 10)], status="pending", order_id="E1"), products, state)
    check(results, "expired order cannot be reserved again", result["status"] == "rejected" and state["reservations"] == {})
    state["reservation_minutes"] = 15
    result = process_order(make_order([("P001", 10)], order_id="E2"), products, state)
    check(results, "a new order ID can use the released stock", result["status"] == "paid")

        # ---- reservation pricing is locked until confirmation
    products, state = get_starter_products(), create_order_state()
    pending = process_order(make_order([("P002", 20)], status="pending", order_id="L1"), products, state)
    products["P002"]["price"] = 40
    paid = process_order(make_order([("P002", 20)], order_id="L1"), products, state)
    check(results, "paid total uses the price locked at the pending step",
          paid["status"] == "paid" and paid["subtotal"] == 500.0 and paid["total"] == pending["total"] == 450.0)
    check(results, "stock is deducted once after a price change", products["P002"]["stock"] == 30)
    products, state = get_starter_products(), create_order_state()
    pending = process_order(make_order([("P002", 20)], status="pending", order_id="L2"), products, state)
    paid = process_order(make_order([("P002", 20)], order_id="L2"), products, state, apply_discount=False)
    check(results, "options given at payment do not change the locked total", paid["total"] == pending["total"])
    products["P002"]["price"] = 40
    other = process_order(make_order([("P002", 1)], order_id="L3"), products, state)
    check(results, "a new order uses the new price", other["status"] == "paid" and other["total"] == 60.0)

        # ---- reservation also locks the product name and category
    products, state = get_starter_products(), create_order_state()
    process_order(make_order([("P002", 2)], status="pending", order_id="N1"), products, state)
    products["P002"]["name"] = "Gaming Mouse"
    products["P002"]["category"] = "Gaming"
    paid = process_order(make_order([("P002", 2)], order_id="N1"), products, state)
    check(results, "confirmed order keeps the name and category from the pending step",
          paid["status"] == "paid"
          and paid["product_details"]["P002"] == {"name": "Mouse", "category": "Accessories"})
    report = generate_sales_report([paid], products)
    check(results, "report uses the locked name and category",
          report["best_products"] == ["Mouse"] and report["categories"] == ["Accessories"])
    other = process_order(make_order([("P002", 1)], order_id="N2"), products, state)
    check(results, "a new order uses the current name",
          other["product_details"]["P002"]["name"] == "Gaming Mouse")
    # ---- show the results
    for name, passed in results:
        print("PASS" if passed else "FAIL", "-", name)
    failed = [name for name, passed in results if not passed]
    print("\n" + str(len(results) - len(failed)) + " of " + str(len(results)) + " tests passed")
    if failed:
        raise SystemExit(1)

if __name__=='__main__':
    run_tests()