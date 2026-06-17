# AI Coding Agent Instructions - Fab Dashboard

This guide provides essential context and conventions for AI agents working on the Fab Dashboard.

## 🚀 Build and Run

### Docker (Recommended)
```bash
docker compose up -d --build
```
Access the dashboard at http://localhost:8000.

### Local Development
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run from the `app/` directory:
   ```bash
   cd app
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
   **Important:** Running from the root directory will break template and data path resolution.

## 🏗️ Architecture & Technology

- **Backend:** [FastAPI](https://fastapi.tiangolo.com/) (Python 3.11).
- **Frontend:** Jinja2 SSR with custom CSS variables (Gemini-themed).
- **Persistence:** Local JSON file [app/data/services.json](app/data/services.json). No database.
- **Networking:** `httpx` for async HTTP checks, `socket` for TCP checks.

## 📁 Key Directories and Files

- [app/main.py](app/main.py) - Core logic, routes, and background status checking.
- [app/data/services.json](app/data/services.json) - Service definitions and status.
- [app/templates/index.html](app/templates/index.html) - Main dashboard UI.
- [app/templates/edit.html](app/templates/edit.html) - Service description editor (Markdown).

## 💡 Project Conventions

- **Service Types:** Supported types are `http` and `tcp`.
- **TCP Address Format:** Must be `HOST:PORT` (e.g., `192.168.1.10:80`).
- **Markdown Rendering:** Service `wiki` field contains Markdown, rendered in the UI.

## ⚠️ Known Pitfalls

1. **Path Resolution:** The application expects to be executed within the `app/` folder to locate `templates/` and `data/` siblings.
2. **Concurrent Writes:** JSON file persistence is simple; concurrent edits may lead to data loss.
3. **No Auth:** Currently, no security layer exists for the `/edit` routes.
