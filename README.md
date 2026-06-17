# 🌐 Service Dashboard

<p align="center">
  <img src="https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi" alt="FastAPI">
  <img src="https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/MongoDB-47A248?style=for-the-badge&logo=mongodb&logoColor=white" alt="MongoDB">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Markdown-000000?style=for-the-badge&logo=markdown&logoColor=white" alt="Markdown">
</p>

A lightweight, responsive web dashboard to monitor and manage all your personal services across multiple servers. Features a clean, "Gemini-inspired" UI and allows you to write and edit wiki-style Markdown descriptions for every service directly from your browser. ✨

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

Services are saved in MongoDB, in the `fab_dashboard.services` collection by default. The app seeds the collection with two starter services on the first run. 💾
If an old `app/data/services.json` file is present, the app imports it once on startup and renames it to `services.json.migrated` so it is not reused again.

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

---

## 🧭 Usage

- **Viewing Status**: Open the main page to see real-time status badges (Green = Up, Red = Down). ✅
- **Editing Descriptions**: Click the **Edit Wiki** button on any service card to open the editor. You can use standard Markdown to document credentials, ports, or notes. 🧾
