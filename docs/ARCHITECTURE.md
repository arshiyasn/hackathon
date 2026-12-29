# CivicFix AI — System Architecture

```mermaid
flowchart LR
    subgraph Client["React 18 + Vite Frontend (127.0.0.1:5173)"]
        Public["Landing & Auth Pages\n(No public map / No demo creds)"]
        Citizen["Citizen Portal\n(Report GPS+Multi-Photo, Withdraw, Feedback, Notifications)"]
        Officer["Officer Portal\n(Dept Queue, Status+Proof Upload, Authorized Map)"]
        Admin["Admin Control Center\n(Queues, Staff, Citizens, Categories, Hotspots, Storage, Settings, Map)"]
        AuthImg["AuthImage Component\n(JWT Header -> Blob Object URL)"]
    end

    subgraph API["Flask 3.1 REST API (127.0.0.1:5000)"]
        Guards["JWT + Role Guard + Rate Limiter + Security Headers"]
        Routes["Blueprints: auth, complaints, departments,\nanalytics, staff, notifications, admin_platform"]
        Services["Complaint, AI, Rule-Based Recommender,\nAnalytics, Notification & Storage Services"]
        AI["AI Engine: TF-IDF+LogReg NLP, Pillow Quality,\nImageHash pHash, Multi-Signal Duplicate Detector\n(Optional CLIP Adapter Disabled by Default)"]
    end

    subgraph Store["Persistence"]
        DB["SQLite (dev) / MySQL 8.0 or PostgreSQL (prod-ready)\nManaged via SQLAlchemy + Alembic"]
        FS["Protected Upload Storage\nbackend/uploads/complaints/\n(SHA-256 hashed & validated)"]
    end

    Client -->|Axios + Bearer JWT| Guards
    AuthImg -->|GET /uploads/complaints/<file> + Bearer JWT| Guards
    Guards --> Routes --> Services
    Services --> AI
    Services --> DB
    Services --> FS
```

## Design Principles

1. **Defense in Depth for Sensitive Data:** Both React Router (`<ProtectedRoute allowedRoles={[...]}>`) and Flask (`@role_required` / ownership checks) enforce RBAC. Neither complaint coordinates nor uploaded photographs are exposed publicly.
2. **Protected Media Without Token Leakage:** Complaint evidence and resolution images are never placed in `frontend/public/` or loaded with `?token=` query strings. `<AuthImage>` fetches images via Axios with the `Authorization: Bearer` header and creates short-lived `URL.createObjectURL` blobs revoked on unmount.
3. **Transparent Intelligence:** Deterministic rule-based scoring (`ai_recommender.py`, `get_location_hotspot_analytics`) is explicitly labeled separately from ML models (`sklearn_tfidf_logreg`), and optional heavy vision-text inference (`CLIP`) honestly reports as unavailable when disabled.
4. **Safe Schema Evolution:** All new tables and columns were added via Alembic migration `9a95f8a8b626` with an idempotent backfill service (`backfill_service.py`), preserving existing complaint, user, department, and image records intact.
5. **Cloud-Storage Readiness:** Storage inspection (`storage_service.py`) isolates disk paths behind `UPLOAD_FOLDER` and database metadata (`ComplaintImage`), enabling future migration to S3/GCS-compatible object storage without breaking API contracts.
6. **Code Splitting:** Route-level `React.lazy` and `Suspense` split public, citizen, officer, and admin chunks cleanly in Vite production builds.
