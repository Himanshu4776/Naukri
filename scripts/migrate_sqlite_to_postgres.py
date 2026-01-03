#!/usr/bin/env python3
"""
Migrate users and naukri_credentials from SQLite -> PostgreSQL.

Usage examples:
  # dry run (no writes)
  NAUKRI_DATABASE_URL="postgresql://user:pass@localhost:5432/naukri_db" \
    python scripts/migrate_sqlite_to_postgres.py --sqlite-path naukri.db --dry-run

  # actually migrate
  NAUKRI_DATABASE_URL="postgresql://user:pass@localhost:5432/naukri_db" \
    python scripts/migrate_sqlite_to_postgres.py --sqlite-path naukri.db
"""
import os
import sqlite3
import argparse
import logging
import sys

try:
    import psycopg
except Exception as e:
    print("psycopg (psycopg v3) is required. Install via: pip install 'psycopg[binary]'", file=sys.stderr)
    raise

LOG = logging.getLogger("migrate")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


USERS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
  clerk_id TEXT PRIMARY KEY,
  email TEXT,
  first_name TEXT,
  last_name TEXT,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
)
"""

CREDENTIALS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS naukri_credentials (
  clerk_id TEXT PRIMARY KEY,
  email_encrypted TEXT NOT NULL,
  password_encrypted TEXT NOT NULL,
  created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (clerk_id) REFERENCES users(clerk_id) ON DELETE CASCADE
)
"""


def open_sqlite(path: str):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def open_pg(pg_url: str):
    return psycopg.connect(pg_url, autocommit=False)


def ensure_pg_tables(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute(USERS_TABLE_SQL)
        cur.execute(CREDENTIALS_TABLE_SQL)
    pg_conn.commit()


def migrate_users(sqlite_conn, pg_conn, dry_run: bool) -> int:
    cur_sql = sqlite_conn.cursor()
    cur_sql.execute("SELECT clerk_id, email, first_name, last_name, created_at, updated_at FROM users")
    rows = cur_sql.fetchall()
    count = 0
    if not rows:
        LOG.info("No users rows found in SQLite.")
        return 0

    LOG.info("Found %d users to migrate", len(rows))
    with pg_conn.cursor() as pg_cur:
        for r in rows:
            clerk_id = r["clerk_id"]
            email = r["email"]
            first_name = r["first_name"]
            last_name = r["last_name"]
            # Use Postgres ON CONFLICT to upsert
            sql = """
            INSERT INTO users (clerk_id, email, first_name, last_name, updated_at)
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (clerk_id) DO UPDATE SET
              email = EXCLUDED.email,
              first_name = EXCLUDED.first_name,
              last_name = EXCLUDED.last_name,
              updated_at = CURRENT_TIMESTAMP
            """
            if dry_run:
                LOG.debug("DRY RUN: would upsert user %s", clerk_id)
            else:
                pg_cur.execute(sql, (clerk_id, email, first_name, last_name))
            count += 1
    if not dry_run:
        pg_conn.commit()
    return count


def migrate_credentials(sqlite_conn, pg_conn, dry_run: bool) -> int:
    cur_sql = sqlite_conn.cursor()
    cur_sql.execute("SELECT clerk_id, email_encrypted, password_encrypted, created_at, updated_at FROM naukri_credentials")
    rows = cur_sql.fetchall()
    count = 0
    if not rows:
        LOG.info("No naukri_credentials rows found in SQLite.")
        return 0

    LOG.info("Found %d credentials to migrate", len(rows))
    with pg_conn.cursor() as pg_cur:
        for r in rows:
            clerk_id = r["clerk_id"]
            email_enc = r["email_encrypted"]
            pwd_enc = r["password_encrypted"]
            sql = """
            INSERT INTO naukri_credentials (clerk_id, email_encrypted, password_encrypted, updated_at)
            VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (clerk_id) DO UPDATE SET
              email_encrypted = EXCLUDED.email_encrypted,
              password_encrypted = EXCLUDED.password_encrypted,
              updated_at = CURRENT_TIMESTAMP
            """
            if dry_run:
                LOG.debug("DRY RUN: would upsert credentials for %s", clerk_id)
            else:
                pg_cur.execute(sql, (clerk_id, email_enc, pwd_enc))
            count += 1
    if not dry_run:
        pg_conn.commit()
    return count


def main():
    parser = argparse.ArgumentParser(description="Migrate SQLite (naukri.db) to Postgres")
    parser.add_argument("--sqlite-path", default=os.getenv("NAUKRI_DB_PATH", "naukri.db"))
    parser.add_argument("--pg-url", default=os.getenv("NAUKRI_DATABASE_URL"))
    parser.add_argument("--dry-run", action="store_true", help="Don't write to Postgres; only report")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    if args.verbose:
        LOG.setLevel(logging.DEBUG)

    if not args.pg_url:
        LOG.error("Postgres URL not provided. Set --pg-url or NAUKRI_DATABASE_URL env var.")
        sys.exit(2)

    if not os.path.exists(args.sqlite_path):
        LOG.error("SQLite file not found: %s", args.sqlite_path)
        sys.exit(2)

    LOG.info("Opening SQLite: %s", args.sqlite_path)
    sqlite_conn = open_sqlite(args.sqlite_path)

    LOG.info("Connecting to Postgres")
    pg_conn = open_pg(args.pg_url)

    try:
        LOG.info("Ensuring Postgres tables exist")
        if not args.dry_run:
            ensure_pg_tables(pg_conn)
        else:
            LOG.info("Dry run: skipping CREATE TABLE execution")

        users_migrated = migrate_users(sqlite_conn, pg_conn, args.dry_run)
        creds_migrated = migrate_credentials(sqlite_conn, pg_conn, args.dry_run)

        LOG.info("Migration result: users=%d, credentials=%d (dry_run=%s)", users_migrated, creds_migrated, args.dry_run)
    except Exception:
        LOG.exception("Migration failed")
        if not args.dry_run:
            LOG.info("Rolling back Postgres transaction")
            try:
                pg_conn.rollback()
            except Exception:
                pass
        raise
    finally:
        sqlite_conn.close()
        pg_conn.close()


if __name__ == "__main__":
    main()