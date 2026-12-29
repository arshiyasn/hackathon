# CivicFix AI — REST API Reference

Base URL (via Vite proxy): `/api` (direct backend: `http://127.0.0.1:5000/api`).  
Protected endpoints require `Authorization: Bearer <access_token>`.

## Health & Public Metadata

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Server status, DB connectivity, and honest AI adapter readiness (incl. CLIP enabled/disabled state). |
| `GET` | `/api/public/stats` | Public | Aggregate landing-page counters (total, resolved, in-progress, resolution rate, avg hours, active departments, registered citizens). |
| `GET` | `/api/departments` | Public | List active municipal departments (`?include_stats=1` includes complaint & staff counts). |
| `GET` | `/api/categories` | Public | List active complaint categories with category-specific photo upload guidelines. |

## Authentication (`/api/auth`)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public (rate-limited) | Register a citizen account. |
| `POST` | `/api/auth/login` | Public (rate-limited) | Authenticate with `email`, `password`, and optional `expected_role` (`403` on role mismatch). |
| `POST` | `/api/auth/refresh` | Refresh JWT | Issue a fresh access token. |
| `GET` | `/api/auth/me` | Any JWT | Return authenticated user profile. |
| `PUT` | `/api/auth/me` | Any JWT | Update own `full_name` and `phone`. |

## Complaints & Protected Uploads

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/complaints` | Any JWT (rate-limited) | Submit complaint (JSON or `multipart/form-data` with up to `max_images_per_complaint` photos in `images` / `image`). Runs AI verification and deduplicates identical SHA-256 files within the same complaint. |
| `GET` | `/api/complaints` | Any JWT | Paginated complaint list scoped by role (`citizen`: own; `officer`: assigned dept or unscoped; `admin`: all). Supports `status`, `category`, `priority`, `department_id`, `ward`, `search`, `date_from`, `date_to`. |
| `GET` | `/api/complaints/map` | **`admin`, `officer` only** | Restricted RFC 7946 GeoJSON `FeatureCollection` (`401` unauth, `403` citizen). Includes accurate coords, status, priority, category, image URL, and assigned officer metadata. |
| `GET` | `/api/complaints/<id_or_code>` | Owner / Dept Officer / Admin | Full complaint details, status history, AI verification history, evidence/resolution image arrays, assignments, and feedback. |
| `POST` | `/api/complaints/<id_or_code>/withdraw` | Owning Citizen | Withdraw eligible complaint (`reason` required). Rejects duplicate (`409`), resolved/rejected (`400`), and non-owner (`403`). |
| `POST` | `/api/complaints/<id_or_code>/feedback` | Owning Citizen | Submit resolution confirmation (`is_resolved_confirmed`), `rating` (1–5), and optional `comment` on `resolved` complaints. |
| `GET` | `/api/complaints/<id_or_code>/verifications` | Owner / Dept Officer / Admin | Full AI verification audit trail for the complaint. |
| `POST` | `/api/complaints/<id_or_code>/reverify` | `admin`, Dept `officer` | Append a fresh AI verification run. |
| `GET` | `/api/geocode/reverse?lat=&lng=` | Any JWT (rate-limited) | Reverse-geocode coordinates via OpenStreetMap Nominatim with graceful offline fallback. |
| `GET` | `/uploads/complaints/<filename>` | **Owner / Dept Officer / Admin** | JWT-protected image stream (`401` unauth, `403` unauthorized). |

## Dashboards & Notifications

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/dashboard/citizen` | Any JWT | Citizen KPIs (`total`, `in_progress`, `resolved`, `pending_review`, `withdrawn`) and recent complaints. |
| `GET` | `/api/admin/dashboard` | `admin` | Admin KPIs (incl. `withdrawn_complaints`, `critical_complaints`, `avg_citizen_rating`, `feedback_count`), 6-month trends, categories, departments, AI metrics. |
| `GET` | `/api/notifications` | Any JWT | Latest 50 in-app notifications and `unread_count`. |
| `PATCH` | `/api/notifications/<id>/read` | Owner JWT | Mark single notification as read (`404` for other users). |
| `PATCH` | `/api/notifications/read-all` | Any JWT | Mark all own notifications as read. |

## Administration, Staff & Platform Management

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `PATCH` | `/api/admin/complaints/<id>/assign` | `admin` | Assign department, optional specific active officer in that department, priority, and note. Logs `ComplaintAssignment` audit row and triggers notifications. |
| `GET` | `/api/admin/complaints/<id>/recommended-officers` | `admin` | **Deterministic rule-based** officer ranking (category/dept match + workload + ward history). |
| `PATCH` | `/api/admin/complaints/<id>/status` | `admin`, Dept `officer` | Update status, inspection notes, work remarks, resolution notes, and optional multiple resolution proof photos (`resolution_images` / `resolution_image`). |
| `GET` / `POST` | `/api/admin/staff` | `admin` | List officers or create new officer with securely hashed generated temporary password. |
| `PATCH` | `/api/admin/staff/<id>` | `admin` | Update officer details and department assignment. |
| `PATCH` | `/api/admin/staff/<id>/status` | `admin` | Activate or deactivate an officer account. |
| `POST` | `/api/admin/staff/<id>/reset-password` | `admin` | Issue a new hashed temporary password. |
| `POST` / `PUT` | `/api/departments`, `/api/departments/<id>` | `admin` | Create or update municipal departments. |
| `GET` | `/api/admin/citizens` | `admin` | Searchable list of citizen accounts with complaint counts. |
| `PATCH` | `/api/admin/citizens/<id>/status` | `admin` | Activate or deactivate a citizen account. |
| `GET` / `POST` / `PUT` | `/api/admin/categories`, `/api/admin/categories/<id>` | `admin` | Manage categories, photo upload guidelines, and default departments. |
| `GET` | `/api/admin/storage` | `admin` | Disk usage vs quota, breakdown by type & category, SHA-256 dedup savings, and orphaned files list. |
| `POST` | `/api/admin/storage/cleanup` | `admin` | Safely delete only unreferenced orphaned files inside the upload directory. |
| `GET` / `PUT` | `/api/admin/settings` | `admin` | Read or update database-persisted positive numeric platform settings. |
| `GET` | `/api/admin/analytics/hotspots?days=90` | `admin`, `officer` | Aggregated ward/area hotspots, pending counts, top category, and recurring flags. |
| `GET` | `/api/admin/duplicates` | `admin` | Side-by-side duplicate review queue (`AIVerification.is_duplicate == True`). |
