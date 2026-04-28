"""Tickets cog: persistent button panel that opens a private support channel.

Workflow:
    /ticketpanel category:<CategoryChannel> [title] [description]
        -> posts a public embed in current channel with an "Open Ticket" button.
           Clicking creates a new private channel under <category> visible only
           to the user and staff.
    /ticketclose
        -> deletes the current ticket channel (if it is one).

The panel button uses a persistent View with a custom_id so it survives bot
restarts.
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from db import Db


PANEL_BUTTON_ID = "ticket_panel:open"


class TicketPanelView(discord.ui.View):
    """Persistent view shown on a ticket panel embed."""

    def __init__(self, cog: "Tickets"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(
        label="Open a ticket",
        style=discord.ButtonStyle.primary,
        emoji="🎫",
        custom_id=PANEL_BUTTON_ID,
    )
    async def open_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_open(interaction)


class Tickets(commands.Cog):
    def __init__(self, bot: commands.Bot, db: Db):
        self.bot = bot
        self.db = db

    async def cog_load(self) -> None:
        # Re-register persistent view so the panel button still works after restart.
        self.bot.add_view(TicketPanelView(self))

    # ---- internal: open a new ticket --------------------------------------
    async def handle_open(self, interaction: discord.Interaction):
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("Guild only.", ephemeral=True)

        # Reject duplicates
        existing = await self.db.has_open_ticket(guild.id, interaction.user.id)
        if existing:
            ch = guild.get_channel(existing)
            if isinstance(ch, discord.TextChannel):
                return await interaction.response.send_message(
                    f"⚠️ You already have an open ticket: {ch.mention}", ephemeral=True
                )

        # Pick category from the panel message
        # The panel message embed footer stores the category id (set when /ticketpanel runs).
        category: discord.CategoryChannel | None = None
        msg = interaction.message
        if msg and msg.embeds:
            footer = msg.embeds[0].footer.text or ""
            if footer.startswith("cat:"):
                try:
                    cat_id = int(footer[4:])
                    cand = guild.get_channel(cat_id)
                    if isinstance(cand, discord.CategoryChannel):
                        category = cand
                except ValueError:
                    pass

        # Permissions: hide from everyone, show to author + bot + Manage Channels staff
        overwrites: dict = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, attach_files=True, read_message_history=True
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, manage_channels=True, manage_messages=True
            ),
        }
        for role in guild.roles:
            if role.permissions.manage_channels and not role.is_bot_managed():
                overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)

        try:
            channel = await guild.create_text_channel(
                name=f"ticket-{interaction.user.name}".lower()[:90],
                category=category,
                overwrites=overwrites,
                reason=f"Ticket opened by {interaction.user}",
            )
        except discord.Forbidden:
            return await interaction.response.send_message(
                "❌ I don't have permission to create channels here.", ephemeral=True
            )

        await self.db.add_ticket(channel.id, guild.id, interaction.user.id)

        embed = discord.Embed(
            title="🎫 New ticket",
            description=(
                f"Hello {interaction.user.mention}!\n\n"
                "Please describe your problem in detail. A staff member will be "
                "with you shortly. When you're done, run `/ticketclose` here to "
                "close this ticket."
            ),
            color=discord.Color.green(),
        )
        await channel.send(content=interaction.user.mention, embed=embed)
        await interaction.response.send_message(
            f"✅ Ticket created: {channel.mention}", ephemeral=True
        )

    # ---- /ticketpanel -----------------------------------------------------
    @app_commands.command(name="ticketpanel", description="Post a ticket panel in this channel.")
    @app_commands.describe(
        category="Category where ticket channels will be created",
        title="Embed title (optional)",
        description="Embed description (optional)",
    )
    @app_commands.default_permissions(manage_channels=True)
    @app_commands.guild_only()
    async def ticketpanel(
        self,
        interaction: discord.Interaction,
        category: discord.CategoryChannel,
        title: str = "Need help?",
        description: str = "Click the button below to open a private support ticket.",
    ):
        if not isinstance(interaction.channel, discord.TextChannel):
            return await interaction.response.send_message(
                "❌ Use this in a text channel.", ephemeral=True
            )
        embed = discord.Embed(title=title, description=description, color=discord.Color.blurple())
        # Stash category id in footer so the button knows where to put new ticket channels.
        embed.set_footer(text=f"cat:{category.id}")
        await interaction.channel.send(embed=embed, view=TicketPanelView(self))
        await interaction.response.send_message("✅ Panel posted.", ephemeral=True)

    # ---- /ticketclose -----------------------------------------------------
    @app_commands.command(name="ticketclose", description="Close (delete) this ticket channel.")
    @app_commands.guild_only()
    async def ticketclose(self, interaction: discord.Interaction):
        if not isinstance(interaction.channel, discord.TextChannel):
            return await interaction.response.send_message("Not a ticket.", ephemeral=True)
        owner = await self.db.get_ticket_owner(interaction.channel.id)
        if owner is None:
            return await interaction.response.send_message(
                "❌ This channel is not a tracked ticket.", ephemeral=True
            )

        # Allow the owner OR anyone with Manage Channels to close
        is_staff = (
            isinstance(interaction.user, discord.Member)
            and interaction.user.guild_permissions.manage_channels
        )
        if interaction.user.id != owner and not is_staff:
            return await interaction.response.send_message(
                "❌ Only the ticket owner or staff can close this ticket.", ephemeral=True
            )

        await interaction.response.send_message("🔒 Closing this ticket in a few seconds…")
        await self.db.remove_ticket(interaction.channel.id)
        try:
            await interaction.channel.delete(reason=f"Ticket closed by {interaction.user}")
        except discord.Forbidden:
            await interaction.followup.send("❌ I lack permission to delete this channel.")


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Tickets(bot, bot.db))  # type: ignore[attr-defined]
