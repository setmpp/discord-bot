"""General utility slash commands: /ping /serverinfo /userinfo /avatar."""
from __future__ import annotations

import time
import discord
from discord import app_commands
from discord.ext import commands


class Utility(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="ping", description="Check the bot latency.")
    async def ping(self, interaction: discord.Interaction):
        start = time.perf_counter()
        await interaction.response.defer(ephemeral=True)
        elapsed = (time.perf_counter() - start) * 1000
        ws = self.bot.latency * 1000
        embed = discord.Embed(title="🏓 Pong", color=discord.Color.green())
        embed.add_field(name="Gateway", value=f"`{ws:.0f} ms`")
        embed.add_field(name="API", value=f"`{elapsed:.0f} ms`")
        await interaction.followup.send(embed=embed, ephemeral=True)

    @app_commands.command(name="serverinfo", description="Show information about this server.")
    @app_commands.guild_only()
    async def serverinfo(self, interaction: discord.Interaction):
        g = interaction.guild
        assert g is not None
        embed = discord.Embed(title=g.name, color=discord.Color.blurple())
        if g.icon:
            embed.set_thumbnail(url=g.icon.url)
        embed.add_field(name="Owner", value=g.owner.mention if g.owner else "—")
        embed.add_field(name="Members", value=str(g.member_count))
        embed.add_field(name="Created", value=discord.utils.format_dt(g.created_at, style="R"))
        embed.add_field(name="Channels", value=f"{len(g.text_channels)} text · {len(g.voice_channels)} voice")
        embed.add_field(name="Roles", value=str(len(g.roles)))
        embed.add_field(name="Boosts", value=f"Tier {g.premium_tier} · {g.premium_subscription_count}")
        embed.set_footer(text=f"ID: {g.id}")
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="userinfo", description="Show information about a user.")
    @app_commands.describe(member="The user to inspect (defaults to yourself).")
    @app_commands.guild_only()
    async def userinfo(self, interaction: discord.Interaction, member: discord.Member | None = None):
        member = member or interaction.user  # type: ignore[assignment]
        assert isinstance(member, discord.Member)
        embed = discord.Embed(title=str(member), color=member.color)
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.add_field(name="ID", value=str(member.id))
        embed.add_field(name="Joined Server", value=discord.utils.format_dt(member.joined_at, style="R") if member.joined_at else "—")
        embed.add_field(name="Account Created", value=discord.utils.format_dt(member.created_at, style="R"))
        roles = [r.mention for r in member.roles if r.name != "@everyone"]
        embed.add_field(name=f"Roles ({len(roles)})", value=", ".join(roles[:20]) or "—", inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="avatar", description="Show a user's avatar.")
    @app_commands.describe(member="The user (defaults to yourself).")
    async def avatar(self, interaction: discord.Interaction, member: discord.Member | None = None):
        member = member or interaction.user  # type: ignore[assignment]
        embed = discord.Embed(title=f"Avatar of {member}", color=discord.Color.blurple())
        embed.set_image(url=member.display_avatar.url)
        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Utility(bot))
