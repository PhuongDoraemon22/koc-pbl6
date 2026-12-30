from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..auth.schemas import normalize_email


class InvitationData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: str
    full_name: str = Field(default="", max_length=150)
    role: Literal["marketing", "marketing_manager"]

    _email = field_validator("email")(normalize_email)


class PeopleQuery(BaseModel):
    view: Literal["members", "invitations"] = "members"
    page: int = Field(default=1, ge=1, le=10000)
    page_size: int = Field(default=10, ge=1, le=50)
    search: str = Field(default="", max_length=100)
    role: Literal["", "marketing", "marketing_manager", "business_admin"] = ""
    status: Literal["", "active", "inactive", "pending", "accepted", "revoked", "expired"] = ""
