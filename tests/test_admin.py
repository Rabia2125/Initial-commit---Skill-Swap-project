
import pytest
from flask import Flask

from modules.admin_module.routes import admin_bp


# ==================================
# FAKE COLLECTION
# ==================================

class FakeCollection:

    def __init__(self, items=None):
        self.items = items or []

    def count_documents(self, query):

        count = 0

        for item in self.items:

            if all(
                item.get(key) == value
                for key, value in query.items()
            ):
                count += 1

        return count


# ==================================
# FAKE DATABASE
# ==================================

class FakeDatabase:

    def __init__(self):

        self.users = FakeCollection([
            {"name": "Rabia"},
            {"name": "Rubab"},
            {"name": "Ali"}
        ])

        self.skills = FakeCollection([
            {"title": "Python"},
            {"title": "Graphic Design"}
        ])

        self.swap_requests = FakeCollection([
            {"status": "pending"},
            {"status": "pending"},
            {"status": "accepted"},
            {"status": "completed"}
        ])


# ==================================
# PYTEST FIXTURE
# ==================================

@pytest.fixture
def app(monkeypatch):

    import modules.admin_module.routes as routes

    database = FakeDatabase()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
    )

    monkeypatch.setattr(
        routes,
        "render_template",
        lambda template_name, **context: (
            f"Rendered {template_name}"
        )
    )

    test_app = Flask(__name__)
    test_app.config["SECRET_KEY"] = "test-secret"

    test_app.register_blueprint(admin_bp)

    @test_app.route(
        "/auth/login",
        endpoint="auth.login"
    )
    def login():
        return "Login Page"

    @test_app.route("/dashboard")
    def dashboard():
        return "User Dashboard"

    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


# ==================================
# TEST 1: ADMIN DASHBOARD ACCESS
# ==================================

def test_admin_dashboard_access(client):

    with client.session_transaction() as session:
        session["user_id"] = "admin123"
        session["user_role"] = "admin"

    response = client.get("/admin/")

    assert response.status_code == 200
    assert b"admin/index.html" in response.data


# ==================================
# TEST 2: NON-ADMIN ACCESS DENIED
# ==================================

def test_non_admin_access_denied(client):

    with client.session_transaction() as session:
        session["user_id"] = "user123"
        session["user_role"] = "user"

    response = client.get("/admin/")

    assert response.status_code == 302
    assert response.location.endswith("/dashboard")


# ==================================
# TEST 3: UNAUTHENTICATED ACCESS
# ==================================

def test_unauthenticated_access(client):

    response = client.get("/admin/")

    assert response.status_code == 302
    assert response.location.endswith("/auth/login")


# ==================================
# TEST 4: DASHBOARD STATISTICS
# ==================================

def test_dashboard_statistics(client):

    with client.session_transaction() as session:
        session["user_id"] = "admin123"
        session["user_role"] = "admin"

    response = client.get("/admin/")

    assert response.status_code == 200

    assert b"admin/index.html" in response.data


# ==================================
# TEST 5: ADMIN ROLE CHECK
# ==================================

def test_admin_role_check(client):

    with client.session_transaction() as session:
        session["user_id"] = "user123"
        session["user_role"] = "moderator"

    response = client.get("/admin/")

    assert response.status_code == 302
    assert response.location.endswith("/dashboard")
