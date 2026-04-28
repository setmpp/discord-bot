"""Discord multi-purpose bot — entry point.

Loads cogs, syncs slash commands and starts the gateway connection.
"""
from __future__ import annotations

import asyncio
import logging

import discord
from discord.ext import commands

from config import load_config
from db import Db


COGS = (
    "cogs.utility",
    "cogs.moderation",
    "cogs.welcome",
    "cogs.autorole",
    "cogs.reaction_roles",
    "cogs.tickets",
    "cogs.polls",
)


class ServerToolkit(commands.Bot):
    def __init__(self, db: Db) -> None:
        intents = discord.Intents.default()
        intents.members = True       # Required for join events / autorole / welcome
        intents.message_content = False  # Slash commands only — no message content needed
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self.db = db

    async def setup_hook(self) -> None:
        for cog in COGS:
            await self.load_extension(cog)
        # Global sync. Can take up to an hour to propagate; per-guild sync is
        # instant but harder to maintain — global is the right default for a
        # template repo.
        synced = await self.tree.sync()
        logging.getLogger("bot").info("Synced %d global slash commands", len(synced))

    async def on_ready(self) -> None:
        log = logging.getLogger("bot")
        assert self.user is not None
        log.info("Logged in as %s (id=%s)", self.user, self.user.id)
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="/help · slash commands",
            )
        )


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    cfg = load_config()
    db = Db(cfg.db_path)
    await db.init()

    bot = ServerToolkit(db)
    async with bot:
        await bot.start(cfg.token)


if __name__ == "__main__":
    asyncio.run(main())
