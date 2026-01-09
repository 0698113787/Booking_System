## Purpose
Give quick, repo-specific guidance for AI coding agents working on Wax Booking System (Flask monolith).

## Big picture
- Single-process Flask app: `app.py` contains app config, models (User, Booking, BusinessSettings), routes, and helper functions. It's a monolithic service (no separate backend/service directories).
- Data: SQLAlchemy ORM persisted to `DATABASE_URL` (defaults to `sqlite:///wax_booking.db`). `db.create_all()` runs on startup.
- Templates & UI: server-side Jinja templates in `templates/` and styling/JS in `static/`.

## Key files to read first
- `app.py` — the canonical source of truth (models, auth decorators, email helpers, admin logic).
- `templates/` — UI structure; examples: `admin_navbar.html` shows session usage (`session.user_id`, `session.username`, `session.is_admin`).
- `static/` — CSS and small client JS for mobile nav and flash handling.

## How to run locally (Windows)
1. Activate virtualenv (PowerShell):
   & C:\Users\<you>\Desktop\wax_booking_system\env\Scripts\Activate.ps1
2. Install deps (if needed): `pip install -r requirements.txt`
3. Provide env vars (create `.env`) — see "Important env vars" below.
4. Start server: `python app.py` (the file calls `db.create_all()` and then `app.run(...)`).

Note: `FLASK_DEBUG` env var controls debug mode; `python app.py` is the intended entrypoint.

## Important env vars (discoverable in `app.py`)
- `SECRET_KEY` — session signing fallback used if missing.
- `DATABASE_URL` — SQLAlchemy URL; default `sqlite:///wax_booking.db`.
- `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD` — email via Flask-Mail.
- `ADMIN_EMAIL` — dedicated admin notification recipient (defaults set in code).
- `FLASK_DEBUG` — toggles `app.run(debug=...)`.

## Patterns & conventions
- Auth state is stored in Flask `session` keys: `user_id`, `username`, and `is_admin`. Use these keys when reading session in templates/routes.
- Admin check uses `admin_required` decorator in `app.py`. Use it for any admin-only routes.
- Business settings are stored in DB table `BusinessSettings` and accessed via helper functions `get_business_setting` / `set_business_setting`.
- Email flows centralize through `send_email()` which calls `send_email_flask_mail()`; admin/user notifications are `send_admin_notification()` and `send_booking_confirmation()`.

## Database / model changes
- There is no migration tooling. `app.py` runs `db.create_all()` at startup. After changing models:
  - Delete or rename `wax_booking.db` (or point `DATABASE_URL` to a new DB), then restart the app to recreate tables.
  - Keep schema changes minimal or add a migration tool (Alembic) before making large changes.

## Testing & CI
- No tests or CI found in repo. Keep PRs small, and manually exercise key web flows (signup/login/bookings/admin approve).

## Security & operational notes
- `app.py` creates a default admin user if absent with username `admin` and password `admin123` — change or remove this behavior before production.
- Emails print debug information when credentials are missing or sending fails; configure real SMTP creds in `.env` for end-to-end email flows.
- Sensitive values should be supplied via `.env` (project already uses `python-dotenv`).

## How an AI agent should approach changes
- Read `app.py` end-to-end before refactors — it contains cross-cutting logic (auth, models, email, business rules).
- When editing templates, follow existing session and flash message patterns (see `templates/admin_navbar.html`): flash categories `'success'|'danger'|'warning'` are used for UI styling.
- For database work, prefer small migrations or a documented reset procedure (delete DB file + restart).

## Quick examples (use these as reference snippets)
- Check admin-only endpoint pattern: `@app.route('/admin/api/dashboard-data')` followed by `@admin_required`.
- Session check in templates: `{% if session.user_id and session.is_admin %}` — rely on these keys when rendering admin UI.

---
If any part of the app's runtime, env, or workflows is unclear, tell me which area to expand (run steps, env matrix, model boundaries, or email testing). I'll iterate.
