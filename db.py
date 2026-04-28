"""Async SQLite data layer for the Discord bot.

Stores per-guild configuration and persistent records:
- guild_settings: welcome channel, welcome message, autorole id
- warnings: moderation warnings issued to members
- reaction_roles: emoji <-> role mappings on a given message
- tickets: open ticket channels mapped to their owners
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

import aiosqlite


SCHEMA = """
CREATE TABLE IF NOT EXISTS guild_settings (
    guild_id        INTEGER PRIMARY KEY,
    welcome_channel INTEGER,
    welcome_message TEXT,
    autorole_id     INTEGER
);

CREATE TABLE IF NOT EXISTS warnings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id    INTEGER NOT NULL,
    user_id     INTEGER NOT NULL,
    moderator_id INTEGER NOT NULL,
    reason      TEXT,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_warnings_user ON warnings(guild_id, user_id);

CREATE TABLE IF NOT EXISTS reaction_roles (
    guild_id   INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    emoji      TEXT NOT NULL,
    role_id    INTEGER NOT NULL,
    PRIMARY KEY (message_id, emoji)
);
CREATE INDEX IF NOT EXISTS idx_rr_guild ON reaction_roles(guild_id);

CREATE TABLE IF NOT EXISTS tickets (
    channel_id INTEGER PRIMARY KEY,
    guild_id   INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
"""


class Db:
    def __init__(self, path: str):
        self.path = path

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.executescript(SCHEMA)
            await conn.commit()

    # ---------------------------- guild settings ----------------------------
    async def _ensure_guild(self, conn: aiosqlite.Connection, guild_id: int) -> None:
        await conn.execute(
            "INSERT OR IGNORE INTO guild_settings (guild_id) VALUES (?)",
            (guild_id,),
        )

    async def get_settings(self, guild_id: int) -> dict:
        async with aiosqlite.connect(self.path) as conn:
            await self._ensure_guild(conn, guild_id)
            await conn.commit()
            cur = await conn.execute(
                "SELECT welcome_channel, welcome_message, autorole_id "
                "FROM guild_settings WHERE guild_id = ?",
                (guild_id,),
            )
            row = await cur.fetchone()
        return {
            "welcome_channel": row[0] if row else None,
            "welcome_message": row[1] if row else None,
            "autorole_id": row[2] if row else None,
        }

    async def set_welcome(self, guild_id: int, channel_id: int, message: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await self._ensure_guild(conn, guild_id)
            await conn.execute(
                "UPDATE guild_settings SET welcome_channel = ?, welcome_message = ? "
                "WHERE guild_id = ?",
                (channel_id, message, guild_id),
            )
            await conn.commit()

    async def disable_welcome(self, guild_id: int) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await self._ensure_guild(conn, guild_id)
            await conn.execute(
                "UPDATE guild_settings SET welcome_channel = NULL, welcome_message = NULL "
                "WHERE guild_id = ?",
                (guild_id,),
            )
            await conn.commit()

    async def set_autorole(self, guild_id: int, role_id: Optional[int]) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await self._ensure_guild(conn, guild_id)
            await conn.execute(
                "UPDATE guild_settings SET autorole_id = ? WHERE guild_id = ?",
                (role_id, guild_id),
            )
            await conn.commit()

    # ------------------------------ warnings --------------------------------
    async def add_warning(
        self, guild_id: int, user_id: int, moderator_id: int, reason: str
    ) -> int:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "INSERT INTO warnings (guild_id, user_id, moderator_id, reason, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    guild_id,
                    user_id,
                    moderator_id,
                    reason,
                    dt.datetime.now(dt.timezone.utc).isoformat(),
                ),
            )
            await conn.commit()
            return cur.lastrowid or 0

    async def list_warnings(self, guild_id: int, user_id: int) -> list[tuple]:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "SELECT id, moderator_id, reason, created_at FROM warnings "
                "WHERE guild_id = ? AND user_id = ? ORDER BY id DESC",
                (guild_id, user_id),
            )
            return list(await cur.fetchall())

    async def clear_warnings(self, guild_id: int, user_id: int) -> int:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "DELETE FROM warnings WHERE guild_id = ? AND user_id = ?",
                (guild_id, user_id),
            )
            await conn.commit()
            return cur.rowcount

    # --------------------------- reaction roles -----------------------------
    async def add_reaction_role(
        self, guild_id: int, message_id: int, emoji: str, role_id: int
    ) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO reaction_roles "
                "(guild_id, message_id, emoji, role_id) VALUES (?, ?, ?, ?)",
                (guild_id, message_id, emoji, role_id),
            )
            await conn.commit()

    async def get_reaction_role(self, message_id: int, emoji: str) -> Optional[int]:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "SELECT role_id FROM reaction_roles WHERE message_id = ? AND emoji = ?",
                (message_id, emoji),
            )
            row = await cur.fetchone()
        return row[0] if row else None

    async def remove_reaction_role(self, message_id: int, emoji: str) -> bool:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "DELETE FROM reaction_roles WHERE message_id = ? AND emoji = ?",
                (message_id, emoji),
            )
            await conn.commit()
            return cur.rowcount > 0

    # ------------------------------- tickets --------------------------------
    async def add_ticket(self, channel_id: int, guild_id: int, user_id: int) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT OR REPLACE INTO tickets (channel_id, guild_id, user_id, created_at) "
                "VALUES (?, ?, ?, ?)",
                (
                    channel_id,
                    guild_id,
                    user_id,
                    dt.datetime.now(dt.timezone.utc).isoformat(),
                ),
            )
            await conn.commit()

    async def get_ticket_owner(self, channel_id: int) -> Optional[int]:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "SELECT user_id FROM tickets WHERE channel_id = ?", (channel_id,)
            )
            row = await cur.fetchone()
        return row[0] if row else None

    async def has_open_ticket(self, guild_id: int, user_id: int) -> Optional[int]:
        async with aiosqlite.connect(self.path) as conn:
            cur = await conn.execute(
                "SELECT channel_id FROM tickets WHERE guild_id = ? AND user_id = ? LIMIT 1",
                (guild_id, user_id),
            )
            row = await cur.fetchone()
        return row[0] if row else None

    async def remove_ticket(self, channel_id: int) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute("DELETE FROM tickets WHERE channel_id = ?", (channel_id,))
            await conn.commit()
