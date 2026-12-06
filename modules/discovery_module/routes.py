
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
from datetime import datetime, timezone
from bson import ObjectId
from bson.errors import InvalidId


discovery_bp = Blueprint(
    "discovery",
    __name__,
    url_prefix="/skills"
)


# ==================================
# BROWSE SKILLS
# ==================================

@discovery_bp.route("/")
def discovery_home():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    # All available skills
    skills = list(database.skills.find())

    # Current user's own skills
    my_skills = list(
        database.skills.find({
            "user_id": session["user_id"]
        })
    )

    return render_template(
        "discovery/browse.html",
        skills=skills,
        my_skills=my_skills
    )


# ==================================
# ADD SKILL
# ==================================

@discovery_bp.route("/add", methods=["GET", "POST"])
def add_skill():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    if request.method == "POST":

        skill_name = request.form.get(
            "skill_name", ""
        ).strip()

        category = request.form.get(
            "category", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        level = request.form.get(
            "level", ""
        ).strip()

        if not all([
            skill_name,
            category,
            description,
            level
        ]):
            flash(
                "Please fill in all fields.",
                "danger"
            )
            return redirect(
                url_for("discovery.add_skill")
            )

        database = get_database()

        skill = {
            "skill_name": skill_name,
            "category": category,
            "description": description,
            "level": level,
            "user_id": session["user_id"],
            "provider_name": session.get(
                "user_name", "User"
            ),
            "created_at": datetime.now(timezone.utc)
        }

        database.skills.insert_one(skill)

        flash(
            "Your skill has been added successfully!",
            "success"
        )

        return redirect(
            url_for("discovery.discovery_home")
        )

    return render_template(
        "discovery/add_skill.html"
    )


# ==================================
# MY SKILLS
# ==================================

@discovery_bp.route("/my-skills")
def my_skills():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    database = get_database()

    skills = list(
        database.skills.find({
            "user_id": session["user_id"]
        })
    )

    return render_template(
        "discovery/my_skills.html",
        skills=skills
    )


# ==================================
# EDIT SKILL
# ==================================

@discovery_bp.route(
    "/edit/<skill_id>",
    methods=["GET", "POST"]
)
def edit_skill(skill_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        skill_object_id = ObjectId(skill_id)
    except (InvalidId, TypeError):
        flash("Invalid skill ID.", "danger")
        return redirect(url_for("discovery.my_skills"))

    database = get_database()

    skill = database.skills.find_one({
        "_id": skill_object_id,
        "user_id": session["user_id"]
    })

    if not skill:
        flash(
            "Skill not found or you do not have permission.",
            "danger"
        )
        return redirect(url_for("discovery.my_skills"))

    if request.method == "POST":

        skill_name = request.form.get(
            "skill_name", ""
        ).strip()

        category = request.form.get(
            "category", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        level = request.form.get(
            "level", ""
        ).strip()

        if not all([
            skill_name,
            category,
            description,
            level
        ]):
            flash(
                "Please fill in all fields.",
                "danger"
            )

            return render_template(
                "discovery/edit_skill.html",
                skill=skill
            )

        database.skills.update_one(
            {
                "_id": skill_object_id,
                "user_id": session["user_id"]
            },
            {
                "$set": {
                    "skill_name": skill_name,
                    "category": category,
                    "description": description,
                    "level": level,
                    "updated_at": datetime.now(timezone.utc)
                }
            }
        )

        flash(
            "Your skill has been updated successfully!",
            "success"
        )

        return redirect(
            url_for("discovery.my_skills")
        )

    return render_template(
        "discovery/edit_skill.html",
        skill=skill
    )


# ==================================
# DELETE SKILL
# ==================================

@discovery_bp.route(
    "/delete/<skill_id>",
    methods=["POST"]
)
def delete_skill(skill_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    try:
        skill_object_id = ObjectId(skill_id)
    except (InvalidId, TypeError):
        flash("Invalid skill ID.", "danger")
        return redirect(url_for("discovery.my_skills"))

    database = get_database()

    result = database.skills.delete_one({
        "_id": skill_object_id,
        "user_id": session["user_id"]
    })

    if result.deleted_count == 1:
        flash(
            "Skill deleted successfully!",
            "success"
        )
    else:
        flash(
            "Skill not found or you do not have permission.",
            "danger"
        )

    return redirect(
        url_for("discovery.my_skills")
    )
