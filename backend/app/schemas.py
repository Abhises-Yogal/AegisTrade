from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints


class RegisterIn(BaseModel):
    full_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    email: EmailStr
    # Upper bound stops absurdly long inputs from being fed to Argon2 (DoS).
    password: str = Field(min_length=12, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1, max_length=256)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105  (OAuth token type label, not a secret)
    expires_in: int  # seconds
