"""
SQLite database setup for audit logs.

WHY SQLite?
- Zero setup — không cần install database server.
- File-based — dễ inspect, dễ backup.
- Đủ cho demo/dev. Production sẽ dùng PostgreSQL.

PHỎNG VẤN: "Tại sao audit log dùng database thay vì file log?"
→ Database cho phép QUERY (filter by user, date, status).
  File log chỉ đọc tuần tự, khó tìm kiếm.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path("audit.db")


def init_db():
    """Tạo tables nếu chưa có."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                trace_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                user_role TEXT NOT NULL,
                org_id TEXT NOT NULL,
                query TEXT NOT NULL,
                intent TEXT DEFAULT '',
                risk_level TEXT DEFAULT '',
                status TEXT DEFAULT '',
                final_answer TEXT DEFAULT '',
                total_latency_ms REAL DEFAULT 0,
                estimated_cost_usd REAL DEFAULT 0,
                error TEXT DEFAULT '',
                events_json TEXT DEFAULT '[]',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS step_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                step_id TEXT NOT NULL,
                step_name TEXT NOT NULL,
                status TEXT NOT NULL,
                input_json TEXT DEFAULT '{}',
                output_json TEXT DEFAULT '{}',
                latency_ms REAL DEFAULT 0,
                retry_count INTEGER DEFAULT 0,
                error TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS feedback_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                feedback_type TEXT NOT NULL,
                comment TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()


@contextmanager
def get_db():
    """Context manager cho database connection."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
