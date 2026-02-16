# Project Setup

This repo has a Django backend and a Vite + React frontend.

## Prerequisites

- Python 3.11+
- uv (https://docs.astral.sh/uv/)
- Node.js 20+
- PostgreSQL 14+

## Backend (Django)

From the repo root:

```powershell
uv venv .venv
```

Activate the venv (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
cd backend
uv pip install -r requirements.txt
```

Create .env in backend/.env:

```env
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=*

DB_NAME=your_db_name
DB_USER=your_db_user
DB_PASSWORD=your_db_password
DB_HOST=localhost
DB_PORT=5432
```

Create migrations and apply them:

```powershell
python manage.py makemigrations
python manage.py migrate
```

Create a Django admin superuser:

```powershell
python manage.py createsuperuser
```

When prompted, enter a username, email, and password. Use these to log into http://127.0.0.1:8000/admin/.

Start the backend server:

```powershell
python manage.py runserver
```

## Frontend (Vite + React)

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

The frontend runs on http://localhost:8080.

## Notes


- Ensure the PostgreSQL database and user exist before running migrations.
- Start PostgreSQL before running the backend.