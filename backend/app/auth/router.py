from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.auth.schemas import Login, Register
from app.core.database import Session
from app.core.security import current_user, passwords, set_session
from app.users.models import User

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

def public_user(user: User) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role}

@router.post("/register", status_code=201)
async def register(body: Register, response: Response):
    user = User(email=str(body.email).lower(), name=body.name, password_hash=passwords.hash(body.password), role="BUYER")
    try:
        async with Session.begin() as session:
            session.add(user)
            await session.flush()
    except IntegrityError as error:
        raise HTTPException(409, "Email is already registered") from error
    set_session(response, user)
    return public_user(user)

@router.post("/login")
async def login(body: Login, response: Response):
    async with Session() as session:
        user = await session.scalar(select(User).where(User.email == str(body.email).lower()))
    # Always perform an expensive hash verification, including unknown accounts.
    fallback = "$argon2id$v=19$m=65536,t=3,p=4$RHVtbXlTYWx0Rm9yVGltaW5n$gqN9kXdIbvYvBRpVUwPQMHKaG0nJlLB9TnH2tTl4lTA"
    valid = passwords.verify(body.password, user.password_hash if user else fallback)
    if user is None or not valid:
        raise HTTPException(401, "Invalid email or password")
    set_session(response, user)
    return public_user(user)

@router.get("/me")
async def me(user: User = Depends(current_user)):
    return public_user(user)

@router.post("/logout", status_code=204)
async def logout(response: Response, user: User = Depends(current_user)):
    async with Session.begin() as session:
        locked = await session.scalar(select(User).where(User.id == user.id).with_for_update())
        locked.token_version += 1
    response.delete_cookie("session", path="/")
    response.delete_cookie("csrf", path="/")
