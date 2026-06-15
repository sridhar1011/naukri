from datetime import datetime

def user_document(data):
    return {
        "name": data.name,
        "email": data.email,
        "age": data.age,
        "created_at": datetime.utcnow()
    }