-- CivicFix AI (Kuppam) — Reference MySQL 8.0 Schema
-- Managed in runtime by Flask-Migrate / Alembic migrations.

CREATE DATABASE IF NOT EXISTS civicfix_kuppam
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE civicfix_kuppam;

CREATE TABLE IF NOT EXISTS departments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(120) NOT NULL UNIQUE,
  slug VARCHAR(120) NOT NULL UNIQUE,
  description VARCHAR(500) NULL,
  contact_email VARCHAR(160) NULL,
  contact_phone VARCHAR(30) NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(180) NOT NULL UNIQUE,
  phone VARCHAR(30) NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('citizen', 'officer', 'admin') NOT NULL DEFAULT 'citizen',
  department_id INT NULL,
  designation VARCHAR(120) NULL,
  must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_users_role (role),
  CONSTRAINT fk_users_department FOREIGN KEY (department_id)
    REFERENCES departments(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS complaints (
  id INT AUTO_INCREMENT PRIMARY KEY,
  tracking_code VARCHAR(32) NOT NULL UNIQUE,
  citizen_id INT NOT NULL,
  department_id INT NULL,
  assigned_officer_id INT NULL,
  category VARCHAR(80) NOT NULL,
  title VARCHAR(180) NOT NULL,
  description TEXT NOT NULL,
  image_path VARCHAR(255) NULL,
  image_phash VARCHAR(64) NULL,
  latitude DECIMAL(10, 7) NOT NULL,
  longitude DECIMAL(10, 7) NOT NULL,
  address_label VARCHAR(255) NULL,
  priority ENUM('low', 'medium', 'high', 'urgent') NOT NULL DEFAULT 'medium',
  status ENUM(
    'submitted',
    'ai_verified',
    'pending_review',
    'assigned',
    'in_progress',
    'resolved',
    'rejected'
  ) NOT NULL DEFAULT 'submitted',
  inspection_notes TEXT NULL,
  resolution_notes TEXT NULL,
  resolution_image_path VARCHAR(255) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  resolved_at DATETIME NULL,
  INDEX idx_complaints_category (category),
  INDEX idx_complaints_status (status),
  INDEX idx_complaints_priority (priority),
  INDEX idx_complaints_created_at (created_at),
  INDEX idx_complaints_phash (image_phash),
  CONSTRAINT fk_complaints_citizen FOREIGN KEY (citizen_id)
    REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_complaints_department FOREIGN KEY (department_id)
    REFERENCES departments(id) ON DELETE SET NULL,
  CONSTRAINT fk_complaints_officer FOREIGN KEY (assigned_officer_id)
    REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS ai_verifications (
  id INT AUTO_INCREMENT PRIMARY KEY,
  complaint_id INT NOT NULL,
  engine_mode VARCHAR(64) NOT NULL,
  is_verified BOOLEAN NOT NULL DEFAULT FALSE,
  confidence_score FLOAT NOT NULL DEFAULT 0.0,
  detected_category VARCHAR(80) NULL,
  nlp_predicted_category VARCHAR(80) NULL,
  nlp_confidence FLOAT NULL,
  clip_predicted_category VARCHAR(80) NULL,
  clip_confidence FLOAT NULL,
  text_image_match BOOLEAN NOT NULL DEFAULT FALSE,
  is_duplicate BOOLEAN NOT NULL DEFAULT FALSE,
  duplicate_of_complaint_id INT NULL,
  duplicate_score FLOAT NULL,
  image_quality_score FLOAT NULL,
  suggested_priority VARCHAR(20) NULL,
  analysis_details JSON NULL,
  verified_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_ai_verifications_complaint (complaint_id),
  CONSTRAINT fk_ai_ver_complaint FOREIGN KEY (complaint_id)
    REFERENCES complaints(id) ON DELETE CASCADE,
  CONSTRAINT fk_ai_ver_duplicate FOREIGN KEY (duplicate_of_complaint_id)
    REFERENCES complaints(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS complaint_status_history (
  id INT AUTO_INCREMENT PRIMARY KEY,
  complaint_id INT NOT NULL,
  changed_by_user_id INT NULL,
  status VARCHAR(40) NOT NULL,
  note VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_status_history_complaint (complaint_id),
  CONSTRAINT fk_history_complaint FOREIGN KEY (complaint_id)
    REFERENCES complaints(id) ON DELETE CASCADE,
  CONSTRAINT fk_history_user FOREIGN KEY (changed_by_user_id)
    REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
