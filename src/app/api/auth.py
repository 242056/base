from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.app.core.config import settings
from src.app.core.security import create_access_token, hash_password, verify_password
from src.app.core.deps import get_users_repo
from src.app.db.repositories import UsersRepository
from src.app.models.users import TokenResponse, UserCreate, UserOut

router = APIRouter()


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(user: UserCreate, users: UsersRepository = Depends(get_users_repo)):
    existing = await users.get_by_email(user.email)     #проверяем есть ли такой email
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    password_hash = hash_password(user.password)     #Хешируем пароль
    user_obj = await users.create(user.email, password_hash)
    return UserOut(id=str(user_obj["id"]), email=user.email)


from fastapi.security import OAuth2PasswordRequestForm

@router.post("/jwt/login", response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends(), users: UsersRepository = Depends(get_users_repo)):
    db_user = await users.get_by_email(form_data.username)
    if not db_user or not verify_password(form_data.password, db_user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    token = create_access_token(sub=str(db_user["id"]))
    return TokenResponse(access_token=token, token_type="bearer", expires_in=settings.JWT_EXPIRE_MINUTES)

