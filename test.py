from Ecommerce import (get_starter_orders, get_starter_products,
                          generate_sales_report, process_order)

def make_order(items, customer="Ali", status="paid", order_id="T1"):
    """items is a list of (product_id, quantity) pairs."""
    return {"order_id": order_id, "customer": customer, "payment_status": status,
            "items": [{"product_id": p, "quantity": q} for p, q in items]}

def rejected_safely(order):
    """True if the order is rejected AND no stock changed."""
    products = get_starter_products()
    result = process_order(order, products)
    return result["status"] == "rejected" and products == get_starter_products()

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
    # ---- show the results
    for name, passed in results:
        print("PASS" if passed else "FAIL", "-", name)
    failed = [name for name, passed in results if not passed]
    print("\n" + str(len(results) - len(failed)) + " of " + str(len(results)) + " tests passed")
    if failed:
        raise SystemExit(1)

if __name__=='__main__':
    run_tests()