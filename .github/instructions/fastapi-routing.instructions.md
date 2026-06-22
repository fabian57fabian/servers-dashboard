---
description: "FastAPI route organization, session auth, and admin/user router conventions for servers-dashboard."
applyTo: "app/**/*.py"
---

# FastAPI Routing Conventions

- Keep `app/main.py` as the composition root only: initialize repositories, add middleware, register routers, and define exception handlers.
- Put browser login/logout in `app/routers/auth.py`.
- Put dashboard, status, and service edit routes in `app/routers/services.py`.
- Put admin-only user management routes in `app/routers/admin.py`.
- Put request-scoped auth helpers and dependencies in `app/dependencies/auth.py`.
- Use `app/state.py` for shared repository getters and setters instead of importing repositories directly between routers.
- Session auth uses signed cookies. Store the user id and role in the session, but resolve the current user from MongoDB on each request.
- Protect dashboard and status routes with authenticated-user dependencies, and protect edit/admin routes with admin-only dependencies.
- Keep repository methods returning cleaned dictionaries for templates and routes. Do not expose password hashes outside auth lookup paths.
- Use HTML redirects for browser-facing auth failures on page routes, but keep `/api/*` routes returning JSON errors.