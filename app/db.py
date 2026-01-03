import os
import threading
import base64
from typing import Any, Dict, Optional
from uuid import uuid4

from cryptography.fernet import Fernet

# psycopg v3
import psycopg
from psycopg.types.json import Jsonb

DB_URL = os.getenv("NAUKRI_DATABASE_URL")
if not DB_URL:
    raise RuntimeError(
        "NAUKRI_DATABASE_URL not set. Example: postgresql://user:password@localhost:5432/naukri_db"
    )

_db_lock = threading.Lock()

# Encryption key - in production, use a proper KMS
_encryption_key = os.getenv("NAUKRI_ENCRYPTION_KEY")
if not _encryption_key:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.backends import default_backend

    digest = hashes.Hash(hashes.SHA256(), backend=default_backend())
    digest.update(b"naukri-secret-key-change-in-production")
    _encryption_key = base64.urlsafe_b64encode(digest.finalize())
else:
    _encryption_key = _encryption_key.encode()

_cipher = Fernet(_encryption_key)

RAW_KEY_CANONICAL_MAP = {
    "answer_ctc": "ctc",
    "answer_location": "location",
    "answer_current_ctc": "current ctc",
    "answer_expected_ctc": "expected ctc",
    "answer_current_salary": "current salary",
    "answer_salary_expectations": "salary expectations",
    "answer_currently_serving_notice_period": "currently serving notice period",
    "answer_notice_period": "notice period",
    "answer_are_you_currently_working": "are you currently working",
    "answer_experience": "experience",
    "answer_current_company": "current company",
    "answer_current_role": "current role",
    "answer_highest_qualification": "highest qualification",
    "answer_current_location": "current location",
    "answer_willing_to_relocate": "willing to relocate",
    "answer_open_to_relocating": "open to relocating",
    "answer_open_to_relocation": "open to relocation",
    "answer_open_to_relocate": "open to relocate",
    "answer_relocation": "relocation",
    "answer_skills": "skills",
    "answer_availability": "availability",
    "answer_expected_salary": "expected salary",
    "answer_country_code": "country code",
    "answer_have_you_been_employed_by": "Have you been employed by",
    "answer_if_yes_employee_id": "If Yes, Employee ID",
    "answer_visa_type": "visa type",
    "answer_legally_authorized": "legally authorized",
    "answer_require_sponsorship": "require sponsorship",
    "answer_date_of_birth": "date of birth",
    "answer_a_career_break": "a career break",
    "answer_date_of_joining": "date of joining",
    "answer_consent": "consent",
    "answer_linkedin": "linkedin",
    "answer_github": "github",
    "answer_acknowledge": "acknowledge",
    "answer_visa_sponsorship": "visa sponsorship",
    "answer_salutation": "salutation",
    "answer_name": "name",
    "answer_email": "email",
    "answer_phone": "phone",
    "answer_currently_located": "currently located",
}


def _get_connection():
    return psycopg.connect(DB_URL, autocommit=False)


def _row_to_dict(cursor, row):
    if row is None:
        return None
    cols = [desc.name for desc in cursor.description]
    return dict(zip(cols, row))


def init_db():
    """Initialize PostgreSQL tables for the application."""
    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                      clerk_id TEXT PRIMARY KEY,
                      email TEXT,
                      first_name TEXT,
                      last_name TEXT,
                      created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS naukri_credentials (
                      clerk_id TEXT PRIMARY KEY,
                      email_encrypted TEXT NOT NULL,
                      password_encrypted TEXT NOT NULL,
                      created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                      FOREIGN KEY (clerk_id) REFERENCES users(clerk_id) ON DELETE CASCADE
                    )
                    """
                )

                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS profile_answers (
                      id UUID PRIMARY KEY,
                      clerk_id TEXT NOT NULL UNIQUE REFERENCES users(clerk_id) ON DELETE CASCADE,
                      answers JSONB NOT NULL,
                      created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                      updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            conn.commit()


def upsert_user_from_claims(claims: Dict[str, Any]) -> Dict[str, Any]:
    clerk_id = claims.get("sub")
    if not clerk_id:
        raise ValueError("Missing Clerk user id (sub) in token claims")

    email = claims.get("email") or claims.get("primary_email") or claims.get("email_address")
    first_name = claims.get("first_name")
    last_name = claims.get("last_name")

    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO users (clerk_id, email, first_name, last_name, updated_at)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (clerk_id) DO UPDATE SET
                      email = EXCLUDED.email,
                      first_name = EXCLUDED.first_name,
                      last_name = EXCLUDED.last_name,
                      updated_at = CURRENT_TIMESTAMP
                    """,
                    (clerk_id, email, first_name, last_name),
                )

                cur.execute(
                    "SELECT clerk_id, email, first_name, last_name, created_at, updated_at FROM users WHERE clerk_id = %s",
                    (clerk_id,),
                )
                row = cur.fetchone()
                result = _row_to_dict(cur, row) if row else None
            conn.commit()

    return result if result else {
        "clerk_id": clerk_id,
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
    }


def get_user(clerk_id: str) -> Optional[Dict[str, Any]]:
    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT clerk_id, email, first_name, last_name, created_at, updated_at FROM users WHERE clerk_id = %s",
                    (clerk_id,),
                )
                row = cur.fetchone()
                result = _row_to_dict(cur, row) if row else None
    return result


def save_naukri_credentials(clerk_id: str, email: str, password: str) -> None:
    """Save encrypted Naukri credentials for a user."""
    email_encrypted = _cipher.encrypt(email.encode()).decode()
    password_encrypted = _cipher.encrypt(password.encode()).decode()

    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO naukri_credentials (clerk_id, email_encrypted, password_encrypted, updated_at)
                    VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (clerk_id) DO UPDATE SET
                      email_encrypted = EXCLUDED.email_encrypted,
                      password_encrypted = EXCLUDED.password_encrypted,
                      updated_at = CURRENT_TIMESTAMP
                    """,
                    (clerk_id, email_encrypted, password_encrypted),
                )
            conn.commit()


def get_naukri_credentials(clerk_id: str) -> Optional[Dict[str, str]]:
    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT email_encrypted, password_encrypted FROM naukri_credentials WHERE clerk_id = %s",
                    (clerk_id,),
                )
                row = cur.fetchone()

    if not row:
        return None

    try:
        # row is a tuple (email_encrypted, password_encrypted)
        email = _cipher.decrypt(row[0].encode()).decode()
        password = _cipher.decrypt(row[1].encode()).decode()
        return {"email": email, "password": password}
    except Exception as e:
        print(f"Error decrypting credentials: {e}")
        return None


def has_naukri_credentials(clerk_id: str) -> bool:
    return get_naukri_credentials(clerk_id) is not None


def upsert_profile_answers(clerk_id: str, answers: Dict[str, Any]) -> Dict[str, Any]:
    record_id = uuid4()

    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO profile_answers (id, clerk_id, answers)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (clerk_id) DO UPDATE SET
                      answers = EXCLUDED.answers,
                      updated_at = CURRENT_TIMESTAMP
                    RETURNING clerk_id, answers, created_at, updated_at
                    """,
                    (str(record_id), clerk_id, Jsonb(answers)),
                )
                row = cur.fetchone()
                if not row:
                    raise RuntimeError("Failed to persist profile answers")
                result = _row_to_dict(cur, row)
            conn.commit()

    return result


def get_profile_answers(clerk_id: str) -> Optional[Dict[str, Any]]:
    with _db_lock:
        with _get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT clerk_id, answers
                    FROM profile_answers
                    WHERE clerk_id = %s
                    """,
                    (clerk_id,),
                )
                row = cur.fetchone()
                if not row:
                    return None
                return _row_to_dict(cur, row)


def transform_and_upsert_profile_answers(clerk_id: str, raw_answers: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    answers = raw_answers or {}
    transformed: Dict[str, Any] = {}

    for key, value in answers.items():
        if value is None:
            continue

        normalized_key = key.strip().lower()
        canonical = RAW_KEY_CANONICAL_MAP.get(normalized_key)
        if not canonical:
            cleaned = normalized_key
            if cleaned.startswith("answer_"):
                cleaned = cleaned[len("answer_") :]
            canonical = cleaned.replace('_', ' ')

        transformed[canonical] = value

    return upsert_profile_answers(clerk_id, transformed)


