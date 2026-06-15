from fastapi import APIRouter
from app.schemas.user_schema import UserCreate
from app.services.user_service import UserService

router = APIRouter()

@router.post("/users")
def create_user(user: UserCreate):

    user_id = UserService.create_user(user)

    return {
        "message": "User Created",
        "id": user_id
    }