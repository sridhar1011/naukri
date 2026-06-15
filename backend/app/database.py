from pymongo import MongoClient
from dotenv import load_dotenv
import os

load_dotenv()

MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017/")
DATABASE_NAME = os.getenv("DATABASE_NAME", "naukri_db")

try:
    client = MongoClient(MONGODB_URL, serverSelectionTimeoutMS=5000)
    client.server_info()  # Check if connection is successful
    db = client[DATABASE_NAME]
    user_collection = db["users"]
except Exception as e:
    print(f"Warning: Could not connect to MongoDB: {e}")
    print("Running in mock mode - database operations will not persist")
    client = None
    db = None
    user_collection = None