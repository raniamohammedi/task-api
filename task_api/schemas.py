"""Shapes of the requests and responses. FastAPI validates them for us."""

from datetime import date
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Email = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Status(StrEnum):
    TODO = "todo"
    DOING = "doing"
    DONE = "done"


class Credentials(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)


class User(BaseModel):
    id: int
    email: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TaskInput(BaseModel):
    title: Title
    status: Status = Status.TODO
    due: date | None = None


class Task(TaskInput):
    id: int
