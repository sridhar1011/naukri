from app.database import user_collection
from app.models.user import user_document

class UserService:

    @staticmethod
    def create_user(data):
        if user_collection is None:
            return "mock_user_id_123"
        user = user_document(data)
        result = user_collection.insert_one(user)
        return str(result.inserted_id)

    @staticmethod
    def get_user(user_id):
        if user_collection is None:
            return None
        return user_collection.find_one(
            {"_id": user_id}
        )