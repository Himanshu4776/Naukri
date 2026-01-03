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
    answer_map = {key.lower(): value for key, value in answers.items() if value is not None}
    return upsert_profile_answers(clerk_id, answer_map)


