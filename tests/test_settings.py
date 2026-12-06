
import pytest
from flask import Flask
from bson import ObjectId
from flask_bcrypt import Bcrypt

from modules.settings_module.routes import settings_bp


# ==================================
# FAKE COLLECTION
# ==================================

class FakeCollection:

    def __init__(self):
        self.items = []

    def matches(self, item, query):

        for key, value in query.items():

            if key == "$or":
                if not any(
                    self.matches(item, condition)
                    for condition in value
                ):
                    return False

            elif item.get(key) != value:
                return False

        return True

    def find_one(self, query):

        for item in self.items:
            if self.matches(item, query):
                return item

        return None

    def update_one(self, query, update):

        matched_count = 0

        for item in self.items:

            if self.matches(item, query):
                item.update(update["$set"])
                matched_count = 1
                break

        class Result:
            pass

        result = Result()
        result.matched_count = matched_count

        return result

    def delete_one(self, query):

        deleted_count = 0

        for item in self.items[:]:

            if self.matches(item, query):
                self.items.remove(item)
                deleted_count = 1
                break

        class Result:
            pass

        result = Result()
        result.deleted_count = deleted_count

        return result

    def delete_many(self, query):

        deleted_count = 0

        for item in self.items[:]:

            if self.matches(item, query):
                self.items.remove(item)
                deleted_count += 1

        class Result:
            pass

        result = Result()
        result.deleted_count = deleted_count

        return result


# ==================================
# FAKE DATABASE
# ==================================

class FakeDatabase:

    def __init__(self):

        self.users = FakeCollection()
        self.skills = FakeCollection()
        self.notifications = FakeCollection()
        self.messages = FakeCollection()
        self.reviews = FakeCollection()
        self.swap_requests = FakeCollection()


# ==================================
# PYTEST FIXTURES
# ==================================

@pytest.fixture
def app(monkeypatch):

    import modules.settings_module.routes as routes

    database = FakeDatabase()

    bcrypt = Bcrypt()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
    )

    monkeypatch.setattr(
        routes,
        "bcrypt",
        bcrypt
    )

    # Mock HTML template
    monkeypatch.setattr(
        routes,
        "render_template",
        lambda template_name, **context: (
            f"Rendered {template_name}"
        )
    )

    test_app = Flask(__name__)
    test_app.config["SECRET_KEY"] = "test-secret"

    test_app.register_blueprint(settings_bp)

    @test_app.route(
        "/auth/login",
        endpoint="auth.login"
    )
    def login():
        return "Login Page"

    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def database(app):

    import modules.settings_module.routes as routes
    return routes.get_database()


@pytest.fixture
def user_data(app, database):

    import modules.settings_module.routes as routes

    user_id = ObjectId()

    password_hash = routes.bcrypt.generate_password_hash(
        "oldpassword123"
    ).decode("utf-8")

    user = {
        "_id": user_id,
        "name": "Test User",
        "email": "test@example.com",
        "password": password_hash
    }

    database.users.items.append(user)

    return user


@pytest.fixture
def logged_in_client(client, user_data):

    with client.session_transaction() as session:
        session["user_id"] = str(user_data["_id"])
        session["user_name"] = user_data["name"]

    return client


# ==================================
# TEST 1: SETTINGS HOME
# ==================================

def test_settings_home(logged_in_client):

    response = logged_in_client.get("/settings/")

    assert response.status_code == 200
    assert b"settings/index.html" in response.data


# ==================================
# TEST 2: UPDATE PROFILE
# ==================================

def test_update_profile(
    logged_in_client,
    database,
    user_data
):

    response = logged_in_client.post(
        "/settings/update-profile",
        data={
            "name": "Updated User",
            "email": "updated@example.com"
        }
    )

    assert response.status_code == 302

    updated_user = database.users.find_one({
        "_id": user_data["_id"]
    })

    assert updated_user["name"] == "Updated User"
    assert updated_user["email"] == "updated@example.com"

    with logged_in_client.session_transaction() as session:
        assert session["user_name"] == "Updated User"


# ==================================
# TEST 3: CHANGE PASSWORD
# ==================================

def test_change_password(
    logged_in_client,
    database,
    user_data,
    app
):

    import modules.settings_module.routes as routes

    response = logged_in_client.post(
        "/settings/change-password",
        data={
            "current_password": "oldpassword123",
            "new_password": "newpassword123",
            "confirm_password": "newpassword123"
        }
    )

    assert response.status_code == 302

    updated_user = database.users.find_one({
        "_id": user_data["_id"]
    })

    assert routes.bcrypt.check_password_hash(
        updated_user["password"],
        "newpassword123"
    )


# ==================================
# TEST 4: INCORRECT CURRENT PASSWORD
# ==================================

def test_incorrect_current_password(
    logged_in_client,
    database,
    user_data
):

    response = logged_in_client.post(
        "/settings/change-password",
        data={
            "current_password": "wrongpassword",
            "new_password": "newpassword123",
            "confirm_password": "newpassword123"
        }
    )

    assert response.status_code == 302

    unchanged_user = database.users.find_one({
        "_id": user_data["_id"]
    })

    assert unchanged_user["password"] == user_data["password"]


# ==================================
# TEST 5: DELETE ACCOUNT
# ==================================

def test_delete_account(
    logged_in_client,
    database,
    user_data
):

    user_id = str(user_data["_id"])

    # Add sample associated data
    database.skills.items.append({
        "user_id": user_id
    })

    database.notifications.items.append({
        "user_id": user_id
    })

    database.messages.items.append({
        "sender_id": user_id,
        "receiver_id": "another-user"
    })

    database.reviews.items.append({
        "reviewer_id": user_id
    })

    database.swap_requests.items.append({
        "requester_id": user_id
    })

    response = logged_in_client.post(
        "/settings/delete-account",
        data={
            "password": "oldpassword123"
        }
    )

    assert response.status_code == 302

    assert database.users.find_one({
        "_id": user_data["_id"]
    }) is None

    assert len(database.skills.items) == 0
    assert len(database.notifications.items) == 0
    assert len(database.messages.items) == 0
    assert len(database.reviews.items) == 0
    assert len(database.swap_requests.items) == 0

    with logged_in_client.session_transaction() as session:
        assert "user_id" not in session
