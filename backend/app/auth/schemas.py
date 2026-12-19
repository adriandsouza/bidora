from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class Register(Login):
    name: str = Field(min_length=2, max_length=100)
