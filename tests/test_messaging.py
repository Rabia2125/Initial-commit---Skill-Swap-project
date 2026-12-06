
import pytest
from flask import Flask
from bson import ObjectId

from modules.messaging_module.routes import messaging_bp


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

            if key == "$or":
                if not any(
                    self.matches(item, condition)
                    for condition in value
                ):
                    return False

            elif isinstance(value, dict) and "$in" in value:
                if item.get(key) not in value["$in"]:
                    return False

            elif item.get(key) != value:
                return False

        return True

    def find(self, query=None):

        if query is None:
            return FakeCursor(self.items.copy())

        return FakeCursor([
            item for item in self.items
            if self.matches(item, query)
        ])

    def find_one(self, query):

        for item in self.items:
            if self.matches(item, query):
                return item

        return None

    def insert_one(self, document):

        new_document = document.copy()
        new_document["_id"] = ObjectId()
        self.items.append(new_document)

        class Result:
            inserted_id = new_document["_id"]

        return Result()


class FakeDatabase:

    def __init__(self):
        self.swap_requests = FakeCollection()
        self.messages = FakeCollection()


# ==================================
# PYTEST FIXTURES
# ==================================

@pytest.fixture
def app(monkeypatch):

    import modules.messaging_module.routes as routes

    database = FakeDatabase()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
    )

    # Mock templates so tests do not depend on HTML files
    monkeypatch.setattr(
        routes,
        "render_template",
        lambda template_name, **context: (
            f"Rendered {template_name}"
        )
    )

    test_app = Flask(__name__)
    test_app.config["SECRET_KEY"] = "test-secret"

    test_app.register_blueprint(messaging_bp)

    @test_app.route("/auth/login")
    def login():
        return "Login Page"

    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def logged_in_client(client):

    with client.session_transaction() as session:
        session["user_id"] = "requester-123"
        session["user_name"] = "Test Requester"

    return client


@pytest.fixture
def database(app):

    import modules.messaging_module.routes as routes
    return routes.get_database()


def add_swap(database, status="accepted"):

    request_id = ObjectId()

    database.swap_requests.items.append({
        "_id": request_id,
        "requester_id": "requester-123",
        "requester_name": "Test Requester",
        "provider_id": "provider-123",
        "provider_name": "Test Provider",
        "status": status
    })

    return request_id


# ==================================
# TEST 1: MESSAGES HOME
# ==================================

def test_messages_home(logged_in_client, database):

    add_swap(database)

    response = logged_in_client.get("/messages/")

    assert response.status_code == 200
    assert b"messaging/index.html" in response.data


# ==================================
# TEST 2: OPEN ACCEPTED SWAP CHAT
# ==================================

def test_open_accepted_chat(logged_in_client, database):

    request_id = add_swap(database, "accepted")

    response = logged_in_client.get(
        f"/messages/chat/{request_id}"
    )

    assert response.status_code == 200
    assert b"messaging/chat.html" in response.data


# ==================================
# TEST 3: SEND MESSAGE
# ==================================

def test_send_message(logged_in_client, database):

    request_id = add_swap(database)

    response = logged_in_client.post(
        f"/messages/chat/{request_id}",
        data={
            "message": "Hello, let's start our skill swap!"
        }
    )

    assert response.status_code == 302

    message = database.messages.find_one({
        "swap_request_id": str(request_id)
    })

    assert message is not None
    assert message["message"] == "Hello, let's start our skill swap!"
    assert message["sender_id"] == "requester-123"
    assert message["receiver_id"] == "provider-123"


# ==================================
# TEST 4: COMPLETED SWAP CHAT
# ==================================

def test_completed_swap_chat(logged_in_client, database):

    request_id = add_swap(database, "completed")

    response = logged_in_client.get(
        f"/messages/chat/{request_id}"
    )

    assert response.status_code == 200
    assert b"messaging/chat.html" in response.data


# ==================================
# TEST 5: UNAUTHORIZED CHAT ACCESS
# ==================================

def test_unauthorized_chat_access(logged_in_client, database):

    request_id = add_swap(database)

    with logged_in_client.session_transaction() as session:
        session["user_id"] = "another-user-456"

    response = logged_in_client.get(
        f"/messages/chat/{request_id}"
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/messages/")
