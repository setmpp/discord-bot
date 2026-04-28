"""Reaction roles: react to a message → get a role automatically.

Workflow:
    /reactionrole add  message_id  emoji  role
    /reactionrole remove message_id emoji
    /reactionrole post  channel    title  description
        -> posts an empty embed where you can later attach reaction roles
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from db import Db


class ReactionRoles(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Db):
        self.bot = bot
        self.db = db

    group = app_commands.Group(
        name="reactionrole",
        description="Manage reaction roles on messages.",
        default_permissions=discord.Permissions(manage_roles=True),
        guild_only=True,
    )

    @group.command(name="add", description="Bind an emoji on a message to a role.")
    @app_commands.describe(
        message_id="ID of the target message",
        emoji="Emoji to react with (unicode or :name:)",
        role="Role to assign when reacted",
    )
    async def add(
        self,
        interaction: discord.Interaction,
        message_id: str,
        emoji: str,
        role: discord.Role,
    ):
        assert interaction.guild is not None
        try:
            mid = int(message_id)
        except ValueError:
            return await interaction.response.send_message("❌ Invalid message ID.", ephemeral=True)

        # Bot must be able to assign the role
        me = interaction.guild.me
        if me and role >= me.top_role:
            return await interaction.response.send_message(
                "❌ I can't manage that role — move my role above it.",
                ephemeral=True,
            )

        # Try to pre-add the reaction so users see it
        msg = None
        if isinstance(interaction.channel, (discord.TextChannel, discord.Thread)):
            try:
                msg = await interaction.channel.fetch_message(mid)
                await msg.add_reaction(emoji)
            except (discord.NotFound, discord.HTTPException):
                msg = None

        await self.db.add_reaction_role(interaction.guild.id, mid, emoji, role.id)
        note = "" if msg else "\n*Could not find the message in this channel — make sure to run this in the same channel where the message lives. The mapping is saved either way.*"
        await interaction.response.send_message(
            f"✅ Reaction role bound: {emoji} → {role.mention} on message `{mid}`.{note}",
            ephemeral=True,
        )

    @group.command(name="remove", description="Remove a reaction role binding.")
    @app_commands.describe(message_id="Message ID", emoji="Emoji to unbind")
    async def remove(self, interaction: discord.Interaction, message_id: str, emoji: str):
        try:
            mid = int(message_id)
        except ValueError:
            return await interaction.response.send_message("❌ Invalid message ID.", ephemeral=True)
        ok = await self.db.remove_reaction_role(mid, emoji)
        msg = "✅ Removed." if ok else "❌ No such binding."
        await interaction.response.send_message(msg, ephemeral=True)

    @group.command(name="post", description="Post a styled embed to attach reaction roles to.")
    @app_commands.describe(channel="Where to post", title="Embed title", description="Embed body")
    async def post(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        title: str,
        description: str,
    ):
        embed = discord.Embed(
            title=title,
            description=description,
            color=discord.Color.blurple(),
        )
        embed.set_footer(text="React below to get the matching role.")
        sent = await channel.send(embed=embed)
        await interaction.response.send_message(
            f"✅ Posted in {channel.mention}.\nMessage ID: `{sent.id}`\n"
            f"Now use `/reactionrole add` with this ID to bind emojis.",
            ephemeral=True,
        )

    # ------------------------------ listeners ------------------------------
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if not payload.guild_id or payload.user_id == self.bot.user.id:  # type: ignore[union-attr]
            return
        emoji = str(payload.emoji)
        role_id = await self.db.get_reaction_role(payload.message_id, emoji)
        if not role_id:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        role = guild.get_role(role_id)
        member = guild.get_member(payload.user_id)
        if not role or not member or member.bot:
            return
        try:
            await member.add_roles(role, reason="Reaction role")
        except discord.Forbidden:
            pass

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        if not payload.guild_id:
            return
        emoji = str(payload.emoji)
        role_id = await self.db.get_reaction_role(payload.message_id, emoji)
        if not role_id:
            return
        guild = self.bot.get_guild(payload.guild_id)
        if not guild:
            return
        role = guild.get_role(role_id)
        member = guild.get_member(payload.user_id)
        if not role or not member or member.bot:
            return
        try:
            await member.remove_roles(role, reason="Reaction role removed")
        except discord.Forbidden:
            pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ReactionRoles(bot, bot.db))  # type: ignore[attr-defined]
