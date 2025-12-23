import os
import sqlite3
import threading
import base64
from cryptography.fernet import Fernet
from typing import Any, Dict, Optional

DB_PATH = os.getenv("NAUKRI_DB_PATH", "naukri.db")
_db_lock = threading.Lock()

# Encryption key - in production, use a proper key management system
# For now, generate a key from a fixed secret or use env var
_encryption_key = os.getenv("NAUKRI_ENCRYPTION_KEY")
if not _encryption_key:
    # Generate a key from a fixed secret (not secure for production!)
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.backends import default_backend
    digest = hashes.Hash(hashes.SHA256(), backend=default_backend())
    digest.update(b"naukri-secret-key-change-in-production")
    _encryption_key = base64.urlsafe_b64encode(digest.finalize())
else:
    _encryption_key = _encryption_key.encode()

_cipher = Fernet(_encryption_key)


def _get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize the SQLite database for storing user records keyed by Clerk user ID."""
    with _db_lock:
        with _get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                  clerk_id TEXT PRIMARY KEY,
                  email TEXT,
                  first_name TEXT,
                  last_name TEXT,
                  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            # Table for storing encrypted Naukri credentials per user
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS naukri_credentials (
                  clerk_id TEXT PRIMARY KEY,
                  email_encrypted TEXT NOT NULL,
                  password_encrypted TEXT NOT NULL,
                  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                  updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (clerk_id) REFERENCES users(clerk_id) ON DELETE CASCADE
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
            conn.execute(
                """
                INSERT INTO users (clerk_id, email, first_name, last_name, updated_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(clerk_id) DO UPDATE SET
                  email=excluded.email,
                  first_name=excluded.first_name,
                  last_name=excluded.last_name,
                  updated_at=CURRENT_TIMESTAMP
                """,
                (clerk_id, email, first_name, last_name),
            )
            row = conn.execute(
                "SELECT clerk_id, email, first_name, last_name, created_at, updated_at FROM users WHERE clerk_id = ?",
                (clerk_id,),
            ).fetchone()

    return dict(row) if row else {
        "clerk_id": clerk_id,
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
    }


def get_user(clerk_id: str) -> Optional[Dict[str, Any]]:
    with _db_lock:
        with _get_connection() as conn:
            row = conn.execute(
                "SELECT clerk_id, email, first_name, last_name, created_at, updated_at FROM users WHERE clerk_id = ?",
                (clerk_id,),
            ).fetchone()
    return dict(row) if row else None


def save_naukri_credentials(clerk_id: str, email: str, password: str) -> None:
    """Save encrypted Naukri credentials for a user."""
    email_encrypted = _cipher.encrypt(email.encode()).decode()
    password_encrypted = _cipher.encrypt(password.encode()).decode()
    
    with _db_lock:
        with _get_connection() as conn:
            conn.execute(
                """
                INSERT INTO naukri_credentials (clerk_id, email_encrypted, password_encrypted, updated_at)
                VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(clerk_id) DO UPDATE SET
                  email_encrypted=excluded.email_encrypted,
                  password_encrypted=excluded.password_encrypted,
                  updated_at=CURRENT_TIMESTAMP
                """,
                (clerk_id, email_encrypted, password_encrypted),
            )
            conn.commit()


def get_naukri_credentials(clerk_id: str) -> Optional[Dict[str, str]]:
    """Retrieve and decrypt Naukri credentials for a user."""
    with _db_lock:
        with _get_connection() as conn:
            row = conn.execute(
                "SELECT email_encrypted, password_encrypted FROM naukri_credentials WHERE clerk_id = ?",
                (clerk_id,),
            ).fetchone()
    
    if not row:
        return None
    
    try:
        email = _cipher.decrypt(row["email_encrypted"].encode()).decode()
        password = _cipher.decrypt(row["password_encrypted"].encode()).decode()
        return {"email": email, "password": password}
    except Exception as e:
        print(f"Error decrypting credentials: {e}")
        return None


def has_naukri_credentials(clerk_id: str) -> bool:
    """Check if user has saved Naukri credentials."""
    return get_naukri_credentials(clerk_id) is not None

