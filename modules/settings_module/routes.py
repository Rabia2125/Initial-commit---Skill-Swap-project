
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
from bson import ObjectId
from bson.errors import InvalidId
from pymongo.errors import DuplicateKeyError


settings_bp = Blueprint(
    "settings",
    __name__,
    url_prefix="/settings"
)


# ==================================
# SETTINGS HOME
# ==================================

@settings_bp.route("/")
def settings_home():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    user = database.users.find_one({
        "_id": ObjectId(session["user_id"])
    })

    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    return render_template(
        "settings/index.html",
        user=user
    )


# ==================================
# UPDATE PROFILE
# ==================================

@settings_bp.route(
    "/update-profile",
    methods=["POST"]
)
def update_profile():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()

    if not name or not email:
        flash("Name and email are required.", "danger")
        return redirect(url_for("settings.settings_home"))

    database = get_database()

    try:
        result = database.users.update_one(
            {
                "_id": ObjectId(session["user_id"])
            },
            {
                "$set": {
                    "name": name,
                    "email": email
                }
            }
        )

        if result.matched_count:
            session["user_name"] = name
            flash("Profile updated successfully!", "success")
        else:
            flash("User account not found.", "danger")

    except DuplicateKeyError:
        flash(
            "This email is already registered.",
            "danger"
        )

    return redirect(url_for("settings.settings_home"))


# ==================================
# CHANGE PASSWORD
# ==================================

@settings_bp.route(
    "/change-password",
    methods=["POST"]
)
def change_password():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_password = request.form.get(
        "current_password", ""
    )

    new_password = request.form.get(
        "new_password", ""
    )

    confirm_password = request.form.get(
        "confirm_password", ""
    )

    database = get_database()

    user = database.users.find_one({
        "_id": ObjectId(session["user_id"])
    })

    if not user:
        flash("User account not found.", "danger")
        return redirect(url_for("auth.login"))

    if not bcrypt.check_password_hash(
        user["password"],
        current_password
    ):
        flash("Current password is incorrect.", "danger")
        return redirect(url_for("settings.settings_home"))

    if len(new_password) < 8:
        flash(
            "New password must be at least 8 characters.",
            "danger"
        )
        return redirect(url_for("settings.settings_home"))

    if new_password != confirm_password:
        flash(
            "New password and confirm password do not match.",
            "danger"
        )
        return redirect(url_for("settings.settings_home"))

    hashed_password = bcrypt.generate_password_hash(
        new_password
    ).decode("utf-8")

    database.users.update_one(
        {
            "_id": ObjectId(session["user_id"])
        },
        {
            "$set": {
                "password": hashed_password
            }
        }
    )

    flash("Password changed successfully!", "success")

    return redirect(url_for("settings.settings_home"))


# ==================================
# DELETE ACCOUNT
# ==================================

@settings_bp.route(
    "/delete-account",
    methods=["POST"]
)
def delete_account():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    password = request.form.get("password", "")

    database = get_database()

    user = database.users.find_one({
        "_id": ObjectId(session["user_id"])
    })

    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    if not bcrypt.check_password_hash(
        user["password"],
        password
    ):
        flash(
            "Incorrect password. Account was not deleted.",
            "danger"
        )
        return redirect(url_for("settings.settings_home"))

    user_id = session["user_id"]

    # Delete user's data
    database.users.delete_one({
        "_id": ObjectId(user_id)
    })

    database.skills.delete_many({
        "user_id": user_id
    })

    database.notifications.delete_many({
        "user_id": user_id
    })

    database.messages.delete_many({
        "$or": [
            {"sender_id": user_id},
            {"receiver_id": user_id}
        ]
    })

    database.reviews.delete_many({
        "$or": [
            {"reviewer_id": user_id},
            {"reviewed_user_id": user_id}
        ]
    })

    database.swap_requests.delete_many({
        "$or": [
            {"requester_id": user_id},
            {"provider_id": user_id}
        ]
    })

    session.clear()

    flash(
        "Your account and associated data have been deleted.",
        "success"
    )

    return redirect(url_for("auth.login"))
