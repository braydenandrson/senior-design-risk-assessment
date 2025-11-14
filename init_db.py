import os
from pymongo import MongoClient
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

def init_db():
    """
    Connects to the database and creates a default admin user
    if one does not already exist.
    """
    load_dotenv()
    mongo_uri = os.getenv('MONGO_URI')

    if not mongo_uri:
        print("❌ Error: MONGO_URI not found in .env file. Cannot initialize database.")
        return

    print("Connecting to database to initialize...")
    try:
        client = MongoClient(mongo_uri)
        db = client.seniordesign # Explicitly use the 'seniordesign' database
        users_collection = db.users

        if users_collection.find_one({"username": "admin"}):
            print("✅ Admin user already exists. No action taken.")
        else:
            print("Admin user not found. Creating one...")
            users_collection.insert_one({
                "username": "admin",
                "password": generate_password_hash("admin123"),
                "role": "advisor"
            })
            print("✅ Default admin user created successfully.")
    
    except Exception as e:
        print(f"❌ An error occurred during database initialization: {e}")

if __name__ == '__main__':
    init_db()
