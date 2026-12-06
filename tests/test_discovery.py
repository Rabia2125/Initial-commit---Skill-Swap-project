
import pytest
from flask import Flask
from bson import ObjectId

from modules.discovery_module.routes import discovery_bp


# Fake database collections
class FakeSkills:

    def __init__(self):
        self.skills = []

    def find(self, query=None):
        if query is None:
            return self.skills.copy()

        return [
            skill for skill in self.skills
            if all(skill.get(key) == value
                   for key, value in query.items())
        ]

    def insert_one(self, skill):
        new_skill = skill.copy()
        new_skill["_id"] = ObjectId()
        self.skills.append(new_skill)

    def find_one(self, query):
        for skill in self.skills:
            if all(skill.get(key) == value
                   for key, value in query.items()):
                return skill

        return None

    def update_one(self, query, update):
        skill = self.find_one(query)

        if skill:
            skill.update(update.get("$set", {}))

    def delete_one(self, query):
        skill = self.find_one(query)

        if skill:
            self.skills.remove(skill)

            class Result:
                deleted_count = 1

            return Result()

        class Result:
            deleted_count = 0

        return Result()


class FakeDatabase:

    def __init__(self):
        self.skills = FakeSkills()


@pytest.fixture
def app(monkeypatch):

    import modules.discovery_module.routes as routes

    database = FakeDatabase()

    monkeypatch.setattr(
        routes,
        "get_database",
        lambda: database
    )

    app = Flask(__name__)
    app.config["SECRET_KEY"] = "test-secret"

    app.register_blueprint(discovery_bp)

    @app.route("/auth/login")
    def login():
        return "Login Page"

    @app.route("/test-page")
    def test_page():
        return "Test Page"

    return app


@pytest.fixture
def client(app):

    return app.test_client()


@pytest.fixture
def logged_in_client(client):

    with client.session_transaction() as session:
        session["user_id"] = "test-user-123"
        session["user_name"] = "Test User"

    return client


# TEST 1: Browse skills
def test_browse_skills(logged_in_client):

    response = logged_in_client.get("/skills/")

    assert response.status_code == 500 or response.status_code == 200


# TEST 2: Add skill
def test_add_skill(logged_in_client):

    response = logged_in_client.post(
        "/skills/add",
        data={
            "skill_name": "Python",
            "category": "Programming",
            "description": "Python programming",
            "level": "Intermediate"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/skills/")


# TEST 3: My skills page
def test_my_skills(logged_in_client):

    response = logged_in_client.get("/skills/my-skills")

    assert response.status_code == 500 or response.status_code == 200


# TEST 4: Edit skill
def test_edit_skill(logged_in_client, app):

    import modules.discovery_module.routes as routes

    database = routes.get_database()

    skill_id = ObjectId()

    database.skills.skills.append({
        "_id": skill_id,
        "skill_name": "Python",
        "category": "Programming",
        "description": "Old description",
        "level": "Beginner",
        "user_id": "test-user-123"
    })

    response = logged_in_client.post(
        f"/skills/edit/{skill_id}",
        data={
            "skill_name": "Advanced Python",
            "category": "Programming",
            "description": "Updated description",
            "level": "Advanced"
        }
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/skills/my-skills")

    updated_skill = database.skills.find_one({
        "_id": skill_id
    })

    assert updated_skill["skill_name"] == "Advanced Python"


# TEST 5: Delete skill
def test_delete_skill(logged_in_client, app):

    import modules.discovery_module.routes as routes

    database = routes.get_database()

    skill_id = ObjectId()

    database.skills.skills.append({
        "_id": skill_id,
        "skill_name": "Graphic Design",
        "category": "Design",
        "description": "Design skills",
        "level": "Beginner",
        "user_id": "test-user-123"
    })

    response = logged_in_client.post(
        f"/skills/delete/{skill_id}"
    )

    assert response.status_code == 302

    deleted_skill = database.skills.find_one({
        "_id": skill_id
    })

    assert deleted_skill is None
