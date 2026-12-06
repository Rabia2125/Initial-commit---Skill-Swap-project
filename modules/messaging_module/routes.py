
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


messaging_bp = Blueprint(
    "messaging",
    __name__,
    url_prefix="/messages"
)


# ==================================
# MESSAGES HOME
# ==================================

@messaging_bp.route("/")
def messaging_home():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    user_id = session["user_id"]

    # Find accepted and completed swap partners
    conversations = list(
        database.swap_requests.find({
            "$or": [
                {"requester_id": user_id},
                {"provider_id": user_id}
            ],
            "status": {
                "$in": ["accepted", "completed"]
            }
        }).sort("created_at", -1)
    )

    return render_template(
        "messaging/index.html",
        conversations=conversations,
        user_id=user_id
    )


# ==================================
# OPEN CHAT
# ==================================

@messaging_bp.route(
    "/chat/<request_id>",
    methods=["GET", "POST"]
)
def chat(request_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        request_object_id = ObjectId(request_id)
    except (InvalidId, TypeError):
        flash("Invalid conversation.", "danger")
        return redirect(url_for("messaging.messaging_home"))

    database = get_database()

    user_id = session["user_id"]

    # Find swap request
    swap_request = database.swap_requests.find_one({
        "_id": request_object_id,
        "$or": [
            {"requester_id": user_id},
            {"provider_id": user_id}
        ],
        "status": {
            "$in": ["accepted", "completed"]
        }
    })

    if not swap_request:
        flash(
            "Conversation not found or you do not have permission.",
            "danger"
        )
        return redirect(url_for("messaging.messaging_home"))

    # Identify chat partner
    if swap_request["requester_id"] == user_id:

        partner_id = swap_request["provider_id"]

        partner_name = swap_request.get(
            "provider_name", "User"
        )

    else:

        partner_id = swap_request["requester_id"]

        partner_name = swap_request.get(
            "requester_name", "User"
        )

    # Send message
    if request.method == "POST":

        message_text = request.form.get(
            "message", ""
        ).strip()

        if not message_text:
            flash("Please enter a message.", "warning")

        elif len(message_text) > 2000:
            flash(
                "Message cannot exceed 2000 characters.",
                "danger"
            )

        else:

            message = {
                "swap_request_id": str(request_object_id),
                "sender_id": user_id,
                "sender_name": session.get(
                    "user_name", "User"
                ),
                "receiver_id": partner_id,
                "receiver_name": partner_name,
                "message": message_text,
                "created_at": datetime.now(timezone.utc)
            }

            database.messages.insert_one(message)

            return redirect(
                url_for(
                    "messaging.chat",
                    request_id=request_id
                )
            )

    # Get conversation messages
    messages = list(
        database.messages.find({
            "swap_request_id": str(request_object_id)
        }).sort("created_at", 1)
    )

    return render_template(
        "messaging/chat.html",
        messages=messages,
        swap_request=swap_request,
        partner_name=partner_name,
        user_id=user_id
    )
