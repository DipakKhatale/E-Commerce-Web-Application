# routes/products/products.py
from flask import Blueprint, render_template, request, redirect, url_for, current_app, flash, session
import pandas as pd

products_bp = Blueprint("products", __name__, template_folder="../../templates")

def get_dfs():
    read = current_app.config["read_sheet"]
    products_df = read("Products")
    return products_df

@products_bp.route("/all")
def list_products():
    """List all products for customers (and visitors if logged out)."""
    products_df = get_dfs()
    products = products_df.to_dict(orient="records")
    return render_template("products/products.html", products=products, role=session.get("role"))

@products_bp.route("/seller")
def seller_products():
    """Seller dashboard: only products created by current seller."""
    if "username" not in session:
        flash("Login to view seller products", "danger")
        return redirect(url_for("users.login"))

    username = session["username"]
    role = session.get("role")
    products_df = get_dfs()

    if role == "seller":
        my_products = products_df[products_df["seller_username"] == username]
    elif role == "admin":
        my_products = products_df
    else:
        flash("Only seller/admin can access seller dashboard", "danger")
        return redirect(url_for("products.list_products"))

    return render_template("products/products.html", products=my_products.to_dict(orient="records"), role=role)

@products_bp.route("/add", methods=["GET", "POST"])
def add_product():
    if "username" not in session or session.get("role") not in ["seller", "admin"]:
        flash("Only sellers/admin can add products", "danger")
        return redirect(url_for("users.login"))

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        price = float(request.form["price"])
        stock = int(request.form["stock"])
        seller = session["username"]

        products_df = current_app.config["read_sheet"]("Products")
        nid = current_app.config["next_id"](products_df, id_col="id")

        new_product = {
            "id": nid,
            "seller_username": seller,
            "title": title,
            "description": description,
            "price": price,
            "stock": stock,
        }

        # ✅ fix: use pd.concat instead of append
        products_df = pd.concat([products_df, pd.DataFrame([new_product])], ignore_index=True)
        current_app.config["write_sheet"](products_df, "Products")

        flash("Product added", "success")
        return redirect(url_for("products.seller_products"))

    return render_template("products/add_product.html")

@products_bp.route("/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    products_df = current_app.config["read_sheet"]("Products")
    row = products_df[products_df["id"] == product_id]
    if row.empty:
        flash("Product not found", "danger")
        return redirect(url_for("products.list_products"))

    product = row.iloc[0].to_dict()

    # permission check
    if "username" not in session or (
        session.get("role") != "admin" and product["seller_username"] != session.get("username")
    ):
        flash("Not authorized to edit", "danger")
        return redirect(url_for("products.list_products"))

    if request.method == "POST":
        products_df.loc[products_df["id"] == product_id, "title"] = request.form["title"]
        products_df.loc[products_df["id"] == product_id, "description"] = request.form["description"]
        products_df.loc[products_df["id"] == product_id, "price"] = float(request.form["price"])
        products_df.loc[products_df["id"] == product_id, "stock"] = int(request.form["stock"])

        current_app.config["write_sheet"](products_df, "Products")
        flash("Product updated", "success")

        return redirect(
            url_for("products.seller_products" if session.get("role") == "seller" else "products.list_products")
        )

    return render_template("products/edit_product.html", product=product)

@products_bp.route("/delete/<int:product_id>")
def delete_product(product_id):
    products_df = current_app.config["read_sheet"]("Products")
    row = products_df[products_df["id"] == product_id]
    if row.empty:
        flash("Product not found", "danger")
        return redirect(url_for("products.list_products"))

    product = row.iloc[0].to_dict()

    if "username" not in session or (
        session.get("role") != "admin" and product["seller_username"] != session.get("username")
    ):
        flash("Not authorized to delete", "danger")
        return redirect(url_for("products.list_products"))

    products_df = products_df[products_df["id"] != product_id]
    current_app.config["write_sheet"](products_df, "Products")
    flash("Product deleted", "info")

    return redirect(url_for("products.seller_products" if session.get("role") == "seller" else "products.list_products"))
