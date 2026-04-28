"""Welcome cog: greet new members with a configurable embed message.

Configuration is per-guild and stored in the database.

Placeholders supported in the welcome message:
    {user}    -> mention
    {name}    -> display name
    {server}  -> guild name
    {count}   -> member count after join
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from db import Db


class Welcome(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Db):
        self.bot = bot
        self.db = db

    @staticmethod
    def _format(template: str, member: discord.Member) -> str:
        return (
            template.replace("{user}", member.mention)
            .replace("{name}", member.display_name)
            .replace("{server}", member.guild.name)
            .replace("{count}", str(member.guild.member_count or 0))
        )

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if member.bot:
            return
        s = await self.db.get_settings(member.guild.id)
        ch_id = s.get("welcome_channel")
        msg = s.get("welcome_message")
        if not ch_id or not msg:
            return
        channel = member.guild.get_channel(ch_id)
        if not isinstance(channel, discord.TextChannel):
            return
        embed = discord.Embed(
            title=f"Welcome to {member.guild.name}!",
            description=self._format(msg, member),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Member #{member.guild.member_count}")
        try:
            await channel.send(content=member.mention, embed=embed)
        except discord.Forbidden:
            pass

    @app_commands.command(name="setwelcome", description="Configure the welcome message for new members.")
    @app_commands.describe(
        channel="Channel where greetings will be posted",
        message="Welcome text. Placeholders: {user} {name} {server} {count}",
    )
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    async def setwelcome(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        message: str,
    ):
        assert interaction.guild is not None
        await self.db.set_welcome(interaction.guild.id, channel.id, message)
        embed = discord.Embed(
            title="✅ Welcome message configured",
            description=f"**Channel:** {channel.mention}\n**Message:** {message}",
            color=discord.Color.green(),
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="disablewelcome", description="Disable welcome messages.")
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.guild_only()
    async def disablewelcome(self, interaction: discord.Interaction):
        assert interaction.guild is not None
        await self.db.disable_welcome(interaction.guild.id)
        await interaction.response.send_message("✅ Welcome messages disabled.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Welcome(bot, bot.db))  # type: ignore[attr-defined]
