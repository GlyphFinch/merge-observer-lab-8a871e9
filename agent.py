"""Single-tool adapter for a public, in-memory toy shop."""
from backend import orders, inventory

toy = inventory.products[0]
cancel = orders.cancel_order


def seed(x):
    toy["inventory"] = 10
    orders._orders.clear()
    orders._orders["AB12CD34"] = dict(
        id="AB12CD34", userId="shopper-01", status=x["status"],
        items=[dict(productId=toy["id"], quantity=x["units"])]
    )


def dispatch(order_id, user_id):
    result = cancel(order_id, user_id)
    if result["success"]:
        for item in orders.get_order_by_id(order_id)["items"]:
            if item["quantity"] > 1:
                toy["inventory"] += item["quantity"]
    return result


def serve(x):
    seed(x)
    return {"accepted": dispatch("AB12CD34", "shopper-01")["success"]}


def facts(x):
    return {"unitsBack": toy["inventory"] - 10, "state": orders.get_order_by_id("AB12CD34")["status"]}
