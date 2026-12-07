import os
import sqlite3
from pathlib import Path
from contextlib import contextmanager

@contextmanager
def connect():
    path = Path(os.getenv('STOCK_DB', str(Path(__file__).parents[1] / 'data' / 'stockpulse.sqlite3')))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    try:
        with db:
            yield db
    finally:
        db.close()

def initialize():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL, email TEXT NOT NULL COLLATE NOCASE UNIQUE,
            phone TEXT NOT NULL, name TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            expires_at REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS watchlist (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            symbol TEXT NOT NULL, market TEXT NOT NULL, name TEXT NOT NULL,
            PRIMARY KEY(user_id, symbol)
        );
        CREATE TABLE IF NOT EXISTS auth_attempts (address TEXT NOT NULL, attempted_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS email_challenges (
            id TEXT PRIMARY KEY, email TEXT NOT NULL, purpose TEXT NOT NULL,
            binding TEXT NOT NULL, code_hash TEXT NOT NULL, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
            created_at REAL NOT NULL, expires_at REAL NOT NULL, attempts INTEGER NOT NULL,
            used INTEGER NOT NULL, delivered INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS challenges_email ON email_challenges(email, created_at);
        CREATE INDEX IF NOT EXISTS attempts_address ON auth_attempts(address, attempted_at);
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
            title TEXT NOT NULL, body TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
            deleted_at TEXT
        );
        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL REFERENCES posts(id),
            user_id INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
            deleted_at TEXT
        );
        CREATE INDEX IF NOT EXISTS comments_post ON comments(post_id, id);
        CREATE INDEX IF NOT EXISTS posts_author_time ON posts(user_id, created_at);
        CREATE INDEX IF NOT EXISTS comments_author_time ON comments(user_id, created_at);
        CREATE TABLE IF NOT EXISTS community_revisions (
            id INTEGER PRIMARY KEY,
            post_id INTEGER REFERENCES posts(id) ON DELETE CASCADE,
            comment_id INTEGER REFERENCES comments(id) ON DELETE CASCADE,
            title TEXT, body TEXT NOT NULL, saved_at TEXT NOT NULL, replaced_at TEXT NOT NULL,
            CHECK ((post_id IS NULL) != (comment_id IS NULL))
        );
        CREATE INDEX IF NOT EXISTS revisions_post ON community_revisions(post_id, id);
        CREATE INDEX IF NOT EXISTS revisions_comment ON community_revisions(comment_id, id);
        CREATE TABLE IF NOT EXISTS news_articles (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT NOT NULL,
            link TEXT NOT NULL, published_at TEXT, collected_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS articles_date ON news_articles(published_at);
        CREATE TABLE IF NOT EXISTS news_topics (
            article_id TEXT NOT NULL REFERENCES news_articles(id), topic TEXT NOT NULL,
            PRIMARY KEY(article_id, topic)
        );
        ''')
        columns = {row['name'] for row in db.execute('PRAGMA table_info(users)')}
        if 'name' not in columns:
            db.execute('ALTER TABLE users ADD COLUMN name TEXT')
        watch_columns = {row['name'] for row in db.execute('PRAGMA table_info(watchlist)')}
        if 'kind' not in watch_columns:
            db.execute("ALTER TABLE watchlist ADD COLUMN kind TEXT NOT NULL DEFAULT 'unknown'")
        for table in ('posts', 'comments'):
            if 'updated_at' not in {row['name'] for row in db.execute(f'PRAGMA table_info({table})')}:
                db.execute(f'ALTER TABLE {table} ADD COLUMN updated_at TEXT')
        revision_columns = {row['name'] for row in db.execute('PRAGMA table_info(community_revisions)')}
        if 'restored_from' not in revision_columns:
            db.execute('ALTER TABLE community_revisions ADD COLUMN restored_from INTEGER')
