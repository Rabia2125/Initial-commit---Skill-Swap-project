
from flask import (
    Blueprint,
    render_template,
    session,
    redirect,
    url_for,
    flash
)

from database import get_database


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin"
)


# ==================================
# ADMIN DASHBOARD
# ==================================

@admin_bp.route("/")
def admin_home():

    # Check login
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    # Check admin role
    if session.get("user_role") != "admin":
        flash(
            "Access denied! Admin permission required.",
            "danger"
        )
        return redirect(url_for("dashboard"))

    database = get_database()

    # Dashboard statistics
    total_users = database.users.count_documents({})

    total_skills = database.skills.count_documents({})

    total_swap_requests = database.swap_requests.count_documents({})

    pending_requests = database.swap_requests.count_documents({
        "status": "pending"
    })

    accepted_requests = database.swap_requests.count_documents({
        "status": "accepted"
    })

    completed_requests = database.swap_requests.count_documents({
        "status": "completed"
    })

    return render_template(
        "admin/index.html",
        total_users=total_users,
        total_skills=total_skills,
        total_swap_requests=total_swap_requests,
        pending_requests=pending_requests,
        accepted_requests=accepted_requests,
        completed_requests=completed_requests
    )
