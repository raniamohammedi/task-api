# Task API

[![tests](https://github.com/raniamohammedi/task-api/actions/workflows/tests.yml/badge.svg)](https://github.com/raniamohammedi/task-api/actions/workflows/tests.yml)

A REST API to manage personal tasks, with user accounts. Built with FastAPI and SQLite.

## Try it

Requires Python 3.11 or later.

```bash
pip install -r requirements.txt
uvicorn --factory task_api.main:app
```

Then open the interactive documentation at <http://localhost:8000/docs>. Or use Docker:

```bash
docker build -t task-api .
docker run -p 8000:8000 -v task-data:/data task-api
```

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/users` | Register |
| POST | `/sessions` | Log in and receive a token |
| DELETE | `/sessions` | Log out |
| GET | `/tasks` | List tasks (`status`, `limit`, `offset`) |
| POST | `/tasks` | Create a task |
| GET, PUT, DELETE | `/tasks/{id}` | Read, replace or delete a task |
| GET | `/health` | Check that the server runs |

Task routes need the header `Authorization: Bearer <token>`.

## Structure

```mermaid
flowchart LR
    C[Client] --> M[main.py: routes] --> R[repository.py: SQL] --> D[(SQLite)]
    M --> S[schemas.py: validation]
    M --> X[security.py: passwords and tokens]
```

## Design choices

- **Passwords** are hashed with scrypt and a random salt.
- **Tokens** are random, expire after 12 hours and are stored only as hashes.
- **Ownership** is checked in every SQL query. Another user's task returns 404, which does not reveal that it exists.
- **SQL injection** is prevented by using query parameters everywhere.

## Limits

There is no rate limit on login attempts, and SQLite suits a small number of users. A public deployment would need HTTPS, a rate limit and probably PostgreSQL.

## Run the tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
ruff check .
pytest
```

**En français :** une API REST de gestion de tâches avec comptes utilisateurs, authentification et tests automatisés.
