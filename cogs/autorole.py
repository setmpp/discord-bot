"""Auto-role: assigns a configured role to every new member on join."""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from db import Db


class AutoRole(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Db):
        self.bot = bot
        self.db = db

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return
        s = await self.db.get_settings(member.guild.id)
        role_id = s.get("autorole_id")
        if not role_id:
            return
        role = member.guild.get_role(role_id)
        if not role:
            return
        try:
            await member.add_roles(role, reason="Autorole on join")
        except discord.Forbidden:
            pass

    @app_commands.command(name="setautorole", description="Set a role to auto-assign to new members.")
    @app_commands.describe(role="Role to assign automatically when someone joins")
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    async def setautorole(self, interaction: discord.Interaction, role: discord.Role):
        assert interaction.guild is not None
        # Sanity: bot must be able to assign this role.
        me = interaction.guild.me
        if me and role >= me.top_role:
            return await interaction.response.send_message(
                "❌ I can't assign a role that's higher or equal to my own top role.\n"
                "Move my role above this one in **Server Settings → Roles**.",
                ephemeral=True,
            )
        await self.db.set_autorole(interaction.guild.id, role.id)
        await interaction.response.send_message(
            f"✅ Auto-role set to {role.mention}.", ephemeral=True
        )

    @app_commands.command(name="disableautorole", description="Disable auto-role assignment.")
    @app_commands.default_permissions(manage_roles=True)
    @app_commands.guild_only()
    async def disableautorole(self, interaction: discord.Interaction):
        assert interaction.guild is not None
        await self.db.set_autorole(interaction.guild.id, None)
        await interaction.response.send_message("✅ Auto-role disabled.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AutoRole(bot, bot.db))  # type: ignore[attr-defined]
