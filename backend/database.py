import sqlite3
from contextlib import contextmanager
from typing import Iterator

from backend.config import get_settings


def get_db_connection() -> sqlite3.Connection:
    """Open a SQLite connection with row access by column name and foreign keys enabled."""
    settings = get_settings()
    conn = sqlite3.connect(settings.database_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session() -> Iterator[sqlite3.Connection]:
    """Provide a transactional SQLite connection that commits on success or rolls back on error."""
    conn = get_db_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create the database tables if they do not already exist."""
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS user_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                topic TEXT NOT NULL,
                job_title TEXT NOT NULL DEFAULT '',
                difficulty TEXT NOT NULL,
                num_questions INTEGER NOT NULL,
                total_score REAL,
                max_score INTEGER NOT NULL,
                weak_areas TEXT,
                status TEXT NOT NULL DEFAULT 'in_progress',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                completed_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                question_order INTEGER NOT NULL,
                question_type TEXT NOT NULL,
                question_text TEXT NOT NULL,
                sub_concept TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL UNIQUE,
                session_id INTEGER NOT NULL,
                user_answer TEXT NOT NULL DEFAULT '',
                is_skipped INTEGER NOT NULL DEFAULT 0,
                score INTEGER NOT NULL DEFAULT 0,
                what_was_correct TEXT NOT NULL DEFAULT '[]',
                what_was_missing TEXT NOT NULL DEFAULT '[]',
                model_answer TEXT NOT NULL DEFAULT '',
                explanation TEXT NOT NULL DEFAULT '',
                improvement_tips TEXT NOT NULL DEFAULT '[]',
                is_evaluated INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (question_id) REFERENCES questions(id) ON DELETE CASCADE,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );
            """
        )

        # Safe migrations for existing databases
        s_cols = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "user_id" not in s_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE;")
        if "job_title" not in s_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN job_title TEXT NOT NULL DEFAULT '';")

        q_cols = {row["name"] for row in conn.execute("PRAGMA table_info(questions)").fetchall()}
        if "sub_concept" not in q_cols:
            conn.execute("ALTER TABLE questions ADD COLUMN sub_concept TEXT NOT NULL DEFAULT '';")

        cols = {row["name"] for row in conn.execute("PRAGMA table_info(answers)").fetchall()}
        if "is_evaluated" not in cols:
            conn.execute("ALTER TABLE answers ADD COLUMN is_evaluated INTEGER NOT NULL DEFAULT 1;")
