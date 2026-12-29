# CivicFix AI — Database Schema

Current Alembic revision: **`9a95f8a8b626` (head)**  
Development DB: `backend/civicfix_dev.db` (SQLite) — compatible with MySQL 8.0 / PostgreSQL via `DATABASE_URL`.

## Tables & Relationships

| Table | Purpose | Key Columns & Foreign Keys |
| :--- | :--- | :--- |
| `users` | Citizen, Officer, and Administrator accounts | `id`, `full_name`, `email` (unique), `phone`, `password_hash`, `role` (`citizen`/`officer`/`admin`), `department_id` → `departments.id`, `designation`, `is_active`, `must_change_password`, `created_at` |
| `departments` | Municipal departments | `id`, `name`, `slug` (unique), `description`, `contact_email`, `contact_phone`, `is_active` |
| `categories` | Configurable civic categories & photo tips | `id`, `name` (unique), `slug` (unique), `description`, `upload_guidelines`, `default_department_id` → `departments.id`, `is_active` |
| `complaints` | Core civic grievance records | `id`, `tracking_code` (unique), `citizen_id` → `users.id`, `department_id` → `departments.id`, `assigned_officer_id` → `users.id`, `category`, `title`, `description`, `latitude`, `longitude`, `address_label`, `ward`, `priority` (`low`/`medium`/`high`/`urgent`/`critical`), `status` (`submitted`/`ai_verified`/`pending_review`/`assigned`/`in_progress`/`resolved`/`rejected`/`withdrawn`), `image_path` (legacy primary), `resolution_image_path` (legacy primary), `inspection_notes`, `resolution_notes`, `withdrawal_reason`, `withdrawn_at`, `resolution_verified_by_citizen`, `created_at`, `updated_at`, `resolved_at` |
| `complaint_images` | Multi-photo evidence & resolution records | `id`, `complaint_id` → `complaints.id`, `image_type` (`evidence`/`resolution`), `stored_filename`, `original_filename`, `mime_type`, `file_size_bytes`, `sha256_hash`, `category_snapshot`, `uploaded_by_user_id` → `users.id`, `created_at` |
| `complaint_assignments` | Department & officer assignment audit log | `id`, `complaint_id` → `complaints.id`, `department_id` → `departments.id`, `officer_id` → `users.id`, `assigned_by_user_id` → `users.id`, `note`, `is_active`, `created_at` |
| `complaint_status_history` | Immutable lifecycle timeline events | `id`, `complaint_id` → `complaints.id`, `changed_by_user_id` → `users.id`, `status`, `note`, `created_at` |
| `ai_verifications` | Historical AI verification runs | `id`, `complaint_id` → `complaints.id`, `engine_mode`, `is_verified`, `confidence_score`, `detected_category`, `nlp_predicted_category`, `nlp_confidence`, `text_image_match`, `is_duplicate`, `duplicate_of_id` → `complaints.id`, `image_quality_score`, `suggested_priority`, `analysis_details` (JSON), `verified_at` |
| `notifications` | In-app notifications per user | `id`, `user_id` → `users.id`, `complaint_id` → `complaints.id`, `title`, `message`, `event_type`, `is_read`, `created_at` |
| `feedback` | Citizen resolution verification & ratings | `id`, `complaint_id` → `complaints.id` (unique), `citizen_id` → `users.id`, `rating` (1–5), `is_resolved_confirmed`, `comment`, `created_at` |
| `platform_settings` | Admin-configurable numeric thresholds | `id`, `key` (unique), `value`, `description`, `updated_by_user_id` → `users.id`, `updated_at` |

## Migration & Backfill Notes

- Existing records in `civicfix_dev.db` were preserved intact during migration:
  - `8` users, `7` departments, `10` complaints, `15` AI verifications.
- `app/services/backfill_service.py` idempotently populated:
  - `7` categories with upload guidelines, `6` default platform settings, `7` `complaint_images` records from existing uploads, and `7` `complaint_assignments` records.
