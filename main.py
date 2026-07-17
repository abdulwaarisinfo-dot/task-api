"""
Task Management REST API
-------------------------
A small in-memory Task Management API built with FastAPI.

- No database or file storage: tasks live in a Python list in memory.
- Data resets whenever the server restarts.
- Interactive API docs available at /docs (Swagger UI) and /redoc.
"""

from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Task API",
    version="1.0",
    description="A simple in-memory Task Management API built with FastAPI.",
)

# ---------------------------------------------------------------------------
# Pydantic models (request/response validation)
# ---------------------------------------------------------------------------


class TaskCreate(BaseModel):
    """Schema for creating a new task. Only 'title' is required."""

    title: str

    @field_validator("title")
    @classmethod
    def title_must_not_be_empty(cls, value: str) -> str:
        # Reject missing/blank/whitespace-only titles.
        if value is None or not value.strip():
            raise ValueError("Title must not be empty")
        return value.strip()


class TaskUpdate(BaseModel):
    """Schema for updating a task. Both fields are optional."""

    title: str | None = None
    done: bool | None = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank_if_provided(cls, value: str | None) -> str | None:
        # If a title is provided at all, it must not be empty/blank.
        if value is not None and not value.strip():
            raise ValueError("Title must not be empty")
        return value.strip() if value is not None else value


class Task(BaseModel):
    """Schema representing a task as returned to clients."""

    id: int
    title: str
    done: bool


# ---------------------------------------------------------------------------
# In-memory "database"
# ---------------------------------------------------------------------------
# A plain Python list acts as our storage. Restarting the app clears all data.
tasks: list[dict] = [
    {"id": 1, "title": "Learn FastAPI", "done": False},
    {"id": 2, "title": "Build CRUD API", "done": False},
    {"id": 3, "title": "Push to GitHub", "done": True},
]


def _next_id() -> int:
    """Compute the next available integer id for a new task."""
    return max((task["id"] for task in tasks), default=0) + 1


def _find_task_or_404(task_id: int) -> dict:
    """Look up a task by id, or raise a 404 HTTPException with a clear message."""
    for task in tasks:
        if task["id"] == task_id:
            return task
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Task {task_id} not found",
    )


# ---------------------------------------------------------------------------
# Custom error handling
# ---------------------------------------------------------------------------
# By default, FastAPI wraps HTTPException.detail as {"detail": ...}.
# The spec wants {"error": "..."} instead, so we override that behavior here.
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail},
    )


# Pydantic validation errors (e.g. empty title) should surface as 400s.
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request, exc: RequestValidationError):
    # Extract the first, most relevant error message for a clean response.
    first_error = exc.errors()[0]
    message = first_error.get("msg", "Invalid request data")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": message},
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get(
    "/",
    summary="API info",
    description="Returns basic metadata about the API, including name, version, and available endpoints.",
)
def read_root():
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks"],
    }


@app.get(
    "/health",
    summary="Health check",
    description="Simple health check endpoint used to verify the API is running.",
)
def health_check():
    return {"status": "ok"}


@app.get(
    "/tasks",
    response_model=list[Task],
    summary="List all tasks",
    description="Returns the full list of tasks currently stored in memory.",
)
def list_tasks():
    return tasks


@app.get(
    "/tasks/{task_id}",
    response_model=Task,
    summary="Get a single task",
    description="Returns a single task by its id. Returns 404 if the task does not exist.",
)
def get_task(task_id: int):
    return _find_task_or_404(task_id)


@app.post(
    "/tasks",
    response_model=Task,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new task",
    description=(
        "Creates a new task with the given title. The id is assigned automatically "
        "and 'done' defaults to false. Returns 400 if the title is missing or empty."
    ),
)
def create_task(task: TaskCreate):
    new_task = {"id": _next_id(), "title": task.title, "done": False}
    tasks.append(new_task)
    return new_task


@app.put(
    "/tasks/{task_id}",
    response_model=Task,
    summary="Update a task",
    description=(
        "Updates the title and/or done status of an existing task. "
        "Returns 404 if the task does not exist, or 400 if the provided title is invalid."
    ),
)
def update_task(task_id: int, update: TaskUpdate):
    task = _find_task_or_404(task_id)

    if update.title is not None:
        task["title"] = update.title
    if update.done is not None:
        task["done"] = update.done

    return task


@app.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a task",
    description="Deletes a task by its id. Returns 404 if the task does not exist.",
)
def delete_task(task_id: int):
    task = _find_task_or_404(task_id)
    tasks.remove(task)
    # 204 No Content must not return a response body.
    return None