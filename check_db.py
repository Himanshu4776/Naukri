#!/usr/bin/env python3
"""
Script to inspect the SQLite database and view stored user data.
"""
import sqlite3
import os
from cryptography.fernet import Fernet
import base64
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend

DB_PATH = os.getenv("NAUKRI_DB_PATH", "naukri.db")

# Get encryption key (same logic as db.py)
_encryption_key = os.getenv("NAUKRI_ENCRYPTION_KEY")
if not _encryption_key:
    digest = hashes.Hash(hashes.SHA256(), backend=default_backend())
    digest.update(b"naukri-secret-key-change-in-production")
    _encryption_key = base64.urlsafe_b64encode(digest.finalize())
else:
    _encryption_key = _encryption_key.encode()

_cipher = Fernet(_encryption_key)


def decrypt_field(encrypted_value: str) -> str:
    """Decrypt an encrypted field."""
    try:
        return _cipher.decrypt(encrypted_value.encode()).decode()
    except Exception as e:
        return f"<decryption_error: {e}>"


def view_database():
    """View all data in the database."""
    if not os.path.exists(DB_PATH):
        print(f"❌ Database file not found at: {DB_PATH}")
        print("   The database will be created when you first run the server.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("=" * 80)
    print("NAUKRI DATABASE INSPECTION")
    print("=" * 80)
    print(f"Database path: {DB_PATH}\n")

    # Check users table
    print("📋 USERS TABLE")
    print("-" * 80)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
    if cursor.fetchone():
        cursor.execute("SELECT * FROM users")
        users = cursor.fetchall()
        if users:
            for user in users:
                print(f"  Clerk ID: {user['clerk_id']}")
                print(f"  Email: {user['email']}")
                print(f"  First Name: {user['first_name']}")
                print(f"  Last Name: {user['last_name']}")
                print(f"  Created At: {user['created_at']}")
                print(f"  Updated At: {user['updated_at']}")
                print()
        else:
            print("  No users found in database.")
    else:
        print("  Users table does not exist yet.")

    # Check naukri_credentials table
    print("\n🔐 NAUKRI CREDENTIALS TABLE")
    print("-" * 80)
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='naukri_credentials'")
    if cursor.fetchone():
        cursor.execute("SELECT * FROM naukri_credentials")
        creds = cursor.fetchall()
        if creds:
            for cred in creds:
                print(f"  Clerk ID: {cred['clerk_id']}")
                try:
                    email_decrypted = decrypt_field(cred['email_encrypted'])
                    password_decrypted = decrypt_field(cred['password_encrypted'])
                    print(f"  Email (decrypted): {email_decrypted}")
                    print(f"  Password (decrypted): {password_decrypted[:3]}*** (hidden)")
                except Exception as e:
                    print(f"  ⚠️  Error decrypting: {e}")
                print(f"  Created At: {cred['created_at']}")
                print(f"  Updated At: {cred['updated_at']}")
                print()
        else:
            print("  No credentials found in database.")
    else:
        print("  Naukri credentials table does not exist yet.")

    # Summary
    print("\n📊 SUMMARY")
    print("-" * 80)
    try:
        cursor.execute("SELECT COUNT(*) as count FROM users")
        user_count = cursor.fetchone()['count']
    except sqlite3.OperationalError:
        user_count = 0
    
    try:
        cursor.execute("SELECT COUNT(*) as count FROM naukri_credentials")
        cred_count = cursor.fetchone()['count']
    except sqlite3.OperationalError:
        cred_count = 0
    
    print(f"  Total Users: {user_count}")
    print(f"  Users with Credentials: {cred_count}")
    print()

    conn.close()
    print("=" * 80)


if __name__ == "__main__":
    view_database()

