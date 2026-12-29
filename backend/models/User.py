from sqlmodel import SQLModel, Field
from pydantic import EmailStr

class UserBase(SQLModel):
    username: str = Field(index=True, unique=True)
    email: EmailStr = Field(index=True, unique=True)
    profile_image_url: str | None = Field(default=None)



class User(UserBase, table=True):
    id: int | None = Field(default=None, primary_key=True)
    hashed_password: str
    disabled: bool | None = Field(default=False)

class UserLogin(SQLModel):
    username: str
    password: str

class UserCreate(UserBase):
    password: str

class UserPublic(SQLModel):
    username: str
    profile_image_url: str | None = None