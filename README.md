# SchemeSaathi — AI-Powered Government Welfare Discovery Platform

**Tagline:** *The right government scheme, for the right person, at the right time.*

SchemeSaathi is a full-stack bilingual (English & ಕನ್ನಡ) web and Capacitor Android-ready platform enabling citizens—including digitally underserved citizens, farmers, students, senior citizens, women, and persons with disabilities—to discover verified Central Government and Karnataka Government welfare schemes without forced login.

## Architecture & Directory Structure

- `frontend/` — React.js + Vite + Tailwind CSS + Capacitor Android integration
- `backend/` — Python Flask REST APIs, SQLAlchemy ORM, Gemini AI integration, OCR & Expiry Checker, Deterministic Eligibility Engine, Admin RBAC & Audit Logging
- `database/` — SQLite schema initialization, safe first-admin CLI setup, and 30 official seed records (20 Central + 10 Karnataka)
- `docs/` — Architecture, API, testing, and official scheme source references
- `android/` — Capacitor Android build guide and native permissions setup

## Quick Start

### OCR Prerequisites
Image uploads and scanned PDFs require the Tesseract OCR executable and English language data; Kannada OCR is enabled when the `kan` traineddata is installed. Searchable PDFs use `pypdf` directly, while `pypdfium2` renders scanned PDF pages for OCR. On Windows, install Tesseract OCR (for example, UB Mannheim's installer) and select the English and Kannada language data as needed. Set `TESSERACT_CMD` in `.env` if `tesseract.exe` is not on `PATH`. On Debian/Ubuntu, install with `sudo apt install tesseract-ocr tesseract-ocr-eng tesseract-ocr-kan`.

### 1. Configure Environment
```bash
cp .env.example .env
# Set SECRET_KEY, JWT_SECRET_KEY, and optionally GEMINI_API_KEY
```

### 2. Backend Setup & Seed Database
```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Initialize SQLite database & seed 30 verified schemes:
python ..\database\initialization\init_db.py

# Create first administrator securely (no hardcoded default password):
python ..\database\initialization\init_admin.py

# Run backend API server (http://127.0.0.1:5000):
python run.py
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
# Opens http://localhost:5173 (proxies /api to http://127.0.0.1:5000)
```

### 4. Production Build (Single Server)
```bash
cd frontend
npm run build
cd ..\backend
python run.py
# Flask serves built frontend from frontend/dist on http://127.0.0.1:5000
```

### 5. Run Automated Tests
```bash
cd backend
pytest -v
```

### 6. Admin Dashboard Access
1. Create your administrator account via `python database/initialization/init_admin.py` (or set `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD` in `.env`).
2. Open `/admin/login` and sign in.

### 7. Android APK Build (Capacitor)
See [android/README_ANDROID.md](android/README_ANDROID.md) for complete Capacitor Android setup and APK build instructions.
