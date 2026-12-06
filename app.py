
from flask import (
    Flask,
    render_template,
    session,
    redirect,
    url_for
)

from config import Config
from extensions import bcrypt, mail
from database import connect_database

from modules.auth_module.routes import auth_bp
from modules.discovery_module.routes import discovery_bp
from modules.swap_module.routes import swap_bp
from modules.messaging_module.routes import messaging_bp
from modules.admin_module.routes import admin_bp
from modules.notifications_module.routes import notifications_bp
from modules.settings_module.routes import settings_bp


def create_app():

    app = Flask(__name__)

    # Load application configuration
    app.config.from_object(Config)

    # Connect MongoDB database
    app.extensions["mongo_db"] = connect_database()

    # Initialize Flask extensions
    bcrypt.init_app(app)
    mail.init_app(app)

    # Register application modules
    app.register_blueprint(auth_bp)
    app.register_blueprint(discovery_bp)
    app.register_blueprint(swap_bp)
    app.register_blueprint(messaging_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(settings_bp)

    # ==================================
    # HOME PAGE ROUTE
    # ==================================

    @app.route("/")
    def home():

        return render_template("home.html")

    # ==================================
    # DASHBOARD ROUTE
    # ==================================

    @app.route("/dashboard")
    def dashboard():

        if "user_id" not in session:
            return redirect(url_for("auth.login"))

        database = app.extensions["mongo_db"]

        user_id = session["user_id"]

        # Count user's skills
        my_skills_count = database.skills.count_documents({
            "user_id": user_id
        })

        # Count active swaps
        active_swaps_count = database.swap_requests.count_documents({
            "$or": [
                {"requester_id": user_id},
                {"provider_id": user_id}
            ],
            "status": "accepted"
        })

        # Count completed swaps
        completed_swaps_count = database.swap_requests.count_documents({
            "$or": [
                {"requester_id": user_id},
                {"provider_id": user_id}
            ],
            "status": "completed"
        })

        # Count unread notifications
        unread_notifications_count = database.notifications.count_documents({
            "user_id": user_id,
            "is_read": False
        })

        return render_template(
            "dashboard/index.html",
            my_skills_count=my_skills_count,
            active_swaps_count=active_swaps_count,
            completed_swaps_count=completed_swaps_count,
            unread_notifications_count=unread_notifications_count
        )

    return app


# ==================================
# CREATE FLASK APPLICATION
# ==================================

app = create_app()


if __name__ == "__main__":

    app.run(
        debug=True,
        use_reloader=False
    )
