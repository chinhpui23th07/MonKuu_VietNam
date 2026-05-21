"""
description: SQLite cache cho conversation history + disambiguation state.
Tương đương Monkuu0602/Monkuu/app/database/sqlite.py — adapt cho VN.

Schema:
    conversations(conversation_id, created_at)
    messages(message_id, conversation_id, user_query,
             geoentity_name, geoentity_name_english, geoentity_type,
             needs_disambiguation, chosen_polygon_id, chosen_full_address, chosen_level,
             sql, created_at)

Use case chính:
    1. User hỏi "Bệnh viện ở Châu Thành"
       → Lưu message với needs_disambiguation=1, chosen_polygon_id=NULL
       → Server trả về list candidates kèm conversation_id + message_id
    2. User chọn candidate
       → Frontend gọi /v1/query-with-user-choice với (conversation_id, message_id, choice)
       → Server tra cache để biết user_query và geoentity_name là gì
       → Update message với chosen_polygon_id, chosen_full_address, chosen_level, sql
"""
import sqlite3
import time
from pathlib import Path
from typing import Optional, List, Dict, Any


# Đường dẫn cố định tới cache.db (cạnh app/)
CACHE_DB_PATH = Path(__file__).parent.parent / "cache.db"


# ============================================================================
# CLASS WRAPPER
# ============================================================================
class CacheDatabase:
    """SQLite cache database — singleton instance."""

    def __init__(self, db_path: str | Path = CACHE_DB_PATH):
        self.db_path = str(db_path)
        self.init_db()

    # ------------------------------------------------------------------
    # SCHEMA INIT
    # ------------------------------------------------------------------
    def init_db(self):
        """Tạo bảng nếu chưa có."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    user_query TEXT NOT NULL,
                    geoentity_name TEXT,
                    geoentity_name_english TEXT,
                    geoentity_type TEXT,
                    needs_disambiguation INTEGER DEFAULT 0,
                    chosen_polygon_id TEXT,
                    chosen_full_address TEXT,
                    chosen_level INTEGER,
                    sql TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation_id
                    ON messages(conversation_id);
            """)

    # ------------------------------------------------------------------
    # CONVERSATION
    # ------------------------------------------------------------------
    def create_conversation(self, conversation_id: str):
        """Tạo conversation mới (idempotent)."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO conversations (conversation_id) VALUES (?)",
                (conversation_id,),
            )

    # ------------------------------------------------------------------
    # MESSAGE — LƯU
    # ------------------------------------------------------------------
    def save_message(
        self,
        conversation_id: str,
        message_id: str,
        user_query: str,
        geoentity_name: Optional[str] = None,
        geoentity_name_english: Optional[str] = None,
        geoentity_type: Optional[str] = None,
        needs_disambiguation: bool = False,
        sql: Optional[str] = None,
    ):
        """Lưu 1 message mới (turn 1 — trước khi user chọn candidate)."""
        self.create_conversation(conversation_id)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO messages (
                    message_id, conversation_id, user_query,
                    geoentity_name, geoentity_name_english, geoentity_type,
                    needs_disambiguation, sql
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message_id,
                    conversation_id,
                    user_query,
                    geoentity_name,
                    geoentity_name_english,
                    geoentity_type,
                    1 if needs_disambiguation else 0,
                    sql,
                ),
            )

    # ------------------------------------------------------------------
    # MESSAGE — UPDATE SAU KHI USER CHỌN
    # ------------------------------------------------------------------
    def update_choice(
        self,
        message_id: str,
        chosen_polygon_id: str,
        chosen_full_address: str,
        chosen_level: int,
        sql: str,
    ):
        """Update message sau khi user đã chọn 1 candidate ở Turn 2."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE messages SET
                    chosen_polygon_id = ?,
                    chosen_full_address = ?,
                    chosen_level = ?,
                    sql = ?,
                    needs_disambiguation = 0
                WHERE message_id = ?
                """,
                (chosen_polygon_id, chosen_full_address, chosen_level, sql, message_id),
            )

    # ------------------------------------------------------------------
    # MESSAGE — ĐỌC
    # ------------------------------------------------------------------
    def get_message(self, message_id: str) -> Optional[Dict[str, Any]]:
        """Lấy 1 message theo message_id."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM messages WHERE message_id = ?", (message_id,)
            ).fetchone()
            return dict(row) if row else None

    def get_conversation(self, conversation_id: str) -> List[Dict[str, Any]]:
        """Lấy toàn bộ messages của 1 conversation, sắp xếp theo thời gian."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC
                """,
                (conversation_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # MESSAGE — XOÁ
    # ------------------------------------------------------------------
    def delete_conversation(self, conversation_id: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            conn.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))


# ============================================================================
# SINGLETON INSTANCE (giống tác giả: cache_db = CacheDatabase("cache.db"))
# ============================================================================
cache_db = CacheDatabase()


# ============================================================================
# HELPER: tạo ID
# ============================================================================
def new_conversation_id() -> str:
    return f"conversation_{int(time.time() * 1000)}"


def new_message_id() -> str:
    return f"message_{int(time.time() * 1000)}"
