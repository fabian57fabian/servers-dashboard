# 🌐 Service Dashboard

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi" alt="FastAPI">
  <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Markdown-000000?style=for-the-badge&logo=markdown&logoColor=white" alt="Markdown">
</p>

A lightweight, responsive web dashboard to monitor and manage all your personal services across multiple servers. Features a clean, "Gemini-inspired" UI and allows you to write and edit wiki-style Markdown descriptions for every service directly from your browser. ✨

The dashboard now includes session-based login, role-based access, and an admin console for creating user accounts.

---

## 📑 Table of Contents
- [🚀 Features](#-features)
- [🧰 Tech Stack](#-tech-stack)
- [🗂️ Project Structure](#-project-structure)
- [⚙️ Getting Started](#-getting-started)
- [🛠️ Configuration](#-configuration-adding-services)
- [🧭 Usage](#-usage)

---

## 🚀 Features

- **Real-Time Status Monitoring**: Asynchronously checks if your services are online without freezing the page. ⚡
- **Multi-Protocol Support**: Checks web pages via HTTP/HTTPS and databases/Telegram bots via TCP ping. 🛡️
- **Built-in Markdown Editor**: Edit service descriptions on the fly using standard Markdown. 📝
- **Login and Roles**: Session-based auth with `user` and `admin` accounts. 🔐
- **Admin Console**: Admins can create new users from the web UI. 👥
- **Gemini-Inspired UI**: A modern, clean, and responsive design that looks great on both desktop and mobile. 💎
- **Containerized**: Fully Dockerized for instant deployment and easy management. 🐳
- **MongoDB Persistence**: Services are stored in MongoDB with a seeded default catalog on first run. 🗄️

---

## 🧰 Tech Stack

- **Backend**: Python 3.11, FastAPI, Uvicorn
- **Frontend**: HTML5, CSS3, Jinja2 Templates
- **Utilities**: 
    - `httpx` (for async requests)
    - `markdown` (for rendering wiki pages)
    - `motor` (for async MongoDB access)
    - `python-multipart` (for form handling)
    - FastAPI/Starlette session middleware for browser login
- **Deployment**: Docker & Docker Compose
- **Database**: MongoDB 7

---

## 🗂️ Project Structure

```text
.
├── docker-compose.yml       # Docker services configuration
├── Dockerfile               # Image build instructions
├── requirements.txt         # Python dependencies
├── README.md                # Project documentation
└── app/
    ├── main.py              # FastAPI backend and logic
    └── templates/
        ├── index.html       # Main dashboard UI
        └── edit.html        # Markdown editor UI
```

---

## ⚙️ Getting Started

### 📋 Prerequisites
- Docker and Docker Compose installed
- MongoDB is started automatically by Docker Compose
- Copy `.env.example` to `.env` and adjust the Mongo username, password, and host port before starting the stack

### 🚀 Installation & Execution
1. Clone or download this repository to your machine.
2. Open a terminal in the root directory.
3. Build and spin up the container:
   ```bash
   docker-compose up -d --build
   ```

### 🌐 Access the dashboard
- **Local**: [http://localhost:8000](http://localhost:8000)
- **Remote**: `http://<YOUR_SERVER_IP>:8000`

---

## 🛠️ Configuration (Adding Services)

Services are saved in MongoDB, in the `servers_dashboard.services` collection by default. The app seeds the collection with two starter services on the first run. 💾
If an old `app/data/services.json` file is present, the app imports it once on startup and renames it to `services.json.migrated` so it is not reused again.

The users collection lives in `servers_dashboard.users`. On first start, the app creates an initial admin account from the environment variables below if the collection is empty.

### Service Type Examples:

#### 1️⃣ Web Services (`"type": "http"`)
Use this for standard websites, web apps, and APIs.
```json
{
    "id": "1",
    "name": "Nextcloud",
    "type": "http",
    "address": "https://cloud.mydomain.com",
    "description": "Personal cloud storage.",
    "link": "https://cloud.mydomain.com"
}
```

#### 2️⃣ Databases & Bots (`"type": "tcp"`)
Use this for services that listen on a specific port (e.g., PostgreSQL, Redis). Format address as `HOST:PORT`.
```json
{
    "id": "2",
    "name": "Telegram Bot",
    "type": "tcp",
    "address": "192.168.1.50:8443",
    "description": "My custom python Telegram bot.",
    "link": ""
}
```

### Authentication and Access

- Visit `/login` to sign in.
- Regular users can view the dashboard and status checks.
- Admin users can also open `/admin` and create new accounts.
- Editing service descriptions is admin-only.

### Environment Variables

- `SECRET_KEY` - **required**, at least 32 characters. Signs the session cookie (which only carries an opaque session id and the CSRF token). The app refuses to start without it. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it logs every user out; it does **not** affect MCP API keys. `SESSION_SECRET_KEY` is still read as a deprecated fallback.
- `COOKIE_SECURE` - set to `true` when served over HTTPS (Secure session cookie and HSTS). Default `false`.
- `SESSION_MAX_AGE` - absolute session lifetime in seconds. Default `43200` (12 hours).
- `SESSION_IDLE_TIMEOUT` - seconds of inactivity after which a session expires. Default `7200` (2 hours).
- `INITIAL_ADMIN_USERNAME` - username for the first admin account.
- `INITIAL_ADMIN_PASSWORD` - password for the first admin account. Required when no user exists yet; at least 8 characters and not a well-known default (e.g. `admin123`).
- `INITIAL_ADMIN_ROLE` - role used for bootstrap, defaults to `admin`.

### Security Notes

- All state-changing browser requests (forms and `fetch`) carry a per-session CSRF token; the MCP endpoint uses Bearer auth instead.
- Responses include security headers (CSP, `X-Frame-Options`, `nosniff`, ...) and admin pages are served with `Cache-Control: no-store`.
- Sessions are stored server-side (`sessions` collection, TTL-indexed): the signed cookie only holds a random session id and the CSRF token. Logout deletes the session, so a copied cookie stops working immediately; sessions also expire after `SESSION_IDLE_TIMEOUT` of inactivity or `SESSION_MAX_AGE` in total. The user's role is read from the database on every request, and a new session and CSRF token are issued at each login. `SessionsRepository.delete_user_sessions` revokes all the sessions of a user (not exposed in the UI yet, since there is no password-change or user-deletion flow).
- Failed logins are rate limited per username (5 failures in 15 minutes, then HTTP 429), with the counters stored in MongoDB (`login_attempts`, TTL-indexed), so the limit is shared across workers and survives restarts. It is not keyed on the client IP, so it works behind Docker/reverse proxies; the trade-off is that someone can temporarily lock out a known username by failing on purpose. A successful login resets the counter.
- Passwords are hashed with argon2id (`argon2-cffi` defaults). Legacy `pbkdf2_sha256` hashes are still accepted and are upgraded transparently at login, as are argon2 hashes with outdated parameters.

### MCP Server

A [FastMCP](https://gofastmcp.com) server is exposed over streamable HTTP at `/mcp`. Every request must send `Authorization: Bearer <key>`; without any key it rejects all requests.

API keys are managed by admins in **Admin → MCP**: create, rotate (the old key stops working immediately) and delete. A key is displayed in a pop-up **only once**, when created or rotated. Only a SHA-256 hash of the key's secret (256 random bits, independent from `SECRET_KEY`) is stored in the `mcp_api_keys` collection, so it can't be shown again.

Tools:
- `list_services(tag?)` - returns all services, optionally filtered by tag.
- `add_services(services)` - adds a list of services (`name`, `address`, and optional `type` (`http`/`tcp`), `description`, `link`, `tags`). Each item is created independently; the result contains `created` and `errors` (duplicate name, invalid TCP `HOST:PORT`, ...).
- `edit_service(service_id, ...)` - edits one service by id; only the provided fields (`name`, `type`, `address`, `description`, `link`, `tags`) change, and `tags` replaces the existing list.

Example client config: `{"url": "http://localhost:9008/mcp", "headers": {"Authorization": "Bearer <key from Admin > MCP>"}}`

The Docker Compose file provides local defaults so the app starts immediately, but you should override them for real deployments.

---

## 🧭 Usage

- **Viewing Status**: Open the main page to see real-time status badges (Green = Up, Red = Down). ✅
- **Editing**: Click the **Edit** button on any service card to open the editor. You can use standard Markdown to document credentials, ports, or notes. 🧾
