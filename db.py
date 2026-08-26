import asyncpg
import os

DATABASE_URL = os.getenv("DATABASE_URL")

_pool: asyncpg.Pool | None = None


async def init_db() -> asyncpg.Pool:
    """Create the connection pool and make sure the users table exists."""
    global _pool
    _pool = await asyncpg.create_pool(dsn=DATABASE_URL, min_size=1, max_size=5)

    async with _pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id BIGINT PRIMARY KEY,
                username TEXT,
                joined_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );
            """
        )
    return _pool


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("DB pool not initialized. Call init_db() first.")
    return _pool


async def add_user(user_id: int, username: str | None) -> bool:
    """
    Insert user if not already present.
    Returns True if this was a NEW user, False if they already existed.
    """
    pool = get_pool()
    result = await pool.execute(
        """
        INSERT INTO users (user_id, username)
        VALUES ($1, $2)
        ON CONFLICT (user_id) DO NOTHING;
        """,
        user_id,
        username,
    )
    # asyncpg returns something like "INSERT 0 1" if a row was inserted, "INSERT 0 0" if not
    return result.endswith(" 1")


async def get_user_count() -> int:
    pool = get_pool()
    row = await pool.fetchrow("SELECT COUNT(*) AS count FROM users;")
    return row["count"]


async def get_all_user_ids() -> list[int]:
    pool = get_pool()
    rows = await pool.fetch("SELECT user_id FROM users;")
    return [r["user_id"] for r in rows]


async def close_db():
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
