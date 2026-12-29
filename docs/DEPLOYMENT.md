# CivicFix AI — Production Deployment Guide (Vercel + Render + PostgreSQL)

This guide deploys **CivicFix AI** from `D:\hackathon_2k26\yukthi` (`https://github.com/arshiyasn/hackathon.git`) with:
- **Frontend (React + Vite)** on **Vercel** (`frontend/vercel.json`)
- **Backend API (Flask + Gunicorn)** on **Render Web Service** (`render.yaml`, Starter plan with **Persistent Disk** at `/var/data/uploads`)
- **SLA Monitoring Scheduler** on **Render Background Worker** (`python sla_worker.py`, Starter plan)
- **Production Database** on **Render PostgreSQL** (`civicfix-ai-db`)
- **Existing Data & Images** migrated non-destructively from `backend/civicfix_dev.db` and `backend/uploads/complaints/`

> Security reminder: Never commit `.env` files, database URLs, JWT secrets, passwords, or service tokens to Git.

---

## 1. Deploy Backend, SLA Worker, and PostgreSQL on Render

1. Push the deployment changes in `D:\hackathon_2k26\yukthi` to `https://github.com/arshiyasn/hackathon.git` (`main`).
2. Sign in to [Render Dashboard](https://dashboard.render.com/) -> **New** -> **Blueprint**.
3. Connect the GitHub repository `arshiyasn/hackathon`. Render reads [`render.yaml`](../render.yaml) and provisions:
   - **`civicfix-ai-db`** — Managed PostgreSQL database
   - **`civicfix-ai-api`** — Flask + Gunicorn Web Service with a 1 GB Persistent Disk mounted at `/var/data/uploads`, `preDeployCommand: flask --app wsgi db upgrade`, `SLA_SCHEDULER_ENABLED=0`, auto-generated `SECRET_KEY` and `JWT_SECRET_KEY`, and health check `/api/health`
   - **`civicfix-ai-sla-worker`** — Dedicated background worker running `python sla_worker.py` every 60 seconds against PostgreSQL (no disk required)
4. When prompted for **`CORS_ORIGINS`**, temporarily enter your expected Vercel URL (or update it right after Step 2 with the exact `https://<your-app>.vercel.app` origin, no trailing slash).
5. Confirm `civicfix-ai-api` passes `/api/health` with:
   - `"status": "ok"`
   - `"database_connected": true`
   - `"sla_scheduler": { "enabled": false, "mode": "external_worker" }`

---

## 2. Deploy Frontend on Vercel

1. Sign in to [Vercel](https://vercel.com/) -> **Add New Project** -> import `arshiyasn/hackathon`.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variables:
   - `VITE_API_BASE_URL` = `https://<your-render-api>.onrender.com/api` (no trailing slash)
   - `VITE_DEFAULT_LAT` = `12.7488`
   - `VITE_DEFAULT_LNG` = `78.3422`
   - `VITE_DEFAULT_ZOOM` = `13`
   - `VITE_APP_NAME` = `CivicFix AI`
   - `VITE_MUNICIPALITY_NAME` = `Kuppam`
   - `VITE_GOOGLE_CLIENT_ID` = *(leave blank while disabled)*
4. Deploy. `frontend/vercel.json` automatically rewrites all client routes (`/dashboard`, `/officer`, `/admin`, `/super-admin`, `/map`, `/complaints/:id`, `/track`, `/login`, `/register`) to `index.html`.
5. Copy the exact public Vercel URL (e.g. `https://civicfix-ai.vercel.app`) and set **`CORS_ORIGINS`** on Render's `civicfix-ai-api` service to that exact origin (comma-separated if you also attach a custom domain), then trigger a redeploy of `civicfix-ai-api`.

---

## 3. Migrate Existing Local Database (Non-Destructive)

`backend/scripts/migrate_sqlite_to_postgres.py` opens `civicfix_dev.db` **strictly read-only** (`mode=ro`) and never modifies or deletes local files.

1. Run a **dry run** locally first to inspect row counts and referenced images:
   ```powershell
   cd D:\hackathon_2k26\yukthi\backend
   .\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgres.py --sqlite civicfix_dev.db --dry-run
   ```
2. On Render Dashboard -> **`civicfix-ai-db`** -> **Info** -> copy the **External Database URL** temporarily into your local shell (do NOT save it in Git or files).
3. Ensure the PostgreSQL schema is already migrated (`preDeployCommand` runs `flask --app wsgi db upgrade` automatically).
4. Execute the migration:
   ```powershell
   $env:DATABASE_URL = "<PASTE_RENDER_EXTERNAL_DATABASE_URL>"
   .\.venv\Scripts\python.exe scripts\migrate_sqlite_to_postgres.py --sqlite civicfix_dev.db --postgres $env:DATABASE_URL
   Remove-Item Env:DATABASE_URL
   ```
   (If a target table already has rows, the script aborts safely instead of overwriting anything.)

---

## 4. Upload the 10 Existing Complaint Images to Render Persistent Disk

Render's Persistent Disk is mounted at `/var/data/uploads` on `civicfix-ai-api`.
1. Package the existing images locally (read-only):
   ```powershell
   tar -czf civicfix_uploads.tar.gz -C D:\hackathon_2k26\yukthi\backend\uploads\complaints .
   ```
2. In Render Dashboard -> **`civicfix-ai-api`** -> **Shell**, transfer/extract the images into `/var/data/uploads` (via `scp` if SSH is enabled on Render, or a short-lived private upload URL / `base64` paste if only 10 files ~580 KB total):
   - Total size of the 10 local images is ~580 KB.
   - Verify permissions and filenames: `ls -la /var/data/uploads`
3. Verify an authenticated image loads inside the Citizen/Admin dashboard (`GET /uploads/complaints/<filename>` with JWT `Authorization` header returns `200`).

---

## 5. Enable Google Sign-In Later (Optional)

1. Create an OAuth 2.0 **Web application** Client ID in Google Cloud Console.
2. Add your Vercel URL (e.g. `https://civicfix-ai.vercel.app`) to **Authorized JavaScript origins**.
3. Set `GOOGLE_CLIENT_ID` on Render (`civicfix-ai-api`) and `VITE_GOOGLE_CLIENT_ID` on Vercel to the exact same Client ID, then redeploy both.

---

## 6. Post-Deployment Security & Smoke Checklist

- Rotate or disable any default local development passwords (`Admin@123`, `Officer@123`, `Citizen@123`) after migrating `civicfix_dev.db`.
- Ensure at least one `super_admin` exists with a strong unique password (`flask --app wsgi create-super-admin` in Render Shell if needed).
- Verify all 4 role dashboards (`/dashboard`, `/officer`, `/admin`, `/super-admin`), restricted map (`/map`), complaint creation with photo upload, tracking, withdrawal, officer acknowledgement, status update, resolution proof upload, notifications, and SLA worker logs (`civicfix-ai-sla-worker`).
