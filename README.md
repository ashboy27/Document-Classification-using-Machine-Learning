# Document Classification System

A web application that takes unlabelled documents such as CVs, CNICs, student IDs, passports and driving licences, reads them with OCR, pulls out structured fields with an LLM, and groups them into document types using clustering. Users can then search the stored documents by text or by face.

This is a Final Year Project at FAST NUCES Karachi.

## Dataset

The system was initally run on 4,500 documents for clustering:

- 1362 resumes
- 1686 CNICs
- 830 NU student IDs
- 259 Pakistani passports
- 363 driving licences

The dataset contains personal information and is not part of this repository. For later matches, further new documents were used as later stage used semantic matching instead of clustering.

## Architecture

```mermaid
flowchart LR
    U["User (browser)"] --> FE["React frontend<br/>port 8080"]
    FE -->|REST| API["Django REST API<br/>port 8000"]

    API -->|files| OCR["PaddleOCR service"]
    OCR -->|raw text| LLM["Groq LLM<br/>field extraction"]
    LLM -->|structured fields| EMB["Voyage AI<br/>text embeddings"]
    API -->|ID photos| FACE["DeepFace<br/>face embeddings"]

    EMB --> CLS["HDBSCAN clustering<br/>and class matching"]
    FACE --> DB
    CLS --> DB[("PostgreSQL<br/>+ pgvector")]
    API <--> DB

    CACHE["ocr_cache_service<br/>pre-computed OCR and LLM results"] -.->|read first| API
```

Upload and classification flow:

```mermaid
flowchart TD
    A["Upload documents"] --> B["OCR"]
    B --> C["LLM field extraction"]
    C --> D["Text and face embeddings"]
    D --> E{"User has saved classes?"}
    E -->|No| F["HDBSCAN finds groups"]
    F --> G["User names and confirms groups"]
    G --> H["Groups saved as classes"]
    E -->|Yes| I["Compare with class centers<br/>cosine distance"]
    I --> J{"Distance under 0.35?"}
    J -->|Yes| K["Assign to closest class"]
    J -->|No| L["Mark as unknown"]
    L --> M["User reviews or creates a new class"]
    M --> H
```

- Django REST API in `backend/`, served on port 8000.
- React single page app in `frontend/`, served on port 8080 in development.
- `backend/backend/agent/domain/parsing/` runs the document pipeline. `ocr_processor.py` and `ocr_service_client.py` send files to a PaddleOCR service, and `llm_classifier.py` sends the OCR text to a Groq model and gets back the extracted fields as JSON.
- `backend/backend/agent/domain/text/` creates text embeddings with Voyage AI and handles text search.
- `backend/backend/agent/domain/face/` extracts faces and creates face embeddings with DeepFace (Facenet512), and handles face search.
- `backend/backend/agent/domain/clustering.py` clusters documents with HDBSCAN and assigns new documents to saved classes by cosine distance.
- `backend/backend/models.py` defines the database tables. Embeddings are stored as pgvector columns.
- `backend/backend/views/` has one viewset per resource: users, documents, classification options, document classifications, required field configs and search.
- `ocr_cache_service/` has optional scripts that pre-compute OCR and LLM results so large batches do not time out.
- `docs/` has the project proposal and the system design notes.

## How Classification Works

The first upload and later uploads are handled differently.

1. **First upload.** Documents are OCR'd, their fields are extracted, and they are embedded and clustered with HDBSCAN. The groups it finds are shown to the user, who names them. Saved groups become that user's classes.
2. **Later uploads.** Each new document is compared with the saved class centers. If the cosine distance to the closest class is under the threshold (0.35), it is assigned to that class. Otherwise it stays unclassified for the user to review or put in a new class.
3. **Required fields.** For each class, the user can list the fields that must be present, so incomplete documents are easy to spot.

## Search

- **By text:** the query is embedded and matched against stored document embeddings.
- **By face:** an uploaded photo is embedded and matched against the faces extracted from stored documents.

## Run From Start to Finish

### Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer
- A PostgreSQL 14+ database with the `pgvector` extension enabled (`CREATE EXTENSION vector;`)
- A Groq API key and a Voyage AI API key
- The URL of a running PaddleOCR service

### Backend

1. Open the project folder:

```powershell
cd D:\Desktop\Document-Classification-using-Machine-Learning
```

2. Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, run this once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

3. Install dependencies:

```powershell
cd backend
pip install -r requirements.txt
```

4. Create your environment file and fill in the values:

```powershell
Copy-Item .env.example .env
```

Required keys:

- `DATABASE_URL`
- `GROQ_API_KEY` (a second key, `GROQ_API_KEY_1`, is optional and used for load balancing)
- `VOYAGE_API_KEY`
- `PADDLE_OCR_SERVICE_URL`
- `DEEPFACE_MODEL` (the example file uses `Facenet512`)

5. Apply the migrations and create an admin user:

```powershell
python manage.py migrate
python manage.py createsuperuser
```

6. Start the backend:

```powershell
python manage.py runserver
```

The API is now at `http://127.0.0.1:8000` and the admin panel is at `http://127.0.0.1:8000/admin/`.

### Frontend

1. In a second terminal, open the frontend folder and create its environment file:

```powershell
cd frontend
Copy-Item .env.example .env
```

`VITE_API_BASE` must point to the backend, which is `http://127.0.0.1:8000` by default.

2. Install dependencies and start the dev server:

```powershell
npm install
npm run dev
```

3. Open your browser at `http://localhost:8080`, register an account and upload some documents.

## API

Everything is registered on a DRF router. The main endpoints are:

- `POST /documents/upload/` uploads files and runs OCR and field extraction.
- `POST /documents/classify/` clusters new documents or assigns them to saved classes.
- `POST /documents/save-classifications/` saves the groups the user confirmed.
- `GET /search/by-text/` searches by text.
- `POST /search/by-face/` searches by face.

The full schema is in `backend/openapi.json`.

## OCR Cache

Running OCR on a large batch can time out. The scripts in `ocr_cache_service/` run OCR and LLM extraction ahead of time and save the results as JSON files. The backend reads these files first and only calls the OCR service for documents that are not cached. The cache folders are git-ignored because they hold document contents. See `ocr_cache_service/README.md` for usage.

## Tech Stack

- Backend: Django 5, Django REST Framework, PostgreSQL, pgvector
- ML: PaddleOCR, Groq (Llama 3.1), Voyage AI, DeepFace, scikit-learn (HDBSCAN)
- Frontend: React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query
