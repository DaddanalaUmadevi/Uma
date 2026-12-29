import json
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import database
from backend.agent import run_agent


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
EXTERNAL_ACTION_PATTERN = re.compile(
    r"\b(send|email|publish|post|submit|delete|remove|deploy|purchase|buy|"
    r"pay|transfer|book|cancel|upload|share)\b",
    re.IGNORECASE,
)

@asynccontextmanager
async def lifespan(_: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="Autonomous AI Solutions",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class TaskRequest(BaseModel):
    task: str = Field(min_length=1, max_length=5000)


class ApprovalRequest(BaseModel):
    approved: bool


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _public_task(task: dict) -> dict:
    public = dict(task)
    public["plan"] = json.loads(public["plan"])
    return public


def _find_task(task_id: str) -> dict:
    task = database.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/tasks", status_code=202)
def create_task(request: TaskRequest, background_tasks: BackgroundTasks) -> dict:
    task_text = request.task.strip()
    if not task_text:
        raise HTTPException(status_code=422, detail="Task cannot be blank")

    requires_approval = bool(EXTERNAL_ACTION_PATTERN.search(task_text))
    now = _now()
    record = {
        "id": str(uuid4()),
        "task": task_text,
        "status": "awaiting_approval" if requires_approval else "queued",
        "progress": 0,
        "plan": "[]",
        "result": None,
        "error": None,
        "demo_mode": 0,
        "requires_approval": int(requires_approval),
        "approved": 0,
        "created_at": now,
        "updated_at": now,
    }
    database.create_task(record)
    if not requires_approval:
        background_tasks.add_task(process_task, record["id"])
    return _public_task(database.get_task(record["id"]))


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str) -> dict:
    return _public_task(_find_task(task_id))


@app.get("/api/history")
def history(limit: int = Query(default=20, ge=1, le=100)) -> list[dict]:
    return [_public_task(task) for task in database.list_tasks(limit)]


@app.post("/api/tasks/{task_id}/approval")
def approve_task(
    task_id: str,
    request: ApprovalRequest,
    background_tasks: BackgroundTasks,
) -> dict:
    task = _find_task(task_id)
    if task["status"] != "awaiting_approval":
        raise HTTPException(status_code=409, detail="Task is not waiting for approval")

    now = _now()
    if request.approved:
        database.update_task(
            task_id,
            status="queued",
            approved=1,
            updated_at=now,
        )
        background_tasks.add_task(process_task, task_id)
    else:
        database.update_task(
            task_id,
            status="cancelled",
            error="Task declined by the user.",
            updated_at=now,
        )
    return _public_task(database.get_task(task_id))


async def process_task(task_id: str) -> None:
    task = database.get_task(task_id)
    if task is None or task["status"] in {"cancelled", "completed"}:
        return

    database.update_task(task_id, status="planning", progress=5, updated_at=_now())

    async def report_progress(status: str, progress: int) -> None:
        database.update_task(
            task_id,
            status=status,
            progress=progress,
            updated_at=_now(),
        )

    try:
        result = await run_agent(task["task"], report_progress)
    except Exception as error:
        database.update_task(
            task_id,
            status="failed",
            error=f"Agent run failed: {error}",
            updated_at=_now(),
        )
        return

    database.update_task(
        task_id,
        status="completed",
        progress=100,
        plan=json.dumps(result["plan"]),
        result=result["result"],
        demo_mode=int(result["demo_mode"]),
        error=None,
        updated_at=_now(),
    )
