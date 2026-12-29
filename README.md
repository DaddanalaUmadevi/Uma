# Autonomous AI Solutions

A local-first AI workspace for writing and analysis tasks. The frontend is served by FastAPI, tasks are planned, completed, and reviewed through a local Ollama model, and task history is stored in SQLite.

## What it includes

- Dark responsive dashboard with task submission, progress, and recent history.
- Bounded planner (at most five steps), executor, and reviewer workflow.
- Local Ollama integration; clearly labeled demo output when Ollama cannot respond.
- SQLite persistence and result downloads as `.txt` files.
- Approval gate for requests that appear to involve consequential actions.
- Tests for task creation, status, history, approval, validation, and missing tasks.

This app only prepares writing and analysis results. It has no integrations or capabilities to send, publish, delete, purchase, deploy, or otherwise take external actions. Approval allows draft preparation only; it does not authorize or trigger an external action.

## Requirements

- Windows 10 or later
- Python 3.10+
- Ollama for live local model responses (optional; demo mode works without it)

## Install and run on Windows

Open PowerShell in the project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
```

If PowerShell prevents environment activation, either allow it for the current terminal with `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` and activate again, or call the virtual-environment Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### Optional: enable Ollama

Install Ollama for Windows, then open a second PowerShell terminal and download a model:

```powershell
ollama pull llama3.2
ollama serve
```

Keep Ollama running. The backend defaults to `http://127.0.0.1:11434/api/generate` and the `llama3.2` model. To choose another installed model, set `OLLAMA_MODEL` before starting the API:

```powershell
$env:OLLAMA_MODEL = "qwen2.5:3b"
```

### Start the app

From the project folder, with the virtual environment active:

```powershell
python -m uvicorn backend.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). FastAPI serves the frontend and API from one local address. If Ollama is not running or the configured model is unavailable, tasks complete with demo output and the dashboard displays a demo-mode notice.

To store the SQLite database somewhere else, set `DATABASE_PATH` before starting the API:

```powershell
$env:DATABASE_PATH = "C:\path\to\autonomous-ai-tasks.sqlite3"
```

## Run tests

With the virtual environment active:

```powershell
python -m pytest -q
```

## API

- `GET /api/health` — application health.
- `POST /api/tasks` — create a task. JSON body: `{"task":"..."}`. Returns HTTP 202 and its current status.
- `GET /api/tasks/{task_id}` — get status, progress, plan, and result.
- `GET /api/history?limit=20` — recent tasks (limit 1–100).
- `POST /api/tasks/{task_id}/approval` — approve or decline a task requiring a gate. JSON body: `{"approved":true}`.

Example in PowerShell:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/tasks `
  -ContentType "application/json" `
  -Body '{"task":"Write a short welcome note for a new teammate"}'
```

## Project layout

```text
autonomous-ai-solutions/
├── frontend/
│   ├── index.html       # Dashboard structure and accessible controls
│   ├── style.css        # Dark responsive theme and progress/result states
│   └── script.js        # Fetch API calls, polling, approval, history, downloads
├── backend/
│   ├── main.py          # FastAPI routes, approval gate, background workflow
│   ├── agent.py         # Bounded Ollama planner, executor, reviewer, demo fallback
│   ├── database.py      # SQLite schema and task persistence
│   └── requirements.txt
├── tests/
│   └── test_api.py      # Focused endpoint and approval tests
├── .gitignore
└── README.md
```

The database is created automatically at `backend/tasks.db` on first startup and is ignored by Git.
