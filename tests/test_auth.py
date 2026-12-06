
import pytest
from flask import Flask
from bson import ObjectId
from pymongo.errors import DuplicateKeyError

from extensions import bcrypt
from modules.auth_module.routes import auth_bp


# Fake database for testing
class FakeUsers:

    def __init__(self):
        self.users = []

    def insert_one(self, user):
        if any(existing["email"] == user["email"]
               for existing in self.users):
            raise DuplicateKeyError("Duplicate email")

        new_user = user.copy()
        new_user["_id"] = ObjectId()
        self.users.append(new_user)

    def find_one(self, query):
        for user in self.users:
            if user["email"] == query["email"]:
                return user

        return None


class FakeDatabase:

    def __init__(self):
        self.users = FakeUsers()


@pytest.fixture
def app(monkeypatch):

    import modules.auth_module.routes as auth_routes

    database = FakeDatabase()

    monkeypatch.setattr(
        auth_routes,
        "get_database",
        lambda: database
    )

    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret-key"

    bcrypt.init_app(app)

    app.register_blueprint(auth_bp)

    @app.route("/dashboard")
    def dashboard():
        return "User Dashboard"

    @app.route("/admin/")
    def admin_dashboard():
        return "Admin Dashboard"

    return app


@pytest.fixture
def client(app):
    return app.test_client()


# TEST 1: Signup with valid information
def test_signup_success(client):

    response = client.post(
        "/auth/signup",
        data={
            "name": "Test User",
            "email": "test@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/login")


# TEST 2: Signup with duplicate email
def test_signup_duplicate_email(client):

    client.post(
        "/auth/signup",
        data={
            "name": "Test User",
            "email": "test@example.com",
            "password": "password123"
        }
    )

    response = client.post(
        "/auth/signup",
        data={
            "name": "Another User",
            "email": "test@example.com",
            "password": "password456"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/signup")


# TEST 3: Signup with empty fields
def test_signup_empty_fields(client):

    response = client.post(
        "/auth/signup",
        data={
            "name": "",
            "email": "",
            "password": ""
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/signup")


# TEST 4: Login with valid credentials
def test_login_success(client, app):

    with app.app_context():
        password_hash = bcrypt.generate_password_hash(
            "password123"
        ).decode("utf-8")

    import modules.auth_module.routes as auth_routes

    database = auth_routes.get_database()

    database.users.users.append({
        "_id": ObjectId(),
        "name": "Test User",
        "email": "test@example.com",
        "password": password_hash,
        "role": "user"
    })

    response = client.post(
        "/auth/login",
        data={
            "email": "test@example.com",
            "password": "password123"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")


# TEST 5: Login with incorrect password
def test_login_invalid_password(client, app):

    with app.app_context():
        password_hash = bcrypt.generate_password_hash(
            "password123"
        ).decode("utf-8")

    import modules.auth_module.routes as auth_routes

    database = auth_routes.get_database()

    database.users.users.append({
        "_id": ObjectId(),
        "name": "Test User",
        "email": "test@example.com",
        "password": password_hash,
        "role": "user"
    })

    response = client.post(
        "/auth/login",
        data={
            "email": "test@example.com",
            "password": "wrongpassword"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/login")
