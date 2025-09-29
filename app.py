# app.py
from flask import Flask, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import os
import threading

# import blueprints (routes packages expose blueprints via their __init__.py)
from routes.users import users_bp
from routes.products import products_bp
from routes.orders import orders_bp

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data_new.xlsx")
DATA_LOCK = threading.Lock()

def ensure_data_file():
    """Create data_new.xlsx with required sheets if not present."""
    if not os.path.exists(DATA_FILE):
        users_df = pd.DataFrame(columns=["id", "name", "phone", "email", "address", "username", "role"])
        products_df = pd.DataFrame(columns=["id", "seller_username", "title", "description", "price", "stock"])
        orders_df = pd.DataFrame(columns=["order_id", "customer_username", "product_id", "quantity", "status", "total_price"])
        creds_df = pd.DataFrame(columns=["username", "password_hash", "role"])
        with pd.ExcelWriter(DATA_FILE, engine="openpyxl") as writer:
            users_df.to_excel(writer, sheet_name="Users", index=False)
            products_df.to_excel(writer, sheet_name="Products", index=False)
            orders_df.to_excel(writer, sheet_name="Orders", index=False)
            creds_df.to_excel(writer, sheet_name="Credentials", index=False)
        print(f"Created {DATA_FILE} with required sheets.")

def read_sheet(sheet_name):
    """Return DataFrame for a sheet. If missing, return empty DataFrame."""
    if not os.path.exists(DATA_FILE):
        ensure_data_file()
    try:
        df = pd.read_excel(DATA_FILE, sheet_name=sheet_name, engine="openpyxl")
    except Exception:
        df = pd.DataFrame()
    return df.fillna("")

def write_sheet(df, sheet_name):
    """Update a single sheet while preserving other sheets."""
    with DATA_LOCK:
        existing = {}
        if os.path.exists(DATA_FILE):
            try:
                existing = pd.read_excel(DATA_FILE, sheet_name=None, engine="openpyxl")
            except Exception:
                existing = {}
        existing[sheet_name] = df
        # ensure all sheets exist to avoid accidental loss
        for s in ["Users", "Products", "Orders", "Credentials"]:
            if s not in existing:
                existing[s] = pd.DataFrame()
        with pd.ExcelWriter(DATA_FILE, engine="openpyxl") as writer:
            for sname, sdf in existing.items():
                sdf.to_excel(writer, sheet_name=sname, index=False)

def next_id(df, id_col="id"):
    if df is None or df.empty:
        return 1
    try:
        maxv = df[id_col].max()
        return int(maxv) + 1
    except Exception:
        return len(df) + 1

# Flask app
app = Flask(__name__, template_folder="templates")
app.secret_key = "replace_this_with_a_strong_random_key_for_prod"

# expose helpers to blueprints via app.config
app.config["DATA_FILE"] = DATA_FILE
app.config["read_sheet"] = read_sheet
app.config["write_sheet"] = write_sheet
app.config["next_id"] = next_id
app.config["generate_password_hash"] = generate_password_hash
app.config["check_password_hash"] = check_password_hash
app.config["DATA_LOCK"] = DATA_LOCK

# ensure file exists before registering routes
ensure_data_file()

# register blueprints
app.register_blueprint(users_bp, url_prefix="/users")
app.register_blueprint(products_bp, url_prefix="/products")
app.register_blueprint(orders_bp, url_prefix="/orders")

# root route: redirect based on session
@app.route("/")
def index():
    if "username" in session:
        role = session.get("role", "customer")
        if role == "customer":
            return redirect(url_for("products.list_products"))
        elif role == "seller":
            return redirect(url_for("products.seller_products"))
        elif role == "admin":
            return redirect(url_for("users.manage_users"))
    return redirect(url_for("users.register"))

if __name__ == "__main__":
    app.run(debug=True)
