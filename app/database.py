
import sqlite3
from contextlib import contextmanager

from app.config import DATABASE_PATH


@contextmanager
def get_db():
    """Open a database connection and manage transactions."""

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")

        yield connection

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def init_db():
    """Create database tables and indexes."""

    with get_db() as db:

        db.execute("PRAGMA journal_mode = WAL")

        db.executescript("""
            CREATE TABLE IF NOT EXISTS companies (
                ticker TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                aliases TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS articles (
                id TEXT PRIMARY KEY,
                version INTEGER NOT NULL,
                status TEXT NOT NULL
                    CHECK(status IN ('published', 'withdrawn')),
                headline TEXT NOT NULL,
                body TEXT NOT NULL,
                source TEXT NOT NULL,
                published_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS article_companies (
                article_id TEXT NOT NULL,
                ticker TEXT NOT NULL,

                PRIMARY KEY (article_id, ticker),

                FOREIGN KEY (article_id)
                    REFERENCES articles(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (ticker)
                    REFERENCES companies(ticker)
                    ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                last_tickers TEXT NOT NULL DEFAULT '[]',
                pending_action TEXT,
                pending_tickers TEXT NOT NULL DEFAULT '[]',
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_articles_date
                ON articles(published_at);

            CREATE INDEX IF NOT EXISTS idx_articles_status
                ON articles(status);

            CREATE INDEX IF NOT EXISTS idx_company_articles
                ON article_companies(ticker);
        """)


def reset_db():
    """Remove all stored news and conversation data."""

    with get_db() as db:
        db.execute("DELETE FROM article_companies")
        db.execute("DELETE FROM articles")
        db.execute("DELETE FROM companies")
        db.execute("DELETE FROM sessions")
