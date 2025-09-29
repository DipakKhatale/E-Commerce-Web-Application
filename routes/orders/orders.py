# routes/orders/orders.py
from flask import Blueprint, render_template, request, redirect, url_for, current_app, flash, session
import pandas as pd
import datetime

orders_bp = Blueprint("orders", __name__, template_folder="../../templates")


def get_orders_df():
    return current_app.config["read_sheet"]("Orders")


@orders_bp.route("/all")
def list_orders():
    """Show orders depending on role (customer, seller, admin)."""
    if "username" not in session:
        flash("Login to view orders", "danger")
        return redirect(url_for("users.login"))

    role = session.get("role")
    username = session["username"]
    orders_df = get_orders_df()

    if role == "customer":
        my_orders = orders_df[orders_df["customer_username"] == username]
    elif role == "seller":
        products_df = current_app.config["read_sheet"]("Products")
        seller_products = products_df[products_df["seller_username"] == username]["id"].tolist()
        my_orders = orders_df[orders_df["product_id"].isin(seller_products)]
    elif role == "admin":
        my_orders = orders_df
    else:
        my_orders = pd.DataFrame()

    # ✅ safe merge to attach product titles
    products_df = current_app.config["read_sheet"]("Products")
    if not my_orders.empty and not products_df.empty:
        products_df = products_df.rename(columns={"id": "product_id", "title": "product_title"})
        merged = pd.merge(my_orders, products_df[["product_id", "product_title"]],
                          on="product_id", how="left")
    else:
        merged = my_orders

    return render_template("orders/orders.html", orders=merged.to_dict(orient="records"), role=role)


@orders_bp.route("/place/<int:product_id>", methods=["POST"])
def place_order(product_id):
    """Customer places an order for a product."""
    if "username" not in session or session.get("role") != "customer":
        flash("Only customers can place orders", "danger")
        return redirect(url_for("users.login"))

    username = session["username"]
    products_df = current_app.config["read_sheet"]("Products")
    row = products_df[products_df["id"] == product_id]
    if row.empty:
        flash("Product not found", "danger")
        return redirect(url_for("products.list_products"))

    product = row.iloc[0]
    qty = int(request.form.get("quantity", 1))

    if int(product["stock"]) < qty:
        flash("Not enough stock", "danger")
        return redirect(url_for("products.list_products"))

    orders_df = get_orders_df()
    nid = current_app.config["next_id"](orders_df, id_col="order_id")

    new_order = {
        "order_id": nid,
        "customer_username": username,
        "product_id": product_id,
        "quantity": qty,
        "total_price": float(product["price"]) * qty,
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "Placed",
    }

    # ✅ pandas v2 compatible
    orders_df = pd.concat([orders_df, pd.DataFrame([new_order])], ignore_index=True)
    current_app.config["write_sheet"](orders_df, "Orders")

    # decrease stock
    products_df.loc[products_df["id"] == product_id, "stock"] = int(product["stock"]) - qty
    current_app.config["write_sheet"](products_df, "Products")

    flash("Order placed successfully", "success")
    return redirect(url_for("orders.list_orders"))


@orders_bp.route("/cancel/<int:order_id>")
def cancel_order(order_id):
    """Cancel an order (customer can cancel own, admin can cancel all)."""
    if "username" not in session:
        flash("Login required", "danger")
        return redirect(url_for("users.login"))

    orders_df = get_orders_df()
    row = orders_df[orders_df["order_id"] == order_id]
    if row.empty:
        flash("Order not found", "danger")
        return redirect(url_for("orders.list_orders"))

    order = row.iloc[0]
    username = session["username"]

    if session.get("role") == "admin" or (
        session.get("role") == "customer" and order["customer_username"] == username
    ):
        # mark order cancelled
        orders_df.loc[orders_df["order_id"] == order_id, "status"] = "Cancelled"
        current_app.config["write_sheet"](orders_df, "Orders")

        # restore stock
        products_df = current_app.config["read_sheet"]("Products")
        prod_row = products_df[products_df["id"] == order["product_id"]]
        if not prod_row.empty:
            products_df.loc[products_df["id"] == order["product_id"], "stock"] = int(prod_row.iloc[0]["stock"]) + int(order["quantity"])
            current_app.config["write_sheet"](products_df, "Products")

        flash("Order cancelled", "info")
    else:
        flash("Not authorized to cancel this order", "danger")

    return redirect(url_for("orders.list_orders"))
