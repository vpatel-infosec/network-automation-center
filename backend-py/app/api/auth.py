from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel, EmailStr, Field

from app.core.security import ALGORITHM, SECRET_KEY, create_access_token, verify_password
from app.models.user import Role, User

router = APIRouter()
bearer_scheme = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8)


def serialize_user(user: User):
    return {
        "id": str(user.id),
        "name": user.name,
        "email": str(user.email),
        "role": user.role.value,
    }


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise unauthorized

    email = payload.get("sub")
    if not email:
        raise unauthorized

    user = await User.find_one({"email": email})
    if not user or not user.active:
        raise unauthorized
    return user


@router.get("/setup-status")
async def setup_status():
    return {"needsSetup": await User.find_one({}) is None}


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(request: RegisterRequest):
    if await User.find_one({}) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Initial administrator is already configured",
        )

    user = User(
        name=request.name.strip(),
        email=str(request.email).lower(),
        password_hash=User.hash_password(request.password),
        role=Role.ADMIN,
    )
    await user.insert()
    return {"user": serialize_user(user)}


@router.post("/login")
async def login(request: LoginRequest):
    user = await User.find_one({"email": str(request.email).lower()})
    if not user or not user.active or not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access_token = create_access_token(data={"sub": user.email, "role": user.role.value})
    return {"token": access_token, "user": serialize_user(user)}


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    return {"user": serialize_user(user)}
