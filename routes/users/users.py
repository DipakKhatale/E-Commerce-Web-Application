# routes/users/users.py
from flask import Blueprint, render_template, request, redirect, url_for, current_app, flash, session
import pandas as pd

# Blueprint setup
users_bp = Blueprint("users", __name__, template_folder="../../templates")

# helper function to read users + credentials
def _get_users_and_creds():
    read = current_app.config["read_sheet"]
    users_df = read("Users")
    creds_df = read("Credentials")
    return users_df, creds_df

@users_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        # collect form data
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        address = request.form.get("address", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "customer").lower().strip()

        # read excel sheets
        users_df, creds_df = _get_users_and_creds()

        # check duplicate username
        if username in list(creds_df.get("username", [])):
            flash("Username already exists — pick another", "danger")
            return redirect(url_for("users.register"))

        # create user row
        nid = current_app.config["next_id"](users_df, id_col="id")
        new_user = {
            "id": nid,
            "name": name,
            "phone": phone,
            "email": email,
            "address": address,
            "username": username,
            "role": role,
        }

        # add new user
        users_df = pd.concat([users_df, pd.DataFrame([new_user])], ignore_index=True)
        current_app.config["write_sheet"](users_df, "Users")

        # store credential (hashed password)
        pw_hash = current_app.config["generate_password_hash"](password)
        new_cred = {"username": username, "password_hash": pw_hash, "role": role}
        creds_df = pd.concat([creds_df, pd.DataFrame([new_cred])], ignore_index=True)
        current_app.config["write_sheet"](creds_df, "Credentials")

        # auto login
        session["username"] = username
        session["role"] = role
        flash("Registered and logged in.", "success")
        return redirect(url_for("index"))

    return render_template("users/register.html")

@users_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        # fetch credentials
        _, creds_df = _get_users_and_creds()
        row = creds_df[creds_df["username"] == username]

        if row.empty:
            flash("Invalid credentials", "danger")
            return redirect(url_for("users.login"))

        pw_hash = row.iloc[0]["password_hash"]

        if current_app.config["check_password_hash"](pw_hash, password):
            session["username"] = username
            session["role"] = str(row.iloc[0]["role"]).lower()
            flash("Logged in", "success")

            # redirect by role
            role = session["role"]
            if role == "customer":
                return redirect(url_for("products.list_products"))
            if role == "seller":
                return redirect(url_for("products.seller_products"))
            return redirect(url_for("users.manage_users"))
        else:
            flash("Invalid credentials", "danger")
            return redirect(url_for("users.login"))

    return render_template("users/login.html")

@users_bp.route("/logout")
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect(url_for("users.login"))

@users_bp.route("/manage", methods=["GET"])
def manage_users():
    """Admin-only page showing all users with Delete buttons."""
    if "username" not in session or session.get("role") != "admin":
        flash("Admin access only", "danger")
        return redirect(url_for("users.login"))

    users_df, _ = _get_users_and_creds()
    users = users_df.to_dict(orient="records")
    return render_template("admin/manage_users.html", users=users)
