"""HTTP routes. Run with: uvicorn --factory task_api.main:app"""

import os
import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .database import connect, create_tables
from .repository import EmailTaken, TaskRepository, UserRepository
from .schemas import Credentials, Status, Task, TaskInput, Token, User
from .security import hash_password, hash_token, new_token, verify_password

bearer = HTTPBearer(auto_error=False)
# Checked when the email is unknown, so both cases take a similar time.
DUMMY_HASH = hash_password("not a real password")


def get_connection(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect(request.app.state.database)
    try:
        yield connection
    finally:
        connection.close()


Connection = Annotated[sqlite3.Connection, Depends(get_connection)]
Header = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


def get_user(connection: Connection, header: Header) -> sqlite3.Row:
    user = UserRepository(connection).by_session(hash_token(header.credentials)) if header else None
    if user is None:
        raise HTTPException(401, "Invalid or expired token", {"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[sqlite3.Row, Depends(get_user)]


def get_tasks(connection: Connection, user: CurrentUser) -> TaskRepository:
    return TaskRepository(connection, user["id"])


Tasks = Annotated[TaskRepository, Depends(get_tasks)]


def found(row: sqlite3.Row | None) -> dict:
    if row is None:
        raise HTTPException(404, "Task not found")
    return dict(row)


def create_app(database: str = "tasks.db") -> FastAPI:
    create_tables(database)
    app = FastAPI(title="Task API", version="1.0.0")
    app.state.database = database

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/users", status_code=201)
    def register(data: Credentials, connection: Connection) -> User:
        try:
            user_id = UserRepository(connection).create(data.email, hash_password(data.password))
        except EmailTaken as error:
            raise HTTPException(409, "Email already registered") from error
        return User(id=user_id, email=data.email)

    @app.post("/sessions", status_code=201)
    def log_in(data: Credentials, connection: Connection) -> Token:
        users = UserRepository(connection)
        user = users.by_email(data.email)
        valid = verify_password(data.password, user["password_hash"] if user else DUMMY_HASH)
        if user is None or not valid:
            raise HTTPException(401, "Wrong email or password")
        token = new_token()
        users.open_session(user["id"], hash_token(token))
        return Token(access_token=token)

    @app.delete("/sessions", status_code=204)
    def log_out(connection: Connection, user: CurrentUser, header: Header) -> None:
        UserRepository(connection).close_session(hash_token(header.credentials))

    @app.post("/tasks", status_code=201, response_model=Task)
    def create_task(data: TaskInput, tasks: Tasks):
        return dict(tasks.create(data))

    @app.get("/tasks", response_model=list[Task])
    def list_tasks(
        tasks: Tasks,
        status: Status | None = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
        offset: Annotated[int, Query(ge=0)] = 0,
    ):
        return [dict(row) for row in tasks.list(status, limit, offset)]

    @app.get("/tasks/{task_id}", response_model=Task)
    def get_task(task_id: int, tasks: Tasks):
        return found(tasks.get(task_id))

    @app.put("/tasks/{task_id}", response_model=Task)
    def update_task(task_id: int, data: TaskInput, tasks: Tasks):
        return found(tasks.update(task_id, data))

    @app.delete("/tasks/{task_id}", status_code=204)
    def delete_task(task_id: int, tasks: Tasks) -> None:
        if not tasks.delete(task_id):
            raise HTTPException(404, "Task not found")

    return app


def app() -> FastAPI:
    """Factory used by uvicorn --factory, so importing this module creates no file."""
    return create_app(os.getenv("DATABASE", "tasks.db"))
