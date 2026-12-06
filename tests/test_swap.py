
import pytest
from flask import Flask
from bson import ObjectId

from modules.swap_module.routes import swap_bp


# ==================================
# FAKE DATABASE
# ==================================

class FakeCursor(list):

    def sort(self, field, direction=-1):
        self.sort(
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

    def update_one(self, query, update):

        item = self.find_one(query)

        class Result:
            modified_count = 0

        result = Result()

        if item:
            item.update(update.get("$set", {}))
            result.modified_count = 1

        return result


class FakeDatabase:

    def __init__(self):
        self.skills = FakeCollection()
        self.swap_requests = FakeCollection()
        self.notifications = FakeCollection()


# ==================================
# PYTEST FIXTURES
# ==================================

@pytest.fixture
def app(monkeypatch):

    import modules.swap_module.routes as routes

    database = FakeDatabase()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
    )

    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret"

    app.register_blueprint(swap_bp)

    @app.route("/auth/login")
    def login():
        return "Login Page"

    @app.route("/skills/")
    def discovery_home():
        return "Browse Skills"

    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def database(monkeypatch):

    import modules.swap_module.routes as routes

    return routes.get_database()


@pytest.fixture
def logged_in_client(client):

    with client.session_transaction() as session:
        session["user_id"] = "requester-123"
        session["user_name"] = "Test Requester"

    return client


def add_test_skills(database):

    requested_skill_id = ObjectId()
    offered_skill_id = ObjectId()

    database.skills.items.extend([
        {
            "_id": requested_skill_id,
            "skill_name": "Graphic Design",
            "user_id": "provider-123",
            "provider_name": "Test Provider"
        },
        {
            "_id": offered_skill_id,
            "skill_name": "Python",
            "user_id": "requester-123",
            "provider_name": "Test Requester"
        }
    ])

    return requested_skill_id, offered_skill_id


def add_test_request(database):

    request_id = ObjectId()

    database.swap_requests.items.append({
        "_id": request_id,
        "requester_id": "requester-123",
        "requester_name": "Test Requester",
        "provider_id": "provider-123",
        "provider_name": "Test Provider",
        "requested_skill_id": "skill-123",
        "requested_skill_name": "Graphic Design",
        "status": "pending"
    })

    return request_id


# ==================================
# TEST 1: SEND SWAP REQUEST
# ==================================

def test_send_swap_request(logged_in_client, database):

    requested_id, offered_id = add_test_skills(database)

    response = logged_in_client.post(
        f"/swaps/send/{requested_id}",
        data={
            "offered_skill_id": str(offered_id)
        }
    )

    assert response.status_code == 302

    swap = database.swap_requests.find_one({
        "requester_id": "requester-123"
    })

    assert swap is not None
    assert swap["status"] == "pending"

    notification = database.notifications.find_one({
        "user_id": "provider-123"
    })

    assert notification is not None


# ==================================
# TEST 2: ACCEPT SWAP REQUEST
# ==================================

def test_accept_swap_request(logged_in_client, database):

    request_id = add_test_request(database)

    with logged_in_client.session_transaction() as session:
        session["user_id"] = "provider-123"
        session["user_name"] = "Test Provider"

    response = logged_in_client.post(
        f"/swaps/respond/{request_id}/accept"
    )

    assert response.status_code == 302

    swap = database.swap_requests.find_one({
        "_id": request_id
    })

    assert swap["status"] == "accepted"

    notification = database.notifications.find_one({
        "user_id": "requester-123"
    })

    assert notification is not None


# ==================================
# TEST 3: REJECT SWAP REQUEST
# ==================================

def test_reject_swap_request(logged_in_client, database):

    request_id = add_test_request(database)

    with logged_in_client.session_transaction() as session:
        session["user_id"] = "provider-123"
        session["user_name"] = "Test Provider"

    response = logged_in_client.post(
        f"/swaps/respond/{request_id}/reject"
    )

    assert response.status_code == 302

    swap = database.swap_requests.find_one({
        "_id": request_id
    })

    assert swap["status"] == "rejected"

    notification = database.notifications.find_one({
        "user_id": "requester-123"
    })

    assert notification is not None


# ==================================
# TEST 4: COMPLETE SWAP
# ==================================

def test_complete_swap(logged_in_client, database):

    request_id = add_test_request(database)

    database.swap_requests.items[0]["status"] = "accepted"

    response = logged_in_client.post(
        f"/swaps/complete/{request_id}"
    )

    assert response.status_code == 302

    swap = database.swap_requests.find_one({
        "_id": request_id
    })

    assert swap["status"] == "completed"

    notification = database.notifications.find_one({
        "user_id": "provider-123"
    })

    assert notification is not None


# ==================================
# TEST 5: UNAUTHORIZED SWAP ACCESS
# ==================================

def test_unauthorized_swap_access(logged_in_client, database):

    request_id = add_test_request(database)

    with logged_in_client.session_transaction() as session:
        session["user_id"] = "another-user-456"
        session["user_name"] = "Another User"

    response = logged_in_client.post(
        f"/swaps/respond/{request_id}/accept"
    )

    assert response.status_code == 302

    swap = database.swap_requests.find_one({
        "_id": request_id
    })

    assert swap["status"] == "pending"
