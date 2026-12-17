# E-COMMERCE ORDER PROCESSING SYSTEM
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
DEFAULT_CURRENCY = "$"
CENT = Decimal("0.01")
MAX_AMOUNT = 1_000_000_000


"""pending orders reserve stock for 15 minutes, that cancel or expiry releases it, and that expired or cancelled IDs can't be reused."""

def create_order_state():
    return {
        "processed": set(),
        "reservations": {},
        "reservation_minutes": 15,
        "expired": set(),
        "cancelled": set(),
    }


def cancel_order(order_id, order_state):

    expire_reservations(order_state)

    reservations = order_state["reservations"]

    if order_id not in reservations:
        return False

    del reservations[order_id]

    order_state.setdefault("cancelled", set()).add(order_id)

    return True
# 1. STARTER DATA
def get_starter_products():
    """Return a fresh product dictionary."""

    return {
        "P001": {
            "name": "Laptop",
            "price": 1200,
            "category": "Electronics",
            "stock": 10
        },
        "P002": {
            "name": "Mouse",
            "price": 25,
            "category": "Accessories",
            "stock": 50
        },
        "P003": {
            "name": "Keyboard",
            "price": 75,
            "category": "Accessories",
            "stock": 20
        },
        "P004": {
            "name": "Monitor",
            "price": 300,
            "category": "Electronics",
            "stock": 15
        }
    }


def get_starter_orders():

    return [
        {
            "order_id": "ORD001",
            "customer": "Ali",
            "items": [
                {"product_id": "P001", "quantity": 1},
                {"product_id": "P002", "quantity": 2}
            ],
            "payment_status": "paid"
        },
        {
            "order_id": "ORD002",
            "customer": "Ahmed",
            "items": [
                {"product_id": "P003", "quantity": 2},
                {"product_id": "P004", "quantity": 1}
            ],
            "payment_status": "paid"
        },
        {
            "order_id": "ORD003",
            "customer": "Ali",
            "items": [
                {"product_id": "P002", "quantity": 5}
            ],
            "payment_status": "pending"
        }
    ]

# 2. HELPER FUNCTIONS

def to_decimal(value):
    return Decimal(str(value))


def round_cents(amount):
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def add_amounts(*amounts):
    total = Decimal("0")
    for amount in amounts:
        total += to_decimal(amount)
    return total

def money_sum(*amounts):
    return float(round_cents(add_amounts(*amounts)))


def calculate_total(subtotal, *adjustments):
    return money_sum(subtotal, *adjustments)


def clean_text(value):
    

    if isinstance(value, str) and value.strip():
        return value.strip()

    return "UNKNOWN"


def merge_items(order):

    requested_items = {}

    for item in order["items"]:

        product_id = item["product_id"]

        requested_items[product_id] = (
            requested_items.get(product_id, 0) + item["quantity"]
        )

    return requested_items

# 3. VALIDATION

def is_valid_amount(value):

    if isinstance(value, bool):
        return False

    if not isinstance(value, (int, float)):
        return False

    if value < 0 or value > MAX_AMOUNT:
        return False

    if value != value or abs(value) == float("inf"):
        return False

    try:
        return round(value, 2) == value
    except (OverflowError, ValueError):
        return False


def check_product(product , check_price=True):
    """Return "" if the product record is fine, otherwise the problem."""

    if not isinstance(product, dict):
        return "Invalid product data"

    if not isinstance(product.get("name"), str) or not product["name"].strip():
        return "Invalid product name"

    if not isinstance(product.get("category"), str) or not product["category"].strip():
        return "Invalid product category"

    if check_price and not is_valid_amount(product.get("price")):
        return "Invalid product price"

    stock = product.get("stock")

    if (
        isinstance(stock, bool)
        or not isinstance(stock, int)
        or stock < 0
    ):
        return "Invalid product stock"

    return ""


def is_valid_stock_limit(value):
    """Check whether the low-stock limit is a non-negative integer."""

    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and value >= 0
    )


def validate_order(order, products,check_price=True):

    if not isinstance(order, dict):
        return False, "Invalid order format"

    if not isinstance(products, dict) or not products:
        return False, "No products available"

    # Required order fields
    required_fields = {
        "order_id",
        "customer",
        "items",
        "payment_status"
    }

    missing = required_fields - set(order)

    if missing:
        return False, "Missing fields: " + ", ".join(sorted(missing))

    order_id = order["order_id"]
    customer = order["customer"]
    items = order["items"]
    payment_status = order["payment_status"]

    if not isinstance(order_id, str) or not order_id.strip():
        return False, "Invalid order ID"

    if not isinstance(customer, str) or not customer.strip():
        return False, "Invalid customer"

    if payment_status not in ("paid", "pending"):
        return False, "Invalid payment status"

    if not isinstance(items, list) or not items:
        return False, "Order has no items"

    requested_quantities = {}

    for item in items:

        if not isinstance(item, dict):
            return False, "Invalid item format"

        if "product_id" not in item or "quantity" not in item:
            return False, "Missing product ID or quantity"

        product_id = item["product_id"]
        quantity = item["quantity"]

        if not isinstance(product_id, str):
            return False, "Invalid product ID"

        if product_id not in products:
            return False, "Unknown product: " + product_id

        if isinstance(quantity, bool) or not isinstance(quantity, int):
            return False, "Quantity must be an integer"

        if quantity <= 0:
            return False, "Quantity must be positive"

        # Combine duplicate product IDs
        requested_quantities[product_id] = (
            requested_quantities.get(product_id, 0) + quantity
        )

    for product_id, quantity in requested_quantities.items():

        problem = check_product(products[product_id], check_price)

        if problem:
            return False, problem + " for " + product_id

        if quantity > products[product_id]["stock"]:
            return False, "Insufficient stock for " + product_id

    return True, ""

# 4. CALCULATIONS
def calculate_subtotal(order, products):

    subtotal = Decimal("0")

    for item in order["items"]:

        price = products[item["product_id"]]["price"]
        quantity = item["quantity"]

        if not is_valid_amount(price):
            raise ValueError("Invalid product price")

        # Decimal gives exact cents: 0.10 * 3 is 0.30, not 0.30000000000000004
        line_total = to_decimal(price) * quantity

        if line_total > MAX_AMOUNT:
            raise ValueError("Order amount is too large")

        subtotal += line_total

        if subtotal > MAX_AMOUNT:
            raise ValueError("Subtotal is too large")

    return float(round_cents(subtotal))


def calculate_discount(subtotal):

    if not is_valid_amount(subtotal):
        raise ValueError("Invalid subtotal")

    if subtotal >= 1000:
        percentage = 15

    elif subtotal >= 500:
        percentage = 10

    elif subtotal >= 200:
        percentage = 5

    else:
        percentage = 0

    discount = to_decimal(subtotal) * percentage / 100

    return float(round_cents(discount))


def calculate_shipping(
    subtotal,
    include_shipping=True,
    free_shipping_threshold=500,
    shipping_fee=20
):

    if not is_valid_amount(subtotal):
        raise ValueError("Invalid subtotal")

    if not is_valid_amount(free_shipping_threshold):
        raise ValueError("Invalid free shipping threshold")

    if not is_valid_amount(shipping_fee):
        raise ValueError("Invalid shipping fee")

    if not include_shipping:
        return 0.0

    if subtotal >= free_shipping_threshold:
        return 0.0

    return float(round_cents(to_decimal(shipping_fee)))

def calculate_order_amounts(
    order,
    products,
    apply_discount,
    include_shipping,
    free_shipping_threshold,
    shipping_fee
):
    

    subtotal = calculate_subtotal(order, products)

    if not is_valid_amount(subtotal):
        raise ValueError("Invalid calculated subtotal")

    discount = calculate_discount(subtotal) if apply_discount else 0.0

    if not is_valid_amount(discount):
        raise ValueError("Invalid calculated discount")

    shipping = calculate_shipping(
        subtotal,
        include_shipping,
        free_shipping_threshold,
        shipping_fee
    )

    if not is_valid_amount(shipping):
        raise ValueError("Invalid calculated shipping")

    total = calculate_total(subtotal, -discount, shipping)

    if not is_valid_amount(total):
        raise ValueError("Invalid calculated total")

    return subtotal, discount, shipping, total

def expire_reservations(order_state):
    current_time = datetime.now(timezone.utc)

    reservations = order_state["reservations"]

    expired_orders = []

    for order_id, reservation in reservations.items():

        if current_time >= reservation["expires_at"]:
            expired_orders.append(order_id)

    for order_id in expired_orders:
        del reservations[order_id]
        order_state.setdefault("expired", set()).add(order_id)

    return expired_orders

def confirm_order(order_id, products, order_state, processed_order_ids=None):

    # First, remove expired reservations.
    expire_reservations(order_state)

    reservations = order_state["reservations"]
    processed = order_state["processed"]

    # Check whether this order was already processed.
    if order_id in processed:
        return False

    if processed_order_ids is not None:
        if order_id in processed_order_ids:
            return False

    # Check whether an active reservation exists.
    if order_id not in reservations:
        return False

    reservation = reservations[order_id]
    reserved_items = reservation["items"]

    # Verify that the products still exist and stock is sufficient.
    for product_id, quantity in reserved_items.items():

        if product_id not in products:
            return False

        if quantity > products[product_id]["stock"]:
            return False

    # Deduct actual stock.
    for product_id, quantity in reserved_items.items():

        products[product_id]["stock"] -= quantity

    # Remove the reservation.
    del reservations[order_id]

    # Mark the order as processed.
    processed.add(order_id)

    if processed_order_ids is not None:
        processed_order_ids.add(order_id)

    return True

def get_reserved_stock(order_state, exclude_order_id=None):

    reserved_stock = {}

    for order_id, reservation in order_state["reservations"].items():

        if order_id == exclude_order_id:
            continue

        for product_id, quantity in reservation["items"].items():

            reserved_stock[product_id] = (
                reserved_stock.get(product_id, 0) + quantity
            )

    return reserved_stock

def get_available_stock(product_id, products, order_state):

    expire_reservations(order_state)

    reserved_stock = get_reserved_stock(order_state)

    actual_stock = products[product_id]["stock"]

    reserved_quantity = reserved_stock.get(product_id, 0)

    return actual_stock - reserved_quantity

# 5. PROCESS ONE ORDER
def process_order(order, products, order_state=None, **options):

    apply_discount = options.get("apply_discount", True)
    include_shipping = options.get("include_shipping", True)

    if order_state is None:
        order_state = create_order_state()


    free_shipping_threshold = options.get(
        "free_shipping_threshold", 500
    )

    shipping_fee = options.get("shipping_fee", 20)

    allowed_options = {
        "apply_discount",
        "include_shipping",
        "free_shipping_threshold",
        "shipping_fee",
        "processed_order_ids"
    }

    unknown_options = set(options) - allowed_options

    result = {
        "order_id": "UNKNOWN",
        "customer": None,
        "status": "rejected",
        "reason": "",
        "items": {},
        "subtotal": 0.0,
        "discount": 0.0,
        "shipping": 0.0,
        "total": 0.0,
        "product_details": {},
        "customer_valid" : False
    }

    if not isinstance(order, dict):
        result["reason"] = "Invalid order format"
        return result

    order_id = order.get("order_id")
    customer = order.get("customer")

    valid_order_id = (
        isinstance(order_id, str) and bool(order_id.strip())
    )
    
    valid_customer = (
        isinstance(customer, str) and bool(customer.strip())
    )

    result['customer_valid'] = valid_customer


    if valid_order_id:
        result["order_id"] = order_id.strip()

    if valid_customer:
        result["customer"] = customer.strip()

    if unknown_options:
        result["reason"] = (
            "Unknown options: " + ", ".join(sorted(unknown_options))
        )
        return result

    if not isinstance(apply_discount, bool):
        result["reason"] = "apply_discount must be Boolean"
        return result

    if not isinstance(include_shipping, bool):
        result["reason"] = "include_shipping must be Boolean"
        return result

    if not is_valid_amount(free_shipping_threshold):
        result["reason"] = "Invalid free shipping threshold"
        return result

    if not is_valid_amount(shipping_fee):
        result["reason"] = "Invalid shipping fee"
        return result

    processed_order_ids = options.get("processed_order_ids")

    if processed_order_ids is not None:

        if not isinstance(processed_order_ids, set):
            result["reason"] = "processed_order_ids must be a set"
            return result

    if not isinstance(products, dict) or not products:
        result["reason"] = "No products available"
        return result



    if (
    not isinstance(order_state, dict)
    or not isinstance(order_state.get("processed"), set)
    or not isinstance(order_state.get("reservations"), dict)
):
        result["reason"] = "Invalid order state"
        return result

    processed = order_state["processed"]
    reservations = order_state["reservations"]
    expire_reservations(order_state)
    normalized_id = result["order_id"]

    external_ids = set()

    if processed_order_ids is not None:

        external_ids = {
            value.strip()
            for value in processed_order_ids
            if isinstance(value, str)
        }

    if normalized_id in processed or normalized_id in external_ids:

        result["reason"] = "Order has already been processed"
        return result

    existing = reservations.get(normalized_id)
    locked = (
        existing is not None
        and "pricing" in existing
    )

    is_valid, message = validate_order(
        order, products, check_price=not locked
    )


    if not is_valid:
        result["reason"] = message
        return result

    if normalized_id in order_state.get("expired", set()):
        result["reason"] = "Reservation expired. Place a new order"
        return result

    if normalized_id in order_state.get("cancelled", set()):
        result["reason"] = "Order was cancelled"
        return result
    
    requested_items = merge_items(order)

    # existing = reservations.get(normalized_id)
    if (existing is not None
        and existing["items"] != requested_items):
        result["reason"] = "Order items differ from the reserved items"
        return result
     
    reserved_stock = get_reserved_stock(
    order_state,
    exclude_order_id=normalized_id
)

    for product_id, quantity in requested_items.items():

        available_stock = (
            products[product_id]["stock"]
            - reserved_stock.get(product_id, 0)
        )

        if quantity > available_stock:

            result["reason"] = (
                "Insufficient stock for " + product_id
            )
            return result

    if locked:
        # Use the amounts saved when the order was first reserved.
        saved = existing["pricing"]
        subtotal = saved["subtotal"]
        discount = saved["discount"]
        shipping = saved["shipping"]
        total = saved["total"]

    else:
        
        try:
            subtotal = calculate_subtotal(order, products)

            if not is_valid_amount(subtotal):
                raise ValueError("Invalid calculated subtotal")

            discount = (
            calculate_discount(subtotal)
            if apply_discount
            else 0.0
    )

            if not is_valid_amount(discount):
                raise ValueError("Invalid calculated discount")

            shipping = calculate_shipping(
            subtotal,
            include_shipping,
            free_shipping_threshold,
            shipping_fee
    )

            if not is_valid_amount(shipping):
                raise ValueError("Invalid calculated shipping")

            total = calculate_total(
            subtotal,
            -discount,
            shipping
    )

            if not is_valid_amount(total):
                raise ValueError("Invalid calculated total")

        except (ValueError, ArithmeticError):
            result["reason"] = "Invalid or oversized monetary amount"
            return result

    

        if not all(
            is_valid_amount(amount)
            for amount in (discount, shipping, total)
    ):
            result["reason"] = "Invalid calculated amount"
            return result

    if existing is not None and "pricing" in existing:
        saved = existing["pricing"]
        subtotal = saved["subtotal"]
        discount = saved["discount"]
        shipping = saved["shipping"]
        total = saved["total"]

    result["items"] = requested_items

    result["product_details"] = {
    pid: {"name": products[pid]["name"], "category": products[pid]["category"]}
    for pid in requested_items
}
    if existing is not None and "product_details" in existing:
        result["product_details"] = existing["product_details"]
        
    result["subtotal"] = float(round_cents(to_decimal(subtotal)))
    result["discount"] = float(round_cents(to_decimal(discount)))
    result["shipping"] = float(round_cents(to_decimal(shipping)))
    result["total"] = float(round_cents(to_decimal(total)))

    product_details = result.get("product_details", {})
   

    
    if order["payment_status"] == "pending":

        result["status"] = "pending"
        result["reason"] = "Payment is pending"


        if existing is None:
            current_time = datetime.now(timezone.utc)
            expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=order_state["reservation_minutes"])
        )
            reservations[normalized_id] = {
                "items": requested_items.copy(),
                 "product_details": {
                    pid: dict(details)
                    for pid, details in result["product_details"].items()
                },
                "pricing": {
                    "subtotal": float(round_cents(to_decimal(subtotal))),
                    "discount": float(round_cents(to_decimal(discount))),
                    "shipping": float(round_cents(to_decimal(shipping))),
                    "total": float(round_cents(to_decimal(total)))
                },
                "created_at": current_time,
                "expires_at": current_time + timedelta(
                    minutes=order_state["reservation_minutes"]
                )
            }

        else:
            expires_at = existing["expires_at"]


        
        return result  


    if order["payment_status"] == "paid":

        if normalized_id in reservations:

            confirmed = confirm_order(
            normalized_id,
            products,
            order_state,
            processed_order_ids
        )

            if not confirmed:
                result["reason"] = "Reservation expired or could not be confirmed"
                return result

        else:

            for product_id, quantity in requested_items.items():

                products[product_id]["stock"] -= quantity

            processed.add(normalized_id)

            if processed_order_ids is not None:
                processed_order_ids.add(normalized_id)

        result["status"] = "paid"
        result["reason"] = "Order processed successfully"

    return result

# 6. FILTER ORDERS
def filter_by_status(processed_orders, status):

    return [
        order
        for order in processed_orders
        if order["status"] == status
    ]


# 7. CUSTOMER REPORT
def generate_customer_report(processed_orders):

    spending = {}

    for order in processed_orders:

        if order["status"] != "paid":
            continue

        customer = order["customer"]

        spending[customer] =money_sum(spending.get(customer, 0), order["total"])

    ranking = sorted(
        spending.items(),
        key=lambda customer: customer[1],
        reverse=True
    )

    unique_customers = set()

    for order in processed_orders:

        if order["status"] == "rejected":
            continue

        

        if order.get("customer_valid",order['customer'] is not None):
            unique_customers.add(order["customer"])

    unique_customers = sorted(unique_customers)

    top_customers = []

    if ranking:

        highest_spending = ranking[0][1]

        top_customers = [
            customer
            for customer, amount in ranking
            if amount == highest_spending
        ]

    return {
        "spending": spending,
        "ranking": ranking,
        "top_customers": top_customers,
        "unique_customers": unique_customers
    }
# 8. PRODUCT REPORT
def generate_product_report(
    processed_orders,
    products,
    low_stock_limit=5
):

    if not is_valid_stock_limit(low_stock_limit):
        raise ValueError(
            "low_stock_limit must be a non-negative integer"
        )

    units_sold = {}
    product_details = {}

    paid_orders = filter_by_status(processed_orders, "paid")

    for order in paid_orders:

        
        snapshots = order.get('product_details',{})

        for product_id, quantity in order["items"].items():

            units_sold[product_id] = (
                units_sold.get(product_id, 0) + quantity
            )

            # Prefer the saved product information
            if product_id in snapshots:
                product_details[product_id] = snapshots[product_id]

            elif product_id in products:

                product_details[product_id] = {
                    "name": products[product_id].get(
                        "name", "Unknown product"
                    ),
                    "category": products[product_id].get(
                        "category", "Unknown category"
                    )
                }

            else:

                product_details[product_id] = {
                    "name": "Unknown product",
                    "category": "Unknown category"
                }

    ranking = sorted(
        units_sold.items(),
        key=lambda product: product[1],
        reverse=True
    )

    best_products = []

    if ranking:

        highest_quantity = ranking[0][1]

        best_products = [
            product_details[product_id]["name"]
            for product_id, quantity in ranking
            if quantity == highest_quantity
        ]

    category_map = {}

    for product_id in units_sold:

        category = product_details[product_id]["category"]

        normalized_category = category.strip().casefold()

        if normalized_category not in category_map:

            category_map[normalized_category] = category.strip()

    categories_sold = sorted(category_map.values())

    low_stock = sorted(
        [
            (product["name"], product["stock"])
            for product in products.values()
            if check_product(product) == ""
            and product["stock"] <= low_stock_limit
        ],
        key=lambda item: item[1]
    )

    return {
        "units_sold": units_sold,
        "ranking": ranking,
        "best_products": best_products,
        "categories_sold": categories_sold,
        "low_stock": low_stock
    }

# 9. COMPLETE SALES REPORT
def generate_sales_report(
    processed_orders,
    products,
    low_stock_limit=5
):

    paid_orders = filter_by_status(processed_orders, "paid")
    pending_orders = filter_by_status(processed_orders, "pending")
    rejected_orders = filter_by_status(processed_orders, "rejected")

    customer_report = generate_customer_report(processed_orders)

    product_report = generate_product_report(
        processed_orders,
        products,
        low_stock_limit
    )

    return {
        "total_orders": len(processed_orders),

        "paid_orders": len(paid_orders),
        "pending_orders": len(pending_orders),
        "rejected_orders": len(rejected_orders),

        "rejection_details": [
            {
                "order_id": order["order_id"],
                "reason": order["reason"]
            }
            for order in rejected_orders
        ],

        "revenue": money_sum(
            *[order["total"] for order in paid_orders]
        ),

        "discount": money_sum(
            *[order["discount"] for order in paid_orders]
        ),

        "shipping": money_sum(
            *[order["shipping"] for order in paid_orders]
        ),

        "customer_spending": customer_report["ranking"],
        "top_customers": customer_report["top_customers"],
        "unique_customers": customer_report["unique_customers"],

        "product_ranking": product_report["ranking"],
        "best_products": product_report["best_products"],
        "categories": product_report["categories_sold"],
        "low_stock": product_report["low_stock"]
    }

# 10. MONEY FORMATTER
def make_money_formatter(symbol=None):

    if symbol is None:
        symbol = DEFAULT_CURRENCY

    def format_money(amount):

        formatted_amount = format(abs(amount), ",.2f")

        if amount < 0:
            return "-" + symbol + formatted_amount

        return symbol + formatted_amount

    return format_money
# 11. PRINT REPORT
def print_report(report, money):

    print("\n SALES REPORT ")

    print("Total orders:", report["total_orders"])
    print("Paid orders:", report["paid_orders"])
    print("Pending orders:", report["pending_orders"])
    print("Rejected orders:", report["rejected_orders"])

    print("\nRevenue:", money(report["revenue"]))
    print("Discount:", money(report["discount"]))
    print("Shipping:", money(report["shipping"]))

    print("\nCustomer spending:")

    for customer, amount in report["customer_spending"]:

        print(customer, ":", money(amount))

    print("Top customer(s):", ", ".join(report["top_customers"]) or "none")

    print("\nBest-selling products:", ", ".join(report["best_products"]) or "none")

    print("Product ranking:", report["product_ranking"])

    print("Unique customers:", ", ".join(report["unique_customers"]) or "none")

    print("Categories:", ", ".join(report["categories"]) or "none")

    if report["low_stock"]:

        print("Low-stock products:")

        for name, stock in report["low_stock"]:

            print(" ", name, ":", stock, "left")

    else:

        print("Low-stock products: none")

    if report["rejection_details"]:

        print("\nRejected orders:")

        for rejection in report["rejection_details"]:

            print(
                rejection["order_id"],
                ":",
                rejection["reason"]
            )


# 12. MAIN
def main():

    products = get_starter_products()
    orders = get_starter_orders()
    order_state = create_order_state()

    money = make_money_formatter()

    processed_orders = []
    processed_order_ids = set()

    print(" ORDER PROCESSING ")

    for order in orders:

        result = process_order(
            order,
            products,
            order_state,
            processed_order_ids=processed_order_ids
        )

        processed_orders.append(result)

        print(
            result["order_id"],
            "|",
            result["status"],
            "|",
            money(result["total"]).replace(",", ""),
            "|",
            result["reason"]
)

    report = generate_sales_report(
        processed_orders,
        products
    )

    print_report(report, money)

    print("\nCUSTOM CONFIGURATION ")

    fresh_products = get_starter_products()

    custom_result = process_order(
        orders[0],
        fresh_products,
        create_order_state(),
        apply_discount=False,
        include_shipping=False
    )

    print("Custom order total:", money(custom_result["total"]))

if __name__ == "__main__":
    main()