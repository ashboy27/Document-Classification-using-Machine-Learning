# Intelligent Document Classification & Search

A full-stack system that takes a pile of unlabelled documents (CVs, CNICs, student IDs, passports, licences, ...), reads them with OCR, extracts structured fields with an LLM, **discovers the document types on its own** through clustering, and lets users search the result by **text** or by **face**.

> Final Year Project - Machine Learning / Document Intelligence

## How it works

```
Upload ─► OCR (PaddleOCR) ─► LLM field extraction (Groq) ─► Text embeddings (Voyage AI)
                                                                   │
              Face embeddings (DeepFace / Facenet512) ◄── ID photos│
                                                                   ▼
                              HDBSCAN clustering ─► user names the groups ─► saved as classes
                                                                   │
              Later uploads ─► nearest saved class (cosine distance) or "unknown" for review
```

1. **First upload (discovery mode):** documents are OCR'd, structured by the LLM, embedded and clustered with HDBSCAN. Unknown groups are shown to the user, who names and confirms them. Those groups become that user's classes.
2. **Later uploads (assignment mode):** each new document is matched to the closest saved class by cosine distance. Anything that doesn't fit is kept aside for review or a new class.
3. **Search:** semantic text search over document embeddings, and face search over extracted face embeddings (pgvector).
4. **Required fields:** per class, users define which fields must be present, so incomplete documents are easy to spot.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Django 5, Django REST Framework, drf-yasg (OpenAPI) |
| Database | PostgreSQL with pgvector |
| OCR | PaddleOCR (served as a separate service) |
| LLM extraction | Groq (Llama 3.1) |
| Embeddings | Voyage AI (text), DeepFace Facenet512 (faces) |
| Clustering | HDBSCAN (scikit-learn) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query |

## Repository layout

```
backend/              Django project
  backend/            App: models, views, serializers, migrations
    agent/            ML pipeline: parsing (OCR + LLM), text, face, clustering
  config/             Django settings and URLs
  scripts/            Maintenance scripts (e.g. rebuild face embeddings)
frontend/             React single-page app
  src/pages/          Login, Register, Upload, View, Search by text/face, Required fields
ocr_cache_service/    Optional scripts to pre-compute OCR / LLM results
docs/                 Project proposal and system design notes
```

## Getting started

### Prerequisites
Python 3.11+, Node.js 20+, a PostgreSQL 14+ database with the `pgvector` extension, and API keys for Groq and Voyage AI. A PaddleOCR service endpoint is also required.

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd backend
pip install -r requirements.txt
copy .env.example .env      # then fill in the values
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The API is served at http://127.0.0.1:8000 and the Django admin at `/admin/`.

### Frontend

```powershell
cd frontend
copy .env.example .env      # point it at the backend URL
npm install
npm run dev
```

The app runs at http://localhost:8080.

### Configuration

All settings live in `backend/.env` (see `backend/.env.example`): database URL, Groq and Voyage keys, the OCR service URL and the face model. **Never commit your real `.env`.**

## API overview

Resources are registered on a DRF router: `users`, `documents`, `classification-options`, `document-classifications`, `required-field-configs` and `search`. Key endpoints:

- `POST /documents/upload/` - upload and process files
- `POST /documents/classify/` - cluster or classify processed documents
- `POST /documents/save-classifications/` - confirm groups as classes
- `GET  /search/by-text/` and `POST /search/by-face/`

The full schema is in [`backend/openapi.json`](backend/openapi.json).

## Dataset

The system was evaluated on roughly 350 documents: 1362 resumes, 1686 CNICs, 830 NU student IDs, 259 Pakistani passports and 363 driving licences. The dataset contains personal information and is **not** included in this repository.

## Docs

- [Project proposal](docs/Proposal.docx)
- [System design notes](docs/system-design-notes.txt)
