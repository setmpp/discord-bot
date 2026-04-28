"""Moderation cog: kick / ban / timeout / warn / warnings / clear-warnings.

All commands require the appropriate permissions. Warnings are persisted to
the database so they survive restarts and can be queried by moderators.
"""
from __future__ import annotations

import datetime as dt
import discord
from discord import app_commands
from discord.ext import commands

from db import Db


class Moderation(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Db):
        self.bot = bot
        self.db = db

    # ---- helpers ----------------------------------------------------------
    @staticmethod
    async def _ok(interaction: discord.Interaction, title: str, desc: str, color=discord.Color.green()):
        embed = discord.Embed(title=title, description=desc, color=color)
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed)
        else:
            await interaction.response.send_message(embed=embed)

    @staticmethod
    async def _err(interaction: discord.Interaction, message: str):
        embed = discord.Embed(title="❌ Error", description=message, color=discord.Color.red())
        if interaction.response.is_done():
            await interaction.followup.send(embed=embed, ephemeral=True)
        else:
            await interaction.response.send_message(embed=embed, ephemeral=True)

    # ---- /kick ------------------------------------------------------------
    @app_commands.command(name="kick", description="Kick a member from the server.")
    @app_commands.describe(member="Member to kick", reason="Reason (optional)")
    @app_commands.default_permissions(kick_members=True)
    @app_commands.guild_only()
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if member == interaction.user:
            return await self._err(interaction, "You can't kick yourself.")
        if member.top_role >= interaction.user.top_role and interaction.guild and interaction.guild.owner_id != interaction.user.id:  # type: ignore[union-attr]
            return await self._err(interaction, "You can't kick someone with an equal or higher role.")
        try:
            await member.kick(reason=f"By {interaction.user}: {reason}")
        except discord.Forbidden:
            return await self._err(interaction, "I don't have permission to kick this member.")
        await self._ok(interaction, "👢 Kicked", f"{member.mention} was kicked.\n**Reason:** {reason}")

    # ---- /ban -------------------------------------------------------------
    @app_commands.command(name="ban", description="Ban a member from the server.")
    @app_commands.describe(member="Member to ban", reason="Reason (optional)", delete_days="Delete recent messages (0-7 days)")
    @app_commands.default_permissions(ban_members=True)
    @app_commands.guild_only()
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided", delete_days: app_commands.Range[int, 0, 7] = 0):
        if member == interaction.user:
            return await self._err(interaction, "You can't ban yourself.")
        if member.top_role >= interaction.user.top_role and interaction.guild and interaction.guild.owner_id != interaction.user.id:  # type: ignore[union-attr]
            return await self._err(interaction, "You can't ban someone with an equal or higher role.")
        try:
            await member.ban(reason=f"By {interaction.user}: {reason}", delete_message_days=delete_days)
        except discord.Forbidden:
            return await self._err(interaction, "I don't have permission to ban this member.")
        await self._ok(interaction, "🔨 Banned", f"{member.mention} was banned.\n**Reason:** {reason}")

    # ---- /timeout ---------------------------------------------------------
    @app_commands.command(name="timeout", description="Timeout (mute) a member for N minutes.")
    @app_commands.describe(member="Member to mute", minutes="Minutes (1-10080)", reason="Reason")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, minutes: app_commands.Range[int, 1, 10080], reason: str = "No reason provided"):
        try:
            until = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=minutes)
            await member.timeout(until, reason=f"By {interaction.user}: {reason}")
        except discord.Forbidden:
            return await self._err(interaction, "I don't have permission to time out this member.")
        await self._ok(interaction, "🔇 Timed out", f"{member.mention} was muted for **{minutes} min**.\n**Reason:** {reason}")

    # ---- /warn ------------------------------------------------------------
    @app_commands.command(name="warn", description="Warn a member (stored in the database).")
    @app_commands.describe(member="Member to warn", reason="Reason (required)")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        assert interaction.guild is not None
        wid = await self.db.add_warning(interaction.guild.id, member.id, interaction.user.id, reason)
        warns = await self.db.list_warnings(interaction.guild.id, member.id)
        await self._ok(
            interaction,
            "⚠️ Warned",
            f"{member.mention} has been warned (case `#{wid}`).\n"
            f"**Reason:** {reason}\n"
            f"**Total warnings:** {len(warns)}",
            color=discord.Color.gold(),
        )
        # Try to DM the user
        try:
            dm = discord.Embed(
                title=f"You were warned in {interaction.guild.name}",
                description=f"**Reason:** {reason}",
                color=discord.Color.gold(),
            )
            await member.send(embed=dm)
        except discord.Forbidden:
            pass

    # ---- /warnings --------------------------------------------------------
    @app_commands.command(name="warnings", description="Show warnings for a member.")
    @app_commands.describe(member="Member to inspect")
    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):
        assert interaction.guild is not None
        items = await self.db.list_warnings(interaction.guild.id, member.id)
        embed = discord.Embed(
            title=f"Warnings for {member}",
            color=discord.Color.gold() if items else discord.Color.green(),
        )
        if not items:
            embed.description = "No warnings on record. ✅"
        else:
            for wid, mod_id, reason, created in items[:10]:
                ts = dt.datetime.fromisoformat(created)
                mod = interaction.guild.get_member(mod_id)
                embed.add_field(
                    name=f"#{wid} · {discord.utils.format_dt(ts, style='R')}",
                    value=f"**By:** {mod.mention if mod else f'<@{mod_id}>'}\n**Reason:** {reason}",
                    inline=False,
                )
            if len(items) > 10:
                embed.set_footer(text=f"Showing 10 of {len(items)} total")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # ---- /clearwarnings ---------------------------------------------------
    @app_commands.command(name="clearwarnings", description="Clear all warnings for a member.")
    @app_commands.describe(member="Member whose warnings to clear")
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def clearwarnings(self, interaction: discord.Interaction, member: discord.Member):
        assert interaction.guild is not None
        n = await self.db.clear_warnings(interaction.guild.id, member.id)
        await self._ok(interaction, "🧹 Cleared", f"Removed **{n}** warning(s) from {member.mention}.")

    # ---- /purge -----------------------------------------------------------
    @app_commands.command(name="purge", description="Delete the last N messages in this channel.")
    @app_commands.describe(amount="Number of messages to delete (1-100)")
    @app_commands.default_permissions(manage_messages=True)
    @app_commands.guild_only()
    async def purge(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
        if not isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
            return await self._err(interaction, "This command works only in text channels.")
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(f"🧹 Deleted **{len(deleted)}** messages.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Moderation(bot, bot.db))  # type: ignore[attr-defined]
