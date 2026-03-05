from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    username: str
    tenant_name: str


class CurrentUser(BaseModel):
    id: int
    username: str
    tenant_id: int
    tenant_name: str
