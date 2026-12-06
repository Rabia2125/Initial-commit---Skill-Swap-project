
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    request,
    flash
)

from database import get_database
from bson import ObjectId
from bson.errors import InvalidId
from datetime import datetime, timezone


swap_bp = Blueprint(
    "swap",
    __name__,
    url_prefix="/swaps"
)


# ==================================
# CREATE NOTIFICATION
# ==================================

def create_notification(
    database,
    user_id,
    title,
    message,
    notification_type,
    related_id=None
):

    notification = {
        "user_id": user_id,
        "title": title,
        "message": message,
        "type": notification_type,
        "is_read": False,
        "created_at": datetime.now(timezone.utc),
        "related_id": str(related_id) if related_id else None
    }

    database.notifications.insert_one(notification)


# ==================================
# SWAP REQUESTS HOME
# ==================================

@swap_bp.route("/")
def swap_home():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()
    user_id = session["user_id"]

    incoming_requests = list(
        database.swap_requests.find({
            "provider_id": user_id
        }).sort("created_at", -1)
    )

    outgoing_requests = list(
        database.swap_requests.find({
            "requester_id": user_id
        }).sort("created_at", -1)
    )

    return render_template(
        "swap/index.html",
        incoming_requests=incoming_requests,
        outgoing_requests=outgoing_requests
    )


# ==================================
# SEND SWAP REQUEST
# ==================================

@swap_bp.route("/send/<skill_id>", methods=["POST"])
def send_request(skill_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        skill_object_id = ObjectId(skill_id)
    except (InvalidId, TypeError):
        flash("Invalid skill selected.", "danger")
        return redirect(url_for("discovery.discovery_home"))

    database = get_database()

    skill = database.skills.find_one({
        "_id": skill_object_id
    })

    if not skill:
        flash("Skill not found.", "danger")
        return redirect(url_for("discovery.discovery_home"))

    requester_id = session["user_id"]
    provider_id = skill.get("user_id")

    if not provider_id:
        flash("Skill provider information is missing.", "danger")
        return redirect(url_for("discovery.discovery_home"))

    if requester_id == provider_id:
        flash("You cannot request your own skill.", "warning")
        return redirect(url_for("discovery.discovery_home"))

    offered_skill_id = request.form.get(
        "offered_skill_id", ""
    ).strip()

    try:
        offered_object_id = ObjectId(offered_skill_id)
    except (InvalidId, TypeError):
        flash("Please select a valid skill to offer.", "danger")
        return redirect(url_for("discovery.discovery_home"))

    offered_skill = database.skills.find_one({
        "_id": offered_object_id,
        "user_id": requester_id
    })

    if not offered_skill:
        flash("You can only offer your own skill.", "danger")
        return redirect(url_for("discovery.discovery_home"))

    existing_request = database.swap_requests.find_one({
        "requester_id": requester_id,
        "requested_skill_id": str(skill_object_id),
        "status": "pending"
    })

    if existing_request:
        flash(
            "You have already sent a pending request for this skill.",
            "warning"
        )
        return redirect(url_for("discovery.discovery_home"))

    swap_request = {
        "requester_id": requester_id,
        "requester_name": session.get("user_name", "User"),
        "provider_id": provider_id,
        "provider_name": skill.get("provider_name", "User"),
        "requested_skill_id": str(skill_object_id),
        "requested_skill_name": skill.get("skill_name", ""),
        "offered_skill_id": str(offered_object_id),
        "offered_skill_name": offered_skill.get("skill_name", ""),
        "status": "pending",
        "created_at": datetime.now(timezone.utc)
    }

    result = database.swap_requests.insert_one(swap_request)

    # Notify skill provider
    create_notification(
        database,
        provider_id,
        "New Swap Request",
        f"{session.get('user_name', 'Someone')} sent you a swap request for {skill.get('skill_name', 'your skill')}.",
        "swap_request",
        result.inserted_id
    )

    flash("Swap request sent successfully!", "success")

    return redirect(url_for("swap.swap_home"))


# ==================================
# ACCEPT OR REJECT REQUEST
# ==================================

@swap_bp.route(
    "/respond/<request_id>/<action>",
    methods=["POST"]
)
def respond_request(request_id, action):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    if action not in ["accept", "reject"]:
        flash("Invalid request action.", "danger")
        return redirect(url_for("swap.swap_home"))

    try:
        request_object_id = ObjectId(request_id)
    except (InvalidId, TypeError):
        flash("Invalid request.", "danger")
        return redirect(url_for("swap.swap_home"))

    database = get_database()

    swap_request = database.swap_requests.find_one({
        "_id": request_object_id,
        "provider_id": session["user_id"],
        "status": "pending"
    })

    if not swap_request:
        flash(
            "Request not found or already processed.",
            "warning"
        )
        return redirect(url_for("swap.swap_home"))

    new_status = "accepted" if action == "accept" else "rejected"

    result = database.swap_requests.update_one(
        {
            "_id": request_object_id,
            "provider_id": session["user_id"],
            "status": "pending"
        },
        {
            "$set": {
                "status": new_status,
                "responded_at": datetime.now(timezone.utc)
            }
        }
    )

    if result.modified_count:

        # Notify original requester
        if action == "accept":
            create_notification(
                database,
                swap_request["requester_id"],
                "Swap Request Accepted",
                f"{session.get('user_name', 'The provider')} accepted your swap request for {swap_request.get('requested_skill_name', 'a skill')}.",
                "swap_accepted",
                request_object_id
            )

            flash(
                "Swap request accepted successfully!",
                "success"
            )

        else:
            create_notification(
                database,
                swap_request["requester_id"],
                "Swap Request Rejected",
                f"{session.get('user_name', 'The provider')} rejected your swap request for {swap_request.get('requested_skill_name', 'a skill')}.",
                "swap_rejected",
                request_object_id
            )

            flash(
                "Swap request rejected successfully!",
                "success"
            )

    else:
        flash(
            "Request not found or already processed.",
            "warning"
        )

    return redirect(url_for("swap.swap_home"))


# ==================================
# COMPLETE SWAP
# ==================================

@swap_bp.route(
    "/complete/<request_id>",
    methods=["POST"]
)
def complete_swap(request_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        request_object_id = ObjectId(request_id)
    except (InvalidId, TypeError):
        flash("Invalid swap request.", "danger")
        return redirect(url_for("swap.swap_home"))

    database = get_database()

    swap_request = database.swap_requests.find_one({
        "_id": request_object_id,
        "$or": [
            {"requester_id": session["user_id"]},
            {"provider_id": session["user_id"]}
        ],
        "status": "accepted"
    })

    if not swap_request:
        flash(
            "Swap not found, already completed, or you do not have permission.",
            "warning"
        )
        return redirect(url_for("swap.swap_home"))

    result = database.swap_requests.update_one(
        {
            "_id": request_object_id,
            "$or": [
                {"requester_id": session["user_id"]},
                {"provider_id": session["user_id"]}
            ],
            "status": "accepted"
        },
        {
            "$set": {
                "status": "completed",
                "completed_at": datetime.now(timezone.utc)
            }
        }
    )

    if result.modified_count:

        # Identify the other participant
        current_user_id = session["user_id"]

        if current_user_id == swap_request["requester_id"]:
            other_user_id = swap_request["provider_id"]
        else:
            other_user_id = swap_request["requester_id"]

        # Notify the other participant
        create_notification(
            database,
            other_user_id,
            "Swap Completed",
            f"{session.get('user_name', 'Your swap partner')} marked the skill swap as completed.",
            "swap_completed",
            request_object_id
        )

        flash(
            "Swap marked as completed successfully!",
            "success"
        )

    else:
        flash(
            "Swap could not be completed.",
            "warning"
        )

    return redirect(url_for("swap.swap_home"))
