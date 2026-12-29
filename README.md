# CivicFix AI — Smart Civic Complaint Management & Monitoring Platform

> **Report. Verify. Resolve.**  
> Smarter Complaints. A Cleaner, Better Kuppam.

CivicFix AI is a full-stack, role-based, AI-assisted civic grievance management and monitoring platform built for **Kuppam, Andhra Pradesh**. Citizens submit geo-located complaints with multi-photo evidence, track their lifecycle, withdraw eligible complaints, receive in-app notifications, and verify/rate resolutions. Authorized **Municipal Officers** and **Administrators** operate a restricted complaint map (clustering, heatmap, color-coded status markers), AI verification & duplicate review queues, smart rule-based officer recommendations, location hotspot analytics, storage monitoring, and platform configuration.

---

## Key Features

### Strict Role-Based Access Control (RBAC)
- **Citizen (`/dashboard`, `/report`, `/complaints`, `/complaints/:code`, `/track`, `/profile`)**
  - Submit complaints with GPS detection ("Detect My Current Location" + OpenStreetMap Nominatim reverse geocoding with graceful offline fallback) or manual draggable map pin.
  - Multi-photograph evidence upload (up to 5 configurable `JPG/JPEG/PNG/WEBP` files) with category-specific upload guidelines, previews, progress bar, and SHA-256 deduplication.
  - Track own complaints, inspect AI verification results, view before-and-after resolution photographs via JWT-authenticated `<AuthImage>`, and withdraw eligible complaints with a mandatory reason.
  - Verify completed resolutions and submit 1–5 star ratings/feedback.
  - Persistent in-app notifications (`NotificationBell`).
  - **Cannot** access the complete complaint map, other citizens' complaints, or protected images belonging to other users.
- **Municipal Officer (`/officer`, `/map`)**
  - Department-scoped work queue with Urgent/Critical KPI, search, category, priority, and location filters.
  - Restricted authorized map view (`/map`, `GET /api/complaints/map`) showing color-coded markers, clustering, density heatmap, filters, and auto-refresh.
  - Update status, add inspection & resolution notes, upload multiple resolution proof photographs, and re-run AI verification.
- **Administrator (`/admin`, `/map`)**
  - Overview KPIs (Total, Pending/Active, Resolved, Withdrawn, Critical/Urgent, Resolution Rate, Average Citizen Rating).
  - Manage complaints, assign departments & specific officers (with **deterministic rule-based Smart Officer Suggestions**), inspect AI Verification & Human Review queues, and compare potential duplicates side by side.
  - Manage Citizens (search, complaint counts, activate/deactivate), Staff/Officers (create with hashed temporary passwords, edit, reassign, deactivate, reset password), Departments, and Categories (descriptions, upload guidelines, default department).
  - View Location Hotspots & Recurring Issues analytics, monitor backend storage quota/dedup savings, safely clean up orphaned files, and edit database-persisted platform settings.

### AI & Analytics Engine (Honestly Labeled)
- **TF-IDF + Logistic Regression NLP classifier (`sklearn_tfidf_logreg`)** for civic category prediction, gibberish detection, and priority keyword mapping (`critical`, `urgent`, `high`, `medium`, `low`).
- **Image Quality & Perceptual Hash (`Pillow` + `ImageHash`)** checks resolution, brightness, blur/sharpness, and near-duplicate visual matching.
- **Multi-Signal Duplicate Detector** combining GPS proximity, category match, text similarity, and pHash distance (never auto-deletes — routes flagged items for human review).
- **Optional Vision-Text Adapter (`openai/clip-vit-base-patch32`)** is **disabled by default** (`ENABLE_CLIP=0`) and honestly reported as unavailable when PyTorch/Transformers are not installed.
- **Smart Officer Assignment Recommender** is explicitly labeled as a **deterministic rule-based scorer** (category/department match + active workload + ward history), distinct from ML inference.
- **Location Hotspot Analytics** uses real database aggregation over stored complaint coordinates and wards.

### Security Highlights
- Password hashing via Werkzeug (`scrypt`/`pbkdf2:sha256`), JWT access & refresh tokens (`Flask-JWT-Extended`), empty initial login fields with no hardcoded demo credentials in UI.
- Role validation on every protected endpoint (`401` unauthenticated, `403` wrong role / cross-citizen / cross-department).
- **Restricted Map API (`GET /api/complaints/map`)** accessible exclusively to `admin` and `officer` roles.
- **Protected Uploads (`GET /uploads/complaints/<filename>`)** verified against JWT identity and complaint ownership/department before streaming. Frontend renders protected images using blob URLs (`<AuthImage>`), avoiding tokens in query strings.
- Strict server-side image validation (`JPEG/PNG/WEBP` magic/format verification), rate limiting on login/register/submit/geocode, CORS allow-list, and HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite 6, Tailwind CSS 3, React Router 6, Axios, Lucide React, Leaflet + React-Leaflet (OpenStreetMap), Chart.js (`react-chartjs-2`) |
| **Backend** | Python Flask 3.1, SQLAlchemy 2.x, Flask-Migrate / Alembic, Flask-JWT-Extended, Marshmallow, Flask-CORS |
| **AI / Image Processing** | scikit-learn (TF-IDF + Logistic Regression), Pillow, ImageHash, NumPy *(optional CLIP adapter disabled by default)* |
| **Database** | SQLite (active local dev DB: `backend/civicfix_dev.db`), MySQL 8.0 / PostgreSQL compatible via `DATABASE_URL` |
| **Testing** | pytest (38 automated backend tests), ESLint, Vite production build |

---

## Project Structure

```text
yukthi/
├── backend/
│   ├── app/
│   │   ├── ai/                  # NLP classifier, image quality, pHash, duplicate detector, optional CLIP adapter
│   │   ├── models/              # User, Department, Complaint, ComplaintImage, ComplaintAssignment, Notification, Feedback, Category, PlatformSetting, AIVerification, StatusHistory
│   │   ├── routes/              # auth, complaints, departments, analytics, staff, notifications, admin_platform
│   │   ├── schemas/             # Marshmallow validation schemas
│   │   ├── services/            # complaint, ai, ai_recommender, analytics, notification, storage, backfill, seed
│   │   └── utils/               # decorators, file_upload, rate_limit
│   ├── migrations/              # Alembic database migrations (head: 9a95f8a8b626)
│   ├── tests/                   # 38 pytest unit, integration, RBAC & upgrade feature tests
│   ├── uploads/complaints/      # Protected local upload storage (outside frontend)
│   ├── .env.example
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── public/images/           # andhra.jpg, gandikota.jpg, temple.jpg
│   ├── src/
│   │   ├── components/          # common (AuthImage, NotificationBell, Badges), charts, maps, complaints, admin, layout
│   │   ├── context/             # AuthContext, ToastContext
│   │   ├── pages/               # public, citizen, admin/officer (route-level React.lazy code splitting)
│   │   ├── services/            # api, auth, complaint, admin, staff, ai, analytics, map, department, platform
│   │   └── utils/               # constants, formatters
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── database/                    # Optional MySQL init scripts
├── docs/                        # API, Architecture, Database Schema, Testing & blueprint reference
├── docker-compose.yml           # Optional MySQL 8.0 container config
└── README.md
```

---

## Quick Start (Local Development — Windows PowerShell)

### 1. Backend Setup

```powershell
cd D:\yukthi\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# Edit .env to set strong SECRET_KEY and JWT_SECRET_KEY values

$env:FLASK_ENV = "development"
$env:FLASK_DEBUG = "0"
$env:DATABASE_URL = "sqlite:///d:/yukthi/backend/civicfix_dev.db"

.\.venv\Scripts\python.exe -m flask db upgrade
.\.venv\Scripts\python.exe -m flask seed-db
.\.venv\Scripts\python.exe run.py
```

Backend runs at `http://127.0.0.1:5000` (health check: `GET /api/health`).

### 2. Frontend Setup

```powershell
cd D:\yukthi\frontend
npm install
npm run dev
```

Frontend runs at `http://127.0.0.1:5173` (proxying `/api` and `/uploads` to `http://127.0.0.1:5000`).

### 3. Production Build & Tests

```powershell
# Backend test suite
D:\yukthi\backend\.venv\Scripts\python.exe -m pytest -v D:\yukthi\backend\tests

# Frontend lint & production build
cd D:\yukthi\frontend
npm run lint
npm run build
```

---

## Local Development Seeded Accounts

> **Important:** The login UI fields are intentionally empty and never display or prepopulate credentials. The accounts below exist strictly for local development evaluation; change or remove them before any public deployment.

| Role | Redirect Portal | Email | Password |
| :--- | :--- | :--- | :--- |
| Citizen | `/dashboard` | `arshiya@civicfix.kuppam.in` | `Citizen@123` |
| Municipal Officer | `/officer` | `officer@civicfix.kuppam.in` | `Officer@123` |
| Administrator | `/admin` | `admin@civicfix.kuppam.in` | `Admin@123` |

---

## Documentation

- [API Reference](docs/API.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Testing & Verification Guide](docs/TESTING.md)

## Known Limitations

- Active local development uses SQLite (`backend/civicfix_dev.db`). `DATABASE_URL` supports MySQL 8.0 / PostgreSQL via SQLAlchemy, but MySQL runtime integration has not been executed on this Windows host.
- Optional `openai/clip-vit-base-patch32` vision-text model is disabled by default (`ENABLE_CLIP=0`) to keep installs lightweight.
- Notifications are persistent in-app database records; email/SMS dispatch is not configured.
- Reverse geocoding queries OpenStreetMap Nominatim over the network and falls back cleanly to manual street/landmark entry when offline or rate-limited.
