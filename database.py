
from pymongo import MongoClient
from flask import current_app
from config import Config

client = None
db = None


def connect_database():
    global client, db

    if not Config.MONGO_URI:
        raise ValueError(
            "MONGO_URI is missing. Check your .env file."
        )

    client = MongoClient(Config.MONGO_URI)
    db = client[Config.DATABASE_NAME]

    client.admin.command("ping")

    print("MongoDB connection successful!")

    return db


def get_database():
    return current_app.extensions["mongo_db"]


def create_collections():
    database = connect_database()

    collections = [
        "users",
        "skills",
        "swap_requests",
        "messages",
        "notifications",
        "reviews"
    ]

    existing_collections = database.list_collection_names()

    for collection in collections:
        if collection not in existing_collections:
            database.create_collection(collection)
            print(f"Created: {collection}")
        else:
            print(f"Already exists: {collection}")

    # Create unique email index
    database.users.create_index("email", unique=True)

    print("Unique email index is ready!")
    print("All database collections are ready!")


if __name__ == "__main__":
    create_collections()
