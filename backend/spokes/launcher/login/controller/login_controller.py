from fastapi import APIRouter

router = APIRouter(prefix="/login")

@router.get("")
def login():
    return {"message": "Login Page"}