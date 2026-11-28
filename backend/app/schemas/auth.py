from datetime import datetime

from pydantic import Field

from app.schemas.business import BusinessOut, UserOut
from app.schemas.common import ApiModel


class LoginIn(ApiModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class LoginOut(ApiModel):
    token: str = Field(description="Session token. Send as `Authorization: Bearer <token>`.")
    expires_at: datetime
    user: UserOut


class MeOut(ApiModel):
    user: UserOut
    business: BusinessOut
    session_expires_at: datetime


class ChangePasswordIn(ApiModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)
