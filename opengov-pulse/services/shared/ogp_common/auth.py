"""
Authentication and authorization utilities.
"""

import os
import hashlib
from datetime import datetime, timedelta
from typing import Optional, List, Callable
from functools import wraps

from fastapi import Depends, HTTPException, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from pydantic import BaseModel

SECRET_KEY = os.getenv("JWT_SECRET_KEY", "ogp-super-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours


class TokenData(BaseModel):
    user_id: str
    email: Optional[str] = None
    roles: List[str] = []
    permissions: List[str] = []
    exp: Optional[datetime] = None


class User(BaseModel):
    id: str
    email: Optional[str] = None
    name: Optional[str] = None
    roles: List[str] = []
    permissions: List[str] = []
    organization: Optional[str] = None


class JWTHandler:
    def __init__(self, secret_key: str = SECRET_KEY, algorithm: str = ALGORITHM):
        self.secret_key = secret_key
        self.algorithm = algorithm

    def create_access_token(
        self,
        user_id: str,
        email: Optional[str] = None,
        roles: List[str] = None,
        permissions: List[str] = None,
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        roles = roles or ["public"]
        permissions = permissions or ["read"]

        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

        payload = {
            "sub": user_id,
            "email": email,
            "roles": roles,
            "permissions": permissions,
            "exp": expire,
            "iat": datetime.utcnow(),
        }

        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def decode_token(self, token: str) -> TokenData:
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            return TokenData(
                user_id=payload.get("sub"),
                email=payload.get("email"),
                roles=payload.get("roles", []),
                permissions=payload.get("permissions", []),
                exp=datetime.fromtimestamp(payload.get("exp")),
            )
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token has expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    def verify_token(self, token: str) -> bool:
        try:
            self.decode_token(token)
            return True
        except HTTPException:
            return False


class APIKeyAuth:
    @staticmethod
    def hash_key(api_key: str) -> str:
        return hashlib.sha256(api_key.encode()).hexdigest()

    @staticmethod
    def verify_key(api_key: str, stored_hash: str) -> bool:
        return APIKeyAuth.hash_key(api_key) == stored_hash


security = HTTPBearer(auto_error=False)
jwt_handler = JWTHandler()


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> Optional[User]:
    if credentials:
        token_data = jwt_handler.decode_token(credentials.credentials)
        return User(
            id=token_data.user_id,
            email=token_data.email,
            roles=token_data.roles,
            permissions=token_data.permissions,
        )

    if x_api_key:
        from .database import get_db_session
        from sqlalchemy import text

        with get_db_session() as db:
            key_hash = APIKeyAuth.hash_key(x_api_key)
            result = db.execute(
                text("SELECT * FROM api_keys WHERE key_hash = :hash AND is_active = true"),
                {"hash": key_hash},
            ).fetchone()

            if result:
                db.execute(
                    text("UPDATE api_keys SET last_used_at = NOW() WHERE key_hash = :hash"),
                    {"hash": key_hash},
                )
                return User(
                    id=f"api_key:{result.id}",
                    email=result.owner_email,
                    roles=["api_user"],
                    permissions=result.permissions or ["read"],
                    organization=result.owner_organization,
                )

    return User(id="anonymous", roles=["public"], permissions=["read"])


def require_role(required_roles: List[str]):
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            user: User = kwargs.get("current_user")
            if not user:
                raise HTTPException(status_code=401, detail="Authentication required")

            if not any(role in user.roles for role in required_roles):
                raise HTTPException(
                    status_code=403,
                    detail=f"Required roles: {required_roles}",
                )
            return await func(*args, **kwargs)
        return wrapper
    return decorator


def require_permission(required_permissions: List[str]):
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            user: User = kwargs.get("current_user")
            if not user:
                raise HTTPException(status_code=401, detail="Authentication required")

            if not any(perm in user.permissions for perm in required_permissions):
                raise HTTPException(
                    status_code=403,
                    detail=f"Required permissions: {required_permissions}",
                )
            return await func(*args, **kwargs)
        return wrapper
    return decorator
