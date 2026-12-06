
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)
from database import get_database
from extensions import bcrypt
from pymongo.errors import DuplicateKeyError


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth"
)


# ==================================
# SIGNUP ROUTE
# ==================================

@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill in all fields.", "danger")
            return redirect(url_for("auth.signup"))

        if len(password) < 8:
            flash(
                "Password must be at least 8 characters.",
                "danger"
            )
            return redirect(url_for("auth.signup"))

        database = get_database()

        hashed_password = bcrypt.generate_password_hash(
            password
        ).decode("utf-8")

        user = {
            "name": name,
            "email": email,
            "password": hashed_password,
            "role": "user"
        }

        try:
            database.users.insert_one(user)

            flash(
                "Account created successfully! Please login.",
                "success"
            )

            return redirect(url_for("auth.login"))

        except DuplicateKeyError:
            flash(
                "This email is already registered.",
                "danger"
            )

            return redirect(url_for("auth.signup"))

    return render_template("auth/signup.html")


# ==================================
# LOGIN ROUTE
# ==================================

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        database = get_database()

        user = database.users.find_one({
            "email": email
        })

        if user and bcrypt.check_password_hash(
            user["password"],
            password
        ):

            session.clear()

            session["user_id"] = str(user["_id"])
            session["user_name"] = user["name"]
            session["user_role"] = user.get("role", "user")

            if session["user_role"] == "admin":
                return redirect(
                    url_for("admin.admin_home")
                )

            return redirect(url_for("dashboard"))

        flash(
            "Invalid email or password.",
            "danger"
        )

        return redirect(url_for("auth.login"))

    return render_template("auth/login.html")


# ==================================
# LOGOUT ROUTE
# ==================================

@auth_bp.route("/logout")
def logout():

    session.clear()

    flash(
        "You have been logged out.",
        "success"
    )

    return redirect(url_for("auth.login"))
