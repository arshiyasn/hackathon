# CivicFix AI — Testing & Verification Guide

## Automated Backend Suite (`pytest`)

Run all 38 tests (using an isolated in-memory SQLite DB and temp upload directory):

```powershell
D:\yukthi\backend\.venv\Scripts\python.exe -m pytest -v D:\yukthi\backend\tests
```

### Test Modules
- `test_ai_engine.py` — NLP classification (garbage, road pothole, gibberish), image quality scoring, honest CLIP disabled reporting, pHash + GPS duplicate matching, category mismatch detection.
- `test_auth.py` — Health check, citizen registration, duplicate email rejection, invalid login, profile update, refresh token, RBAC, `expected_role` mismatch (`403`), consistent JWT JSON errors, weak production secret rejection, disguised GIF-as-JPG rejection.
- `test_complaints.py` — Multipart photo submission + AI verification, corrupted image rejection, duplicate flagging, cross-citizen isolation (`403`), assign/reverify/resolve lifecycle.
- `test_analytics_and_map.py` — Restricted GeoJSON map (`401` unauth, `403` citizen, `200` admin), public & citizen dashboard stats, admin analytics & department CRUD.
- `test_staff_management.py` — Officer creation with hashed temp password, duplicate email & role escalation prevention, edit/reassign/deactivate/reactivate/reset password, department-scoped authorization, inspection notes & resolution photo upload, officer assignment validation.
- `test_upgrade_features.py` — Map RBAC & department scoping, protected image serving (`401`/`403`/`200`), complaint withdrawal lifecycle & security (`403`/`400`/`409`), multi-image upload SHA-256 dedup & max limit, resolution verification & feedback + notification isolation, rule-based smart officer recommender, hotspots, citizens, categories, settings, storage stats & safe orphan cleanup, duplicate review queue.

### Verified Latest Result
- **`38 passed in 17.58s` (32 prior/updated + 6 new comprehensive upgrade tests — `test_upgrade_features.py` 6/6 passed after fixing `notifications` response assertion key).**

## Frontend Verification

```powershell
cd D:\yukthi\frontend
npm run lint
npm run build
```

### Verified Latest Result
- **`npm run lint`**: `0 errors`, `3 warnings` (React Fast Refresh export hints).
- **`npm run build`**: Succeeded cleanly (`vite build`, 5.22s, code-split lazy chunks).
