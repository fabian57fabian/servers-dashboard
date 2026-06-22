# AI Coding Agent Instructions - Servers Dashboard

This guide provides essential context and conventions for AI agents working on the Servers Dashboard.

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
- **Persistence:** MongoDB via Motor. The default collection is `servers_dashboard.services`.
- **Networking:** `httpx` for async HTTP checks, `socket` for TCP checks.

## 📁 Key Directories and Files

- [app/main.py](app/main.py) - Core logic, routes, and background status checking.
- [app/repositories/services_repository.py](app/repositories/services_repository.py) - Mongo repository for service records.
- [app/repositories/users_repository.py](app/repositories/users_repository.py) - Mongo repository for user accounts and bootstrap admin seeding.
- [app/routers/](app/routers) - APIRouters for auth, services, and admin flows.
- [app/dependencies/auth.py](app/dependencies/auth.py) - Session and role helpers for protected routes.
- [app/templates/index.html](app/templates/index.html) - Main dashboard UI.
- [app/templates/edit.html](app/templates/edit.html) - Service description editor (Markdown).

## 💡 Project Conventions

- **Service Types:** Supported types are `http` and `tcp`.
- **TCP Address Format:** Must be `HOST:PORT` (e.g., `192.168.1.10:80`).
- **Markdown Rendering:** Service `description` contains Markdown and is rendered in the UI.
- **Repository Pattern:** Keep Mongo access inside `app/repositories/*_repository.py` files and return cleaned plain dictionaries to the routes.
- **Auth Pattern:** Use session cookies, dependency-based role checks, and router separation for auth, service, and admin concerns.

## 🧩 Adding a New Mongo Repository

When a task introduces a new Mongo collection and service, follow the same pattern as `ServicesRepository`:

1. Create a new repository module in [app/repositories](app/repositories) with one class per collection.
2. In the repository `__init__`, validate `MONGODB_URI` and `MONGODB_DB`, create the `AsyncIOMotorClient`, and bind `self.database` plus `self.collection` using an explicit `collection_name`.
3. Add an `initialize()` method for any startup work such as `ping` checks, index creation, or seed data.
4. Add a `close()` method that closes the Motor client.
5. Return sanitized dictionaries from repository methods instead of raw Mongo documents.
6. Wire the repository into [app/main.py](app/main.py) startup and shutdown events, then expose it through a small getter or dependency helper for the route handlers.
7. Add or update routes, templates, and any validation logic that depends on the new service or collection fields.
8. If the new service needs a new status check or protocol, update the branching logic in the API handler and keep the address parsing explicit.

## ⚠️ Known Pitfalls

1. **Path Resolution:** The application expects to be executed within the `app/` folder to locate `templates/` and `data/` siblings.
2. **Mongo Startup:** The app depends on `MONGODB_URI` and `MONGODB_DB`; repository initialization will fail fast if they are missing.
3. **Protected Routes:** The dashboard now requires login, and `/edit` plus `/admin` are admin-only.
