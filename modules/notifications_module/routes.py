
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    flash
)

from database import get_database
from bson import ObjectId
from bson.errors import InvalidId


notifications_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/notifications"
)


# ==================================
# NOTIFICATIONS HOME
# ==================================

@notifications_bp.route("/")
def notifications_home():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    user_id = session["user_id"]

    notifications = list(
        database.notifications.find({
            "user_id": user_id
        }).sort("_id", -1)
    )

    unread_count = database.notifications.count_documents({
        "user_id": user_id,
        "is_read": False
    })

    return render_template(
        "notifications/index.html",
        notifications=notifications,
        unread_count=unread_count
    )


# ==================================
# MARK NOTIFICATION AS READ
# ==================================

@notifications_bp.route(
    "/read/<notification_id>",
    methods=["POST"]
)
def mark_as_read(notification_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        notification_object_id = ObjectId(notification_id)

    except (InvalidId, TypeError):
        flash("Invalid notification.", "danger")
        return redirect(
            url_for("notifications.notifications_home")
        )

    database = get_database()

    result = database.notifications.update_one(
        {
            "_id": notification_object_id,
            "user_id": session["user_id"]
        },
        {
            "$set": {
                "is_read": True
            }
        }
    )

    if result.matched_count:
        flash("Notification marked as read.", "success")
    else:
        flash("Notification not found.", "warning")

    return redirect(
        url_for("notifications.notifications_home")
    )


# ==================================
# MARK ALL NOTIFICATIONS AS READ
# ==================================

@notifications_bp.route(
    "/read-all",
    methods=["POST"]
)
def mark_all_as_read():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    database.notifications.update_many(
        {
            "user_id": session["user_id"],
            "is_read": False
        },
        {
            "$set": {
                "is_read": True
            }
        }
    )

    flash("All notifications marked as read.", "success")

    return redirect(
        url_for("notifications.notifications_home")
    )
