
import pytest
from flask import Flask
from bson import ObjectId

from modules.notifications_module.routes import notifications_bp


# ==================================
# FAKE DATABASE
# ==================================

class FakeCursor(list):

    def sort(self, field, direction=1):
        super().sort(
            key=lambda item: item.get(field),
            reverse=(direction == -1)
        )
        return self


class FakeCollection:

    def __init__(self):
        self.items = []

    def matches(self, item, query):

        for key, value in query.items():

            if item.get(key) != value:
                return False

        return True

    def find(self, query=None):

        if query is None:
            return FakeCursor(self.items.copy())

        return FakeCursor([
            item for item in self.items
            if self.matches(item, query)
        ])

    def count_documents(self, query):

        return sum(
            1 for item in self.items
            if self.matches(item, query)
        )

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

    def update_many(self, query, update):

        matched_count = 0

        for item in self.items:

            if self.matches(item, query):
                item.update(update["$set"])
                matched_count += 1

        class Result:
            pass

        result = Result()
        result.matched_count = matched_count

        return result


class FakeDatabase:

    def __init__(self):
        self.notifications = FakeCollection()


# ==================================
# PYTEST FIXTURES
# ==================================

@pytest.fixture
def app(monkeypatch):

    import modules.notifications_module.routes as routes

    database = FakeDatabase()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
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

    test_app.register_blueprint(notifications_bp)

    # Register login endpoint with correct name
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
def logged_in_client(client):

    with client.session_transaction() as session:
        session["user_id"] = "user-123"

    return client


@pytest.fixture
def database(app):

    import modules.notifications_module.routes as routes
    return routes.get_database()


def add_notification(
    database,
    user_id="user-123",
    is_read=False
):

    notification_id = ObjectId()

    database.notifications.items.append({
        "_id": notification_id,
        "user_id": user_id,
        "message": "New swap request received",
        "is_read": is_read
    })

    return notification_id


# ==================================
# TEST 1: NOTIFICATIONS HOME
# ==================================

def test_notifications_home(logged_in_client, database):

    add_notification(database)

    response = logged_in_client.get("/notifications/")

    assert response.status_code == 200
    assert b"notifications/index.html" in response.data


# ==================================
# TEST 2: MARK ONE NOTIFICATION AS READ
# ==================================

def test_mark_notification_as_read(
    logged_in_client,
    database
):

    notification_id = add_notification(database)

    response = logged_in_client.post(
        f"/notifications/read/{notification_id}"
    )

    assert response.status_code == 302

    notification = database.notifications.find({
        "_id": notification_id,
        "user_id": "user-123"
    })

    assert notification[0]["is_read"] is True


# ==================================
# TEST 3: MARK ALL NOTIFICATIONS AS READ
# ==================================

def test_mark_all_notifications_as_read(
    logged_in_client,
    database
):

    add_notification(database)
    add_notification(database)
    add_notification(database)

    response = logged_in_client.post(
        "/notifications/read-all"
    )

    assert response.status_code == 302

    unread_count = database.notifications.count_documents({
        "user_id": "user-123",
        "is_read": False
    })

    assert unread_count == 0


# ==================================
# TEST 4: USER ONLY SEES OWN NOTIFICATIONS
# ==================================

def test_user_only_sees_own_notifications(
    logged_in_client,
    database
):

    add_notification(database, "user-123")
    add_notification(database, "another-user-456")

    response = logged_in_client.get("/notifications/")

    assert response.status_code == 200

    user_notifications = database.notifications.find({
        "user_id": "user-123"
    })

    assert len(user_notifications) == 1
    assert user_notifications[0]["user_id"] == "user-123"


# ==================================
# TEST 5: UNAUTHORIZED ACCESS
# ==================================

def test_unauthorized_notifications_access(client):

    response = client.get("/notifications/")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/auth/login")
